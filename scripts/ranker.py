#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""brain 순위 검색 - 낱말이 그대로 맞지 않아도 지금 하는 일과 가까운 기억을 순위로 고른다. thalamus(훅)와 recall.sh(nbsearch)가 함께 쓴다.

색인: .active/cache/rank.sqlite (SQLite FTS5). 기억 하나가 한 줄이고 칸이 셋이다
  title  파일 이름의 낱말과 제목(결론 한 문장)        가중 3
  line   그 기억을 가리키는 색인 줄(해마가 쓴 증상, 식별자, 동의어 - 기억에 붙은 문맥이다)   가중 2
  body   본문                                          가중 1
낱말: 한국어는 조사를 뗀 어간과 두 글자 조각(#가나), 식별자는 통째와 camelCase, _ 조각, 영어는 원형과 어간(stem.py)을 함께 넣고 어간은 문장 검색만 쓴다. 색인과 질의를 같은 규칙으로 자른다.
갱신: 바뀐 파일(수정 시각, 크기)만 다시 넣는다. 훅은 CHECK_SEC 에 한 번만 파일을 훑는다.
순위: 질의마다 BM25 순위를 내고, 사용 이력(최근에 열린 기억), 함께 열린 기억(같은 세션에서 연 짝)의 순위와 RRF 로 합친다.
기권: 순위는 늘 무언가를 내놓는다. 믿을 만한지는 confidence 가 따로 본다 - 제목과 색인 줄에 드문 낱말이 얼마나 맞았나.
FTS5 가 없는 파이썬이면 Ranker.ok 가 False 이고 search 는 파일을 직접 읽어 같은 식으로 계산한다(느려서 훅은 쓰지 않는다).

명령행: ranker.py build | search --root <경로> <글>   (확인용)
"""
import collections
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nbsearch as ns  # noqa: E402
from stem import stem  # noqa: E402

VERSION = '5'           # 색인 형식 - 자르는 규칙이나 칸을 바꾸면 올린다(다시 만든다)
WEIGHT = (3.0, 2.0, 1.0)
RRF_K = 8               # 순위 융합 상수 - 작을수록 앞 순위를 더 믿는다
CHECK_SEC = 60          # 훅이 바뀐 파일을 다시 훑는 최소 간격(초)
HALF_DAYS = 5.0         # 사용 이력의 감쇠(일)
MAX_TERMS = 48          # 질의 낱말 상한 - 드문 것부터 남긴다
BODY_CHARS = 12000
WORD_RE = re.compile(r'[A-Za-z][A-Za-z0-9_]*|\d+|[\uac00-\ud7a3]+|[\u3040-\u30ff\u4e00-\u9fff]+')
CAMEL_RE = re.compile(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+')
SKIP_DIRS = ('_archive', '.hippocampus', 'scripts', 'refs')
# 어느 글에나 나와 뜻을 가르지 못하는 낱말 - 믿음을 셀 때 뺀다(순위에는 BM25 의 idf 가 알아서 낮춘다)
STOP = frozenset('the a an and or of to in on for is are was were be by at as it its this that with from not no do does did can will if then else '
                 'you your we our they i me my he she file files code run line name path use used using new old set get add all one two first last '
                 'when what how why which who user test check read edit write bash python python3 sed grep cat echo head tail json true false none null '
                 'src assets cs py js ts md sh txt users desktop http https www com'.split())
# 질의에서 빼는 영어 기능어 - 기억이 적은 저장소에서는 이런 낱말도 드물어 보여 순위를 흔든다
ASK = frozenset('a an the and or but if of to in on at by for from with as is are was were be been being am it its this that these those there here '
                'i me my mine we us our you your he him his she her they them their do does did doing done have has had having can could will would '
                'shall should may might must not no nor so than then too very just what which who whom whose when where why how'.split())
ASK |= frozenset('~' + stem(w) for w in ASK)


def tokens(text, grams=True, stems=False):
    """[글 → 색인 낱말] 색인과 질의가 같은 함수를 쓴다. stems 면 영어 낱말마다 어간(~pay)을 함께 낸다"""
    out = []
    for w in WORD_RE.findall(ns.nfc(text)):
        c = w[0]
        if '\uac00' <= c <= '\ud7a3':
            k = ns.word_key(w)
            if len(k) > 1:
                out.append(k)
            if grams and len(w) > 2:
                out += ['#' + w[i:i + 2] for i in range(len(w) - 1)]
        elif ord(c) > 0x3000:
            out += [w] if len(w) < 3 else ['#' + w[i:i + 2] for i in range(len(w) - 1)]
        else:
            lw = w.lower().strip('_')
            if lw:
                out.append(lw)
                if stems and lw.isalpha() and len(lw) > 2:
                    out.append('~' + stem(lw))
            parts = [x.lower() for y in w.split('_') for x in CAMEL_RE.findall(y)]
            if len(parts) > 1:
                out += [x for x in parts if len(x) > 2]
                if stems:
                    out += ['~' + stem(x) for x in parts if len(x) > 2 and x.isalpha()]
    return out


def title_of(text, rel):
    for line in text.split('\n', 6)[:6]:
        if line.startswith('# '):
            return line[2:].strip()
    return os.path.basename(rel)[:-3].replace('-', ' ')


def layers_of(slug, stack):
    out = ['projects/' + x for x in (slug or '').split(',') if x and x != '?']
    out += ['stacks/' + x for x in (stack or '').split(',') if x and x not in ('?', '-')]
    return out + ['common']


def layer_of(rel):
    p = rel.split('/')
    return '/'.join(p[:2]) if p[0] in ('projects', 'stacks') else p[0]


def rrf(lists, k=RRF_K):
    """[순위 융합] [(가중, [기억...])] → [(기억, 점수)] 점수 순"""
    s = collections.defaultdict(float)
    for w, items in lists:
        for i, x in enumerate(items):
            s[x] += w / (k + i + 1.0)
    return sorted(s.items(), key=lambda kv: (-kv[1], kv[0]))


class Ranker(object):
    def __init__(self, cx, active, check_sec=0, log=None):
        self.cx = cx
        self.active = active
        self.log = log or os.path.join(active, 'recall.log')
        self.ok = False
        self.db = None
        self._mem = None
        self._idf = {}
        try:
            import sqlite3
            p = os.path.join(active, 'cache', 'rank.sqlite')
            os.makedirs(os.path.dirname(p), exist_ok=True)
            for again in (False, True):
                try:
                    self.db = sqlite3.connect(p, timeout=0.4, isolation_level=None)
                    self._open()
                    break
                except sqlite3.OperationalError:   # 잠김, FTS5 없음
                    raise
                except sqlite3.DatabaseError:   # 깨진 파일 - 색인은 언제든 다시 만들 수 있으니 버린다
                    self.db.close()
                    if again:
                        raise
                    for x in ('', '-wal', '-shm'):
                        if os.path.exists(p + x):
                            os.remove(p + x)
            self.ok = True
            self.sync(check_sec)
        except Exception:   # 갱신만 실패했으면(다른 훅이 쓰는 중) 있는 색인으로 찾는다
            pass
        if self.ok:
            try:
                self.n = self.db.execute('SELECT count(*) FROM doc').fetchone()[0]
                self.ok = self.n > 0
            except Exception:
                self.ok = False

    # ---- 색인 ----
    def _open(self):
        c = self.db
        c.execute('PRAGMA journal_mode=WAL')
        c.execute('PRAGMA synchronous=OFF')
        c.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)')
        v = c.execute("SELECT v FROM meta WHERE k='version'").fetchone()
        if v is None or v[0] != VERSION:
            c.execute('BEGIN IMMEDIATE')
            for t in ('ft_v', 'ft', 'doc', 'opens', 'shown'):
                c.execute('DROP TABLE IF EXISTS ' + t)
            c.execute('DELETE FROM meta')
            c.execute("CREATE VIRTUAL TABLE ft USING fts5(title, line, body, content='', contentless_delete=1, tokenize=\"unicode61 remove_diacritics 0 tokenchars '#_~'\")")
            c.execute("CREATE VIRTUAL TABLE ft_v USING fts5vocab(ft, 'row')")
            c.execute('CREATE TABLE doc(id INTEGER PRIMARY KEY, rel TEXT UNIQUE, layer TEXT, sig TEXT, title TEXT, head TEXT, main INTEGER)')
            c.execute('CREATE TABLE opens(sid TEXT, rel TEXT, t INTEGER, PRIMARY KEY(sid, rel)) WITHOUT ROWID')
            c.execute('CREATE INDEX opens_rel ON opens(rel, t)')
            c.execute('CREATE TABLE shown(sid TEXT, rel TEXT, t INTEGER, PRIMARY KEY(sid, rel)) WITHOUT ROWID')
            c.execute('CREATE INDEX shown_rel ON shown(rel)')
            c.execute("INSERT INTO meta VALUES('version', ?)", (VERSION,))
            c.execute('COMMIT')

    def _meta(self, k, default=''):
        r = self.db.execute('SELECT v FROM meta WHERE k=?', (k,)).fetchone()
        return r[0] if r else default

    def sync(self, check_sec=0):
        """[바뀐 것만 다시 넣기] 파일은 check_sec 에 한 번만 훑고, 떠올림 기록은 늘 지난 자리 뒤만 읽는다"""
        now = time.time()
        fresh = now - float(self._meta('checked', '0') or 0) < check_sec
        size = os.path.getsize(self.log) if os.path.exists(self.log) else 0
        pos = int(self._meta('log_pos', '0') or 0)
        if fresh and size == pos:
            return
        c = self.db
        c.execute('BEGIN IMMEDIATE')
        try:
            if not fresh:
                self._sync_docs()
                c.execute("INSERT OR REPLACE INTO meta VALUES('checked', ?)", (str(now),))
            if size != pos:
                self._sync_log(0 if size < pos else pos)
            c.execute('COMMIT')
        except Exception:
            c.execute('ROLLBACK')
            raise

    def scan(self):
        """[기억 파일들] {상대 경로: 서명}과 색인 파일 목록. 색인 줄이 바뀌면 그 레이어 기억의 서명도 바뀐다"""
        docs, idx = {}, collections.defaultdict(list)

        def walk(d, rel, layer, top):
            try:
                ents = sorted(os.scandir(d), key=lambda e: e.name)
            except OSError:
                return
            for e in ents:
                n = e.name
                if n.startswith('.'):
                    continue
                r = rel + '/' + n
                if e.is_dir(follow_symlinks=False):
                    if n not in SKIP_DIRS:
                        walk(e.path, r, layer, False)
                elif n.endswith('.md'):
                    st = e.stat()
                    b = n.lower()
                    if top or b.startswith('index') or 'router' in b:
                        if top and b not in ('search-aliases.md', 'dormant.md'):
                            idx[layer].append((e.path, st.st_mtime_ns, st.st_size))
                    else:
                        docs[r] = '%d.%d' % (st.st_mtime_ns, st.st_size)

        for kind in ('projects', 'stacks'):
            try:
                names = sorted(os.listdir(os.path.join(self.cx, kind)))
            except OSError:
                names = []
            for n in names:
                if not n.startswith('.') and os.path.isdir(os.path.join(self.cx, kind, n)):
                    walk(os.path.join(self.cx, kind, n), '%s/%s' % (kind, n), '%s/%s' % (kind, n), True)
        walk(os.path.join(self.cx, 'common'), 'common', 'common', True)
        return docs, idx

    def lines(self, paths):
        """[색인 줄] {기억 상대 경로: 그것을 첫 링크로 가리키는 줄들} - 링크 글과 설명만 남긴다"""
        out = collections.defaultdict(str)
        for p, _, _ in paths:
            t = ns.read_text(p) or ''
            base = os.path.dirname(p)
            for line in t.split('\n'):
                lk = ns.first_link(line)
                if lk is None:
                    continue
                rel = ns.disp(os.path.relpath(ns.npath(os.path.join(base, line[lk[2]:lk[3]])), self.cx))
                out[rel] += ' ' + line[:lk[2] - 1] + ' ' + line[lk[4]:]
        return out

    def _sync_docs(self):
        c = self.db
        docs, idx = self.scan()
        old = {r: (i, s) for i, r, s in c.execute('SELECT id, rel, sig FROM doc')}
        old_ix = json.loads(self._meta('index_sig', '{}') or '{}')
        new_ix = {k: '|'.join('%s.%d.%d' % (os.path.basename(p), m, s) for p, m, s in v) for k, v in idx.items()}
        todo = set(r for r, s in docs.items() if r not in old or old[r][1] != s)
        moved = set(k for k in set(old_ix) | set(new_ix) if old_ix.get(k) != new_ix.get(k))
        lines = {}
        for k in moved | set(layer_of(r) for r in todo):
            lines.update(self.lines(idx.get(k, [])))
        if moved:   # 색인 파일이 바뀐 레이어는 줄이 실제로 달라진 기억만 다시 넣는다
            heads = dict(c.execute('SELECT rel, head FROM doc'))
            for r in docs:
                if layer_of(r) in moved and r not in todo and self._head(r, None, lines.get(r, ''), heads.get(r)) is None:
                    todo.add(r)
        for r in set(old) - set(docs):
            c.execute('DELETE FROM ft WHERE rowid=?', (old[r][0],))
            c.execute('DELETE FROM doc WHERE id=?', (old[r][0],))
        for r in sorted(todo):
            t = ns.read_text(os.path.join(self.cx, r))
            if t is None:
                continue
            title = title_of(t, r)
            line = lines.get(r, '')
            if r in old:
                c.execute('DELETE FROM ft WHERE rowid=?', (old[r][0],))
                c.execute('DELETE FROM doc WHERE id=?', (old[r][0],))
            head = self._head(r, title, line, None)
            cur = c.execute('INSERT INTO doc(rel, layer, sig, title, head, main) VALUES(?,?,?,?,?,?)',
                            (r, layer_of(r), docs[r], title, head, 1 if line else 0))
            slug = os.path.basename(r)[:-3].replace('-', ' ')
            c.execute('INSERT INTO ft(rowid, title, line, body) VALUES(?,?,?,?)',
                      (cur.lastrowid, ' '.join(tokens(slug + ' ' + title, stems=True)), ' '.join(tokens(line, stems=True)), ' '.join(tokens(t[:BODY_CHARS], stems=True))))
        c.execute("INSERT OR REPLACE INTO meta VALUES('index_sig', ?)", (json.dumps(new_ix),))

    @staticmethod
    def _head(rel, title, line, prev):
        """[머리 낱말] '제목 낱말 | 색인 줄 낱말'. prev 를 주면 색인 줄이 같은지만 본다(같으면 prev, 다르면 None)"""
        lt = ' '.join(sorted(set(tokens(line, False))))
        if prev is not None:
            return prev if prev.split('|', 1)[-1] == lt else None
        if title is None:
            return None
        return ' '.join(sorted(set(tokens(os.path.basename(rel)[:-3].replace('-', ' ') + ' ' + title, False)))) + '|' + lt

    def _sync_log(self, pos):
        """[떠올림 기록 → 열람, 떠올림 표] 지난 자리 뒤의 온전한 줄만"""
        c = self.db
        if pos == 0:
            c.execute('DELETE FROM opens')
            c.execute('DELETE FROM shown')
        with open(self.log, 'rb') as f:
            f.seek(pos)
            data = f.read()
        end = data.rfind(b'\n') + 1
        for raw in data[:end].split(b'\n'):
            if b'"open"' not in raw and b'"shown"' not in raw:
                continue
            try:
                d = json.loads(raw)
            except ValueError:
                continue
            sid, t = d.get('sid') or '', int(d.get('t') or 0)
            if d.get('ev') == 'open' and d.get('body'):
                c.execute('INSERT OR IGNORE INTO opens VALUES(?,?,?)', (sid, d['body'], t))
            for r in d.get('shown') or []:
                c.execute('INSERT OR IGNORE INTO shown VALUES(?,?,?)', (sid, r, t))
        c.execute("INSERT OR REPLACE INTO meta VALUES('log_pos', ?)", (str(pos + end),))

    # ---- 질의 ----
    def idf(self, w):
        """[드문 정도] 많은 기억에 나온 낱말일수록 0 에 가깝다. 색인에 없는 낱말은 0"""
        v = self._idf.get(w)
        if v is None:
            r = self.db.execute('SELECT doc FROM ft_v WHERE term=?', (w,)).fetchone()
            d = r[0] if r else 0
            v = self._idf[w] = math.log(1 + (self.n - d + .5) / (d + .5)) if d else 0.0
        return v

    def terms(self, text, stems=False):
        ws, words = [], tokens(text, stems=stems)
        if stems:   # 문장 질의는 영어 낱말을 어간으로만 찾는다 (원형까지 넣으면 같은 낱말을 두 번 센다)
            words = [w for w in words if '~' + stem(w) not in words]
        for w in words:
            if w not in ws and w not in ASK:
                ws.append(w)
        ws = [w for w in ws if self.idf(w) > 0.35]
        if len(ws) > MAX_TERMS:
            keep = set(sorted(ws, key=lambda w: -self.idf(w))[:MAX_TERMS])
            ws = [w for w in ws if w in keep]
        return ws

    def bm25(self, text, layers, limit=60, cols=None, skip=(), stems=False):
        """[질의 하나의 순위] [(기억, 점수)]. stems 는 사람이 쓴 문장에만 켠다 - 도구 단계에는 식별자가 많아 어간으로 뭉치면 순위가 나빠진다(실제 작업 505건, 상위 10개 47.3% → 45.0%)"""
        ws = self.terms(text, stems)
        if not ws:
            return []
        q = ' OR '.join('"%s"' % w for w in ws)
        if cols:
            q = '{%s} : (%s)' % (cols, q)
        ph = ','.join('?' * len(layers))
        rows = self.db.execute('SELECT d.rel, -bm25(ft, %f, %f, %f) s FROM ft JOIN doc d ON d.id = ft.rowid WHERE ft MATCH ? AND d.layer IN (%s) '
                               'ORDER BY s DESC LIMIT ?' % (WEIGHT + (ph,)), [q] + list(layers) + [limit + len(skip)]).fetchall()
        return [(r, s) for r, s in rows if r not in skip][:limit]

    def used(self, layers, now=None, limit=60, skip=()):
        """[사용 이력 순위] 세션이 최근에, 자주 연 기억"""
        now = now or time.time()
        ph = ','.join('?' * len(layers))
        s = collections.defaultdict(float)
        for r, t in self.db.execute('SELECT o.rel, o.t FROM opens o JOIN doc d ON d.rel = o.rel WHERE d.layer IN (%s) AND o.t < ? AND o.t > ?' % ph,
                                    list(layers) + [now, now - 45 * 86400]):
            if r not in skip:
                s[r] += math.exp(-(now - t) / 86400.0 / HALF_DAYS)
        return sorted(s.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]

    def together(self, seeds, layers, now=None, limit=60, skip=()):
        """[함께 열린 기억] 이번 세션이 연 기억(seeds)을 전에 같이 연 세션들이 열었던 다른 기억. 흔히 열리는 것은 낮춘다"""
        if not seeds:
            return []
        now = now or time.time()
        s = collections.defaultdict(float)
        for x in list(seeds)[-6:]:
            for r, n in self.db.execute('SELECT b.rel, count(*) FROM opens a JOIN opens b ON b.sid = a.sid WHERE a.rel = ? AND b.rel != a.rel AND a.t < ? AND b.t < ? '
                                        'GROUP BY b.rel', (x, now, now)):
                s[r] += n
        lay = set(layers)
        out = []
        for r, v in s.items():
            if r in skip or r in seeds or layer_of(r) not in lay:
                continue
            tot = self.db.execute('SELECT count(*) FROM opens WHERE rel = ? AND t < ?', (r, now)).fetchone()[0]
            out.append((r, v / math.sqrt(1.0 + tot)))
        return sorted(out, key=lambda kv: (-kv[1], kv[0]))[:limit]

    def ignored(self, rels):
        """[떠올려도 열리지 않은 기억] 다섯 세션 넘게 떠올렸는데 한 번도 안 열린 것 - 순위만 낮춘다"""
        out = set()
        for r in rels:
            n = self.db.execute('SELECT count(*) FROM shown WHERE rel = ?', (r,)).fetchone()[0]
            if n >= 5 and not self.db.execute('SELECT 1 FROM opens WHERE rel = ? LIMIT 1', (r,)).fetchone():
                out.add(r)
        return out

    def scale(self):
        """[Scale of idf] makes a word that only one memory has weigh 7 whatever the number of memories (the thresholds were chosen on a store of 1,500, where its idf is 6.9)"""
        return 7.0 / math.log(1 + (max(self.n, 2) - 0.5) / 1.5)

    def content(self, text):
        """[Content words] the whole words of a text (no pieces) that are not common words or numbers"""
        return set(w for w in tokens(text, False) if w not in STOP and len(w) > 1 and not w.isdigit())

    def weight(self, text):
        """[Weight of a text] the most that confidence can give for it: the sum over all of its content words. It grows with the length of the text"""
        k = self.scale()
        return k * sum(self.idf(w) for w in self.content(text))

    def confidence(self, text, rels):
        """[믿을 만한가] {기억: (머리 일치, 제목 일치, 맞은 낱말)} - 질의의 온전한 낱말(조각 제외, 흔한 낱말 제외) 가운데 제목이나 색인 줄에 있는 것의 드문 정도 합"""
        q, k = self.content(text), self.scale()
        out = {}
        for r in rels:
            row = self.db.execute('SELECT head FROM doc WHERE rel = ?', (r,)).fetchone()
            if not row:
                continue
            a, _, b = row[0].partition('|')
            ta, tb = set(a.split()), set(b.split())
            hit = sorted(q & (ta | tb), key=lambda w: -self.idf(w))
            out[r] = (k * sum(self.idf(w) for w in hit), k * sum(self.idf(w) for w in hit if w in ta), hit)
        return out

    def titles(self, rels):
        out = {}
        for r in rels:
            row = self.db.execute('SELECT title FROM doc WHERE rel = ?', (r,)).fetchone() if self.db else None
            out[r] = row[0] if row else title_of(ns.read_text(os.path.join(self.cx, r)) or '', r)
        return out

    def rank(self, layers, steps=(), now='', prompt='', seeds=(), t=None, skip=(), limit=10):
        """[융합 순위] 최근 단계들, 지금 하는 일, 요청 글, 사용 이력, 함께 열린 기억의 순위를 합친다. [(기억, 점수)]
        - 가중은 2026-12 대화록 재생으로 정했다(benchmarks/replay): 앞 기간에서 고르고 뒤 기간에서 확인 - 상위 10개 적중이 문맥만 28%, 합치면 43%
        """
        ls = []
        ctx = '\n'.join(list(steps) + [now] if now else steps)
        if ctx:
            ls.append((1.0, [r for r, _ in self.bm25(ctx, layers, skip=skip)]))
            ls.append((0.5, [r for r, _ in self.bm25(ctx, layers, cols='title line', skip=skip)]))
        if now and steps:
            ls.append((0.7, [r for r, _ in self.bm25(now, layers, skip=skip)]))
        if prompt:
            ls.append((0.7, [r for r, _ in self.bm25(prompt, layers, skip=skip)]))
        ls.append((1.2, [r for r, _ in self.used(layers, t, skip=skip)]))
        if seeds:
            ls.append((1.0, [r for r, _ in self.together(seeds, layers, t, skip=skip)]))
        out = rrf(ls)[:limit * 2]
        low = self.ignored([r for r, _ in out])
        out = sorted(((r, s * (0.7 if r in low else 1.0)) for r, s in out), key=lambda kv: (-kv[1], kv[0]))
        return out[:limit]

    def search(self, text, layers, limit=5):
        """[직접 검색의 순위] 사람이나 세션이 친 낱말 - 낱말 순위에 사용 이력을 조금 섞는다. FTS5 가 없으면 파일을 읽어 계산한다"""
        if not self.ok:
            return self._plain(text, layers, limit)
        a = self.bm25(text, layers, stems=True)
        if not a:
            return []
        have = set(r for r, _ in a)
        return rrf([(1.0, [r for r, _ in a]), (1.0, [r for r, _ in self.bm25(text, layers, cols='title line', stems=True)]),
                    (0.3, [r for r, _ in self.used(layers) if r in have])])[:limit]

    def _plain(self, text, layers, limit):
        docs, idx = self.scan()
        lines = {}
        for k in layers:
            lines.update(self.lines(idx.get(k, [])))
        tf, dl, df = {}, {}, collections.Counter()
        q = set(tokens(text, stems=True)) - ASK
        for r in docs:
            if layer_of(r) not in layers:
                continue
            t = ns.read_text(os.path.join(self.cx, r)) or ''
            c = collections.Counter()
            for s, w in ((os.path.basename(r)[:-3].replace('-', ' ') + ' ' + title_of(t, r), WEIGHT[0]), (lines.get(r, ''), WEIGHT[1]), (t[:BODY_CHARS], WEIGHT[2])):
                for x, n in collections.Counter(tokens(s, stems=True)).items():
                    c[x] += w * n
            dl[r] = sum(c.values())
            tf[r] = {x: c[x] for x in q if x in c}
            df.update(tf[r].keys())
        if not dl:
            return []
        avg = sum(dl.values()) / len(dl)
        out = []
        for r, c in tf.items():
            s = sum(math.log(1 + (len(dl) - df[x] + .5) / (df[x] + .5)) * n * 2.2 / (n + 1.2 * (.25 + .75 * dl[r] / avg)) for x, n in c.items())
            if s:
                out.append((r, s))
        return sorted(out, key=lambda kv: (-kv[1], kv[0]))[:limit]


def main():
    a = sys.argv[1:]
    brain = os.path.dirname(HERE)
    if a[:1] == ['build']:
        t = time.time()
        r = Ranker(os.path.join(brain, 'cortex'), os.path.join(brain, '.active'))
        print('기억 %d개, %.0fms%s' % (getattr(r, 'n', 0), (time.time() - t) * 1000, '' if r.ok else ' (FTS5 없음 - 훅은 순위 검색을 쓰지 않는다)'))
        return 0
    if a[:1] == ['search'] and len(a) > 1:
        import thalamus
        root = os.getcwd()
        a = a[1:]
        if a[0] == '--root':
            root, a = a[1], a[2:]
        sc = thalamus.search_scope(root)
        r = Ranker(os.path.join(brain, 'cortex'), os.path.join(brain, '.active'))
        text = ' '.join(a)
        res = r.search(text, layers_of(sc[1], sc[2]))
        conf = r.confidence(text, [x for x, _ in res]) if r.ok else {}
        for rel, s in res:
            print('%.4f %5.1f %s | %s' % (s, conf.get(rel, (0,))[0], rel, r.titles([rel])[rel][:90]))
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main())
