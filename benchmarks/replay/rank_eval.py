#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""순위 검색 벤치 - 세션이 기억을 처음 연 순간의 작업 문맥(그 전 도구 단계 6개, 마지막 요청)으로 순위를 매겨, 그 기억이 몇 번째에 있는지 본다.

replay_eval.py rank 가 부른다. 사용 이력과 함께 열린 기억은 그 순간보다 앞선 기록만 쓴다. 그 순간에 아직 없던 기억은 후보에서 뺀다.
기억을 찾거나 여는 명령(recall.sh, cortex 경로)은 문맥에 넣지 않는다 - 답이 질의에 섞이지 않게.
"""
import collections
import json
import multiprocessing as mp
import os
import shutil
import tempfile

R = None


def cases_one(f):
    T, _ = R.load.cache if hasattr(R.load, 'cache') else R.load()
    R.load.cache = (T, _)
    out, steps, prompt = [], collections.deque(maxlen=6), ''
    done = []
    for t, d in R.events(f):
        ev = d['hook_event_name']
        if ev == 'UserPromptSubmit':
            prompt = T.clean_prompt(d['prompt']) if hasattr(T, 'clean_prompt') else d['prompt']
            continue
        if ev != 'PreToolUse' and not (ev == 'PostToolUse' and d.get('tool_name') == 'Read'):
            continue
        cmd = (d.get('tool_input') or {}).get('command') or ''
        ops = []
        if d.get('tool_name') == 'Bash':
            ops = T.cortex_opens(cmd) + (T.recall_opens(cmd, d['cwd']) if 'recall.sh' in cmd else [])
        elif d.get('tool_name') == 'Read':
            p = d['tool_input'].get('file_path') or ''
            if T.under(T.CX, p):
                ops = [os.path.relpath(p, T.CX)]
        if ops or 'recall.sh' in cmd or '/cortex' in cmd:
            sc = T.scope(d['cwd'])
            for rel in ops:
                if rel not in done:
                    if sc and '/lessons/' in rel and R.born(T.CX, rel) < t:
                        out.append({'t': t, 'rel': rel, 'slug': sc[1], 'stack': sc[2], 'steps': list(steps), 'prompt': prompt[:1500], 'seen': list(done)})
                    done.append(rel)
            continue
        if ev == 'PreToolUse':
            s = T.step_of(d) if hasattr(T, 'step_of') else R.step_text(d)
            if s:
                steps.append(s)
    return out


def methods(r, rk, c, lay, skip):
    now, ctx, pr, seeds = c['t'], '\n'.join(c['steps'][-4:]), c['prompt'], [x for x in c['seen'] if '/lessons/' in x]
    ids = lambda x: [a for a, _ in x]   # noqa: E731
    q, hd, p = ids(r.bm25(ctx, lay, skip=skip)), ids(r.bm25(ctx, lay, cols='title line', skip=skip)), ids(r.bm25(pr, lay, skip=skip))
    u, g = ids(r.used(lay, now, skip=skip)), ids(r.together(seeds, lay, now, skip=skip))
    return {'prompt': p, 'context': q, 'context head': hd, 'history': u, 'together': g,
            'rank without history': ids(rk.rrf([(1, q), (.5, hd), (.7, p)])),
            'rank': ids(r.rank(lay, c['steps'][:-1], c['steps'][-1] if c['steps'] else '', pr, seeds, now, skip))}


def rank_some(cs):
    import ranker as rk
    r = rk.Ranker(rank_some.cx, rank_some.tmp, 10 ** 9, log=rank_some.log)
    hit = collections.defaultdict(collections.Counter)
    rels = [x[0] for x in r.db.execute('SELECT rel FROM doc')]
    for c in cs:
        lay = rk.layers_of(c['slug'], c['stack'])
        skip = set(c['seen']) | set(x for x in rels if R.born(rank_some.cx, x) >= c['t'])
        first = not any('/lessons/' in x for x in c['seen'])
        for m, ids in methods(r, rk, c, lay, skip).items():
            k = ids.index(c['rel']) if c['rel'] in ids else 999
            for key in ([m, m + ' | first open'] if first and m in ('context', 'rank') else [m]):
                hit[key]['n'] += 1
                for a in (1, 3, 5, 10):
                    hit[key]['@%d' % a] += k < a
    return hit


def run(fs, A, mod):
    global R
    R = mod
    with mp.get_context('fork').Pool(A['jobs']) as p:
        cs = [c for r in p.map(cases_one, fs, chunksize=2) for c in r]
    if A.get('dump'):   # 사례를 파일로 - 다른 검색 방식(임베딩 등)을 같은 사례로 비교할 때 쓴다. 대화 내용이 들어 있어 .active/bench 아래에만 둔다
        with open(A['dump'], 'w', encoding='utf-8') as f:
            json.dump(cs, f, ensure_ascii=False)
    T, _ = R.load()
    import ranker as rk
    tmp = tempfile.mkdtemp(prefix='brain-rank-')
    rank_some.cx, rank_some.tmp, rank_some.log = T.CX, tmp, os.path.join(A['brain'], '.active', 'recall.log')
    rk.Ranker(T.CX, tmp, log=rank_some.log).db.close()   # 색인을 한 번 만들고 자식들은 읽기만 한다
    n = A['jobs'] * 4
    with mp.get_context('fork').Pool(A['jobs']) as p:
        hs = p.map(rank_some, [cs[i::n] for i in range(n) if cs[i::n]], chunksize=1)
    shutil.rmtree(tmp, ignore_errors=True)
    tot = collections.defaultdict(collections.Counter)
    for h in hs:
        for m, c in h.items():
            tot[m].update(c)
    return {'cases': len(cs), 'methods': {m: 'n=%d @1 %s @3 %s @5 %s @10 %s' % ((c['n'],) + tuple(R.pct(c['@%d' % a], c['n']) for a in (1, 3, 5, 10))) for m, c in tot.items()}}
