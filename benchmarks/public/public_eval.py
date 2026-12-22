#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""공개 데이터셋으로 재는 검색 벤치 - brain 의 순위 검색(scripts/ranker.py)이 필요한 기억을 상위에 올리는지 본다. 모델 호출이 없어 비용은 0 이다.

데이터셋 (저장소에 넣지 않는다. --get 이 받아 온다)
  longmemeval  LongMemEval-S (ICLR 2025, MIT)       영어. 질문마다 세션 약 48개에서 근거 세션을 찾는다
  locomo       LoCoMo (ACL 2024, CC BY-NC 4.0)       영어. 대화 하나(수백 턴)에서 근거 턴을 찾는다
  kosqa        Ko-StrategyQA (MTEB 한국어 검색 과제)  한국어. 문서 9,251개에서 근거 문서를 찾는다

비교 대상 - 같은 문서, 같은 질문, 같은 채점
  bm25     LongMemEval 공식 코드의 기준선과 같은 BM25Okapi (공백으로만 자름, k1 1.5, b 0.75)
  brain    scripts/ranker.py 의 search. 실제 설치본과 같은 코드, 같은 상수다
  그 밖의 검색기(임베딩 등)는 --run <이름>=<순위 JSON> 으로 끼워 같은 채점을 받게 한다 (만드는 법: baselines.py)

공정성
  - ranker.py 의 가중치와 문턱은 개인 대화록 재생으로 정했다. 이 데이터셋들로 맞춘 값은 없다
  - 다만 영어 어간과 기능어 처리는 이 벤치의 첫 결과(표준 전처리 BM25 보다 낮음)를 보고 넣었다. 넣는 방식은 LoCoMo 를 보고 골랐고
    LongMemEval 결과도 본 뒤 확정했다. 그래서 영어 두 데이터셋의 지금 값은 완전히 처음 보는 자료의 값이 아니다. 넣기 전 값도 README 에 함께 적는다
  - brain 에 불리한 조건이다: 실제로는 기억마다 해마가 쓴 결론 제목과 색인 줄이 있지만 여기서는 원문만 넣는다. 사용 이력도 없다
  - LongMemEval 의 채점은 공식 코드(src/retrieval)를 그대로 옮겼다: 사용자 발화만 색인, 답 없는 질문(_abs)과 사용자 발화에 근거가 없는 질문은 뺀다
    recall_all@k = 근거 세션이 모두 상위 k 안에 든 비율(엄격), recall_any@k = 하나라도 든 비율(다른 기억 도구들이 흔히 R@k 로 적는 값)
  - LoCoMo 는 답이 없는 범주 5 를 빼고, Recall@k = 상위 k 안에 든 근거 턴 수 / 근거 턴 수
  - 95% 구간은 질문 단위 부트스트랩 2,000회(시드 고정)

사용: python3 public_eval.py --get              데이터 받기 (약 290MB, 기본 자리 ~/.cache/brain-bench)
      python3 public_eval.py [longmemeval locomo kosqa] [--data <폴더>] [--out results.json] [--run e5=run.json ...]
