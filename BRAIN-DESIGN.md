# brain 설계 요약 (작업자용, 2026-09-29)

사용자 결정: n-worker 에서 장기 기억과 무의식(기억하기, 떠올리기, 저장, 정리)을 떼어 **brain** 이라는 별도 스킬,저장소로 만든다.
n-worker 는 오케스트레이션(인터뷰, 플랜, 생산, 검증, 보고)만 남고 기억이 어떻게 도는지 모른다. 세션(에이전트)도 기억 장치를 의식하지 않는다 -
기억이 떠오를 뿐이다. 이름은 뇌 부위와 기능(영어).

## 부품과 이름

| 옛 이름 | 새 이름 | 뇌 기능 | 파일 |
|---|---|---|---|
| 노트북 (notebook/) | cortex (기억 저장소) | 대뇌 피질: 굳어진 장기 기억 | `<brain>/cortex/` (registry.md, common/, stacks/, projects/) |
| curator | hippocampus | 해마: 새 기억 형성, 되짚어 피질로 옮기며 정리 | `agents/hippocampus.md`, `scripts/hippocampus-{daemon,enqueue,ctl}.sh`, 큐 `cortex/.hippocampus/{queue,processing,done,logs}` |
| (없음) nb-gate 대신 | thalamus | 시상: 감각을 걸러 의식으로 올리고, 깨어남 조절 | `scripts/thalamus.py` (훅), 순위 검색 `scripts/ranker.py` |
| nb-grep.sh | recall.sh | 의식적 떠올리기(사용자 /brain 과 hippocampus 가 씀. 세션은 모른다) | `scripts/recall.sh` + 엔진 `scripts/nbsearch.py` |
| nb-sleep.sh | sleep.sh | 잠: 하루를 되짚어 공고화, 망각 | `scripts/sleep.sh`, `sleep-stats.py`, `forget.py`, `replay.py`, `slices.py`, `check.py` |

`<brain>` = `~/.claude/skills/brain` (설치본), 원본 저장소 = 개발용 클론(설치본과 따로 둔다).

## 동작

- **thalamus (훅, 모든 세션, registry 프로젝트 안에서만)**:
  - SessionStart: 프로젝트 요지(registry 비고) + 프로젝트 INDEX(2,500자 상한) + 절차 기억(단계 카드) 줄. 머리에 "[기억] 으로 시작하는 메시지는 이 프로젝트에 대한 장기 기억" 한 줄. compact 면 떠올린 목록도 비운다.
  - UserPromptSubmit: 요청에서 자동 태그와 문구를 뗀 뒤(`clean_prompt`) 순위 검색으로 최대 2건. 맞은 드문 단어의 합이 `NEED_PROMPT` 를 넘거나, 요청에 있는 드문 단어 가운데 맞은 비율이 `NEED_SHARE` 를 넘을 때 건네고 (합만 보면 요청의 길이에 따라 커져서 300자 미만 요청 178건에서 한 번도 떠오르지 않았다. 2026-12-24 에 판정한 후보 672건으로 비율을 정했고, 뒤쪽 기간 269건에서 짧은 요청의 관련 비율은 87% 다) `config.sh prompt off` 로 끈다. 2026-10-28 에 뺀 요청 떠올림(글자 일치, 정밀도 22~50%)과 달리 새 표본 53건에서 관련 있는 비율이 87% 였다(2026-12-22).
  - PreToolUse(Edit/Write/Bash), PostToolUse(Read, Bash), PostToolUseFailure(Bash): 지금 다루는 파일 이름, 새로 부르는 API, 명령이 다루는 파일, 언어별 에러(종료 코드 0 인 명령의 출력도 에러 형식에 맞으면)로 인덱스 줄을 찾아 기억의 결론 한 줄과 키워드를 `[기억]` 으로 건넨다. 항목 1~2개, 항목당 약 150자. ZEditor 의 파일 도구(`mcp__*editor*`, `mcp__*nstudio*`, `tab_call` 로 감싼 것 포함)도 같은 규칙이다.
  - 세션에 보이는 것은 **결론 한 줄(본문 첫 제목 줄, 110자까지)과 키워드(기억 파일 이름, 끝 날짜를 뗀 것), 날짜**다. 세션은 `recall.sh <키워드>` 로 근거와 본문을 펼친다. 그래서 제목 줄 = 한 문장 결론, 파일 이름 = 뜻이 읽히는 영어 kebab 문장, 인덱스 줄 앞부분(첫 링크까지) = 식별자와 요지가 떠올림 품질을 정한다. 세션이 recall.sh 로 펼친 것도 열람(open)으로 기록하고, 이미 연 기억은 다시 떠올리지 않는다.
  - **순위 떠올림(`scripts/ranker.py`)**: 글자가 그대로 맞는 단서가 없을 때 최근 도구 단계 6개(`step_of`)와 요청을 질의로 1건 고른다. 필드 가중 BM25 + 사용 이력 + 함께 열린 기억을 RRF(k=8)로 합치고, 지금 단계의 드문 낱말이 제목과 색인 줄에 맞은 idf 합(`confidence`)이 `NEED_TOOL` 을 넘어야 건넨다. 이 합은 기억 수와 무관하게 맞춘 눈금이다. 단서로 찾은 기억도 `CUE_NEED` 로 거른다. 문턱과 가중을 바꿀 때는 `benchmarks/replay` 로 다시 잰다.
  - **영어 어간(`scripts/stem.py`)**: 색인에는 원형과 어간(`~` 표시)을 함께 넣고, 사람이 쓴 문장(요청, 직접 검색)만 어간으로 찾는다. 도구 단계에는 식별자가 많아 어간으로 뭉치면 나빠진다(실제 작업 505건 상위 10개 47.3% → 45.0%). 질의에서는 영어 기능어(`ASK`)를 뺀다.
  - **공개 데이터셋 검색 벤치(`benchmarks/public`, 2026-12-22)**: Recall@5 가 LongMemEval-S 87.6, LoCoMo 52.5, Ko-StrategyQA 61.9 로 표준 전처리 BM25 와 같은 수준이다. 임베딩(e5-small, bge-m3)은 영어 두 가지에서 같거나 낮고, 한국어 백과 질문에서 14~20%p 높다. 순위 코드를 바꾸면 이 벤치와 `replay_eval.py rank` 를 함께 본다.
  - **임베딩은 넣지 않았다(2026-12-22 비교)**: 같은 사례 527건에서 multilingual-e5-small 과 그 한국어 조정판을 RRF 에 더했을 때, 확인용 기간(343건) 상위 5개 적중이 31.8% 에서 가장 좋아도 34.7% 였다. 넣는 기준(+5%p)에 못 미치고, 단독으로는 13.4% 이하다. EmbeddingGemma 는 사용 조건 동의가 필요한 모델이라 재지 않았다.
  - 범위는 다루는 파일이나 명령 속 절대 경로의 프로젝트가 먼저이고, 없으면 cwd 다. 훅 매처는 `thalamus.HOOKS` 한 곳에 있고 install.sh 가 그대로 건다.
