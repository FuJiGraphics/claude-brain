<h1 align="center">brain</h1>
<p align="center"><b>Claude Code 에 필요한 기억을 알아서 넣어 주는 가벼운 RAG</b></p>

<p align="center">
  <a href="README.md">English</a> | <b>한국어</b> | <a href="README.ja.md">日本語</a> | <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-CC%20BY--ND%204.0-lightgrey.svg" alt="CC BY-ND 4.0"></a>
  <a href="https://claude.com/claude-code"><img src="https://img.shields.io/badge/Claude%20Code-Skill-d97757?logo=anthropic&logoColor=white" alt="Claude Code skill"></a>
  <img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20(beta)%20%7C%20Linux-lightgrey" alt="platforms">
  <img src="https://img.shields.io/badge/lang-KO%20%7C%20EN%20%7C%20JA%20%7C%20ZH-blue" alt="languages">
</p>

<p align="center">
  <a href="https://cdn.jsdelivr.net/gh/FuJiGraphics/claude-brain@media/brain-promo-ko-720p.mp4">
    <img src="https://raw.githubusercontent.com/FuJiGraphics/claude-brain/media/brain-promo-ko-preview.gif" alt="brain 앱 미리보기" width="720">
  </a>
  <br><sub>▶ <a href="https://cdn.jsdelivr.net/gh/FuJiGraphics/claude-brain@media/brain-promo-ko-720p.mp4">영상으로 보기</a> (화면 속 프로젝트와 기억은 데모용으로 만든 것입니다)</sub>
</p>

Claude Code 는 새 세션을 시작하면 지난 세션에서 함께 알아낸 것을 대부분 모릅니다. 지난주에 찾은 버그의 원인도, 두 달 전에 정한 규칙도 다시 설명해야 합니다.

brain 은 그 내용을 대화에서 골라 저장해 두고, Claude 가 관련된 파일을 열거나 명령을 실행하거나 에러를 만나는 순간에 **맞는 기억 한두 줄을 찾아 넣어 줍니다**. 검색해 달라고 말할 필요가 없습니다.

```
[기억] `PaymentClient` 에 걸린 기억:
- 결제 재시도는 멱등 키를 재사용한다 - 새로 만들면 이중 결제가 난다 (`payment-retry-reuses-key`, 2026-10-01)
```

- **알아서 넣어 줍니다.** 파일 열람, 수정, 명령, 에러, 요청마다 훅이 검색합니다. 맞는 기억이 없으면 아무것도 넣지 않습니다.
- **가볍습니다.** 임베딩 모델도, 벡터 DB 도, 서버도, 떠올릴 때의 API 호출도 없습니다. SQLite 파일 하나로 검색하고 훅 한 번에 중앙값 68ms 가 걸립니다.
- **알아서 쌓입니다.** 백그라운드 에이전트가 대화록에서 정정, 결정, 어렵게 찾은 원인만 골라 적고, 매일 밤 겹친 기억을 합칩니다.
- **내 것입니다.** 기억은 내 컴퓨터의 마크다운 파일입니다. 앱에서 읽고 고칠 수 있습니다.

## 설치

```bash
git clone --single-branch https://github.com/FuJiGraphics/claude-brain.git ~/.claude/skills/brain
bash ~/.claude/skills/brain/scripts/install.sh
```

그다음 일하는 프로젝트 폴더에서 Claude Code 에 `/claude-brain-register` 를 한 번 입력해 주세요. 그 프로젝트부터 기억이 쌓입니다. 이후에는 평소처럼 쓰시면 됩니다.

## 어떤 RAG 인가요

RAG(검색 증강 생성)는 필요한 자료를 검색해 모델의 입력에 넣어 주는 방식입니다. brain 은 이것을 코딩 세션에 맞게 줄였습니다.

| 단계 | 흔한 RAG | brain |
|---|---|---|
| 자료 | 문서를 일정한 길이로 자른 조각 | 대화에서 뽑은 기억. 하나에 결론 하나, 제목이 곧 결론입니다 |
| 색인 | 임베딩 + 벡터 DB | SQLite FTS5 파일 하나. 제목, 색인 줄(증상, 식별자, 동의어), 본문에 가중치를 다르게 둡니다 |
| 질의 | 사용자의 질문 | 지금 하는 작업: 파일 이름, 에러 코드, API 이름, 최근 도구 단계 6개, 요청 |
| 순위 | 벡터 유사도 | 정확히 일치하는 단서가 먼저, 없으면 BM25 + 사용 이력 + 함께 열린 기억을 RRF 로 합친 순위 |
| 주입 | 상위 조각의 본문 전체 | 결론 한 줄(약 150자)만. 근거가 필요하면 Claude 가 본문을 엽니다 |
| 확신이 없을 때 | 그래도 상위 결과를 넣음 | 넣지 않습니다 |

한국어는 조사를 떼고, 영어는 어간으로, 식별자는 `PaymentClient` 를 `payment`, `client` 로도 나눠 찾습니다. 기억은 대화 뒤에 덧붙이므로 프롬프트 캐시를 깨지 않습니다(설치 뒤 세션 7개의 캐시 적중 98.0%).

## 벤치마크

### 1. 검색 성능: 공개 데이터셋 3종