"""
import collections
import concurrent.futures as cf
import json
import math
import os
import random
import re
import shutil
import statistics
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'scripts'))
import ranker  # noqa: E402

HF = 'https://huggingface.co/datasets/'
FILES = {
    'longmemeval/s.json': HF + 'xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_s_cleaned.json',
    'locomo/locomo10.json': 'https://raw.githubusercontent.com/snap-research/locomo/main/data/locomo10.json',
    'kosqa/corpus.jsonl': HF + 'taeminlee/Ko-StrategyQA/resolve/main/corpus.jsonl',
    'kosqa/queries.jsonl': HF + 'taeminlee/Ko-StrategyQA/resolve/main/queries.jsonl',
    'kosqa/qrels/dev.tsv': HF + 'taeminlee/Ko-StrategyQA/resolve/main/qrels/dev.tsv',
}
SETS = ('longmemeval', 'locomo', 'kosqa')
KS = (5, 10)
DEPTH = 50


# ---------------------------------------------------------------- 데이터 → [(묶음, {문서 id: (제목, 글)}, [(질문 id, 종류, 질문, {정답 문서 id})])]
def load_longmemeval(d):
    out = []
    for x in json.load(open(os.path.join(d, 'longmemeval', 's.json'), encoding='utf-8')):
        docs, gold = {}, set()
        for sid, turns in zip(x['haystack_session_ids'], x['haystack_sessions']):
            mine = [t for t in turns if t['role'] == 'user']
            if 'answer' in sid and all(not t.get('has_answer') for t in mine):
                sid = sid.replace('answer', 'noans')
            docs[sid] = ('', ' '.join(t['content'] for t in mine))
            if 'answer' in sid:
                gold.add(sid)
        if gold and not x['question_id'].endswith('_abs'):
            out.append((x['question_id'], docs, [(x['question_id'], x['question_type'], x['question'], gold)]))
    return out


def load_locomo(d):
    names = {1: 'multi-hop', 2: 'temporal', 3: 'open-domain', 4: 'single-hop'}
    out = []
    for x in json.load(open(os.path.join(d, 'locomo', 'locomo10.json'), encoding='utf-8')):
        docs = {}
        for k, v in x['conversation'].items():
            if re.match(r'session_\d+$', k):
                for t in v:
                    docs[t['dia_id']] = ('', '%s: %s%s' % (t['speaker'], t['text'], ' [%s]' % t['blip_caption'] if t.get('blip_caption') else ''))
        qs = []
        for i, q in enumerate(x['qa']):
            gold = {e for e in re.findall(r'D\d+:\d+', ' '.join(q.get('evidence') or [])) if e in docs}
            if q['category'] != 5 and gold:
                qs.append(('%s-%d' % (x['sample_id'], i), names[q['category']], q['question'], gold))
        out.append((x['sample_id'], docs, qs))
    return out


def load_kosqa(d):
    p = os.path.join(d, 'kosqa')
    rows = lambda f: [json.loads(x) for x in open(os.path.join(p, f), encoding='utf-8')]   # noqa: E731
    docs = {r['_id']: (r.get('title') or '', r['text']) for r in rows('corpus.jsonl')}
    gold = collections.defaultdict(set)
    for x in open(os.path.join(p, 'qrels', 'dev.tsv'), encoding='utf-8').read().split('\n')[1:]:
        c = x.split('\t')
        if len(c) == 3 and float(c[2]) > 0:
            gold[c[0]].add(c[1])
    text = {r['_id']: r['text'] for r in rows('queries.jsonl')}
    return [('kosqa', docs, [(q, 'dev', text[q], g) for q, g in sorted(gold.items())])]


# ---------------------------------------------------------------- 검색기
def run_bm25(docs, queries):
    """[rank_bm25.BM25Okapi 와 같은 식] 공백으로만 자른다. 음수 idf 는 평균 idf 의 0.25 배로 바꾼다"""
    ids = list(docs)
    toks = [(docs[i][0] + ' ' + docs[i][1]).strip().split(' ') for i in ids]
    dl = [len(t) for t in toks]
    avg = sum(dl) / len(dl)
    post = collections.defaultdict(list)
    for n, t in enumerate(toks):
        for w, c in collections.Counter(t).items():
            post[w].append((n, c))
    idf = {w: math.log(len(ids) - len(p) + .5) - math.log(len(p) + .5) for w, p in post.items()}
    low = 0.25 * sum(idf.values()) / len(idf)
    idf = {w: (v if v >= 0 else low) for w, v in idf.items()}
    out, ms = {}, []
    for q, text in queries:
        t0 = time.perf_counter()
        s = collections.defaultdict(float)
        for w in text.split(' '):
            for n, c in post.get(w, ()):
                s[n] += idf[w] * c * 2.5 / (c + 1.5 * (.25 + .75 * dl[n] / avg))
        out[q] = [ids[n] for n, _ in sorted(s.items(), key=lambda kv: (-kv[1], kv[0]))[:DEPTH]]
        ms.append((time.perf_counter() - t0) * 1000)
    return out, ms, 0.0


def run_brain(docs, queries):
    """[설치본과 같은 길] 문서마다 기억 파일(.md)을 쓰고 색인을 만든 뒤 ranker.Ranker.search 로 찾는다"""
    root = tempfile.mkdtemp(prefix='brain-public-')
    try:
        d = os.path.join(root, 'cortex', 'projects', 'q', 'lessons')
        os.makedirs(d)
        back = {}
        for n, (i, (title, text)) in enumerate(docs.items()):
            f = 'm%05d.md' % n
            back['projects/q/lessons/' + f] = i
            with open(os.path.join(d, f), 'w', encoding='utf-8') as h:
                h.write(('# %s\n\n' % title if title else '') + text)
        t0 = time.perf_counter()
        r = ranker.Ranker(os.path.join(root, 'cortex'), os.path.join(root, 'active'))
        built = (time.perf_counter() - t0) * 1000
        if not r.ok:
            raise SystemExit('이 파이썬의 sqlite3 에 FTS5 가 없습니다')
        out, ms = {}, []
        for q, text in queries:
            t0 = time.perf_counter()
            got = r.search(text, ['projects/q'], DEPTH)
            ms.append((time.perf_counter() - t0) * 1000)
            out[q] = [back[x] for x, _ in got]
        r.db.close()
        return out, ms, built
    finally:
        shutil.rmtree(root, ignore_errors=True)


RUN = {'bm25': run_bm25, 'brain': run_brain}


def job(a):
    name, docs, queries = a
    return (name,) + RUN[name](docs, queries)


# ---------------------------------------------------------------- 채점
def score(got, gold, partial):
    """partial: 근거를 몇 개 찾았는지의 비율(LoCoMo, Ko-StrategyQA). 아니면 LongMemEval 공식 정의"""
    m = {}
    for k in KS:
        top = got[:k]
        hit = len(gold & set(top))
        if partial:
            m['recall@%d' % k] = hit / len(gold)
        else:
            m['recall_all@%d' % k] = float(hit == len(gold))
            m['recall_any@%d' % k] = float(hit > 0)
        # LongMemEval 공식 ndcg 는 첫 두 자리의 할인이 같다. 나머지는 표준 식(log2(순위 + 1))
        disc = (lambda i: 1.0 if i == 0 else 1 / math.log2(i + 1)) if not partial else (lambda i: 1 / math.log2(i + 2))
        dcg = sum(disc(i) for i, x in enumerate(top) if x in gold)
        m['ndcg@%d' % k] = dcg / sum(disc(i) for i in range(min(k, len(gold))))
    return m


def boot(v, n=2000):
    """[95% 구간] 질문을 다시 뽑은 평균의 2.5%, 97.5% 자리"""
    r = random.Random(20261222)
    s = sorted(statistics.fmean(r.choices(v, k=len(v))) for _ in range(n))
    return [round(100 * s[int(n * .025)], 1), round(100 * s[int(n * .975)], 1)]


def evaluate(name, data, extra):
    groups = {'longmemeval': load_longmemeval, 'locomo': load_locomo, 'kosqa': load_kosqa}[name](data)
    qs = [q for _, _, x in groups for q in x]
    runs, ms, built = collections.defaultdict(dict), collections.defaultdict(list), collections.defaultdict(list)
    jobs = [(k, docs, [(q[0], q[2]) for q in x]) for _, docs, x in groups for k in RUN]
    with cf.ProcessPoolExecutor(max(1, min(6, (os.cpu_count() or 2) // 2))) as ex:
        for k, out, t, b in ex.map(job, jobs, chunksize=4 if len(jobs) > 50 else 1):
            runs[k].update(out)
            ms[k] += t
            built[k].append(b)
    for k, p in extra.items():
        r = json.load(open(p, encoding='utf-8')).get(name)
        if r:
            runs[k] = r
    res = {'questions': len(qs), 'docs': round(statistics.fmean(len(d) for _, d, _ in groups)), 'systems': {}}
    bases = {}
    for k, r in runs.items():
        per = [score(r.get(q[0], []), q[3], name != 'longmemeval') for q in qs]
        row = {m: {'mean': round(100 * statistics.fmean(x[m] for x in per), 1), 'ci95': boot([x[m] for x in per])} for m in per[0]}
        kinds = collections.defaultdict(list)
        main = [m for m in per[0] if m.startswith('recall')][0]
        for q, x in zip(qs, per):
            kinds[q[1]].append(x[main])
        if len(kinds) > 1:
            row['by_type'] = {t: {main: round(100 * statistics.fmean(v), 1), 'n': len(v)} for t, v in sorted(kinds.items())}
        if k in ms:
            row['query_ms'] = {'median': round(statistics.median(ms[k]), 2), 'p95': round(sorted(ms[k])[int(len(ms[k]) * .95)], 2)}
        if k == 'brain':
            row['index_ms'] = round(statistics.fmean(built[k]), 1)
        for name_, other in bases.items():   # 같은 질문끼리의 차이
            row['vs_' + name_] = {m: {'diff': round(100 * statistics.fmean(a[m] - b[m] for a, b in zip(per, other)), 1), 'ci95': boot([a[m] - b[m] for a, b in zip(per, other)])} for m in per[0]}
        if k in ('bm25', 'brain'):
            bases[k] = per
        res['systems'][k] = row
    return res


def get(data):
    for f, url in FILES.items():
        p = os.path.join(data, f)
        if not os.path.exists(p):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            print('받는 중', f)
            urllib.request.urlretrieve(url, p + '.part')
            os.replace(p + '.part', p)


def main(a):
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d   # noqa: E731
    data = opt('--data', os.path.expanduser('~/.cache/brain-bench'))
    if '--get' in a:
        get(data)
        return 0
    extra = dict(a[i + 1].split('=', 1) for i, x in enumerate(a) if x == '--run')
    out = {'date': time.strftime('%Y-%m-%d'), 'python': sys.version.split()[0], 'sets': {}}
    for name in [x for x in a if x in SETS] or SETS:
        t0 = time.time()
        r = out['sets'][name] = evaluate(name, data, extra)
        print('\n== %s: 질문 %d개, 묶음당 문서 %d개 (%.0f초)' % (name, r['questions'], r['docs'], time.time() - t0))
        for k, row in r['systems'].items():
            print('  %-8s' % k + '  '.join('%s %.1f [%s~%s]' % (m, v['mean'], *v['ci95']) for m, v in row.items() if isinstance(v, dict) and 'mean' in v), row.get('query_ms', ''))
            for o in ('bm25', 'brain'):
                if 'vs_' + o in row:
                    print('           %s 와의 차이  ' % o + '  '.join('%s %+.1f [%+.1f~%+.1f]' % (m, v['diff'], *v['ci95']) for m, v in row['vs_' + o].items()))
            if 'by_type' in row:
                print('           ' + '  '.join('%s %.1f (%d)' % (t, list(v.values())[0], v['n']) for t, v in row['by_type'].items()))
    if '--out' in a:
        with open(opt('--out', ''), 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
            f.write('\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
