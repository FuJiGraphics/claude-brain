#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세션 안 패널(mods/brain-panel)의 뒷단 - 상태, 검색, 본문을 JSON 한 줄로 주고 켜기,끄기를 config.sh 로 넘긴다.

사용:
  panel.py line  --cwd <폴더> --sid <세션> [--on <화면,화면>]   입력창 위 한 줄에 필요한 값만 (빠르다). --on 은 세션이 지금 그려지는 화면(terminal, desktop ...)
  panel.py state --cwd <폴더> --sid <세션>     패널 전체 (해마, 적중률, 사용량까지)
  panel.py search --cwd <폴더> <찾는 말>       순위 검색 상위 10개
  panel.py body <기억 상대 경로>               기억 본문
  panel.py set <on|off|mute|unmute|prompt> [값] --cwd <폴더> --sid <세션>   바꾼 뒤의 line 을 준다
  panel.py app                                 brain 앱 열기
기억을 바꾸는 일은 하지 않는다. 화면 글은 cli_i18n.py 의 pn.* 를 tx 로 함께 보내 모드에는 문구를 두지 않는다.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BRAIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cli_i18n  # noqa: E402
import plat  # noqa: E402
import ranker  # noqa: E402
import spend  # noqa: E402
import state  # noqa: E402
import thalamus as T  # noqa: E402

HC = os.path.join(T.CX, '.hippocampus')
SHOW = 30   # 이번 세션에 떠오른 기억 목록의 최대 길이


def opt(a, k, d=''):
    return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d


def rest(a):
    """[옵션과 그 값을 뺀 나머지 인자]"""
    out, skip = [], False
    for x in a:
        if skip:
            skip = False
        elif x in ('--cwd', '--sid', '--on'):
            skip = True
        else:
            out.append(x)
    return out


def row(rel, old):
    t, day = T.title(rel)
    return {'rel': rel, 'title': t, 'kw': T.keyword(rel), 'day': day, 'stale': rel in old}


def drawn(on):
    """[패널이 그려진 화면 기록] .active/panel.json 에 화면마다 마지막 시각을 둔다 - 앱에 안 보인다는 문제를 가를 때 본다"""
    p = os.path.join(T.ACTIVE, 'panel.json')
    names = [x for x in on.split(',') if x.isalpha()][:6]
    if not names:
        return
    try:
        with open(p, encoding='utf-8') as f:
            was = json.load(f)
    except (OSError, ValueError):
        was = {}
    was = was if isinstance(was, dict) else {}
    was.update({x: int(time.time()) for x in names})
    try:
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(was, f)
    except OSError:
        pass


def tokens(sid):
    """[이 세션의 토큰] 화면에 바로 쓸 짧은 글로. 아직 응답이 없으면 None"""
    s = spend.summary(sid) if sid else None
    return dict({k: spend.short(s[k]) for k in ('total', 'new', 'out', 'reuse', 'ctx', 'mine', 'map', 'recall', 'open', 'again', 'last')}, share=s['share']) if s else None


def line(cwd, sid):
    c = state.config(T.ACTIVE, HC)
    sc = T.scope(cwd)
    slug = sc[1] if sc else ''
    n = 0
    if slug:
        try:
            n = sum(1 for f in os.listdir(os.path.join(T.CX, 'projects', slug, 'lessons')) if f.endswith('.md'))
        except OSError:
            pass
    st = T.load_state(T.state_file(sid, '')) if sid else {}
    seen = [x for x in st.get('seen') or [] if os.path.isfile(os.path.join(T.CX, x))]
    last = st.get('last') if st.get('last') in seen else (seen[-1] if seen else '')
    return {'ok': True, 'enabled': c['enabled'], 'slug': slug, 'muted': bool(slug) and slug in c['mute'], 'prompt': T.prompt_recall(), 'count': n,
            'shown': len(seen), 'last': row(last, {}) if last else None, 'lang': c['lang'], 'spend': tokens(sid),
            'tx': {k[3:]: v for k, v in dict(cli_i18n.TEXT['ko'], **cli_i18n.TEXT[c['lang']]).items() if k.startswith('pn.')}}, st, c


def full(cwd, sid):
    out, st, c = line(cwd, sid)
    old = T.stale()
    seen = [x for x in reversed(st.get('seen') or []) if os.path.isfile(os.path.join(T.CX, x))]
    w = state.worker(HC)
    hits = [v for k, v in state.stats(T.CX, T.ACTIVE)['hits'].items() if not out['slug'] or k.startswith('projects/%s/' % out['slug'])]
    import usage
    u = usage.summary(7, T.ACTIVE)
    out.update({'items': [row(x, old) for x in seen[:SHOW]],
                'hippo': {'alive': w['alive'], 'queue': len(w['queue_files']), 'login': w['login']}, 'last_sleep': c['last_sleep'],
                'hits': round(100.0 * sum(v[1] for v in hits) / sum(v[0] for v in hits)) if hits else None,
                'usage': {'runs': u['runs'], 'cost': '%.2f' % u['cost'], 'tokens': spend.short(u['tin'] + u['tout'])}, 'hooks_missing': state.hooks_missing(state.settings_path())})
    return out


def search(cwd, text):
    sc = T.search_scope(cwd)
    r = ranker.Ranker(T.CX, T.ACTIVE)
    old = T.stale()
    return {'ok': True, 'items': [row(x, old) for x, _ in r.search(text, ranker.layers_of(sc[1], sc[2]), 10)]}


def body(rel):
    """[기억 본문] cortex 안의 md 만"""
    p = os.path.realpath(os.path.join(T.CX, rel))
    if not p.startswith(os.path.realpath(T.CX) + os.sep) or not p.endswith('.md') or not os.path.isfile(p):
        return {'ok': False}
    return dict(row(rel, T.stale()), ok=True, text=state.read(p, 20000))


def change(a, cwd, sid):
    act, val = a[0] if a else '', a[1] if len(a) > 1 else ''
    if act in ('mute', 'unmute') and not val:
        sc = T.scope(cwd)
        val = sc[1] if sc else ''
    if act not in ('on', 'off', 'mute', 'unmute', 'prompt') or (act in ('mute', 'unmute', 'prompt') and not val):
        return {'ok': False}
    p = subprocess.run([plat.bash(), os.path.join(HERE, 'config.sh'), act] + ([val] if val else []), capture_output=True, timeout=15)
    return dict(line(cwd, sid)[0], ok=p.returncode == 0)


def main():
    a = sys.argv[1:]
    cwd, sid = opt(a, '--cwd', os.getcwd()), opt(a, '--sid')
    r = rest(a)
    cmd, r = (r[0] if r else ''), r[1:]
    drawn(opt(a, '--on'))
    if cmd == 'line':
        out = line(cwd, sid)[0]
    elif cmd == 'state':
        out = full(cwd, sid)
    elif cmd == 'search' and r:
        out = search(cwd, ' '.join(r))
    elif cmd == 'body' and r:
        out = body(r[0])
    elif cmd == 'set':
        out = change(r, cwd, sid)
    elif cmd == 'app':
        out = {'ok': subprocess.run([plat.bash(), os.path.join(HERE, 'editor.sh')], capture_output=True, timeout=20).returncode == 0}
    else:
        print(__doc__)
        return 2
    sys.stdout.buffer.write((json.dumps(out, ensure_ascii=False) + '\n').encode('utf-8'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
