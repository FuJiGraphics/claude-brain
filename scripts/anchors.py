#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""낡은 기억 찾기 - 기억이 인용한 코드 파일이 저장소에서 사라졌는지 git 기록으로 본다. 밤 정리(sleep.sh)가 돌린다.

사용: anchors.py [--nb <cortex>]   → <cortex>/.hippocampus/stale.json 을 쓰고 한 줄 요약을 출력한다
- 사라짐 = git 기록에 있었는데 지금은 추적되지도, 작업 폴더에 있지도 않은 이름. 다른 저장소의 파일을 인용한 이름은 기록에 없으므로 세지 않는다
- 인용한 이름(기록에 있거나 지금 있는 것)의 절반 넘게 사라진 기억만 낡은 것으로 본다
- 지우지 않는다. 떠올릴 때 '낡음 가능' 을 붙이고(thalamus.render), 밤 정비가 그 조각을 먼저 고르게 한다(slices.py --due). 맞는지는 해마가 다시 확인한다
stale.json: {"checked": 시각, "memories": {상대 경로: [사라진 이름들]}}
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import thalamus as T  # noqa: E402

FILE_RE = re.compile(r'(?<![\w.-])[\w-]{4,}\.(?:cs|prefab|asset|unity|shader|hlsl|asmdef|mjs|cjs|js|ts|tsx|jsx|py|sh|css|html|swift|go|rs)\b')


def git(root, *args):
    p = subprocess.run(['git', '-C', root, '-c', 'core.quotepath=off'] + list(args), capture_output=True, timeout=120)
    return p.stdout.decode('utf-8', 'replace').splitlines() if p.returncode == 0 else []


def names(lines):
    return set(os.path.basename(x) for x in lines if x)


def gone_of(text, now, past):
    """[사라진 이름들] 인용의 절반 넘게 사라졌으면 그 목록, 아니면 빈 목록"""
    cited = set(FILE_RE.findall(text))
    known = [n for n in cited if n in now or n in past]
    gone = sorted(n for n in known if n not in now)
    return gone if gone and len(gone) * 2 > len(known) else []


def main():
    a = sys.argv[1:]
    cx = os.path.abspath(os.path.expanduser(a[a.index('--nb') + 1])) if '--nb' in a else T.CX
    T.CX = cx
    out, seen = {}, 0
    for root, slug, _, _, _ in T.registry():
        d = os.path.join(cx, 'projects', slug)
        if not os.path.isdir(d) or not os.path.isdir(root):
            continue
        now = names(git(root, 'ls-files', '-co', '--exclude-standard'))
        if not now:
            continue
        past = names(git(root, 'log', '--all', '--no-renames', '--diff-filter=D', '--name-only', '--format='))
        for dp, dn, fn in os.walk(d):
            dn[:] = [x for x in dn if x not in ('_archive', 'scripts', 'refs')]
            for f in fn:
                if f.endswith('.md') and os.path.basename(dp) == 'lessons':
                    p = os.path.join(dp, f)
                    seen += 1
                    gone = gone_of(open(p, encoding='utf-8', errors='replace').read(), now, past)
                    if gone:
                        out[os.path.relpath(p, cx).replace(os.sep, '/')] = gone[:12]
    st = os.path.join(cx, '.hippocampus', 'stale.json')
    os.makedirs(os.path.dirname(st), exist_ok=True)
    with open(st + '.tmp', 'w', encoding='utf-8') as f:
        json.dump({'checked': int(time.time()), 'memories': out}, f, ensure_ascii=False, indent=1)
    os.replace(st + '.tmp', st)
    print('낡았을 수 있는 기억 %d개 (프로젝트 기억 %d개 가운데)' % (len(out), seen))
    return 0


if __name__ == '__main__':
    sys.exit(main())
