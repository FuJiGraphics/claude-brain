#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Claude Code 자동 기억(<설정 폴더>/projects/*/memory/*.md)을 brain 으로 옮길 후보로 해마에게 넘긴다.

사용: import_memory.py [--dry-run]
- 원본은 읽기만 한다. 고치거나 지우지 않는다
- 무엇을 남길지는 해마가 정한다(agents/hippocampus.md §2 의 '옛 자동 기억'). 이미 있는 기억, 지금 코드와 다른 것, 뒤집힌 결정은 거른다
- 넘긴 파일은 .active/imported-memory.json 에 적어 두고, 내용이 바뀌지 않으면 다시 넘기지 않는다
"""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plat  # noqa: E402
import thalamus as T  # noqa: E402

DONE = os.path.join(T.ACTIVE, 'imported-memory.json')
PER = 7   # 요청 하나에 담을 파일 수


def folder_of(root):
    """[프로젝트 경로 → 대화록 폴더 이름] Claude Code 는 영문과 숫자가 아닌 글자를 - 로 바꾼다"""
    return re.sub(r'[^A-Za-z0-9]', '-', root)


def head(p):
    s = open(p, encoding='utf-8', errors='replace').read(4000)
    m = re.search(r'^description:\s*(.+)$', s, re.M)
    return (m.group(1).strip().strip('"') if m else next((x.strip('# ').strip() for x in s.splitlines() if x.strip() and x.strip() != '---'), ''))[:400]


def requests():
    """[(요청 JSON, 파일들)] 프로젝트마다 PER 개씩"""
    try:
        done = json.load(open(DONE, encoding='utf-8'))
    except (OSError, ValueError):
        done = {}
    reg = {folder_of(r[0]): r for r in T.registry()}
    base = os.path.join(os.environ.get('CLAUDE_CONFIG_DIR') or os.path.expanduser('~/.claude'), 'projects')
    out = []
    for d in sorted(glob.glob(os.path.join(base, '*', 'memory'))):
        files = [p for p in sorted(glob.glob(os.path.join(d, '*.md'))) if os.path.basename(p) != 'MEMORY.md' and done.get(p) != int(os.path.getmtime(p))]
        row = reg.get(os.path.basename(os.path.dirname(d)))
        for i in range(0, len(files), PER):
            part = files[i:i + PER]
            out.append(({'mode': 'record', 'project_root': row[0] if row else '', 'slug': row[1] if row else '-', 'stack': (row[2] if row else '') or '-', 'caller': 'brain-import',
                         'payload': {'source': 'auto-memory', 'proposals': [
                             {'what': head(p), 'file': p, 'evidence': '옛 자동 기억 %s (마지막 수정 %s)' % (os.path.basename(p), time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(p))))}
                             for p in part]}}, part))
    return done, out


def main():
    dry = '--dry-run' in sys.argv
    done, reqs = requests()
    n = 0
    for req, files in reqs:
        n += len(files)
        print('%s: %d개' % (req['slug'], len(files)))
        if dry:
            for p in files:
                print('  ' + os.path.basename(p))
            continue
        fd, tmp = tempfile.mkstemp(suffix='.json', prefix='brain-import-')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(req, f, ensure_ascii=False, indent=1)
        ok = subprocess.run([plat.bash(), os.path.join(HERE, 'hippocampus-enqueue.sh'), tmp], capture_output=True, timeout=60).returncode == 0
        os.remove(tmp)
        if not ok:
            print('  큐에 넣지 못했다')
            return 1
        done.update({p: int(os.path.getmtime(p)) for p in files})
        with open(DONE + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(done, f, ensure_ascii=False, indent=0)
        os.replace(DONE + '.tmp', DONE)
    print('%s %d개, 요청 %d건' % ('넘길 파일' if dry else '해마에게 넘긴 파일', n, len(reqs)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
