#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세션 토큰 - 이 세션이 쓴 토큰과 그 가운데 기억이 차지한 몫을 대화록에서 센다. 모델은 부르지 않는다.

세는 것 (서브에이전트는 빼고 본 대화만):
  new    새로 처리한 입력 (캐시에 새로 쓴 것 + 캐시 안 된 것)     out  출력     reuse  캐시로 다시 읽은 입력
  map    세션 시작 지도     recall  떠올림     open  세션이 직접 연 기억(recall.sh, cortex 파일)
  again  캐시가 식어 대화 전체를 다시 쓸 때 함께 다시 쓰인 기억
  last   마지막 떠올림 한 번     ctx  마지막 응답의 컨텍스트 크기
응답의 토큰은 API 가 준 값이고, 기억의 토큰은 글자 수에 PER_CHAR 를 곱한 추정이다.
대화록은 뒤에 덧붙기만 하므로 읽은 자리를 .active/cache/spend/ 에 두고 새 줄만 읽는다.

명령행: spend.py <세션 id> [대화록 경로]
"""
import glob
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import thalamus as T  # noqa: E402

PER_CHAR = 0.704   # 기억 문구 1글자의 토큰 수: 실제로 넣은 문구 24,000자 = 16,891 토큰 (claude-opus-5-6, 2026-12-22 실측)
VERSION = 1        # 세는 법이 바뀌면 올린다 - 옛 중간값을 버리고 처음부터 다시 센다
KEEP_DAYS = 14
MARKS = ('[기억]', '[memory]', '[記憶]', '[记忆]')
KINDS = ('map', 'recall', 'open', 'again')
CORTEX = '%s/cortex' % os.path.basename(os.path.dirname(HERE))   # ~, $HOME, 절대 경로 가운데 무엇으로 적어도 맞는 부분


def transcript(sid):
    """[세션 id 의 대화록 경로] 없으면 빈 글"""
    if not sid or sid != T._safe(sid):
        return ''
    root = os.path.join(os.environ.get('CLAUDE_CONFIG_DIR') or os.path.expanduser('~/.claude'), 'projects')
    got = glob.glob(os.path.join(glob.escape(root), '*', sid + '.jsonl'))
    return max(got, key=os.path.getmtime) if got else ''


def text_len(c):
    if isinstance(c, str):
        return len(c)
    if isinstance(c, list):
        return sum(text_len(x) for x in c)
    if isinstance(c, dict):
        return text_len(c.get('text') or c.get('content') or '')
    return 0


def fresh():
    return dict({k: 0 for k in ('new', 'out', 'reuse', 'ctx', 'last', 'held', 'pos', 'n') + KINDS}, v=VERSION, id='', calls=[])


def put(s, kind, chars):
    n = int(round(chars * PER_CHAR))
    s[kind] += n
    s['held'] += n   # 지금 컨텍스트에 들어 있는 기억
    return n


def step(s, d):
    """[대화록 한 줄을 합계에 더하기]"""
    if not isinstance(d, dict) or d.get('isSidechain'):
        return
    ty = d.get('type')
    if ty == 'system' and d.get('subtype') == 'compact_boundary':
        s['held'] = 0
    elif ty == 'attachment':
        a = d.get('attachment') or {}
        if a.get('type') != 'hook_additional_context':
            return
        c = a.get('content')
        for x in c if isinstance(c, list) else [c]:
            if isinstance(x, str) and x.startswith(MARKS):
                if a.get('hookEvent') == 'SessionStart':
                    put(s, 'map', len(x))
                else:
                    s['last'] = put(s, 'recall', len(x))
    elif ty == 'assistant':
        g = d.get('message') or {}
        for c in g.get('content') or []:
            if isinstance(c, dict) and c.get('type') == 'tool_use':
                i = json.dumps(c.get('input'), ensure_ascii=False)
                if 'recall.sh' in i or CORTEX in i or T.CX in i:
                    s['calls'] = (s['calls'] + [c.get('id')])[-40:]
        u = g.get('usage')
        if isinstance(u, dict) and g.get('id') and g['id'] != s['id']:   # 한 응답은 여러 줄로 나뉘어 적히고 줄마다 같은 usage 가 붙는다
            s['id'], s['out_was'] = g['id'], 0
            r, w = u.get('cache_read_input_tokens') or 0, (u.get('cache_creation_input_tokens') or 0) + (u.get('input_tokens') or 0)
            if s['n'] and w > r:
                s['again'] += max(0, s['held'] - s.get('fresh_held', 0))
            s['n'] += 1
            s['new'] += w
            s['reuse'] += r
            s['ctx'] = r + w
            s['fresh_held'] = 0
        if isinstance(u, dict) and g.get('id') == s['id']:
            o = u.get('output_tokens') or 0
            s['out'] += max(0, o - s.get('out_was', 0))
            s['out_was'] = max(o, s.get('out_was', 0))
    elif ty == 'user':
        c = (d.get('message') or {}).get('content')
        for x in c if isinstance(c, list) else []:
            if isinstance(x, dict) and x.get('type') == 'tool_result' and x.get('tool_use_id') in s['calls']:
                put(s, 'open', text_len(x.get('content')))


def scan(path, s):
    """[읽은 자리 뒤의 새 줄만 더하기] 아직 덜 적힌 마지막 줄은 다음에 읽는다"""
    size = os.path.getsize(path)
    if s.get('v') != VERSION or size < s.get('pos', 0):
        s = fresh()
    with open(path, 'rb') as f:
        f.seek(s['pos'])
        for raw in f:
            if not raw.endswith(b'\n'):
                break
            s['pos'] += len(raw)
            if b'"usage"' not in raw and b'tool_result' not in raw and b'hook_additional_context' not in raw and b'compact_boundary' not in raw:
                continue
            before = s['held']
            try:
                step(s, json.loads(raw.decode('utf-8', 'replace')))
            except (ValueError, TypeError, AttributeError):
                continue
            if s['held'] > before:
                s['fresh_held'] = s.get('fresh_held', 0) + s['held'] - before   # 아직 응답에 실리지 않은 새 기억
    return s


def summary(sid, path='', active=None):
    """[세션의 토큰] 대화록이 없거나 아직 응답이 없으면 None"""
    path = path or transcript(sid)
    if not path or not os.path.isfile(path):
        return None
    d = os.path.join(active or T.ACTIVE, 'cache', 'spend')
    keep = os.path.join(d, T._safe(sid) + '.json')
    try:
        with open(keep, encoding='utf-8') as f:
            s = json.load(f)
        if not isinstance(s, dict) or s.get('path') != path:
            s = fresh()
    except (OSError, ValueError):
        s = fresh()
        sweep(d)
    try:
        s = scan(path, s)
    except OSError:
        return None
    s['path'] = path
    try:
        os.makedirs(d, exist_ok=True)
        tmp = '%s.%d.tmp' % (keep, os.getpid())
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(s, f)
        os.replace(tmp, keep)
    except OSError:
        pass
    if not s['n']:
        return None
    mine = sum(s[k] for k in KINDS)
    total = s['new'] + s['out']
    out = {k: s[k] for k in ('new', 'out', 'reuse', 'ctx', 'last', 'held') + KINDS}
    out.update(total=total, mine=mine, share=round(100.0 * mine / total, 1) if total else 0.0)
    return out


def sweep(d):
    """[오래된 중간값 정리] 이 파일이 만든 것만 지운다"""
    try:
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if f.endswith(('.json', '.tmp')) and os.path.getmtime(p) < time.time() - KEEP_DAYS * 86400:
                os.remove(p)
    except OSError:
        pass


def short(n):
    """[토큰 수를 짧게] 940, 5.2k, 182k, 3.4M"""
    n = int(n or 0)
    if n < 1000:
        return str(n)
    if n < 999500:
        return ('%.1fk' if n < 9950 else '%.0fk') % (n / 1000.0)
    return '%.1fM' % (n / 1e6)


def main(a):
    if not a:
        print(__doc__)
        return 2
    s = summary(a[0], a[1] if len(a) > 1 else '')
    print(json.dumps(s, ensure_ascii=False))
    return 0 if s else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
