#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""brain 재생 벤치 - 지난 대화록의 요청과 도구 호출을 훅(thalamus.hook)에 그대로 다시 넣어, 떠올림이 실제로 쓸모 있었는지 잰다. 모델은 부르지 않는다(비용 0).

사용: python3 replay_eval.py [hook|rank|search|latency|all] [옵션]
  hook     훅 떠올림: 세션이 연 기억을 미리 떠올린 비율, 떠올린 것을 세션이 연 비율, 세션당 주입 글자, 도구 종류별 훅 동작 비율
  rank     순위 검색(ranker.py): 세션이 기억을 처음 연 순간의 작업 문맥으로 순위를 매겨 @1/@3/@5/@10 을 잰다
  search   직접 검색(recall.sh): 세션이 실제로 찾은 낱말로 다시 찾아 결과 없음 비율을 잰다
  latency  훅 프로세스를 실제로 띄워 지연(p50, p95)을 잰다
옵션:
  --brain <폴더>      기억과 기록이 있는 설치본 (기본 ~/.claude/skills/brain). 읽기만 한다
  --scripts <폴더>    시험할 코드의 scripts 폴더 (기본: 이 저장소의 scripts)
  --settings <파일>   훅 매처를 읽을 settings.json. 없으면 시험할 코드의 thalamus.HOOKS, 그것도 없으면 모든 도구를 넣는다
  --projects <폴더>   대화록 폴더 (기본 ~/.claude/projects)
  --days <N>          최근 N일 (기본 30)      --until <YYYY-MM-DD>  이 날짜 전까지만
  --jobs <N>          프로세스 수 (기본 8)    --json <파일>          결과를 JSON 으로도 쓴다
  --set <JSON>        시험할 코드의 thalamus 상수를 바꾼다 (예: '{"NEED_TOOL": 0}')
  --dump <파일>       떠올림마다 한 줄(문맥, 기억)을 쓴다 - judge.py 의 입력. 대화 내용이 들어가므로 .active/bench 아래에만 둔다

