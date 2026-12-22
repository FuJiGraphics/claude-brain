# Public retrieval benchmark / 공개 데이터셋 검색 벤치

Does brain's ranked search (`scripts/ranker.py`, the same code and constants as the installed version) put the needed evidence near the top? Every system below gets the same documents, the same questions and the same scoring. No model is called except the embedding models themselves.

brain 의 순위 검색(설치본과 같은 코드, 같은 상수)이 필요한 근거를 상위에 올리는지 봅니다. 모든 방식이 같은 문서, 같은 질문, 같은 채점을 받습니다.

## LongMemEval-S (419 questions, English)

| | recall_all@5 | recall_any@5 | ndcg@5 | recall_all@10 | ndcg@10 | recall_all@5 vs brain | query ms |
|---|---|---|---|---|---|---|---|
| bm25 | 74.2 [70.2, 78.3] | 88.8 [85.7, 91.9] | 77.2 [73.8, 80.6] | 82.3 [78.5, 85.9] | 79.4 [76.3, 82.5] | -13.4 [-17.4, -9.8] | 0.1 |
| bm25-std | 87.6 [84.2, 90.7] | 95.5 [93.3, 97.4] | 89.2 [86.7, 91.4] | 92.4 [89.7, 94.7] | 90.2 [88.0, 92.3] | +0.0 [-1.2, +1.2] |  |
| **brain** | 87.6 [84.2, 90.7] | 95.9 [94.0, 97.6] | 89.7 [87.3, 91.9] | 92.6 [90.0, 95.0] | 90.9 [88.7, 92.8] | - | 0.5 |
| e5-small | 90.2 [87.1, 93.1] | 96.7 [94.7, 98.3] | 89.1 [86.9, 91.2] | 96.4 [94.5, 98.1] | 90.5 [88.6, 92.3] | +2.6 [-0.7, +6.0] |  |
| bge-m3 | 89.7 [86.6, 92.6] | 96.9 [95.2, 98.6] | 89.5 [87.3, 91.6] | 98.1 [96.7, 99.3] | 91.1 [89.3, 92.8] | +2.1 [-1.4, +5.5] |  |

## LoCoMo (1,535 questions, English)

| | recall@5 | ndcg@5 | recall@10 | ndcg@10 | recall@5 vs brain | query ms |
|---|---|---|---|---|---|---|
| bm25 | 29.4 [27.4, 31.6] | 22.8 [21.0, 24.6] | 37.5 [35.2, 39.8] | 25.5 [23.7, 27.3] | -23.1 [-25.3, -21.0] | 0.1 |
| bm25-std | 52.9 [50.6, 55.2] | 44.3 [42.3, 46.4] | 61.1 [58.8, 63.5] | 47.2 [45.2, 49.2] | +0.3 [-0.4, +1.2] |  |
| **brain** | 52.5 [50.1, 54.9] | 44.3 [42.3, 46.5] | 60.9 [58.6, 63.1] | 47.3 [45.3, 49.3] | - | 0.4 |
| e5-small | 48.5 [46.1, 51.0] | 39.7 [37.7, 41.7] | 56.9 [54.5, 59.2] | 42.6 [40.6, 44.6] | -4.0 [-6.4, -1.5] |  |
| bge-m3 | 45.6 [43.2, 48.0] | 35.0 [32.9, 37.0] | 56.8 [54.4, 59.1] | 38.9 [37.0, 40.8] | -6.9 [-9.4, -4.6] |  |

## Ko-StrategyQA (592 questions, Korean)

