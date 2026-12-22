#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""떠올림 관련도 판정 - replay_eval.py hook --dump 가 쓴 떠올림에서 표본을 뽑아, 그 순간의 작업에 도움이 되는 기억이었는지 Haiku 에게 묻는다.

사용: python3 judge.py <dump.jsonl> [--n 60] [--seed 1] [--brain <설치본>] [--jobs 6] [--out <판정 파일>]
  --n    사건 종류(bash, edit, read, error, near, prompt)마다 뽑을 수
판정은 <판정 파일>(기본 <설치본>/.active/bench/judged.jsonl)에 쌓고, 같은 (세션, 시각, 기억)은 다시 묻지 않는다.
입력에 대화와 기억 내용이 들어가므로 두 파일 모두 저장소 밖(.active/bench)에 둔다.

점수: 2 = 지금 작업의 판단이나 결과를 바꿀 수 있는 사실, 1 = 같은 기능이나 부품에 관한 것이라 알아 둘 만함, 0 = 낱말만 겹치거나 무관
정밀도는 1 이상을 센 값과 2 만 센 값을 함께 적는다. 모델이 매긴 값이라 사람이 표본을 다시 본다.
"""
import collections
import concurrent.futures as cf
import json
import os
import random
import shutil
import subprocess
import sys

SYSTEM = ('You judge whether a recalled developer note helps the work being done at that moment. Be strict: sharing a word is not enough. Answer with JSON only.')
ASK = ('For each case: the user request, the recent tool steps, the current step, and one recalled note. Grade the note for THIS moment.\n'
       '2 = the note states a fact, pitfall or decision that could change what the assistant does or concludes in this work\n'
       '1 = the note is about the same feature, component or file being worked on, worth a one-line glance, but not clearly needed\n'
       '0 = unrelated, or only shares a generic word\n'
       'Reply: {"g":[[case number, grade], ...]}\n\n')
MODEL = 'claude-haiku-5-5'


def arg(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default


def ask(prompt, cwd):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('CLAUDE_CODE_', 'CLAUDECODE', 'CLAUDE_PID', 'CLAUDE_EFFORT'))}
    env['MAX_THINKING_TOKENS'] = '0'
    p = subprocess.run([shutil.which('claude') or 'claude', '-p', '--model', MODEL, '--effort', 'low', '--tools', '', '--system-prompt', SYSTEM, '--disable-slash-commands',
                        '--strict-mcp-config', '--setting-sources', 'project', '--no-session-persistence', '--output-format', 'json', '--max-turns', '1'],
                       input=prompt, capture_output=True, text=True, timeout=180, cwd=cwd, env=env)
    d = json.loads(p.stdout or '{}')
    t = d.get('result') or ''
    if '{' not in t:
        raise RuntimeError((t or p.stderr)[:200])
    return json.loads(t[t.find('{'):t.rfind('}') + 1]).get('g') or [], d.get('total_cost_usd') or 0


def case(i, x, cx):
    try:
        body = open(os.path.join(cx, x['mem']), encoding='utf-8', errors='replace').read()[:900]
    except OSError:
        body = x['mem']
    steps = [s for s in x['steps'] if s][-3:]
    return '### case %d\nrequest: %s\nrecent steps: %s\ncurrent step: %s\nnote: %s\n' % (
        i, x['prompt'][-500:] or '-', ' | '.join(s[:160] for s in steps) or '-', (x['now'] or '(the request itself)')[:300], ' '.join(body.split()))


def key(x):
    return '%s|%s|%s' % (x['sid'], x['t'], x['mem'])


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith('-'):
        print(__doc__)
        return 2
    brain = os.path.abspath(os.path.expanduser(arg('--brain', '~/.claude/skills/brain')))
    cx = os.path.join(brain, 'cortex')
    out = os.path.expanduser(arg('--out', os.path.join(brain, '.active', 'bench', 'judged.jsonl')))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    rnd = random.Random(int(arg('--seed', '1')))
    rows = [json.loads(x) for x in open(sys.argv[1], encoding='utf-8')]
    by = collections.defaultdict(list)
    for x in rows:
        by[x['ev']].append(x)
    pick = []
    for k in sorted(by):
        rnd.shuffle(by[k])
        pick += by[k][:int(arg('--n', '60'))]
    have = {}
    if os.path.exists(out):
        for line in open(out, encoding='utf-8'):
            r = json.loads(line)
            have[r['key']] = r['g']
    todo = [x for x in pick if key(x) not in have]
    rnd.shuffle(todo)
    cost, bad = 0.0, 0
    groups = [todo[i:i + 8] for i in range(0, len(todo), 8)]
    with cf.ThreadPoolExecutor(int(arg('--jobs', '6'))) as ex, open(out, 'a', encoding='utf-8') as f:
        fs = {ex.submit(ask, ASK + '\n'.join(case(i + 1, x, cx) for i, x in enumerate(g)), cx): g for g in groups}
        for r in cf.as_completed(fs):
            g = fs[r]
            try:
                res, c = r.result()
            except Exception as e:
                bad += 1
                print('판정 실패: %s' % str(e)[:160], file=sys.stderr)
                continue
            cost += c
            for i, v in res:
                if isinstance(i, int) and 1 <= i <= len(g) and v in (0, 1, 2):
                    x = g[i - 1]
                    have[key(x)] = v
                    f.write(json.dumps({'key': key(x), 'g': v, 'ev': x['ev'], 'conf': x.get('conf'), 'cues': x.get('cues')}, ensure_ascii=False) + '\n')
    tab = collections.defaultdict(list)
    for x in pick:
        if key(x) in have:
            tab[x['ev']].append(have[key(x)])
    for k, v in sorted(tab.items()):
        print('%-7s 전체 %4d, 표본 %3d, 관련(1 이상) %.0f%%, 꼭 필요(2) %.0f%%' % (k, len(by[k]), len(v), 100.0 * sum(1 for g in v if g) / len(v), 100.0 * sum(1 for g in v if g == 2) / len(v)))
    print('새로 물은 것 %d건, 실패한 묶음 %d, 비용 $%.2f (API 요금 기준)' % (len(todo), bad, cost))
    return 0


if __name__ == '__main__':
    sys.exit(main())