- **세션 안 패널(`mods/brain-panel`)**: 화면 배치만 둔다. 값, 문구, 켜기와 끄기는 `scripts/panel.py` 가 맡고, 앱과 같은 수치를 쓰도록 상태 읽기는 `scripts/state.py` 하나로 모았다.
- **세션 토큰(`scripts/spend.py`)**: 대화록의 usage 로 세션이 쓴 토큰을, 넣은 글자 수 x 0.704(claude-opus-5-6 실측)로 기억의 몫을 센다. 최근 14일 211세션에서 기억의 몫은 세션당 중앙값 25k 토큰(5.6%), 합계 기준 4.9% 였다. 가장 큰 항목은 떠올림(중앙값 0.7k)이 아니라 Claude 가 직접 연 기억 본문(13k)이다. 이 값은 쓴 양이고 절감량이 아니다. 켬/끔 비교에서 비용은 늘었다: 작은 과제 48회(2026-12-22) 합계 +19%, 실제 기능 2건(2026-09-30) 1.5~3.0배.
- **낡은 기억(`scripts/anchors.py`, 밤)**: 인용한 코드 파일의 절반 넘게 git 기록에만 남은 기억을 `cortex/.hippocampus/stale.json` 에 적는다. 떠올릴 때 `낡음 가능` 을 붙이고 `slices.py --due` 의 한 자리가 그 조각을 먼저 고른다.
  - SubagentStart: 한 줄(작업 폴더 프로젝트 + [기억] 은 장기 기억 + recall.sh 로 찾는 법).
  - Stop(턴 끝), PreCompact(압축 직전), SessionEnd: 새로 쌓인 대화록 구간이 두드러지면 `replay.py awake` 를 백그라운드로 띄운다 → hippocampus `replay` 요청(payload.kind = "awake").
