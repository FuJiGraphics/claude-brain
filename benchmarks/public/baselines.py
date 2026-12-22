#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""공개 벤치의 강한 비교 대상 - 순위만 만들어 JSON 으로 쓴다. 채점은 public_eval.py --run 이 똑같이 한다.

  bm25-std   표준 전처리 BM25: 소문자, 문장부호 제거, 불용어 제거, 영어는 Snowball 어간, 한국어는 Kiwi 형태소 (k1 1.5, b 0.75)
  e5-small   intfloat/multilingual-e5-small (MIT, 384차원, 약 470MB)
  bge-m3     BAAI/bge-m3 (MIT, 1024차원, 약 2.3GB)
임베딩은 글을 480토큰 조각으로 나눠 넣고 문서의 점수를 가장 가까운 조각의 점수로 한다(긴 세션이 잘려 손해 보지 않게).

준비: pip install sentence-transformers kiwipiepy PyStemmer
사용: python3 baselines.py <bm25-std|e5-small|bge-m3> --data <폴더> --out <run.json> [데이터셋 ...]
"""
import collections
import json
import math
import re
import sys
import time

import public_eval as P

MODELS = {'e5-small': ('intfloat/multilingual-e5-small', 'query: ', 'passage: '), 'bge-m3': ('BAAI/bge-m3', '', '')}
EN_STOP = frozenset('a an and are as at be but by for if in into is it no not of on or such that the their then there these they this to was will with '
                    'i me my we our you your he she his her what which who whom when where why how do does did have has had can could would should'.split())


def tokenizer(name):
    if name == 'kosqa':
        from kiwipiepy import Kiwi
        kw = Kiwi()
        keep = ('NN', 'VV', 'VA', 'XR', 'SL', 'SN', 'MAG')
        return lambda t: [x.form.lower() for x in kw.tokenize(t) if x.tag.startswith(keep)]
    import Stemmer
    st = Stemmer.Stemmer('english')
    return lambda t: st.stemWords([w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in EN_STOP])


def bm25_std(groups, name):
    tok, out = tokenizer(name), {}
    memo = {}
    for _, docs, qs in groups:
        ids, post, dl = list(docs), collections.defaultdict(list), []
        for n, i in enumerate(ids):
            t = ' '.join(docs[i]).strip()
            if t not in memo:
                memo[t] = tok(t)
            dl.append(len(memo[t]))
            for w, c in collections.Counter(memo[t]).items():
                post[w].append((n, c))
        avg = sum(dl) / len(dl)
        for q in qs:
            s = collections.defaultdict(float)
            for w in tok(q[2]):
                p = post.get(w, ())
                idf = math.log(1 + (len(ids) - len(p) + .5) / (len(p) + .5))
                for n, c in p:
                    s[n] += idf * c * 2.5 / (c + 1.5 * (.25 + .75 * dl[n] / avg))
            out[q[0]] = [ids[n] for n, _ in sorted(s.items(), key=lambda kv: (-kv[1], kv[0]))[:P.DEPTH]]
    return out


def dense(groups, model):
    import numpy as np
    from sentence_transformers import SentenceTransformer
    repo, qp, dp = MODELS[model]
    m = SentenceTransformer(repo, model_kwargs={'torch_dtype': 'float16'} if model == 'bge-m3' else {})   # 큰 모델은 16비트로 - 메모리를 아낀다
    m.max_seq_length = 512
    tk = m.tokenizer
    texts, spans = [], {}   # 같은 글(여러 질문에 거듭 나오는 세션)은 한 번만 넣는다
    for _, docs, _ in groups:
        for title, body in docs.values():
            t = (title + ' ' + body).strip()
            if t in spans:
                continue
            at = tk(t, add_special_tokens=False, return_offsets_mapping=True, truncation=False, verbose=False)['offset_mapping']
            cut = [t[at[i][0]:at[min(i + 480, len(at)) - 1][1]] for i in range(0, len(at), 480)] or [t or ' ']
            spans[t] = (len(texts), len(texts) + len(cut))
            texts += [dp + c for c in cut]
    print('  조각', len(texts), flush=True)
    enc = lambda x: m.encode(x, batch_size=8 if model == 'bge-m3' else 64, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)   # noqa: E731
    D = enc(texts)
    qs = [q for _, _, x in groups for q in x]
    Q = dict(zip([q[0] for q in qs], enc([qp + q[2] for q in qs])))
    out = {}
    for _, docs, x in groups:
        ids = list(docs)
        se = [spans[(docs[i][0] + ' ' + docs[i][1]).strip()] for i in ids]
        rows = np.concatenate([np.arange(a, b) for a, b in se])
        own = np.concatenate([np.full(b - a, n) for n, (a, b) in enumerate(se)])
        M = D[rows]
        for q in x:
            s = np.full(len(ids), -9.0)
            np.maximum.at(s, own, M @ Q[q[0]])
            out[q[0]] = [ids[n] for n in np.argsort(-s, kind='stable')[:P.DEPTH]]
    return out


def main(a):
    opt = lambda k: a[a.index(k) + 1]   # noqa: E731
    res = {}
    for name in [x for x in a if x in P.SETS] or P.SETS:
        t0 = time.time()
        groups = {'longmemeval': P.load_longmemeval, 'locomo': P.load_locomo, 'kosqa': P.load_kosqa}[name](opt('--data'))
        res[name] = bm25_std(groups, name) if a[0] == 'bm25-std' else dense(groups, a[0])
        print(a[0], name, '%.0f초' % (time.time() - t0), flush=True)
        with open(opt('--out'), 'w', encoding='utf-8') as f:
            json.dump(res, f)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