장기 기억 검색에 널리 쓰이는 [LongMemEval](https://arxiv.org/abs/2410.10813)(ICLR 2025)과 [LoCoMo](https://aclanthology.org/2024.acl-long.747)(ACL 2024), 한국어 검색 과제 [Ko-StrategyQA](https://huggingface.co/datasets/mteb/Ko-StrategyQA)(MTEB)로 쟀습니다. 모든 방식에 같은 문서, 같은 질문, 같은 채점 코드를 썼습니다.

<p align="center">
<picture><source media="(prefers-color-scheme: dark)" srcset="benchmarks/public/recall-ko-dark.svg"><img src="benchmarks/public/recall-ko-light.svg" alt="공개 데이터셋 검색 성능 - 아래 표와 같은 값" width="780"></picture>
</p>

| Recall@5 (%) | 필요한 모델 | LongMemEval-S<br>419문항 | LoCoMo<br>1,535문항 | Ko-StrategyQA<br>592문항 |
|---|---|---|---|---|
| BM25, 공백 분리 (LongMemEval 공식 기준선) | 없음 | 74.2 | 29.4 | 38.7 |
| BM25, 표준 전처리 (형태소, 어간) | 없음 | 87.6 | 52.9 | 61.9 |
| **brain** | 없음 | **87.6** | **52.5** | **61.9** |
| multilingual-e5-small | 470MB | 90.2 | 48.5 | 76.2 |
| bge-m3 | 2.3GB | 89.7 | 45.6 | 81.5 |

- **모델 없이 표준 BM25 와 같은 수준입니다.** LongMemEval 공식 코드의 BM25 기준선보다 13.4%p, LoCoMo 에서 23.1%p, 한국어에서 23.2%p 높습니다. 질의 하나에 0.4~5.3ms 가 걸립니다.
- **임베딩 모델과는 자료에 따라 다릅니다.** 영어 장기 기억 두 가지에서는 뒤지지 않습니다. LoCoMo 는 e5-small 보다 4.0%p, bge-m3 보다 6.9%p 높고, LongMemEval 은 차이가 오차 범위 안입니다. 반대로 한국어 백과 지식 질문(Ko-StrategyQA)은 임베딩이 14~20%p 높습니다. 질문과 문서가 서로 다른 낱말을 쓰는 자료에서는 의미 검색이 유리합니다.
- 그래도 brain 이 임베딩을 쓰지 않는 것은 실제 코딩 작업 기록으로 비교했을 때 이득이 작았기 때문입니다. 필요한 기억이 상위 5개에 든 비율이 31.8% 에서 34.7% 로 올랐고, 미리 정한 도입 기준(+5%p)에 못 미쳤습니다.

<details><summary>측정 방법, 95% 신뢰 구간, 한계</summary>

- LongMemEval 은 공식 검색 평가 코드의 채점을 옮겨 근거 세션이 **모두** 상위 5개에 든 비율(recall_all@5)을 적었습니다. 다른 도구가 흔히 적는 "하나라도 든 비율"(recall_any@5)로는 brain 이 95.9% 입니다.
- LoCoMo 는 대화 턴 단위이고, 답이 없는 질문(범주 5)은 뺐습니다. Ko-StrategyQA 는 문서 9,251개에서 찾습니다.
- 이 값은 **검색** 성능입니다. 답변 정확도를 적은 다른 도구의 점수와는 비교할 수 없습니다.
- brain 은 실제로 쓰는 결론 제목, 색인 줄, 사용 이력 없이 원문만 넣고 쟀습니다.
- 영어 어간 처리는 이 벤치의 첫 결과를 보고 넣었습니다. 넣기 전 값은 LongMemEval 84.0, LoCoMo 44.7, Ko-StrategyQA 61.9 였습니다. 그래서 영어 두 값은 처음 보는 자료의 값보다 조금 좋게 나왔을 수 있습니다.
- 다시 재기: `python3 benchmarks/public/public_eval.py --get` 다음에 `python3 benchmarks/public/public_eval.py`. 자세한 표와 구간은 [`benchmarks/public`](benchmarks/public) 에 있습니다.
</details>

### 2. 코딩 과제: 기억이 있을 때와 없을 때

작은 Python 프로젝트의 과제 4종을 모델 3종(Haiku, Sonnet, Opus)으로 두 번씩, 켜고 끄고 모두 48회 돌렸습니다. 채점은 스크립트가 합니다(2026-12-22).

| 과제 | brain 없음 | brain 있음 | 실행당 비용 |
|---|---|---|---|
| 결정이 예전 대화에만 있는 과제 2종 | 통과 0 / 12 | **통과 12 / 12** | $0.055 → $0.060 |
| 기억이 필요 없는 과제 | 통과 6 / 6 | 통과 6 / 6 | $0.045 → $0.050 |
| 저장된 기억이 낡아 틀린 과제 | 통과 3 / 6 | 통과 4 / 6 | $0.050 → $0.076 |

첫 줄은 "기억이 없으면 풀 수 없게" 만든 과제입니다. 코드가 전반적으로 좋아진다는 뜻이 아니라, 필요한 기억이 제때 떠올라 쓰이는지를 봅니다. 나머지 두 줄은 부작용을 보는 과제입니다. 기억이 필요 없을 때 결과를 망치지 않았고, 기억이 낡았을 때도 통과 수가 줄지 않았습니다. 다만 낡은 기억은 확인하느라 비용이 50% 늘었습니다. 원자료: [`coding-ab.json`](benchmarks/2026-12-22/coding-ab.json)

<details><summary>실제 프로젝트에서 같은 기능을 두 번 만들어 본 결과 (2026-09-30, 2건)</summary>

모델(Sonnet 5.5), 요청, 시작 커밋을 같게 하고 한 번은 brain 을 달고 한 번은 달지 않았습니다. Opus 5.5 판정 모델 둘이 어느 쪽인지 모르는 상태로 채점했습니다.

| | 사례 1: 회전판 미니게임 | 사례 2: 핀볼 미니게임 |
|---|---|---|
| 판정 점수 (50점 만점, 판정 2회 평균) | **brain 34** / 기본 29 | **brain 30.5** / 기본 22 |
| 걸린 시간 | 9.9분 / 6.9분 | 13.9분 / 4.7분 |
| 비용 (API 요금 환산) | $2.98 / $1.96 | $3.37 / $1.12 |

차이는 코드나 문서에 없는 지식에서 났습니다. brain 쪽은 두 달 전 대화에서 정한 규칙(시트 데이터는 TSV 로 받는다)을 지켰고, 이미 알아낸 함정 두 개를 피했습니다. 대신 시간은 1.4~3.0배, 비용은 1.5~3.0배 들었습니다. 사례 2건이라 초기 신호로만 봐 주세요. 원자료: [`results.json`](benchmarks/2026-09-30/results.json)
</details>

### 3. 토큰은 얼마나 드나요

**brain 은 토큰을 아껴 주는 도구가 아닙니다.** 토큰을 조금 더 쓰고, 같은 설명과 같은 실수를 되풀이하지 않게 합니다.

| 잰 것 | 값 |
|---|---|
| 세션이 쓴 토큰 중 기억의 몫 | 중앙값 5.6%, 약 25,000 토큰 (작성자의 14일, 211세션) |
| 위 48회 시험의 비용 차이 | 합계 $1.23 → $1.47 (+19%) |
| 기억을 쌓는 백그라운드 에이전트 | 전체 토큰의 약 1.2% (작성자의 7일) |
| 기억을 통째로 넣는다면 | 기억 881개에 약 179만 토큰. 컨텍스트에 들어가지 않습니다 |

세션 안에서도 이번 세션이 쓴 토큰과 기억의 몫을 계속 볼 수 있습니다(아래 [세션 안 기억 패널](#panel)).

### 4. 실제 작업 기록으로 잰 값

작성자의 최근 30일 대화록을 재생해 쟀습니다(2026-12-22). 대화록은 공개하지 않지만 재는 코드는 [`benchmarks/replay`](benchmarks/replay) 에 있어 자기 기록으로 재 볼 수 있습니다.

| 잰 것 | 값 |
|---|---|
| 떠올린 기억이 지금 작업과 관련 있는 비율 (455건, Haiku 판정) | 요청 87%, 순위 검색 78%, 명령 78%, 파일 열람 70%, 편집 61%, 에러 52% |
| 필요했던 기억이 순위 상위 10개에 든 비율 (505건) | 47.7% |
| 훅 한 번에 걸리는 시간 | 중앙값 68ms, 95% 가 119ms 안쪽 |
| 세션이 연 기억을 그 전에 미리 떠올린 비율 | 20.3% (목표 25% 에 못 미쳤습니다) |

관련 비율은 영어 어간 처리를 넣기 직전 버전으로 판정했습니다. 넣은 뒤에도 떠올림의 91% 가 같습니다.

## 다른 방법과 무엇이 다른가요

가장 큰 차이는 기억이 **언제, 누구의 판단으로** 컨텍스트에 들어가느냐입니다. 2026년 10월 기준 각 프로젝트의 공식 문서를 보고 정리했습니다.

| | 누가 기억을 쓰나요 | 어떻게 떠오르나요 | 정리와 망각 | 저장 위치 |
|---|---|---|---|---|
| **brain** | 백그라운드 에이전트가 대화록에서 (+ 사용자 피드백) | **파일, 명령, 에러에 맞춰 자동으로**, 필요한 순간에 | 매일 밤 병합, 숨기기, 사용 횟수 집계, 링크 검사 | 로컬 마크다운 |
| `CLAUDE.md` / rules | 사용자 (요청하면 Claude) | 세션 시작에 통째로 | 없음 | 로컬 파일 |
| Claude Code 자동 메모리 | 세션 중 Claude 가 | 시작할 때 `MEMORY.md` 앞부분, 주제 파일은 Claude 가 읽을 때 | 한도 근처에서 정리 안내 | 로컬 |
| [claude-mem](https://github.com/thedotmack/claude-mem) | 훅이 수집, 워커가 요약 | 시작에 최근 세션 주입, MCP 도구로 검색 | 문서상 없음 | 로컬 SQLite |
| [Mem0 MCP](https://docs.mem0.ai/platform/mem0-mcp) | 에이전트가 `add_memory` 호출 | 에이전트가 검색해야 함 | OSS 는 추가만 | 클라우드 또는 직접 호스팅 |
| [Basic Memory](https://github.com/basicmachines-co/basic-memory) | 에이전트가 MCP 로 노트 작성 | 에이전트가 검색해야 함 | 수동 | 로컬 마크다운 |
| [MCP memory 서버](https://github.com/modelcontextprotocol/servers/tree/main/src/memory) | 에이전트가 엔터티 생성 | 에이전트가 읽거나 검색해야 함 | 없음 | 로컬 JSONL |

<details><summary>다른 편집기의 기억 기능 (Cline, Cursor, Windsurf, Copilot)</summary>

| | 누가 기억을 쓰나요 | 어떻게 떠오르나요 | 정리와 망각 | 저장 위치 |
|---|---|---|---|---|
| [Cline Memory Bank](https://docs.cline.bot/customization/memory-bank) | "update memory bank" 라고 하면 Cline 이 | 작업마다 파일 전부 읽음 | 없음 | 프로젝트 마크다운 |
| [Cursor rules](https://cursor.com/docs/context/rules) | 사용자 (자동 메모리는 2.1 에서 제거) | 항상, 설명 기반, glob | 없음 | 프로젝트, 대시보드 |
| [Windsurf memories](https://docs.devin.ai/desktop/cascade/memories) | Cascade 가 자동으로 | Cascade 가 관련 있다고 판단할 때 | 문서상 없음 | 로컬 |
| [Copilot Memory](https://docs.github.com/en/copilot/concepts/agents/copilot-memory) | Copilot 이 근거 인용과 함께 | 쓰기 전에 현재 브랜치로 검증 | 28일 안 쓰면 만료 | GitHub 서버 |
</details>

- **모든 세션에 필요한 몇 가지 규칙**: `CLAUDE.md` 가 가장 좋습니다. brain 과 함께 쓰세요.
- **다 적어 두기 어려운 수백 개의 함정과 결정**: brain 이 맡습니다.
- **여러 도구, 여러 사람이 함께 쓰는 기억**: Mem0, Basic Memory 가 맞습니다. brain 은 기기 하나에서, Claude Code 와만 동작합니다.

<a name="panel"></a>
## 세션 안 기억 패널

설치하면 새 세션의 입력창 위에 두 줄이 나옵니다. 터미널과 Claude 데스크톱 앱의 Code 탭에서 같은 화면을 씁니다.

```
기억 켜짐 - shop 128개 - 이번 세션 443k 토큰, 기억 몫 25k (5.6%)        [ 끄기 ] [ 패널 ]
방금 떠오른 기억 +118 토큰: 결제 재시도는 멱등 키를 재사용한다
```

- **끄기, 켜기**: 누르는 즉시 적용됩니다. 쉬게 해 둔 프로젝트라면 [켜기] 가 그 프로젝트만 깨웁니다.
- **토큰**: 이번 세션이 쓴 토큰(새 입력 + 출력)과 기억의 몫을 계속 보여 주고, 기억이 떠오를 때마다 그 기억의 토큰을 보여 줍니다. 기억의 몫은 글자 수로 추정한 값이고, 세는 데는 토큰을 쓰지 않습니다.
- **패널**: 이번 세션에 떠오른 기억과 본문, 기억 검색, 토큰 내역, 해마 상태, 7일 사용량이 나옵니다. `/brain-panel` 로도 열립니다.
- 플러그인 화면을 지원하는 Claude Code 가 필요합니다(2.1.354 에서 확인). 이 컴퓨터에서 도는 세션에만 나오고, 클라우드 세션에는 나오지 않습니다. 원하지 않으시면 `install.sh --no-panel` 로 설치해 주세요.

## brain 앱

`/claude-brain-app` 을 입력하면 폰 모양의 작은 창이 뜹니다. 이 컴퓨터 밖에서는 접속할 수 없습니다.

<p align="center">
  <img src="https://raw.githubusercontent.com/FuJiGraphics/claude-brain/media/brain-shots-ko.png" alt="brain 앱 화면 - 프로젝트의 뇌, 쉬운 말 풀이, 물어보기" width="100%">
</p>

- **쉬운 말 풀이**: AI 가 쓴 짧은 메모를 한 줄 요약, 왜 기억하는지, 언제 떠올리는지로 풀어 보여 줍니다.
- **피드백**: "네, 맞아요", "달라졌어요", "중요해요", "이제 필요 없어요" 가운데 하나를 누르고 우체통에서 보내면 해마가 확인한 뒤 고칩니다.
- **물어보기**: 프로젝트의 기억 안에서만 답하고, 근거로 쓴 기억을 함께 보여 줍니다.
- **먹이 주기, 뇌 최적화**: 꼭 기억할 내용을 직접 알려 주거나, 무거워진 색인의 정리를 맡깁니다.
- **자라는 뇌**: 기억이 늘수록 알, 아기, 어린이, 어른, 현자로 자랍니다.
- **그 밖에**: 해마 일지, 잠든 기억과 보관함, 프로젝트별 쉬기, 이번 주 사용량, 백업.

앱은 기억 파일을 직접 고치지 않습니다. 모든 요청은 해마의 작업 대기열로 들어가고, 기억 파일을 고치는 것은 해마뿐입니다.

## 명령어

대부분 훅이 바로 처리해서 토큰을 쓰지 않습니다.

| 명령 | 하는 일 |
|---|---|
| `/claude-brain-app` | brain 앱 열기 |
| `/claude-brain-status` | 켜짐 여부, 해마 작업과 실패, 마지막 밤 정리, 최근 떠올림, 이번 주 사용량 |
| `/claude-brain-register` | 지금 이 프로젝트를 바로 등록하기 |
| `/claude-brain-on`, `/claude-brain-off` | brain 켜고 끄기. 뒤에 `here` 를 붙이면 이 프로젝트만 해당합니다 |
| `/claude-brain-remember <내용>` | 기억할 내용 직접 알려 주기 |
| `/claude-brain-recall <이름>...` | 파일, 심볼, API, 에러, 증상으로 기억 찾기 |

<details><summary>나머지 명령</summary>

| 명령 | 하는 일 |
|---|---|
| `/claude-brain-config [default\|eco\|quality]` | 해마 모델 고르기: Sonnet medium / Sonnet low / Opus high. `lang ko` 처럼 언어도 바꿀 수 있습니다 |
| `/claude-brain-model`, `/claude-brain-effort` | 해마 모델과 effort 를 따로 정하기 |
| `/claude-brain-sleep` | 밤 정리를 지금 돌리기 |
| `/claude-brain-results` | 해마가 한 일 보기 |
| `/claude-brain-stop` | 지금 하던 일이 끝나면 해마 멈추기 |
| `/claude-brain-update` | 새 버전 받기 (기억은 그대로 둡니다) |
| `/claude-brain-backup` | 기억을 zip 하나로 백업하기 |
| `/claude-brain-run-bench [low\|medium\|high] [recall\|encode]` | 깨끗한 환경에서 코딩 과제 벤치를 돌려 보고서를 바탕화면에 두기 |
</details>

## 비용과 개인정보

- **떠올리기**: API 를 따로 부르지 않습니다. 세션을 시작할 때 프로젝트 기억 지도(평균 약 3,700자), 작업 중에 기억의 결론 한 줄(세션 평균 약 2,900자, 상한 9,000자)이 컨텍스트에 더해집니다.
- **쌓기**: 해마는 작업 한 건마다 `claude -p` 를 한 번 실행합니다(기본 Sonnet 5.5, effort medium). 데모 저장소에서 한 건에 0.05~0.13달러였습니다(API 요금 기준). `/claude-brain-config eco` 로 줄일 수 있습니다.
- **앱의 AI 기능**: Claude Haiku 를 부르고 한 번에 0.002~0.004달러쯤 듭니다.
- Pro, Max 구독이라면 이 금액은 청구액이 아니라 쓴 양을 가늠하는 기준입니다. 쓴 양은 `/claude-brain-status` 에서 확인하실 수 있습니다.
- **개인정보**: 기억 파일은 이 컴퓨터에만 저장됩니다. 다만 Claude 세션, 해마, 앱이 Claude 를 부를 때 필요한 기억 내용이 프롬프트에 담겨 Anthropic API 로 전송됩니다. 해마는 확인이 필요하면 웹을 검색하거나 읽을 수 있습니다. 하루 한 번 새 버전을 확인하며(`git fetch`), `~/.claude/skills/brain/.active/config` 에 `update_check=0` 을 적으면 끕니다.
- **권한**: 해마는 승인 프롬프트 없이 실행됩니다. git 쓰기, `rm`, `sudo`, 설정 파일 편집은 거부 규칙으로 막아 두었습니다. 자세한 내용은 [해마의 권한](#hippocampus-permissions)에 있습니다.

## 설치가 하는 일, 업데이트, 백업

Windows 에서는 Git Bash 에서 설치해 주세요. 설치는 여러 번 해도 결과가 같고, 고치는 설정 파일은 `<파일>.brain-bak-<시각>` 으로 백업합니다.

1. `~/.claude/settings.json` 에 brain 훅을 등록합니다. 다른 훅은 건드리지 않습니다. brain 훅은 도구 호출을 막지 않습니다.
2. 상태줄 끝에 `[BRAIN]` 표시를 붙입니다. 원래 쓰시던 상태줄은 그대로 둡니다.
3. `~/.claude/CLAUDE.md` 에 `[기억]` 메시지가 무엇인지 알려 주는 한 줄을 넣습니다. 이 줄이 없으면 Claude 가 기억을 출처를 알 수 없는 글로 여기고 무시했습니다.
4. 매일 04:30 에 밤 정리를 예약합니다(macOS 는 launchd, Windows 는 작업 스케줄러). Linux 에서는 cron 에 `scripts/sleep.sh` 를 직접 걸어 주세요.
5. `/claude-brain-*` 명령어를 만들고, 운영체제 언어에 맞춰 언어를 정합니다.
6. 기억 패널(`brain-panel`)을 Claude Code 플러그인으로 설치합니다.

**프로젝트 등록**: brain 은 등록된 프로젝트 안에서만 동작합니다. 최근 7일 안에 세션 3개 이상, 요청 10개 이상을 주고받은 git 폴더는 밤마다 한 곳씩 자동으로 등록됩니다. 바로 시작하려면 `/claude-brain-register` 를 입력해 주세요.

**업데이트**: `/claude-brain-update` 가 새 버전을 받고 설치를 다시 돌립니다. 직접 고친 파일이 있으면 덮어쓰지 않고 멈춘 뒤 알려 드립니다.

**백업, 다른 컴퓨터로 옮기기**: `/claude-brain-backup` 이 기억을 zip 하나로 `~/Downloads` 에 저장합니다. 새 컴퓨터에서는 brain 을 설치한 뒤 `bash ~/.claude/skills/brain/scripts/backup.sh restore <zip 경로>` 를 실행해 주세요. 그 컴퓨터에 있던 기억은 `.active/before-restore-<시각>/` 으로 옮겨 둡니다.

**제거**: `bash ~/.claude/skills/brain/scripts/install.sh --uninstall` 이 훅, 상태줄 표시, CLAUDE.md 의 한 줄, 명령어, 밤 정리 예약을 해제하고 해마를 멈춥니다. 기억은 폴더를 지우기 전까지 남아 있습니다.

<details><summary>2026년 10월 5일 이전에 설치하셨다면 (처음 한 번만)</summary>

예전 버전은 기억 폴더(`cortex/`)의 일부를 git 이 관리해서 `git pull` 이 충돌로 멈춥니다. 아래 명령을 한 번만 실행해 주시면 기억을 그대로 둔 채 새 구조로 옮겨집니다.

```bash
cd ~/.claude/skills/brain
cp -R cortex .active/cortex-backup          # 기억을 먼저 복사해 둡니다
git checkout -- cortex && git pull          # 새 버전을 받습니다
cp -R .active/cortex-backup/. cortex/       # 기억을 제자리로 돌려놓습니다
bash scripts/install.sh
```

이후부터는 `/claude-brain-update` 로 업데이트하시면 됩니다.
</details>

## 자주 묻는 질문

**`CLAUDE.md` 만으로는 부족한가요?** 몇 가지 규칙에는 가장 좋습니다. 다만 매번 통째로 읽히고, 사람이 직접 써야 하고, 스스로 정리되지 않습니다. brain 은 지금 다루는 파일이나 에러와 관련된 것만 꺼내 줍니다.

**Claude Code 의 자동 메모리는 켜 두어도 될까요?** `~/.claude/settings.json` 에 `"autoMemoryEnabled": false` 를 넣어 끄시기를 권합니다. 낡은 메모가 brain 의 새 기억과 부딪칠 수 있습니다. 이미 쌓인 메모는 `python3 ~/.claude/skills/brain/scripts/import_memory.py` 로 넘기실 수 있습니다. 해마가 중복과 낡은 내용을 거르고, 원본은 그대로 둡니다.

**기억이 틀렸으면 어떻게 하나요?** 앱에서 그 기억을 열고 "달라졌어요"를 눌러 지금 상황을 적은 뒤 우체통에서 보내 주세요. 기억에는 확인한 날짜가 붙어 있고, 지금 코드와 다르면 언제나 지금 코드가 우선입니다.

**기억이 끝없이 늘어나지는 않나요?** 매일 밤 겹친 기억을 합치고, 45일(결정, 함정은 120일) 넘게 쓰지 않은 기억은 숨깁니다. 지우지는 않으며 숨긴 기억도 검색으로 찾을 수 있습니다.

**특정 프로젝트에서만 끄고 싶어요.** 그 폴더에서 `/claude-brain-off here` 를 입력하시거나 패널에서 끄시면 됩니다. 기억은 그대로 남습니다.

**팀이 함께 쓸 수 있나요?** 아직은 어렵습니다. 기억은 기기마다 따로 있습니다.

**Cursor 나 Codex 에서도 되나요?** 되지 않습니다. Claude Code 의 훅 위에서 동작합니다.

**어떤 언어를 지원하나요?** 앱, 명령어 결과, 설치 안내, 세션 문구는 한국어, 영어, 일본어, 중국어를 지원합니다. 기억은 대화한 언어로 쌓입니다. 언어는 `/claude-brain-config lang en` 처럼 바꾸실 수 있습니다.

**무엇이 세션에 들어갔는지 볼 수 있나요?** 패널과 `/claude-brain-status` 에서 보실 수 있고, `~/.claude/skills/brain/.active/recall.log` 에 모든 기록이 남습니다.

## 알아 두실 점

- 측정은 한 사람의 프로젝트에서 했습니다(macOS, 주로 Unity/C# 와 VS Code 확장). 에러는 언어별 형식 표로 알아봅니다(tsc, MSVC, C#, gcc, clang, swift, javac, Rust, Go, Python, Node, vitest, jest, Java, Kotlin, Ruby, PHP). `| tail` 을 붙여 종료 코드 0 으로 끝난 명령도 출력이 이 형식에 맞으면 에러로 봅니다. 열거나 고치는 파일의 이름으로 떠올리는 부분은 언어와 상관없이 동작합니다. 명령 속 파일은 흔한 언어의 소스와 설정 파일 확장자를 알아봅니다. API 이름은 `PaymentClient.Charge(` 처럼 대문자로 시작하는 점 표기와, 고치는 코드 안의 `chargeCard(`, `charge_card(`, `Vec::with_capacity(`, `http.HandleFunc(` 처럼 낱말이 둘 이상인 함수 이름을 알아봅니다. `charge.ts` 처럼 흔한 영어 낱말 하나로 된 파일 이름은 그 낱말이 프로젝트나 스택 기억의 파일 이름이나 제목에 있을 때만 단서로 씁니다.
- Windows 지원은 베타입니다. 경로, 훅, 작업 스케줄러, 앱을 Windows 에 맞게 옮기고 검토했지만 실제 Windows 기기에서는 아직 충분히 써 보지 못했습니다. 문제가 있으면 이슈로 알려 주시면 감사하겠습니다.
- 검색은 낱말이 맞아야 찾습니다. 기억과 전혀 다른 낱말로 물으면 못 찾을 수 있습니다(위의 Ko-StrategyQA 결과를 참고해 주세요).
- 시간과 토큰을 조금 더 씁니다. 한 번 쓰고 버릴 스크립트보다는 몇 주 넘게 이어지는 프로젝트에서 이득이 큽니다.
- 해마는 이 컴퓨터에서 감독 없이 도는 에이전트입니다. 거부 규칙을 두었지만, 불편하시면 `scripts/hippocampus-perm.mode` 를 `acceptEdits` 로 바꾸실 수 있습니다. 다만 그러면 해마가 기억 파일을 쓰지 못해 brain 이 더는 새로 배우지 않습니다(떠올리기는 그대로 됩니다).

## 동작 원리

뇌의 구조에서 이름을 빌려 왔습니다.

| 부품 | 사람의 뇌에서 | 이 스킬에서 |
|---|---|---|
| **cortex** | 대뇌 피질, 굳어진 장기 기억 | 마크다운 기억 저장소입니다. `common/`, `stacks/<스택>/`, `projects/<슬러그>/` 세 층으로 나뉘고, 층마다 얇은 색인과 기억 본문이 있습니다 |
| **thalamus** | 시상, 감각을 걸러 의식으로 올림 | 훅입니다. 지금 다루는 파일, 명령, 에러에 걸린 기억을 건네고, 세션 시작 때 프로젝트 지도를 펼칩니다 |
| **hippocampus** | 해마, 새 기억을 만듦 | 백그라운드 `claude -p` 작업자입니다. cortex 에 쓰는 유일한 주체로 등록, 기록, 재생, 정리를 맡습니다 |
| **sleep** | 잠, 기억을 굳히고 잊음 | 매일 밤 사용 횟수 집계, 망각, 남은 대화 재생, 검색 실패 학습, 정리, 검사를 합니다 |

```
[떠올리기 - 세션 안]
도구 호출 ─ 훅 ─▶ thalamus ─▶ cortex 에서 걸린 기억 ─▶ [기억] 메시지가 세션에 들어갑니다

[기록하기 - 세션 밖]
턴 끝, 압축 직전, 세션 끝 ─▶ thalamus ─▶ 재생(깨어 있을 때) ──────────┐
매일 04:30 ─▶ sleep ─▶ 재생, 검색 실패 학습, 정리 ─────────────────┴─▶ 큐 ─▶ hippocampus ─▶ cortex
```

Claude Code 가 이미 남기고 있는 대화록이 단기 기억 역할을 합니다. 같은 구간은 한 번만 처리합니다.

<details><summary><b>떠올리기 - thalamus</b></summary>

훅은 SessionStart, UserPromptSubmit, PreToolUse(Edit, Write, MultiEdit, NotebookEdit, Bash), PostToolUse(Read, Bash), PostToolUseFailure(Bash), SubagentStart, Stop, PreCompact, SessionEnd 에 걸립니다. `cortex/registry.md` 에 등록된 프로젝트 안에서만 동작합니다.

| 훅 이벤트 | 단서 |
|---|---|
| SessionStart | 프로젝트 요지, 프로젝트 `INDEX.md`(3,000자 상한), 스택과 공용 색인(각각 2,000자, 1,200자), 절차 기억 줄 |
| UserPromptSubmit | 요청의 드문 낱말이 기억의 제목과 색인 줄에 뚜렷이 겹칠 때만 최대 2건. 끄기: `config.sh prompt off` (`/claude-brain-*` 명령도 여기서 처리) |
| PostToolUse (Read, Bash) | 연 파일 이름, 종료 코드 0 으로 끝난 명령 출력 속 에러 |
| PreToolUse (Edit, Write, MultiEdit, NotebookEdit) | 고칠 파일 이름, 편집 내용에 새로 나온 API 이름 |
| PreToolUse (Bash) | 명령이 읽거나 쓰는 파일 이름, 명령 속 코드의 API 이름 |
| PostToolUseFailure (Bash) | 언어별 에러 형식에서 뽑은 파일, 오류 코드, 인용된 식별자, 예외 이름, 프로젝트 안 스택 프레임의 파일 |
| SubagentStart | 작업 폴더의 프로젝트와 `[기억]` 이 무엇인지 알리는 한 줄 |
| Stop, PreCompact, SessionEnd | 떠올림은 없고, 새 대화 구간이 두드러지면 재생을 시작합니다 |

- 걸린 기억이 없으면 아무것도 출력하지 않습니다. 기억마다 결론 한 줄과 키워드(파일 이름), 날짜를 건네고(항목당 약 150자), 근거와 본문은 세션이 `recall.sh <키워드>` 로 펼칩니다. 한 번에 1~2개(Bash 는 1개), 세션당 40개 또는 9,000자가 상한입니다(세션 시작 지도는 따로 셉니다).
- 글자가 그대로 맞는 단서가 없으면 순위 검색(`ranker.py`)이 최근 도구 단계 6개와 요청을 문맥으로 삼아 가장 가까운 기억 하나를 고릅니다. 필드 가중 BM25(제목, 색인 줄, 본문), 사용 이력, 함께 열린 기억의 순위를 합치고(RRF), 믿을 만하지 않으면 아무것도 건네지 않습니다. 세션당 5번까지입니다. 색인은 SQLite FTS5 파일 하나이고 외부 서비스를 쓰지 않습니다.
- 인용한 코드 파일의 절반 넘게 사라진 기억에는 `낡음 가능` 을 붙입니다.
- 단서 하나가 서로 다른 기억 4개 이상에 걸리면 흔한 단서로 보고 파일 이름에 그 단서가 든 기억만 남깁니다.
- 문턱은 대화록 재생으로 정했습니다. 문턱을 정할 때 쓰지 않은 떠올림 455건을 Haiku 로 판정한 결과, 지금 작업과 관련 있는 비율이 순위 떠올림 78%, 명령 78%, 파일 열람 70%, 편집 61%, 에러 52%, 요청 87% 였습니다(2026-12-22, `benchmarks/replay`). "안 된다"는 결론과 명령 속 CLI 이름은 관련이 낮아 단서로 쓰지 않습니다.
</details>

<details><summary><b>기록, 잠, 망각</b></summary>

| | 깨어 있을 때 | 잠 |
|---|---|---|
| 시작 | 턴 끝, 압축 직전, 세션 끝에 백그라운드로 | 매일 04:30. 놓치면 깨어난 뒤 한 번. `/claude-brain-sleep` 으로 바로 |
| 대상 | 지난번 처리 위치 뒤에 새로 쌓인 대화 구간 | 깨어 있을 때 처리하지 못한 구간 |
| 조건 | 4,000바이트 이상, 두드러짐 6 이상(압축 직전과 세션 끝은 3 이상). 같은 대화록은 20분에 한 번(압축 직전과 세션 끝은 예외), 전체는 시간당 4건 | 두드러짐 6 이상, 높은 순 4건 |

두드러짐 점수는 사용자의 정정 3, 결정 표현 3, 기억 요청 5, 권한 거부 2, 도구 실패 1(최대 5), 반복 조사 1(최대 3), 요청이 5개 이상이면 1로 매깁니다. 정정, 결정, 기억 요청은 한국어, 영어, 일본어, 중국어 표현을 모두 알아봅니다.

세션은 겪은 것 가운데 기억해 둘 만한 것을 `remember.sh --mark "<내용>"` 으로 대화록에 표시할 수 있습니다(세션 시작 범례가 알려 줍니다). 표시는 대화록 안에 남으므로 재생 위치와 함께 움직이고, 표시가 있는 구간은 점수와 상관없이 해마에게 넘어갑니다. 재생 요약은 실패한 명령(`| tail` 로 가려진 실패 포함)마다 에러에서 뽑은 오류 코드, 인용된 이름, 파일을 단서로 붙이고, 같은 명령이 뒤에 에러 없이 끝나면 그 사실을 적습니다. 해마는 이것으로 조사 사실과 함정을 증상, 원인, 수정, 앵커, 근거 칸으로 짧게 쓰고, 나중에 세션이 볼 증상을 색인 줄에 새깁니다.

잠은 사용 횟수와 검색 실패 집계, 망각, 남은 구간 재생(최대 4건)과 활발한 미등록 프로젝트 1곳 등록, 검색 실패 학습, 조각 3개 정리(가장 오래 정리하지 않은 순서이고, 한 자리는 인용한 코드 파일이 사라진 기억이 많은 조각에 먼저 줍니다), 검사 순서로 진행됩니다. `scripts/sleep.conf` 를 만들어 `FORGET_DAYS=60` 처럼 적으면 기본값을 바꿀 수 있습니다.

마지막으로 쓰인 날에서 45일(결정, 함정, 사고가 든 기억은 120일)이 지나면 색인 줄을 `dormant.md` 로 옮깁니다. 본문은 남아 검색으로 찾을 수 있고, 다시 쓰이면 원래 색인으로 돌아옵니다. 해마가 정리하며 내려놓은 기억은 `_archive/` 로 옮겨 앱의 보관함에서 되살릴 수 있습니다. 하드 삭제는 하지 않습니다.
</details>

<a name="hippocampus-permissions"></a>
<details><summary><b>해마의 권한</b></summary>

> [!IMPORTANT]
> 해마는 기본적으로 승인 프롬프트 없이 실행됩니다(`scripts/hippocampus-perm.mode` 의 `bypassPermissions`). brain 을 `~/.claude/skills/` 아래에 두면 기억 폴더도 그 아래에 놓이는데, Claude Code 는 `.claude/` 를 보호 경로로 보고 편집마다 승인을 요구합니다. 해마는 비대화형 `claude -p` 라서 승인할 사람이 없습니다.

- 이 설정은 해마 프로세스에만 적용되고, 여러분의 대화 세션 권한은 그대로입니다.
- 도구는 Read, Write, Edit, Grep, Glob, Bash, WebFetch, WebSearch 로 한정하고 MCP 서버와 다른 스킬은 붙이지 않습니다.
- git 쓰기(`commit`, `push`, `checkout`, `reset` 등), `rm`, `sudo`, `find -delete`, 다른 스킬 본문과 `settings.json`, `CLAUDE.md`, `hooks/` 편집은 거부 규칙으로 막습니다. 거부 규칙은 이 모드에서도 유효합니다.
- 끄시려면 `echo acceptEdits > ~/.claude/skills/brain/scripts/hippocampus-perm.mode` 를 실행해 주세요. 그러면 기억 쓰기가 모두 거부되어(`denied`) 판정만 남고, brain 은 더는 새로 배우지 않습니다.
</details>

<details><summary><b>설계의 근거가 된 측정</b></summary>

| 사실 | 근거 |
|---|---|
| 명령형 훅 문구는 프롬프트 주입으로 의심받아 지켜지지 않았습니다 | Claude Code 2.1.283 격리 실행, 2026-09-29 |
| `CLAUDE.md` 의 한 줄이 없으면 `[기억]` 을 출처를 알 수 없는 글로 보고 무시했습니다 | 같은 날 |
| "고치기 전에 노트를 확인하라"는 강제 규칙이 Edit, Write 6,300건 중 20%, Bash 쓰기 893건 중 32%에서 지켜지지 않았습니다 | 분리 전 구조의 게이트 기록 |
| 세션이 시켜야 도는 정리는 돌지 않았습니다 (큐 668건 중 기록 322, 정리 0) | 분리 전 구조의 큐 기록 |
| 앱의 Haiku 호출은 생각을 켜면 38초 0.024달러, 끄면 6초 0.004달러였습니다 | 2026-10-05 |
</details>

<details><summary><b>폴더 구조와 요구 사항</b></summary>

```
brain/
├── SKILL.md, commands/        # 제어판, /claude-brain-* 명령 템플릿
├── agents/hippocampus.md      # 해마 지침
├── scripts/                   # thalamus.py(훅), ranker.py, nbsearch.py(검색), hippocampus-*.sh, sleep.sh, install.sh,
│                              # update.py, backup.py, register.py, stem.py(영어 어간), lang.py, cli_i18n.py, plat.py …
├── mods/brain-panel/          # 세션 안 기억 패널 (Claude Code 플러그인, 뒷단은 scripts/panel.py)
├── editor/                    # brain 앱 (server.py + web/)
├── seed/cortex/               # 처음 설치할 때 쓰는 기억 저장소 골격
├── promo/                     # 홍보 영상, 스크린샷 도구 (가상의 데모 뇌)
├── cortex/                    # 기억 (이 컴퓨터에서 자랍니다, git 이 추적하지 않음)
└── .active/                   # 실행 상태 (git 이 추적하지 않음)
```

| | |
|---|---|
| Claude Code | 2.1.28x 이상 (2.1.283 에서 검증) |
| Python | 3.7 이상 (`python3`, `python`, `py` 중 하나) |
| `claude` CLI | PATH 에 있어야 합니다 (해마와 앱이 부릅니다) |
| 셸 | bash 3.2 이상. Windows 는 Git Bash |
| 앱 창 | Chrome(macOS, Linux) 또는 Edge(Windows) 앱 모드, 없으면 기본 브라우저 |
| OS | macOS (만들고 측정한 곳), Windows (베타), Linux (동작, 밤 정리는 cron) |
</details>

## 라이선스

[CC BY-ND 4.0](LICENSE) (저작자표시-변경금지 4.0 국제). Copyright (c) 2026 Cheol Jin Choi (FuJiGraphics).

| 항목 | 내용 |
|---|---|
| 상업적 이용 | 가능합니다. 회사 업무나 유료 서비스 안에서 쓰셔도 됩니다 |
| 공유, 재배포 | 원본 그대로라면 가능합니다 |
| 수정본 배포 | 고치거나 일부를 떼어 낸 버전은 배포할 수 없습니다 |
| 저작자 표기 | 저작자, 저장소 주소(https://github.com/FuJiGraphics/claude-brain), 라이선스를 밝혀 주세요 |

수정본을 배포하고 싶으시면 저작자에게 따로 연락해 주세요. 설치한 컴퓨터에서 쌓이는 기억은 사용자 본인의 것이며 이 라이선스와 관계가 없습니다.