읽는 법
- 정답은 '세션이 그 기억을 열었다' 이다. 세션은 옛 훅이 보여 준 것을 보고 움직였으므로 옛 방식에 조금 유리한 지표다. 관련도는 judge.py 로 따로 잰다
- 같은 첫 요청으로 시작한 세션이 8개 이상이면 자동 실행으로 보고 뺀다. 해마, brain 폴더의 세션도 뺀다
- 기억은 지금 저장소를 쓴다. 이름 끝 날짜나 만든 날이 사건보다 늦은 기억은 떠올렸어도 세지 않는다
"""
import collections
import glob
import io
import json
import multiprocessing as mp
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
FILE_TOOLS = {'codetab_read': 'read', 'code_read': 'read', 'unity_read': 'read', 'file_read': 'read',
              'codetab_edit': 'edit', 'code_write': 'edit', 'unity_write': 'edit'}
SKIP_PROMPT = ('[Request interrupted', 'This session is being continued', 'Caveat:', 'Base directory')
SLUG_DAY = re.compile(r'-(\d{4}-\d{2}-\d{2})$')
A = {}   # 명령행 값 - 자식 프로세스가 물려받는다(fork)


def arg(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default


def setup():
    A['brain'] = os.path.abspath(os.path.expanduser(arg('--brain', '~/.claude/skills/brain')))
    A['scripts'] = os.path.abspath(os.path.expanduser(arg('--scripts', os.path.join(REPO, 'scripts'))))
    A['projects'] = os.path.abspath(os.path.expanduser(arg('--projects', '~/.claude/projects')))
    A['days'] = float(arg('--days', '30'))
    A['until'] = arg('--until')
    A['jobs'] = int(arg('--jobs', '8'))
    A['settings'] = arg('--settings')
    A['dump'] = arg('--dump')
    A['set'] = json.loads(arg('--set', '{}'))


def load():
    """[시험할 코드 싣기] 기억과 기록은 설치본에서 읽고, 상태와 기록은 임시 폴더에만 쓴다"""
    sys.dont_write_bytecode = True
    sys.path.insert(0, A['scripts'])
    import thalamus as T
    T.BRAIN = A['brain']
    T.CX = os.path.join(A['brain'], 'cortex')
    tmp = tempfile.mkdtemp(prefix='run-', dir=A['tmp'])
    T.ACTIVE = tmp
    T.STATE_DIR = os.path.join(tmp, 'recall')
    T.LOG = os.path.join(tmp, 'recall.log')
    if hasattr(T, 'open_ranker') and A.get('rank_dir'):
        r = PastRanker(T)
        T.open_ranker = lambda: r
    for k, v in A.get('set', {}).items():
        setattr(T, k, v)
    return T, tmp


class PastRanker(object):
    """[그때의 순위 검색] 사용 이력은 사건보다 앞선 것만 쓰고, 그때 없던 기억은 뺀다. 색인은 한 번 만들어 자식 프로세스들이 함께 읽는다"""

    def __init__(self, T):
        import ranker
        self.r = ranker.Ranker(T.CX, A['rank_dir'], 10 ** 9, log=os.path.join(A['brain'], '.active', 'recall.log'))
        self.births = sorted((born(T.CX, x[0]), x[0]) for x in self.r.db.execute('SELECT rel FROM doc'))
        self.t = time.time()

    def __getattr__(self, k):
        return getattr(self.r, k)

    def rank(self, *a, **k):
        import bisect
        late = set(x for _, x in self.births[bisect.bisect_left(self.births, (self.t, '')):])
        k.update(t=self.t, skip=set(k.get('skip') or ()) | late)
        return self.r.rank(*a, **k)


def build_ranker():
    """[순위 색인 한 번 만들기] 시험할 코드에 ranker.py 가 있을 때만"""
    if os.path.isfile(os.path.join(A['scripts'], 'ranker.py')):
        sys.path.insert(0, A['scripts'])
        import ranker
        d = tempfile.mkdtemp(prefix='rank-', dir=A['tmp'])
        ranker.Ranker(os.path.join(A['brain'], 'cortex'), d, log=os.path.join(A['brain'], '.active', 'recall.log')).db.close()
        A['rank_dir'] = d


def matchers(T):
    """[훅 매처] {사건: [정규식]} - 빈 목록이면 그 사건은 모두 받는다"""
    want = None
    if A['settings']:
        want = []
        for ev, gs in json.load(open(os.path.expanduser(A['settings']), encoding='utf-8')).get('hooks', {}).items():
            for g in gs:
                if any('scripts/thalamus.py' in (h.get('command') or '') for h in g.get('hooks', [])):
                    want.append((ev, g.get('matcher')))
    elif hasattr(T, 'HOOKS'):
        want = T.HOOKS
    if want is None:
        return None
    out = {}
    for ev, m in want:
        out.setdefault(ev, [])
        if m not in (None, '', '*'):
            out[ev].append(re.compile('^(?:%s)$' % m))
    return out


def fires(mt, ev, tool):
    return mt is None or (ev in mt and (not tool or not mt[ev] or any(x.match(tool) for x in mt[ev])))


# ---------------------------------------------------------------- 대화록
def sessions():
    since = time.time() - A['days'] * 86400
    fs = [f for f in glob.glob(os.path.join(A['projects'], '*', '*.jsonl'))
          if os.path.getmtime(f) > since and not os.path.basename(os.path.dirname(f)).startswith('-private-') and 'brain-cortex' not in f]
    fs.sort(key=lambda f: -os.path.getsize(f))
    with mp.get_context('fork').Pool(A['jobs']) as p:
        first = p.map(first_prompt, fs, chunksize=8)
    n = collections.Counter(x for x in first if x)
    auto = set(f for f, x in zip(fs, first) if x and n[x] >= 8)
    return [f for f in fs if f not in auto], len(auto)


def user_text(r):
    m = (r.get('message') or {}).get('content')
    if isinstance(m, str):
        return m
    if isinstance(m, list) and not any(isinstance(b, dict) and b.get('type') == 'tool_result' for b in m):
        return '\n'.join(b.get('text') or '' for b in m if isinstance(b, dict) and b.get('type') == 'text')
    return ''


def first_prompt(f):
    for line in open(f, encoding='utf-8', errors='replace'):
        if '"type":"user"' in line:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            t = '' if r.get('isMeta') or r.get('isSidechain') else user_text(r)
            if t and not t.startswith('<command-'):
                return ' '.join(t.split())[:60]
    return ''


def when(r):
    try:
        import calendar
        return calendar.timegm(time.strptime(r['timestamp'][:19], '%Y-%m-%dT%H:%M:%S'))
    except (KeyError, ValueError, TypeError):
        return 0


def events(f):
    """[대화록 → 훅 입력들] 실제로 훅이 받는 순서대로: 세션 시작, 요청, 도구 앞, 도구 뒤, 압축"""
    calls = {}
    cwd = ''
    started = False
    sid = os.path.basename(f)[:-6]
    since = time.time() - A['days'] * 86400
    until = time.mktime(time.strptime(A['until'], '%Y-%m-%d')) if A['until'] else 9e18
    for line in open(f, encoding='utf-8', errors='replace'):
        if '"type":"user"' not in line and '"type":"assistant"' not in line:
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get('isSidechain') or r.get('type') not in ('user', 'assistant'):
            continue
        cwd = r.get('cwd') or cwd
        t = when(r)
        if t < since or t > until:
            continue
        base = {'session_id': sid, 'cwd': cwd}
        if not started:
            started = True
            yield t, dict(base, hook_event_name='SessionStart', source='startup')
        if r.get('isCompactSummary'):
            yield t, dict(base, hook_event_name='SessionStart', source='compact')
            continue
        content = (r.get('message') or {}).get('content')
        if r['type'] == 'assistant':
            for b in content if isinstance(content, list) else []:
                if isinstance(b, dict) and b.get('type') == 'tool_use':
                    e = dict(base, tool_name=b.get('name') or '', tool_input=b.get('input') or {}, tool_use_id=b.get('id'))
                    calls[b.get('id')] = e
                    yield t, dict(e, hook_event_name='PreToolUse')
            continue
        res = [b for b in content if isinstance(b, dict) and b.get('type') == 'tool_result'] if isinstance(content, list) else []
        for b in res:
            e = calls.pop(b.get('tool_use_id'), None)
            if not e:
                continue
            body = b.get('content')
            if b.get('is_error'):
                txt = body if isinstance(body, str) else '\n'.join(x.get('text') or '' for x in body or [] if isinstance(x, dict))
                yield t, dict(e, hook_event_name='PostToolUseFailure', error=txt)
            else:
                tr = r.get('toolUseResult')
                yield t, dict(e, hook_event_name='PostToolUse', tool_response=tr if e['tool_name'] == 'Bash' and isinstance(tr, dict) else body)
        if not res and not r.get('isMeta'):
            p = user_text(r)
            if p and not p.startswith(SKIP_PROMPT) and not p.startswith(('<command-', '<local-command', '/')):
                yield t, dict(base, hook_event_name='UserPromptSubmit', prompt=p)


def born(cx, rel, memo={}):
    """[기억이 생긴 날] 파일 이름 끝 날짜, 없으면 파일을 만든 시각"""
    if rel not in memo:
        m = SLUG_DAY.search(rel[:-3])
        if m:
            memo[rel] = time.mktime(time.strptime(m.group(1), '%Y-%m-%d'))
        else:
            try:
                st = os.stat(os.path.join(cx, rel))
                memo[rel] = min(getattr(st, 'st_birthtime', st.st_mtime), st.st_mtime)
            except OSError:
                memo[rel] = 9e18
    return memo[rel]


def editor_tool(name, ti):
    """[에디터 파일 도구인가] (종류, tab_call 로 감쌌나) 또는 (None, False)"""
    m = re.match(r'^mcp__(.+?)__(.+)$', name)
    if not m or not re.search('editor|nstudio', m.group(1)):
        return None, False
    t, wrap = m.group(2), False
    if t == 'tab_call':
        t, wrap = str(ti.get('tool') or '').split('__')[-1], True
        ti = ti.get('input') if isinstance(ti.get('input'), dict) else {}
    if not isinstance(ti.get('path') or ti.get('file'), str):
        return None, False
    return FILE_TOOLS.get(t), wrap


# ---------------------------------------------------------------- 1. 훅 떠올림
def hook_one(f):
    T, tmp = load.cache if hasattr(load, 'cache') else load()
    load.cache = (T, tmp)
    mt = matchers(T)
    recs, outs = [], []
    T.log = recs.append
    T.emit = lambda ev, text: outs.append(text)
    c = collections.Counter()
    shown = {}      # 기억 -> (순번, 사건 종류)
    opened = {}
    dump = []
    ctx = collections.deque(maxlen=4)
    prompt = ''
    for n, (t, d) in enumerate(events(f)):
        ev, tool = d['hook_event_name'], d.get('tool_name') or ''
        ed, wrap = editor_tool(tool, d.get('tool_input') or {}) if tool.startswith('mcp__') else (None, False)
        target = ed and ev == ('PreToolUse' if ed == 'edit' else 'PostToolUse')
        if target:
            c['editor'] += 1
            c['editor_wrapped'] += wrap
        if ev == 'UserPromptSubmit':
            prompt = T.clean_prompt(d['prompt']) if hasattr(T, 'clean_prompt') else d['prompt']
            c['prompts'] += 1
        if not fires(mt, ev, tool):
            continue
        if target:
            c['editor_matched'] += 1
            if T.classify(d)[0] is not None:
                c['editor_fired'] += 1
        del recs[:], outs[:]
        if A.get('rank_dir'):
            T.open_ranker().t = t
        sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps(d).encode('utf-8', 'replace')), encoding='utf-8')
        so, sys.stdout = sys.stdout, io.StringIO()
        try:
            T.hook()
        except Exception as e:
            c['errors'] += 1
            c['error:' + e.__class__.__name__] += 1
        finally:
            sys.stdout = so
        if ev == 'PreToolUse':
            c['calls'] += 1
        for r in recs:
            if r.get('ev') == 'open':
                opened.setdefault(r['body'], n)
            for i, rel in enumerate(r.get('shown') or []):
                if born(T.CX, rel) > t:
                    c['future'] += 1
                    continue
                shown.setdefault(rel, (n, r['ev']))
                c['shown_' + r['ev']] += 1
                if A['dump']:
                    dump.append({'sid': d['session_id'], 't': t, 'ev': r['ev'], 'mem': rel, 'cues': r.get('cues'), 'conf': (r.get('conf') or [None] * 9)[i], 'prompt': prompt[-700:],
                                 'steps': list(ctx), 'now': step_text(d)})
            if r.get('shown'):
                c['chars'] += r.get('chars') or 0
                c['events'] += 1
            if r.get('ev') == 'orient':
                c['orient'] += 1
                c['orient_chars'] += r.get('chars') or 0
        if ev == 'PreToolUse':
            ctx.append(step_text(d))
    for rel, n in opened.items():
        c['opened'] += 1
        c['covered'] += rel in shown and shown[rel][0] < n
    for rel, (n, ev) in shown.items():
        hit = rel in opened and opened[rel] > n
        c['shown'] += 1
        c['hit'] += hit
        c['uniq_' + ev] += 1
        c['hit_' + ev] += hit
    c['sessions'] += 1
    c['sessions_shown'] += bool(shown)
    return c, dump


def step_text(d):
    ti = d.get('tool_input') or {}
    if isinstance(ti.get('input'), dict):
        ti = ti['input']
    t = ti.get('file_path') or ti.get('path') or ti.get('file') or ti.get('command') or ti.get('query') or ti.get('pattern') or ti.get('description') or ''
    return ((d.get('tool_name') or '').split('__')[-1] + ' ' + str(t))[:300] if d.get('tool_name') else ''


def pct(a, b):
    return '%.1f%%' % (100.0 * a / b) if b else '-'


def run_hook(fs):
    build_ranker()
    with mp.get_context('fork').Pool(A['jobs']) as p:
        rs = p.map(hook_one, fs, chunksize=1)
    c = sum((r[0] for r in rs), collections.Counter())
    if A['dump']:
        os.makedirs(os.path.dirname(os.path.abspath(A['dump'])), exist_ok=True)
        with open(A['dump'], 'w', encoding='utf-8') as f:
            for _, d in rs:
                for x in d:
                    f.write(json.dumps(x, ensure_ascii=False) + '\n')
    if A.get('rank_dir'):
        shutil.rmtree(A['rank_dir'], ignore_errors=True)
    kinds = [k[5:] for k in c if k.startswith('uniq_')]
    out = {'sessions': c['sessions'], 'tool_calls': c['calls'], 'errors': c['errors'],
           'editor_calls': c['editor'], 'editor_matched': pct(c['editor_matched'], c['editor']), 'editor_fired': pct(c['editor_fired'], c['editor']),
           'opened': c['opened'], 'covered': pct(c['covered'], c['opened']), 'shown': c['shown'], 'opened_after_shown': pct(c['hit'], c['shown']),
           'sessions_with_recall': c['sessions_shown'], 'chars_per_session': c['chars'] // max(1, c['sessions_shown']),
           'by_event': {k: '%d, %s' % (c['uniq_' + k], pct(c['hit_' + k], c['uniq_' + k])) for k in sorted(kinds)},
           'orient': c['orient'], 'orient_chars': c['orient_chars'] // max(1, c['orient'])}
    if c['errors']:
        out['error_kinds'] = {k[6:]: v for k, v in c.items() if k.startswith('error:')}
    return out


# ---------------------------------------------------------------- 3. 직접 검색
def search_one(f):
    """[세션이 부른 recall.sh] (작업 폴더, 낱말, 그 뒤 처음 연 기억)"""
    T, _ = load.cache if hasattr(load, 'cache') else load()
    load.cache = (T, _)
    out, wait = [], []
    for t, d in events(f):
        if d['hook_event_name'] != 'PreToolUse' or d.get('tool_name') != 'Bash':
            continue
        cmd = d['tool_input'].get('command') or ''
        ops = T.cortex_opens(cmd)
        for w in wait:
            if ops and w[3] is None:
                w[3] = ops[0]
        for m in T.RECALL_SH_RE.finditer(cmd):
            import shlex
            try:
                a = shlex.split(m.group(1))
            except ValueError:
                a = m.group(1).split()
            root = d['cwd']
            if a[:1] == ['--root'] and len(a) > 1:
                root, a = a[1], a[2:]
            for x in a:
                if x and not x.startswith('-') and not any(ch in x for ch in '<>$'):
                    w = [root, x, t, None]
                    out.append(w)
                    wait.append(w)
    return out


def run_search(fs):
    with mp.get_context('fork').Pool(A['jobs']) as p:
        rows = [w for r in p.map(search_one, fs, chunksize=2) for w in r]
    build_ranker()
    T, _ = load()
    import nbsearch as ns
    c = collections.Counter()
    ctxs = {}
    finds = {}
    ms = []
    for root, name, t, nxt in rows:
        sc = T.search_scope(root) if hasattr(T, 'search_scope') else (T.scope(root) or (None, '?', '-'))
        key = tuple(sc[1:3])
        if key not in ctxs:
            ctxs[key] = ns.Ctx(T.CX, sc[1], sc[2])
            finds[key] = [ns.finder(sc[1], sc[2], T.CX, A['rank_dir'])] if hasattr(ns, 'finder') else []
        ko = any(ns.is_hangul(ch) for ch in name)
        kind = ('ko' if ko else 'ascii') + ('_multi' if len(name.split()) > 1 else '_single')
        t0 = time.time()
        lines, files, per = ns.render_name(ctxs[key], ns.clean_name(name), set(), *finds[key])
        ms.append((time.time() - t0) * 1000)
        c['n'] += 1
        c['n_' + kind] += 1
        c['nohit'] += per['hits'] == 0
        c['nohit_' + kind] += per['hits'] == 0
        c['empty'] += not lines
        c['empty_' + kind] += not lines
        if nxt and per['hits'] == 0:
            c['next'] += 1
            c['next_in'] += any(T.CX and os.path.relpath(p, T.CX) == nxt for p in per['candidates'])
    if A.get('rank_dir'):
        shutil.rmtree(A['rank_dir'], ignore_errors=True)
    ms.sort()
    ks = ('ascii_single', 'ascii_multi', 'ko_single', 'ko_multi')
    return {'lookups': c['n'], 'ms(p50, p95)': '%.0f, %.0f' % (ms[len(ms) // 2], ms[int(len(ms) * .95)]) if ms else '-', 'no_index_hit': pct(c['nohit'], c['n']), 'nothing_shown': pct(c['empty'], c['n']),
            'by_kind(no index hit / nothing shown)': {k: '%d: %s / %s' % (c['n_' + k], pct(c['nohit_' + k], c['n_' + k]), pct(c['empty_' + k], c['n_' + k])) for k in ks},
            'next_opened_was_candidate(when no index hit)': '%d/%d' % (c['next_in'], c['next'])}


# ---------------------------------------------------------------- 4. 지연
def run_latency(fs, n=120):
    rnd = random.Random(5)
    T, tmp = load()
    mt = matchers(T)
    pool = []
    for f in rnd.sample(fs, min(40, len(fs))):
        for t, d in events(f):
            ev, tool = d['hook_event_name'], d.get('tool_name') or ''
            if ev in ('PreToolUse', 'PostToolUse', 'UserPromptSubmit') and fires(mt, ev, tool):
                pool.append(d)
    out = {}
    # 임시 brain: 시험할 scripts + 설치본 기억과 기록(심볼릭 링크로 읽기만). 상태는 임시 폴더에 남는다
    b = os.path.join(tmp, 'brain')
    shutil.copytree(A['scripts'], os.path.join(b, 'scripts'), ignore=shutil.ignore_patterns('__pycache__'))
    os.symlink(os.path.join(A['brain'], 'cortex'), os.path.join(b, 'cortex'))
    os.makedirs(os.path.join(b, '.active'))
    shutil.copyfile(os.path.join(A['brain'], '.active', 'recall.log'), os.path.join(b, '.active', 'recall.log'))
    by = collections.defaultdict(list)
    for d in rnd.sample(pool, min(n, len(pool))):
        t0 = time.time()
        p = subprocess.run([sys.executable, os.path.join(b, 'scripts', 'thalamus.py'), 'hook'], input=json.dumps(d).encode(), capture_output=True)
        ms = (time.time() - t0) * 1000
        by['all'].append(ms)
        by['prompt' if d['hook_event_name'] == 'UserPromptSubmit' else 'tool'].append(ms)
        if p.stdout.strip():
            by['recalled'].append(ms)
    for k, v in by.items():
        v.sort()
        out[k] = 'n=%d p50=%.0fms p95=%.0fms max=%.0fms' % (len(v), v[len(v) // 2], v[int(len(v) * .95)], v[-1])
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def main():
    if '-h' in sys.argv or '--help' in sys.argv:
        print(__doc__)
        return 0
    setup()
    A['tmp'] = tempfile.mkdtemp(prefix='brain-replay-')   # 자식 프로세스의 임시 폴더도 이 아래에 둔다 - 끝나면 한 번에 지운다
    try:
        return measure()
    finally:
        shutil.rmtree(A['tmp'], ignore_errors=True)


def measure():
    part = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else 'hook'
    t0 = time.time()
    fs, auto = sessions()
    res = {'scripts': A['scripts'], 'days': A['days'], 'transcripts': len(fs), 'automated_excluded': auto}
    if part in ('hook', 'all'):
        res['hook'] = run_hook(fs)
    if part in ('rank', 'all'):
        import rank_eval
        res['rank'] = rank_eval.run(fs, A, sys.modules[__name__])
    if part in ('search', 'all'):
        res['search'] = run_search(fs)
    if part in ('latency', 'all'):
        res['latency'] = run_latency(fs)
    res['seconds'] = round(time.time() - t0, 1)
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    print(txt)
    if arg('--json'):
        with open(os.path.expanduser(arg('--json')), 'w', encoding='utf-8') as f:
            f.write(txt + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