- **대화록 = 단기 기억 버퍼**. 처리 위치는 `<brain>/.active/replay-marks.json`(대화록별 바이트) 하나를 깨어 있는 중 재생과 밤 재생이 같이 쓴다. 같은 구간을 두 번 넘기지 않는다.
- **replay 요청 payload**: `{kind: "awake"|"sleep", digest: <요약 파일>, session, transcript, score, bytes: [시작, 끝]}`. 요약은 그 구간만 담고, 구간이 중간부터면 "세션 첫 요청(맥락)" 한 줄이 있다. awake 는 effort medium, sleep 은 high.
- **재생 요약의 단서와 세션 표시**: 요약(`replay.digest`)의 E 는 도구 실패와, 종료 코드 0 인데 에러 형식인 Bash 출력(`thalamus.bash_error_output` - 훅과 같은 판정)이다. E 마다 `thalamus.error_cues` 로 뽑은 단서(오류 코드, 인용된 이름, 파일)를 붙이고, 같은 명령(문자열 전체)이 뒤에 에러 없이 끝나면 그 사실만 적는다(해결됐는지는 해마가 판단). 종료 코드 0 에러는 점수에 넣지 않는다. 세션은 `remember.sh --mark` 로 대화록에 `[brain-mark]` 표식을 남기고 요약이 M 줄로 싣는다 - 표식이 대화록 안에 있어 재생 위치, 되돌리기와 함께 움직이고, 표시가 있는 구간은 점수 문턱을 건너뛴다. 해마는 조사 사실과 함정을 증상, 원인, 수정, 앵커, 근거 칸으로 쓰고 단서를 색인 줄에 새긴다(hippocampus.md §2 의 5, 6).
- **register 자동 제안**: 밤에 최근 7일 대화록 3개 이상, 사람 요청 10개 이상인 미등록 git 폴더 1곳을 `register` 로 넣는다(payload.auto = true, reason, instruction). 스택,버전,컨벤션 문서는 프로젝트 파일에서 확인하고 모르면 `?` 로 둔다(해마는 사용자에게 묻지 않는다).
- **망각(forget.py, 밤)**: 기억 = 검색 대상 인덱스 줄의 첫 링크가 가리키는 본문. 마지막 사용일(떠올림,열람,검색 히트 = `cortex/.hippocampus/strength.json` 의 last, 본문 수정일, brain 설치일 중 가장 늦은 날)에서 45일(두드러진 기억 - 본문에 사용자 결정, 함정, 사고, 손실, 파괴 - 은 120일) 지나면 그 인덱스 줄을 `<레이어>/dormant.md` 로 옮긴다(줄 끝 `<!-- dormant <원래 파일> <날짜> -->`). 본문은 남는다. dormant.md 는 이름에 index 가 없어 자동 떠올림에 안 걸리고 recall.sh 본문 대체 검색으로는 찾힌다(잠재 기억). 숨긴 뒤 다시 쓰이면 원래 인덱스로 돌아간다. **hippocampus 는 dormant.md 를 손으로 고치지 않는다**(forget.py 소유) - 단 정비에서 dormant 기억 본문을 읽고 병합,아카이브 판단은 할 수 있다.
- **기억 강도(strength.json)**: `{generated, memories: {상대 경로: {shown, opened, grepped, last}}}`. 망각과 thalamus 순위(최근 14일 사용 +2, 45일 +1)가 쓴다. 정비의 판단 재료이고, 강도가 낮다고 지우는 근거는 아니다. 집계 정의는 `scripts/recall_stats.py` 하나이고, 열람(opened)은 Read 와 cortex 경로가 든 명령(cat, sed, grep)을 함께 센다. 앱의 활용도와 적중률(떠오른 기억을 같은 세션이 그 뒤 연 비율)은 밤 잠을 기다리지 않고 같은 정의로 recall.log 를 바로 센다.
- **sleep.sh 순서**: 강도 집계 → 망각(데몬이 쉴 때만) → 재생 scan → 검색 실패 학습(targeted) → 낡은 기억 찾기 → 조각 정비(sweep, payload.slice) → 검사 → 30일 지난 세션별 기록 합치기, 순위 색인 갱신. launchd 매일 04:30.
- **세션이 직접 기록하는 통로는 없다**(세션은 기억 장치를 모른다). 새 기억은 전부 대화록 재생(awake, sleep)으로 들어온다. record 모드는 사용자가 /brain 으로 직접 넣을 때와 옛 세션 호환용으로 남긴다.

## n-worker 로 옮긴 것 (cortex 에서 빠짐)

- `common/model-routing.md` → n-worker `references/model-routing.md` (서브에이전트 모델,effort 표는 n-worker 운용 설정). 그래서 **hippocampus 의 model-refresh 모드는 없앤다**.
- `common/report-conventions.md` → n-worker `references/report-conventions.md`.
- `common/harness-routing.md` 는 cortex 에 남는다(도구 동작에 대한 기억). harness-refresh 모드는 유지.

## 용어 규칙 (문서 전체)

- 표준 용어만. 억지 직역, 비유, 신조어 금지. 특수문자 '·', '—' 금지(구분자 '-', 나열 ',').
- 부품 이름은 위 표의 영어 이름을 그대로 쓴다(hippocampus, cortex, thalamus). 한국어 설명어는 "기억 저장소", "해마" 정도만.
- 지침은 명령이 아니라 사실과 이유로 쓴다. 파손 방지 강제("지켜야 하는 것")만 강제로 둔다.