| | recall@5 | ndcg@5 | recall@10 | ndcg@10 | recall@5 vs brain | query ms |
|---|---|---|---|---|---|---|
| bm25 | 38.7 [35.2, 41.9] | 35.1 [31.9, 38.1] | 45.4 [41.8, 48.8] | 37.7 [34.6, 40.7] | -23.2 [-26.6, -19.9] | 0.1 |
| bm25-std | 61.9 [58.6, 65.0] | 56.7 [53.5, 59.7] | 69.6 [66.3, 72.6] | 59.7 [56.7, 62.6] | +0.1 [-2.6, +2.8] |  |
| **brain** | 61.9 [58.4, 65.3] | 55.7 [52.6, 59.1] | 69.0 [65.6, 72.2] | 58.6 [55.5, 61.9] | - | 5.3 |
| e5-small | 76.2 [73.3, 79.0] | 72.5 [69.6, 75.4] | 82.1 [79.4, 84.9] | 74.9 [72.1, 77.7] | +14.4 [+11.6, +17.1] |  |
| bge-m3 | 81.5 [78.7, 84.2] | 77.8 [75.2, 80.6] | 85.2 [82.5, 87.7] | 79.4 [76.8, 82.1] | +19.6 [+16.6, +22.6] |  |

Brackets are 95% intervals from a paired bootstrap over questions (2,000 resamples, fixed seed). `vs brain` is the difference on the same questions; an interval that contains 0 means no clear difference. / 대괄호는 질문 단위 부트스트랩 95% 구간입니다. `vs brain` 의 구간에 0 이 들어 있으면 뚜렷한 차이가 없다는 뜻입니다.

## Datasets / 데이터셋

| | Source | What is searched | Notes |
|---|---|---|---|
| LongMemEval-S | [Wu et al., ICLR 2025](https://arxiv.org/abs/2410.10813), [cleaned release](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned) | About 48 chat sessions per question | Scoring ported from the official retrieval code: user turns only, questions without an answer or without evidence in user turns left out |
| LoCoMo | [Maharana et al., ACL 2024](https://aclanthology.org/2024.acl-long.747) | Every turn of one long conversation (588 on average) | Category 5 (unanswerable) left out |
| Ko-StrategyQA | [MTEB task card](https://huggingface.co/datasets/mteb/Ko-StrategyQA) | 9,251 Korean paragraphs | Dev split, 592 questions |

The datasets are not stored in this repository. `--get` downloads them from the sources above; each keeps its own license (LoCoMo is CC BY-NC 4.0).

## Systems / 비교한 방식

- **bm25**: BM25Okapi on whitespace-separated words, the baseline in LongMemEval's official code (k1 1.5, b 0.75).
- **bm25-std**: BM25 with standard preprocessing. English: lowercase, stopwords, Snowball stemming. Korean: morphemes from [Kiwi](https://github.com/bab2min/kiwipiepy).
- **brain**: `ranker.py` as installed. It gets only raw text here. In real use every memory also has a conclusion title, an index line and usage history.
- **e5-small**: [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), 384 dimensions.
- **bge-m3**: [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3), dense vectors, 1,024 dimensions, 16-bit.

Both embedding models read documents in 480-token chunks, and a document scores as high as its best chunk, so long sessions are not cut off.

## Read this before quoting / 인용하기 전에

- These are retrieval scores, not answer accuracy. / 답변 정확도가 아니라 검색 점수입니다.
- The weights and thresholds in `ranker.py` were set on private coding transcripts. English stemming and function-word handling were added **after** seeing the first results here; the variant was picked on LoCoMo and confirmed after also looking at LongMemEval. Before that change, Recall@5 was 84.0 / 44.7 / 61.9 (LongMemEval / LoCoMo / Ko-StrategyQA). / 영어 어간과 기능어 처리는 이 벤치의 첫 결과를 본 뒤 넣었습니다. 넣기 전 값은 84.0 / 44.7 / 61.9 입니다.
- `query ms` was measured on an Apple M5 Pro and excludes building the index.

## Run it / 다시 재기

```bash
python3 public_eval.py --get                       # about 290 MB, into ~/.cache/brain-bench
python3 public_eval.py --out results.json          # bm25 and brain, standard library only

pip install sentence-transformers kiwipiepy PyStemmer
python3 baselines.py bm25-std --data ~/.cache/brain-bench --out std.json     # also: e5-small, bge-m3
python3 public_eval.py --run bm25-std=std.json --out results.json
python3 chart.py                                   # redraw the README charts
```
