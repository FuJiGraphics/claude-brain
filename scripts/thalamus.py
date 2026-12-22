#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""brain thalamus(시상) - 감각(세션의 요청, 지금 다루는 파일, 명령, 에러)을 걸러 관련 장기 기억의 키워드를 의식(세션)으로 올려 보내고,
깨어날 때(세션 시작) 그 자리에 맞는 기억 지도를 켠다. 내용 대신 키워드(기억 파일 이름)만 건네고, 펼칠지는 세션이 recall.sh 로 정한다.

훅 등록(~/.claude/settings.json, 명령은 `python3 <brain>/scripts/thalamus.py hook`):
  SessionStart                                        깨어남: 프로젝트 요지, 기억 지도(프로젝트 INDEX), 절차 기억(단계 카드) 줄, recall.sh 로 찾는 법
                                                      compact 면 이미 떠올린 목록도 비운다(압축으로 컨텍스트에서 빠졌다)
  UserPromptSubmit                                    /claude-brain-* 제어 명령만 처리한다. 요청 글로는 떠올리지 않는다(아래 근거)
  PreToolUse  Edit|Write|MultiEdit|NotebookEdit|Bash  고칠 파일, 새로 부르는 API, 명령이 다루는 파일. recall.sh 명령은 펼친 기억을 열람으로 기록만 한다
  PostToolUse Read|Bash                               연 파일(기억 저장소 파일이면 열람 기록만 - 기억 강도), 종료 코드 0 인 명령 출력 속 에러(형식 표에 맞을 때만)
  PostToolUseFailure Bash                             언어별 에러 형식 표(ERR_PATTERNS)의 파일, 오류 코드, 인용 식별자, 예외, 프로젝트 안 스택 프레임
  SubagentStart                                       새 에이전트: 작업 폴더의 프로젝트, '[기억] 은 장기 기억', recall.sh 한 줄
  (성격)                                              persona/<슬러그>.json 이 있으면 SessionStart 에 작업 방식 문장, UserPromptSubmit 에
                                                      상기 한 줄, PreToolUse(AskUserQuestion 포함) 관문, Stop 검증 검사를 더한다(persona.py)
  mcp__*editor*__*, mcp__*nstudio*__*                 ZEditor 의 파일 도구(classify_zed): 읽기, 고치기, 검사 출력. 서버 이름은 editor, tb-editor, nstudio-dev 등이다.
                                                      다른 탭의 도구는 tab_call {tab, tool, input} 으로 감싸 오므로 풀어서 본다. 경로는 작업 폴더나 그 위의 Unity 프로젝트 기준이다.
                                                      턴마다 --resume 으로 새 프로세스가 떠서 SessionStart(resume) 가 턴마다 오므로, 이미 깨운 세션은 다시 지도를 넣지 않는다
  Stop, PreCompact, SessionEnd                        쉬는 순간: 새로 쌓인 대화록 구간이 두드러지면 깨어 있는 중 재생(replay.py awake)을
                                                      백그라운드로 띄운다 - 해마가 몇 분 안에 새기고, 그 뒤 모든 세션에서 떠오른다
명령행: thalamus.py probe --cwd <경로> --event <read|edit|bash|error|orient> -- <경로 또는 글>
        thalamus.py scope <경로>   → '루트<TAB>슬러그<TAB>스택' (등록 안 된 곳이면 빈 출력)
        thalamus.py search-scope <경로>   → 같은 꼴. 등록 안 된 곳이면 모든 프로젝트(슬러그와 스택을 쉼표로 잇는다) - recall.sh 가 쓴다
범위: 떠올림은 지금 다루는 파일(또는 명령 속 절대 경로)의 프로젝트에서 찾고, 그것으로 못 정할 때만 작업 폴더의 프로젝트를 쓴다(event_scope).
원칙: 걸린 게 없으면 출력 없음. 같은 기억은 세션에 한 번. 명령하지 않고 사실과 출처만(명령형 훅 문구는 모델이
      프롬프트 주입으로 의심한다). 확신이 없으면 건네지 않는다 - 무관한 기억은 판단을 흐린다(정밀도 우선). 어떤 오류도 조용히 통과(exit 0).
근거(2026-09-29, 과거 대화록 431세션 재생 + Sonnet 판정 371건): 파일 열람 방해 0~3%, 편집 8~20%, 명령이 다루는 파일 10%.
      '안 된다' 결론(75%), CLI 이름(64%)은 글자 일치로 의도를 못 알아봐 떠올리지 않는다. 모델은 CLAUDE.md 의 한 줄
      ('[기억] 은 너의 장기 기억')이 있어야 이 문구를 믿고 쓴다 - 없으면 출처 불명 삽입으로 보고 무시했다(같은 날 실측).
근거(2026-10-28, 최근 30일 대화록 80세션 재생, 옛 코드 대비): 세션당 주입(도구,요청) 2,687 → 1,063자. 떠올린 것을 세션이 그 뒤 연 비율
      6.0 → 4.8%, 세션이 연 기억 가운데 미리 떠올린 비율 4.8 → 4.4%(옛 세션은 옛 문구를 보고 움직였으므로 옛 코드 쪽으로 기운 지표다).
      성공한 명령 출력 618건이 에러 형식에 맞았다(대부분 `| grep`, `| tail` 을 붙인 cargo 빌드,테스트 실패).
      요청 글로 떠올리기와 요청 낱말로 후보 순위 매기기는 시험한 뒤 걷어 냈다: 요청 566개에서 문턱을 바꿔 가며 정밀도 22~50%(떠올림 6~18건),
      후보를 빼도 떠올림 270 → 263건으로 결과가 같았다. 이 요청에 무엇이 필요한지, 얼마나 애써 찾을지는 세션이 판단하고
      recall.sh 로 찾는다 - 훅은 확실한 단서(파일 이름, 오류 코드, 인용된 식별자)만 맡는다.
      통제 벤치(benchmarks/bench, 모델 3 x 과제 3 x 2회): 통과 brain 없음 6/18, 옛 코드 18/18, 새 코드 17/18(실패 1건은 sonnet 이
      핵심 기억을 열고도 기본 옵션으로 생성), 주입 평균 434 → 202자. 기억 과제는 정답이 기억에만 있게 만든 것이라 brain 에 유리하다
"""
import collections
import json
import os
import re
import shlex
import subprocess
import sys
import time

# 훅 목록 [(사건, 매처)] - install.sh 가 settings.json 에 거는 값이고, state.py 가 설치본이 낡았는지 견주는 기준이다
ED_SERVER = r'^mcp__[A-Za-z0-9_-]*(editor|nstudio)[A-Za-z0-9-]*__'
HOOKS = [
    ('SessionStart', '*'), ('UserPromptSubmit', None),
    ('PreToolUse', 'Edit|Write|MultiEdit|NotebookEdit|Bash|AskUserQuestion'),
    ('PreToolUse', ED_SERVER + r'(codetab_edit|code_write|code_apply|unity_write|script_write|ui_edit|tab_call)$'),
    ('PostToolUse', 'Read|Bash'),
    ('PostToolUse', ED_SERVER + r'(codetab_read|code_read|unity_read|file_read|unity_compile|code_check|tab_call)$'),
    ('PostToolUseFailure', 'Bash'),
    ('PostToolUseFailure', ED_SERVER + r'(unity_compile|code_check|tab_call)$'),
    ('SubagentStart', None), ('Stop', None), ('PreCompact', None), ('SessionEnd', None),
]

HERE = os.path.dirname(os.path.abspath(__file__))
BRAIN = os.path.dirname(HERE)
CX = os.path.join(BRAIN, 'cortex')
ACTIVE = os.path.join(BRAIN, '.active')
STATE_DIR = os.path.join(ACTIVE, 'recall')
LOG = os.path.join(ACTIVE, 'recall.log')

# ---- 조정값 ----
MAX_ITEMS = {'read': 2, 'edit': 2, 'bash': 1, 'error': 2}
ITEM_CHARS = 240          # 지도 줄(단계 카드) 요지의 글자 상한
DF_MAX = 3                # 단서가 가리키는 서로 다른 기억이 이보다 많으면 흔한 단서 - 파일 이름에 그 단서가 든 기억만 남긴다
SHORT_ID = 6              # 이보다 짧은 단서는 낱말 경계 일치나 파일 이름 일치만 인정
HEAD_CHARS = 160          # 단서가 인덱스 줄의 이 앞부분이나 첫 링크 글에 있어야 그 기억의 주제로 본다(뒤쪽 키워드 나열은 곁가지)
SESSION_CAP = 40          # 세션에 떠올릴 기억 수 상한
SESSION_CHARS = 9000      # 세션에 주입할 글자 상한(약 3천 토큰, 깨어남 지도 제외)
BASH_ITEMS = 8            # 명령 떠올림이 세션에 쓸 수 있는 항목 수 - 조사 명령이 많아 상한이 없으면 예산을 다 먹는다
SUB_CHARS = 3000          # 서브에이전트 하나에 주입할 글자 상한 - 서브는 좁은 일을 짧게 한다(과거 서브 352개 재생: 서브당 평균 899자)
SUB_BASH = 3              # 서브에이전트 하나의 명령 떠올림 항목 상한
TREE_SUB_CHARS = 12000    # 한 세션의 서브에이전트 전부를 합친 글자 상한 - Workflow 가 에이전트를 많이 띄워도 비용이 묶인다
# 순위 떠올림(ranker.py) - 글자가 그대로 맞는 단서가 없을 때 지금 하는 일과 가까운 기억을 고른다. 문턱은 제목과 색인 줄에 맞은 드문 낱말의 idf 합이다
STEPS = 6                 # 문맥으로 쓰는 최근 도구 단계 수
NEAR_TOOL = 1             # 도구 사건 하나에 순위로 떠올릴 기억 수
NEAR_CAP = 5              # 세션 하나(서브에이전트 하나)에서 도구 사건으로 순위 떠올림을 하는 최대 횟수 - 압축되면 다시 센다
NEAR_PROMPT = 2           # 요청 하나에 떠올릴 기억 수
NEAR_TOP = 5              # 융합 순위의 이 안에 있는 것만 본다
# 문턱 (믿음, 제목 믿음) - 2026-12 대화록 재생에서 뽑은 떠올림 1,800건을 관련도 판정한 결과로 정했다(benchmarks/replay/judge.py)
NEED_TOOL = (12.0, 3.0)
NEED_PROMPT = (26.0, 9.0)
# 글자가 그대로 맞은 단서도 지금 단계와 겹치는 드문 낱말이 이만큼은 있어야 건넨다(오류는 앞 단계 셋까지 본다). 문턱 없이는 관련 있는 비율이 수정 50%, 오류 33% 였다
CUE_NEED = {'bash': 3.0, 'edit': 3.0, 'error': 6.0}
PROMPT_DEFAULT = True     # 요청 시점 떠올림의 기본값
TITLE_CHARS = 110         # 떠올린 기억의 결론 한 줄 글자 상한
SUB_OFF = frozenset(('Explore', 'claude-code-guide', 'statusline-setup'))   # 위치 찾기,안내 전용 에이전트 - 기억이 결과를 바꾸지 않는다
ORIENT_NOTE = 500         # 깨어남: 프로젝트 요지 글자 상한
ORIENT_INDEX = 3000       # 깨어남: 프로젝트 INDEX 글자 상한(넘으면 줄 경계에서 자르고 전문 경로를 적는다)
ORIENT_STACK = 2000       # 깨어남: 스택 INDEX 글자 상한 - 옛 세션이 연 기억의 38% 는 색인을 타고, 55% 는 지도를 보고 찾아갔다(2026-09-29 실측)
ORIENT_COMMON = 1200      # 깨어남: 공용 INDEX 글자 상한
ORIENT_MODE = os.environ.get('BRAIN_ORIENT', 'legend')   # legend = 상한 + 지도 범례 한 줄, full = 세 지도 전문(상한 없음) - 2차 A/B 로 고른다
# 지도 범례 문구는 lang.T[언어]['legend'] 에 있다
ORIENT_NONE = 400         # 깨어남: 등록 안 된 폴더에서 시작한 세션의 안내 글자 상한
ORIENT_CARDS = 8          # 깨어남: 절차 기억(단계 카드) 줄 수 상한
AWAKE_GAP = 20 * 60       # 같은 대화록의 깨어 있는 중 재생 사이 최소 간격(초) - replay.py 와 같은 값
AWAKE_MIN_BYTES = 4000    # 지난 처리 위치 뒤 새로 쌓인 대화록이 이보다 작으면 재생을 띄우지 않는다

TMP_PREFIX = ('/tmp/', '/private/tmp/', '/var/folders/', '/private/var/folders/')
GENERIC_IDS = frozenset('fileID guid PrefabInstance MonoBehaviour RectTransform GameObject Transform SerializeField propertyPath '
                        'spriteMode Assets A_Prefab A_Prefabs A_Scripts A_Res A_Data Editor.log TextMeshProUGUI ScriptableObject '
                        'Debug.Log Debug.LogError Debug.LogWarning UnityEngine UnityEditor System.IO NullReferenceException '
                        'MissingReferenceException ArgumentException InvalidOperationException'.split())
# 명령이 다루는 파일 - Unity 자산과 흔한 언어의 소스, 설정 파일. 문서(.md)는 너무 흔해 뺀다
CODE_EXT = (r'(?:cs|prefab|asset|unity|mat|shader|anim|controller|uss|uxml|asmdef|json|ojn|ojm|py|sh|mjs|cjs|js|ts|tsx|jsx'
            r'|vue|svelte|go|rs|java|kt|kts|swift|c|cc|cpp|h|hpp|m|mm|rb|php|dart|scala|lua|sql|gradle|toml|ya?ml'
            r'|zig|exs?|erl|hs|fs|clj|r|jl|nim|ml|elm|proto|graphql|tf|hcl|glsl|hlsl|wgsl|metal|cmake|bzl|gd|astro'
            r'|css|scss|sass|less|html|xml)')
FILE_TOKEN_RE = re.compile(r'[\w@+.-]+\.' + CODE_EXT + r'\b')
CODE_FILE_RE = re.compile(r'\.' + CODE_EXT + r'$', re.I)
HEREDOC_RE = re.compile(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?[^\n]*\n.*?\n\s*\1\s*(?:\n|$)", re.S)
API_RE = re.compile(r'\b([A-Z][A-Za-z0-9_]*(?:\.[A-Z][A-Za-z0-9_]*)+)\s*[(<]')
# 소문자로 시작하는 받는 쪽의 호출(stripe.paymentIntents.create(, self.charge_card() - JS, TS, Python 의 흔한 꼴. 쓰는 것은 낱말이 둘 이상인 부분뿐
# 받는 쪽 없이 부르는 소문자 시작 함수(chargeCard(, charge_card() 도 같다. C# 의 대문자 시작 호출은 API_RE 만 본다(전과 같다)
CALL_RE = re.compile(r'(?<![\w.$])([a-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)\s*\(')
# 어느 코드에나 나오는 내장 호출 - 단서가 못 된다
COMMON_CALLS = frozenset('setTimeout setInterval clearTimeout clearInterval requestAnimationFrame parseInt parseFloat toString '
                         'toFixed forEach indexOf lastIndexOf startsWith endsWith toLowerCase toUpperCase addEventListener '
                         'removeEventListener querySelector querySelectorAll getElementById getAttribute setAttribute '
                         'preventDefault stopPropagation appendChild removeChild createElement useState useEffect useMemo '
                         'useCallback useRef useContext hasOwnProperty isArray fromEntries getItem setItem removeItem '
                         'readFileSync writeFileSync existsSync mkdirSync join_path __init__ __name__ __main__ '
                         'to_string to_owned unwrap_or unwrap_or_else unwrap_or_default into_iter iter_mut as_ref as_mut as_str '
                         'is_some is_none is_ok is_err push_str with_capacity HashMap HashSet BTreeMap BTreeSet VecDeque '
                         'make_unique make_shared unique_ptr shared_ptr push_back emplace_back Println Printf Sprintf Errorf'.split())
# Rust, C++, PHP 의 :: 와 -> 호출(Vec::with_capacity(, obj->DoThing(, $this->doThing() - 낱말이 둘 이상인 부분만 쓴다(편집에만)
SCOPE_CALL_RE = re.compile(r'(?<![\w$])([A-Za-z_][\w]*(?:(?:::|->)[A-Za-z_~][\w]*)+)\s*[(<]')
# Go 의 패키지.함수( 꼴(http.HandleFunc(, strings.TrimSpace() - 소문자 패키지 + 대문자 함수라 API_RE, CALL_RE 어느 쪽에도 안 걸렸다
GO_CALL_RE = re.compile(r'(?<![\w.$])[a-z][a-z0-9_]*\.([A-Z]\w*)\s*\(')
# 너무 흔한 파일 이름 - 소문자 한 낱말 이름 가운데 어느 프로젝트에나 있는 것. 이 밖의 한 낱말(charge, billing)은 기억 파일 이름이나 제목에 있을 때만 쓴다
GENERIC_STEMS = frozenset('index main app utils util helpers helper types type config configs constants const common models model '
                          'routes route router server client test tests spec setup init base core lib api views view controller '
                          'controllers service services store schema schemas styles style layout page component components hooks '
                          'context provider handler handlers middleware database settings urls admin apps forms serializers tasks '
                          'signals manage wsgi asgi conftest package readme license makefile dockerfile global globals logger errors '
                          'error mock mocks fixtures data default loading template templates script scripts module modules plugin '
                          'plugins options props state actions reducer reducers selectors slice slices entry bootstrap vite webpack '
                          'babel eslint jest tsconfig next nuxt'.split())
# ---- 에러 형식 표 - 도구마다 위치와 오류 코드를 적는 꼴이 다르다. 표의 패턴이 하나라도 맞아야 에러 사건으로 본다 ----
# 각 패턴의 이름 있는 묶음: f = 파일, c = 오류 코드, m = 메시지(인용된 식별자, 모듈 경로를 뽑는다), x = 예외 이름
ERR_PATTERNS = [
    # 괄호 위치 - MSVC(C2065), C#(CS0246), tsc --pretty false(TS2307), F#(FS0039): 파일.확장자(줄[,칸]): error 코드: 글
    ('paren', re.compile(r'(?P<f>[^\s()\'"]+\.\w+)\(\d+(?:,\d+)?\): *(?:fatal )?(?:error|warning) (?P<c>[A-Za-z]+\d+): *(?P<m>[^\n]*)')),
    # tsc 기본(pretty): 파일:줄:칸 - error TS2307: 글
    ('tsc', re.compile(r'(?P<f>[^\s:\'"]+\.\w+):\d+:\d+ - (?:error|warning) (?P<c>[A-Z]+\d+): *(?P<m>[^\n]*)')),
    # 콜론 위치 - gcc, clang, swift, javac, mypy: 파일:줄[:칸]: [fatal ]error|warning[...]: 글
    ('colon', re.compile(r'(?m)^\s*(?P<f>[^\s:\'"]+\.\w+):\d+(?::\d+)?: *(?:fatal )?(?:error|warning)(?:\[[^\]\n]*\])?: *(?P<m>[^\n]*)')),
    # ruff, flake8: 파일:줄:칸: 코드 글 / eslint unix: 파일:줄:칸: 글 [Error/규칙]
    ('lint', re.compile(r'(?m)^(?P<f>[^\s:\'"]+\.\w+):\d+:\d+: (?P<c>[A-Z]{1,4}\d{2,4})\b(?P<m>[^\n]*)')),
    ('eslint', re.compile(r'(?m)^(?P<f>[^\s:\'"]+\.\w+):\d+:\d+: (?P<m>[^\n]*?) \[(?:Error|Warning)/(?P<c>[\w@/-]+)\]$')),
    # 링커 - MSVC: x.obj : error LNK2019: 글
    ('link', re.compile(r'(?:fatal )?error (?P<c>LNK\d{4}): *(?P<m>[^\n]*)')),
    # Rust: error[E0308]: 글 다음 줄 --> 파일.rs:줄:칸, 패닉 위치
    ('rust', re.compile(r'(?m)^(?:error|warning)(?:\[(?P<c>E\d{4})\])?: (?P<m>[^\n]*)\n\s*--> (?P<f>[^\s:]+):\d+:\d+')),
    ('rustpanic', re.compile(r"panicked at (?:'[^\n]*', )?(?P<f>[^\s:']+\.rs):\d+")),
    # Python: 트레이스백(위치는 py_frame 이 고른다), pytest 실패 줄
    ('pytb', re.compile(r'Traceback \(most recent call last\):')),
    # Python 마지막 예외 줄(ModuleNotFoundError: No module named 'x') - 인용된 이름을 쓴다. 이 줄만으로는 에러 출력으로 치지 않는다
    ('pyexc', re.compile(r'(?m)^(?:[\w.]+\.)?(?P<x>\w+(?:Error|Exception))(?:: (?P<m>[^\n]*))?$')),
    ('pytest', re.compile(r'(?m)^FAILED (?P<f>[^\s:]+\.py)::(?P<c>\w+)')),
    # JS, TS: 예외 줄 + 스택 프레임(at 함수 (파일:줄:칸)), node 오류 코드 Error [ERR_X]
    ('jsstack', re.compile(r'(?m)^\s*(?P<x>\w*Error)(?: \[(?P<c>ERR_\w+)\])?: (?P<m>[^\n]*)(?:\n[^\n]*){0,6}?\n\s+at (?:[^\n(]+ \()?(?:file://)?[^\s()]+:\d+:\d+')),
    ('nodeerr', re.compile(r'Error \[(?P<c>ERR_[A-Z0-9_]+)\]: (?P<m>[^\n]*)')),
    # node:test(✖, TAP not ok), vitest, jest(FAIL 파일, ❯ 파일:줄:칸), esbuild(✘ [ERROR])
    ('nodetest', re.compile(r'(?m)^\s*(?:✖ |not ok \d+ - )(?P<m>[^\n]*)')),
    ('testfail', re.compile(r'(?m)^\s*FAIL\s+(?P<f>[^\s>]+\.\w+)')),
    ('vitestloc', re.compile(r'(?m)^\s*❯ (?P<f>[^\s:]+\.\w+):\d+:\d+')),
    ('esbuild', re.compile(r'✘ \[ERROR\] (?P<m>[^\n]*)(?:\n\s*\n)?\s*(?P<f>[^\s:]+\.\w+):\d+:\d+:')),
    # Java, Kotlin: Exception in thread / Caused by: 예외, 프레임 at pkg.Cls.m(File.java:12), kotlinc e: 파일:줄:칸
    ('javaexc', re.compile(r'(?:Exception in thread "[^"\n]*" |Caused by: )(?:[\w$]+\.)*(?P<x>[\w$]+(?:Exception|Error))(?:: (?P<m>[^\n]*))?')),
    ('kotlin', re.compile(r'(?m)^e: (?:file://)?(?P<f>[^\s:]+\.kts?)[: ](?:\d+:\d+ |\(\d+, \d+\): )?(?P<m>[^\n]*)')),
    # Go: ./x.go:12:5: 글, panic:, --- FAIL: TestX
    ('go', re.compile(r'(?m)^(?P<f>\.{0,2}/?[^\s:]+\.go):\d+:\d+: (?P<m>\S[^\n]*)')),
    ('gopanic', re.compile(r'(?m)^panic: (?P<m>[^\n]*)')),
    ('gotest', re.compile(r'(?m)^--- FAIL: (?P<c>\w+)')),
    # Ruby: x.rb:12:in 'm': 글 (NameError)
    ('ruby', re.compile(r"(?m)^(?P<f>[^\s:]+\.rb):\d+:in [`'](?P<c>[^'\n]+)': (?P<m>[^\n]*) \((?P<x>[\w:]+)\)$")),
    # PHP: Fatal error: ... in /x.php on line 12 / in /x.php:12
    ('php', re.compile(r'(?:PHP )?(?:Fatal|Parse) error: +(?:Uncaught )?(?P<m>[^\n]*?) in (?P<f>[^\s:]+\.php)(?: on line |:)\d+')),
    # Unity C# 예외: (at Assets/x/Foo.cs:12), in /path/Foo.cs:12 - 예외 이름은 EXC_RE 로
    ('unity', re.compile(r'\(at (?:[\w./-]*/)?(?P<f>[\w-]+\.cs):\d+\)|in [^\n]*?/(?P<f2>[\w-]+\.cs):\d+')),
]
ERR_CHEAP = ('error', 'fail', 'panic', 'traceback', 'exception', '✖', 'not ok', '✘', 'e: ', '.go:')   # 성공한 명령 출력을 싸게 거른다(소문자 비교, Go 컴파일 에러에는 error 낱말이 없다)
# 언어별 스택 프레임 - 프로젝트 안 프레임을 고른다(Python 은 마지막, 나머지는 첫 프레임이 에러가 난 곳)
PY_FRAME_RE = re.compile(r'File "([^"]+)", line \d+')
JS_FRAME_RE = re.compile(r'(?m)^\s+at (?:[^\n(]+ \()?(?:file://)?([^\s()]+?):\d+:\d+\)?$')
JAVA_FRAME_RE = re.compile(r'(?m)^\s+at ([\w$.]+)\.[\w$<>]+\(([\w$]+\.(?:java|kt|scala|groovy)):\d+\)')
GO_FRAME_RE = re.compile(r'(?m)^\t(\S+\.go):\d+')
RUBY_FRAME_RE = re.compile(r'(?m)^\s+from ([^\s:]+\.rb):\d+:in ')
LIB_PATH = ('node_modules', 'site-packages', 'dist-packages', '/.cargo/', '/rustc/', 'go/pkg/mod', '/vendor/', 'vendor/bundle',
            'node:', '<frozen', '/lib/python', '/usr/lib/', '/usr/local/lib/', '/usr/local/go/', '/Library/Frameworks/', '/.rustup/',
            '/gems/', '/.pyenv/', '/.nvm/', 'internal/')
JAVA_LIB = ('java.', 'javax.', 'jdk.', 'sun.', 'kotlin.', 'kotlinx.', 'org.junit.', 'junit.', 'org.gradle.', 'org.apache.maven.',
            'scala.', 'groovy.', 'org.codehaus.')
EXC_RE = re.compile(r'\b([A-Z][A-Za-z0-9_]*(?:Exception|Error))\b')
# 어느 언어에서나 흔한 예외 이름 - 단서가 못 된다(메시지 속 인용 식별자는 쓴다)
GENERIC_EXC = frozenset('Error Exception TypeError ValueError KeyError IndexError AttributeError NameError RuntimeError SyntaxError '
                        'ReferenceError RangeError AssertionError ImportError IOError OSError StandardError NoMethodError '
                        'ArgumentError IOException RuntimeException NullPointerException IllegalArgumentException '
                        'IllegalStateException UnsupportedOperationException AggregateError SystemError'.split())
QUOTE_ID_RE = re.compile(r"'([A-Za-z_][\w.<>]*)'|`([A-Za-z_][\w:.<>]*)`")
QUOTE_PATH_RE = re.compile(r"""['"`]((?:\.{0,2}/)?[\w@.-]+(?:/[\w@.-]+)*\.\w{1,6})['"`]""")
ERR_CODE_RE = re.compile(r'\b(TS\d{4,5}|CS\d{4}|C\d{4}|LNK\d{4}|E\d{4}|FS\d{4}|ERR_[A-Z0-9_]{3,})\b')
HARNESS_ERR = ("The user doesn't want to proceed", 'The tool use was rejected', '<tool_use_error>', 'Blocked:',
               'Permission for this command was denied', 'Permission to use')
LINK_RE = re.compile(r'\[([^\]]*)\]\(([^()\s]+)\)')
# 옛 n-worker 절차 문구 - 지금은 없는 도구,단계를 가리켜 모델을 헛걸음시킨다. 지도를 보일 때 이런 설명 줄은 뺀다(저장소 원문은 hippocampus 가 정리)
PROC_RE = re.compile(r'(nb-grep|nb-load|nb-gate|curator|AskUserQuestion|model-refresh|대조\(|대조 전용|\bP[0-5]\b)')

sys.path.insert(0, HERE)
import lang as L  # noqa: E402  세션 문구의 언어(.active/config 의 lang=, 없으면 ko)
import plat  # noqa: E402  경로 비교, bash, 프로세스 분리(macOS, Linux, Windows)


# ---------------------------------------------------------------- 범위
def registry():
    """[registry 행]
    - [(루트, 슬러그, 스택, 스택 버전, 비고)]
    """
    rows = []
    try:
        with open(os.path.join(CX, 'registry.md'), encoding='utf-8') as f:
            for line in f:
                if not line.startswith('|'):
                    continue
                c = [x.strip().strip('`') for x in line.strip().strip('|').split('|')]
                if len(c) >= 3 and plat.is_abs(c[0]):
                    c += [''] * (5 - len(c))
                    rows.append((plat.norm(c[0]), c[1], c[2], c[3], '|'.join(c[4:]).strip()))
    except (IOError, OSError):
        pass
    return rows


def _wintmp():
    import tempfile
    return tempfile.gettempdir()


def under(root, p):
    return plat.under(root, p)   # Windows 는 C:\, C:/, /c/ 표기와 대소문자를 맞춰 비교한다


def scope(cwd, full=False):
    """[세션 범위]
    - (루트, 슬러그, 스택) 또는 None(등록 안 된 곳, brain 폴더 아래 = hippocampus 자신). full 이면 registry 행 전체
    """
    if not cwd:
        return None
    cwd = plat.norm(cwd)
    if under(BRAIN, cwd) or under(os.path.realpath(BRAIN), cwd):
        return None
    best = None
    for row in registry():
        if under(row[0], cwd) and (best is None or len(row[0]) > len(best[0])):
            best = row
    if best is None:
        return None
    return best if full else best[:3]


ABS_TOKEN_RE = re.compile(r'(?:^|(?<=[\s\'"=:(,]))(?:~|\$HOME|\$\{HOME\}|/[\w.-]|[A-Za-z]:[\\/])[^\s\'"`|;&<>(),]*')


def event_scope(cwd, path=None, cmd=None):
    """[사건의 범위] 다루는 파일의 프로젝트가 먼저, 없으면 작업 폴더의 프로젝트. (루트, 슬러그, 스택) 또는 None
    - 명령은 그 안의 절대 경로로 정한다. 작업 폴더의 프로젝트가 하나라도 나오면 그것을, 아니면 처음 나온 프로젝트를 쓴다
    - 작업 폴더만 보면 홈에서 시작한 세션은 아무것도 못 떠올리고, 다른 저장소를 고치는 세션은 엉뚱한 프로젝트의 기억을 떠올린다
      (2026-12 대화록: 도구 호출의 7.1% 가 앞, 2.1% 가 뒤에 해당했다)
    """
    here = scope(cwd)
    if path:
        return scope(path) or here
    if cmd:
        home = os.path.expanduser('~')
        first = None
        for tok in ABS_TOKEN_RE.findall(HEREDOC_RE.sub('\n', cmd))[:40]:
            sc = scope(re.sub(r'^(?:~|\$HOME|\$\{HOME\})(?=/|$)', lambda m: home, tok))
            if sc is not None:
                if here and sc[1] == here[1]:
                    return here
                first = first or sc
        return first or here
    return here


def search_scope(root):
    """[직접 검색의 범위] 등록된 곳이면 그 프로젝트, 아니면 모든 프로젝트(슬러그와 스택을 쉼표로 잇는다). brain 폴더 아래(해마)는 공용 층만"""
    sc = scope(root)
    if sc is not None:
        return sc
    cwd = plat.norm(root or '')
    if under(BRAIN, cwd) or under(os.path.realpath(BRAIN), cwd):
        return ('', '?', '-')
    slugs, stacks = [], []
    for _, slug, stack, _, _ in registry():
        if slug and slug not in slugs:
            slugs.append(slug)
        if stack and stack not in ('-', '?') and stack not in stacks:
            stacks.append(stack)
    return ('', ','.join(slugs) or '?', ','.join(stacks) or '-')


# ---------------------------------------------------------------- 단서
def plain_word(x):
    """[흔한 낱말인가]
    - 소문자 알파벳만으로 된 한 낱말(common, manifest, plan), 엔진 공통 타입,필드(fileID, RectTransform, m_Name)는 어느 기억에나 걸려 단서가 못 된다
    """
    return (x.isalpha() and x.islower()) or x in GENERIC_IDS or (x.startswith('m_') and x[2:3].isupper())


def path_cues(path):
    """[파일 경로의 단서] [(단서, 세기)]
    - 파일 이름 줄기 하나. 대문자 문서 이름(README, CLAUDE)과 짧은 이름은 뺀다
    - 소문자 한 낱말(charge.ts, billing.py)은 'plain' - JS, TS, Python 은 파일 이름이 대개 이 꼴이라 빼 버리면 파일로 떠올리는 길이 막힌다.
      영어 낱말이라 우연히 겹치기 쉬워(render.ts 와 frame-render) 소스, 설정 파일만, index, utils 같은 흔한 이름은 빼고, Mem.by_id 에서 더 좁힌다
    - 그때 확장자까지 붙은 이름(charge.ts)도 'file' 로 - 인덱스 줄 머리에 파일 이름을 그대로 적은 기억은 그 파일에 관한 것이다.
      제목이 한국어, 일본어, 중국어인 뇌에서는 제목에 영어 낱말이 없어 'plain' 만으로는 거의 안 걸린다
    """
    if not path:
        return []
    name = os.path.basename(path.replace('\\', '/').rstrip('/'))   # 에러 출력 속 Windows 경로(C:\\proj\\x.cpp)도 같다
    if name.endswith('.meta'):
        name = name[:-5]
    stem = os.path.splitext(name)[0]
    if len(stem) < 4 or stem.isupper():
        return []
    if plain_word(stem):
        ok = CODE_FILE_RE.search(name) and stem not in GENERIC_STEMS and stem not in GENERIC_IDS
        return [(stem, 'plain'), (name, 'file')] if ok else []
    return [(stem, 'head')]


def bash_cues(cmd, exclude=()):
    """[명령의 단서]
    - 명령이 읽거나 쓰는 파일의 줄기(head - 파일을 연 것과 같다)
    - CLI 이름, grep 패턴, heredoc 코드 같은 명령문 속 낱말은 쓰지 않는다(판정 방해 64%)
    """
    out = []
    for m in FILE_TOKEN_RE.finditer(HEREDOC_RE.sub('\n', cmd)):
        stem = os.path.splitext(os.path.basename(m.group(0)))[0]
        # 소문자 한 낱말(check.sh, capture.py)은 쓰지 않는다 - 조사, 검증 스크립트 이름이라 실제 세션 재생에서 엉뚱한 기억을 끌어오고 맞던 것을 밀어냈다
        if len(stem) >= 4 and not plain_word(stem) and stem not in exclude and all(stem != x for x, _ in out):
            out.append((stem, 'head'))
    return out[:10]


def api_cues(new, old='', exclude=(), calls=True):
    """[편집 내용, 명령문 속 코드의 단서]
    - 새로 부르는 점 표기 API(AssetDatabase.SaveAssets, UniTask.Yield)와 그 메서드 이름(SaveAssets). 원래 있던 호출은 뺀다
    - 세기 'api': 줄 머리 일치까지 인정하고, 여러 기억이 그 API 를 말하면 가장 들어맞는 하나만 고른다(부르려는 API 는 의도가 분명한 단서다)
    """
    had = set(API_RE.findall(old or ''))
    out = []

    def add(c):
        if c and c not in exclude and c not in GENERIC_IDS and all(c != x for x, _ in out):
            out.append((c, 'api'))

    for m in API_RE.finditer(new or ''):
        a = m.group(1)
        if a in had:
            continue
        add(a)
        meth = a.rsplit('.', 1)[-1]
        if len(meth) >= 6 and any(ch.isupper() for ch in meth[1:]):
            add(meth)
        if len(out) >= 8:
            break
    # Rust, C++, PHP 의 :: 와 -> 호출, Go 의 패키지.함수( - 낱말이 둘 이상인 부분(with_capacity, DoThing, HandleFunc)만. 편집에만
    if calls:
        had3 = set(SCOPE_CALL_RE.findall(old or '')) | set(GO_CALL_RE.findall(old or ''))
        for m in list(SCOPE_CALL_RE.finditer(new or '')) + list(GO_CALL_RE.finditer(new or '')):
            if len(out) >= 8 or m.group(1) in had3:
                continue
            for part in re.split(r'::|->', m.group(1)):
                if multi_word(part) and part not in COMMON_CALLS:
                    add(part)
    # 소문자로 시작하는 호출(JS, TS, Python): 낱말이 둘 이상인 이름(paymentIntents, chargeCard, charge_card)만 - create, get, log 같은 한 낱말은 어디에나 있다.
    # 편집에만 쓴다 - 명령의 heredoc 속 조사 코드는 의도가 아니다(명령문 속 낱말은 판정 방해 64%)
    had2 = set(CALL_RE.findall(old or '')) if calls else ()
    for m in (CALL_RE.finditer(new or '') if calls else ()):
        if len(out) >= 8:
            break
        if m.group(1) in had2:
            continue
        parts = m.group(1).split('.')
        if any(x[:1].isupper() for x in parts):
            continue   # 대문자 부분이 낀 사슬(button.onClick.AddListener)은 C# 꼴 - API_RE 만 본다
        for part in parts[1:] if len(parts) > 1 else parts:
            p = part.strip('_$')
            if p[:1].islower() and multi_word(p) and p not in COMMON_CALLS:
                add(p)
    return out


def multi_word(p):
    """[낱말이 둘 이상인 이름인가] 6자 이상이고 중간에 대문자나 _ 가 있다(chargeCard, charge_card, HandleFunc)"""
    p = p.strip('_$')
    return len(p) >= 6 and (any(ch.isupper() for ch in p[1:]) or '_' in p)


def err_window(text):
    """[에러를 볼 범위] 앞 6,000자와 뒤 2,000자 - Python 처럼 에러가 출력 끝에 몰리는 언어가 있다"""
    return text if len(text) <= 8000 else text[:6000] + '\n' + text[-2000:]


def project_file(p, root):
    """[프로젝트의 파일인가] 라이브러리(node_modules, site-packages, .cargo 등), 런타임 내부, 프로젝트 밖 임시 파일은 아니다.
    상대 경로는 프로젝트 것으로 본다
    """
    if not p or p.startswith('<'):   # <string>, <stdin>, <frozen ...> 같은 가상 프레임
        return False
    if p.startswith('file://'):
        p = p[7:]
    if any(x in p for x in LIB_PATH):
        return False
    if plat.is_abs(p):
        return bool(root) and under(root, p)
    return True


def is_error_output(text):
    """[성공한 명령의 출력이 에러인가] 싼 낱말 거르기 뒤 에러 형식 표의 패턴이 하나라도 맞아야 한다
    - `| tail` 을 붙인 빌드처럼 종료 코드가 0 이어도 에러를 낸 명령이 있다. grep -n 같은 조사 출력은 표의 꼴(위치 바로 뒤 error, 오류 코드)에 안 맞는다
    - Unity 프레임은 로그에도 붙으므로 예외 이름이 함께 있을 때만. Python 의 예외 줄 하나만으로는 치지 않는다(트레이스백이 있어야 한다)
    """
    low = text.lower()
    if not any(k in low for k in ERR_CHEAP):
        return False
    for name, rx in ERR_PATTERNS:
        if name == 'unity':
            if 'Exception' in text and rx.search(text):
                return True
        elif name != 'pyexc' and rx.search(text):
            return True
    return False


def error_cues(text, exclude=(), root=None):
    """[에러의 단서]
    - 에러 형식 표(ERR_PATTERNS)로 컴파일러,린터,테스트,런타임 에러를 언어마다 알아본다: 위치의 파일(파일 단서), 오류 코드와
      규칙 이름, 실패한 테스트 이름(strong), 메시지 속 인용된 식별자(strong), 인용된 모듈 경로(파일 단서)
    - 예외: 언어별 스택 프레임 가운데 프로젝트 안 프레임 하나(Python 은 마지막, 나머지는 첫 프레임)의 파일, 예외 이름(strong, 흔한 예외 제외)
    - 하네스 차단,권한 거부, 형식에 맞지 않는 일반 셸 실패는 단서 없음
    """
    t = text.lstrip()
    if t.startswith(HARNESS_ERR) or 'Blocked:' in t[:80]:
        return []
    w = err_window(text)
    out = []

    def add(c, st):
        if c and len(c) >= 4 and c not in exclude and not plain_word(c) and c not in GENERIC_IDS and all(c != x for x, _ in out):
            out.append((c, st))

    def add_file(f):
        # 낱말이 둘 이상인 파일 이름만(type-check, world_query, PlayerMover). limits.rs, compile.rs 같은 한 낱말 이름은 쓰지 않는다 -
        # 2026-10-28 대화록 재생에서 Rust 컴파일,테스트 에러 87건이 낱말만 겹친 기억(deploy-build-limits 등)을 끌어왔고 세션은 하나도 열지 않았다
        if project_file(f, root):
            for c, st in path_cues(f):
                if st == 'head' and c not in exclude and all(c != x for x, _ in out):
                    out.append((c, st))

    def add_msg(m):
        for q1, q2 in QUOTE_ID_RE.findall(m or ''):
            q = q1 or q2
            if '/' not in q and not CODE_FILE_RE.search(q):
                add(q.split('::')[-1] if q.count('::') else q, 'strong')
        for qp in QUOTE_PATH_RE.findall(m or ''):
            if '/' in qp or CODE_FILE_RE.search(qp):   # 'ledger.gen.rates' 같은 점 표기 모듈 이름은 경로가 아니다
                add_file(qp)

    hits = []
    seen_kinds = set()
    for name, rx in ERR_PATTERNS:
        for mt in rx.finditer(w):
            if name == 'unity' and 'Exception' not in w:
                break
            hits.append((mt.start(), name, mt))
            seen_kinds.add(name)
            if len(hits) > 60:
                break
    hits.sort(key=lambda h: h[0])
    for _, name, mt in hits:
        g = mt.groupdict()
        if g.get('c'):
            add(g['c'], 'strong')
        if g.get('x') and g['x'] not in GENERIC_EXC:
            add(g['x'].split('::')[-1], 'strong')
        add_msg(g.get('m'))
        add_file(g.get('f') or g.get('f2'))
        if len(out) >= 8:
            return out[:8]
    for line in w.splitlines():
        if 'error' in line.lower():
            for c in ERR_CODE_RE.findall(line):
                add(c, 'strong')
    # 예외 이름과 프로젝트 안 스택 프레임
    for m in EXC_RE.finditer(w[:3000] + '\n' + w[-2000:]):
        if m.group(1) not in GENERIC_EXC:
            add(m.group(1), 'strong')
    if 'pytb' in seen_kinds:
        fr = [f for f in PY_FRAME_RE.findall(w) if project_file(f, root)]
        if fr:
            add_file(fr[-1])
    if seen_kinds & {'jsstack', 'nodeerr', 'nodetest', 'testfail'}:
        fr = [f for f in JS_FRAME_RE.findall(w) if project_file(f, root)]
        if fr:
            add_file(fr[0])
    if 'javaexc' in seen_kinds:
        fr = [f for cls, f in JAVA_FRAME_RE.findall(w) if not cls.startswith(JAVA_LIB)]
        if fr:
            add_file(fr[0])
    if seen_kinds & {'gopanic', 'gotest'}:
        fr = [f for f in GO_FRAME_RE.findall(w) if project_file(f, root)]
        if fr:
            add_file(fr[0])
    if 'ruby' in seen_kinds:
        fr = [f for f in RUBY_FRAME_RE.findall(w) if project_file(f, root)]
        if fr:
            add_file(fr[0])
    return out[:8]


# ---------------------------------------------------------------- 검색
def camel_words(cue):
    """[API 이름의 낱말] AssetDatabase.SaveAssets -> [save, assets] (마지막 부분만, 3자 이상)"""
    last = cue.rsplit('.', 1)[-1]
    return [w.lower() for w in re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])', last) if len(w) >= 3]


def slug_has(slug, ncue):
    """[파일 이름이 단서를 낱말 단위로 품는가]
    - eval-file-newtonsoft 는 eval_file 을 품고, headless-browser 는 head 를 품지 않는다
    """
    toks = [t for t in slug.lower().replace('_', '-').split('-') if t]
    for i in range(len(toks)):
        acc = ''
        for j in range(i, len(toks)):
            acc += toks[j]
            if acc == ncue:
                return True
            if len(acc) >= len(ncue):
                break
    return False


class Mem(object):
    """한 번의 훅 호출 동안의 기억 저장소 읽기(검색 엔진 nbsearch 를 쓴다)"""

    def __init__(self, slug, stack):
        import nbsearch
        self.ns = nbsearch
        self.ctx = nbsearch.Ctx(CX, slug, stack)

    def by_id(self, cue, strong_only=False, top1=False, plain=False):
        """[단서 하나]
        - [(기억 경로, 순위, 점수, 줄)] 순위 0 그대로, 1 별칭, 2 정규화
        - strong_only 면 기억 파일 이름이나 첫 링크 글에 단서가 있을 때만. 흔한 단서는 파일 이름 일치만
        - plain(소문자 한 낱말 파일 이름과 그 확장자 붙은 이름): 낱말 단위 일치만, 공용 층 기억은 빼고 프로젝트, 스택 기억만.
          진짜 사용자 뇌 5개 프로젝트에서 공용 층 일치는 거의 우연이었다(protocol.ts -> collaboration-protocol 같은 것)
        """
        hits = [h for h in self.ns.find_hits(self.ctx, cue) if h.tier <= 2 and h.body is not None
                and not self.ctx.is_index_like(h.body) and os.path.isfile(h.body)]
        if not hits:
            return []
        ncue = self.ns.norm(cue)
        out = []
        for h in hits:
            line = h.line
            s, e = h.s, h.e
            wb = (s <= 0 or not self.ns.is_word(line[s - 1])) and (e >= len(line) or not self.ns.is_word(line[e]))
            slug_hit = bool(h.slug) and len(ncue) >= 3 and slug_has(h.slug, ncue)
            lk = self.ns.first_link(line)
            in_title = lk is not None and ((lk[0] >= 0 and lk[0] <= s < lk[1]) or lk[2] <= s < lk[3])
            if not in_title and lk is not None and len(ncue) >= 6:
                # 줄 뒤쪽에 글자 그대로 나온 히트가 제목 속 같은 이름(ledger.gen.rates 와 ledger/gen/rates.py)을 가린다 - 첫 링크 안을 정규화해 본다
                in_title = ncue in self.ns.norm(line[max(0, lk[0]):lk[4]])
            if not (slug_hit or in_title or (s < HEAD_CHARS and not strong_only)):
                continue
            if plain and (not (wb or slug_hit) or self.ctx.rel(h.body).startswith('common/')):
                continue
            if len(cue) < SHORT_ID and not (wb or slug_hit):
                continue
            if h.tier == 2 and not (wb or slug_hit) and len(ncue) < 10:
                continue
            bonus = 3 if slug_hit else 0
            if top1 and h.slug:
                # API 이름의 낱말(SaveAssets -> save, assets)이 기억 파일 이름에 있으면 그 API 에 관한 기억일 가능성이 높다
                stoks = set(h.slug.lower().replace('_', '-').split('-'))
                bonus += sum(1 for w in camel_words(cue) if w in stoks)
            out.append((h.body, h.tier, h.score + bonus, line, slug_hit))
        if len(set(x[0] for x in out)) > DF_MAX:
            slugs = [x for x in out if x[4]]
            if slugs and len(set(x[0] for x in slugs)) <= DF_MAX:
                out = slugs
            elif top1 and out:
                out = [min(out, key=lambda x: (x[1], -x[2]))]
            else:
                return []
        return [(b, t, sc, ln) for b, t, sc, ln, _ in out]


def clip(s, limit):
    if len(s) <= limit:
        return s
    cut = s.rfind(' ', 0, limit)
    if cut < limit * 0.6:
        cut = limit
    return s[:cut].rstrip(' ,;-') + '…'


def gist(line, limit=ITEM_CHARS):
    s = line.strip()
    if s[:2] in ('- ', '* '):
        s = s[2:]
    s = LINK_RE.sub(lambda m: m.group(1), s)
    s = s.replace('**', '').replace('`', '')
    return clip(s, limit)


# ZEditor 와 하네스가 요청에 붙이는 태그와 자동 문구 - 사용자의 말이 아니라서 떠올림의 질의에서 뺀다
AUTO_TAGS = ('current_tab', 'reply_language', 'target_project', 'system-reminder', 'ide_opened_file', 'ide_selection', 'ide_diagnostics', 'artifact-view-context',
             'artifact-content-authored-by-others', 'focus', 'workflow', 'workflow_request', 'compact_request', 'local-command-caveat', 'local-command-stdout',
             'command-name', 'command-message', 'command-args', 'bash-input', 'bash-stdout', 'bash-stderr')
AUTO_TAG_RE = re.compile(r'<(%s)(?:\s[^<>]*)?/>|<(%s)(?:\s[^<>]*)?>.*?</\2>' % (('|'.join(AUTO_TAGS),) * 2), re.S)
AUTO_LINE_RE = re.compile(r'(?m)^\[(?:Previous turn stopped|Automatic continue|Current request|Attachments|Pen marks|References|Attached references|Earlier conversation|'
                          r'Image #\d+|Message from another session|Question from another session|Delegated task)[^\]\n]*\]')
AUTO_SENT_RE = re.compile(r'The user stopped the previous turn themselves[^\n]*?(?=\[|\n|$)|Tools running at that moment:[^\n]*')
AUTO_START = ('<task-notification', '[Automatic continue]', '[SYSTEM NOTIFICATION', 'The user asked the summary', 'This session is being continued', '<conversation_summary',
              '<summary>', 'Another Claude session sent')


def clean_prompt(p):
    """[요청에서 사용자의 말만] 태그와 자동 문구를 뗀다. 자동 알림(작업 완료, 이어 가기, 요약)이면 빈 글"""
    p = (p or '').strip()
    if p.startswith(AUTO_START):
        return ''
    p = AUTO_SENT_RE.sub(' ', AUTO_LINE_RE.sub(' ', AUTO_TAG_RE.sub(' ', p)))
    return ' '.join(p.split())[:1500]


def step_of(d):
    """[도구 호출 → 문맥 한 줄] 다루는 파일 끝 세 마디, 설명, 명령, 찾는 말, 새로 쓰는 내용의 앞부분. 기억을 찾거나 여는 명령은 빈 글"""
    ti = d.get('tool_input') if isinstance(d.get('tool_input'), dict) else {}
    if (d.get('tool_name') or '').endswith('__tab_call') and isinstance(ti.get('input'), dict):
        ti = ti['input']
    p = ti.get('file_path') or ti.get('path') or ti.get('file') or ''
    out = ['/'.join(p.replace('\\', '/').split('/')[-3:])] if isinstance(p, str) else []
    cmd = ti.get('command') if isinstance(ti.get('command'), str) else ''
    if 'recall.sh' in cmd or 'remember.sh' in cmd or '/cortex' in cmd:
        return ''
    for k in ('description', 'command', 'query', 'pattern', 'search', 'grep', 'label', 'reason'):
        if isinstance(ti.get(k), str):
            out.append(ti[k][:400])
    for k in ('new_string', 'content', 'code'):
        if isinstance(ti.get(k), str):
            out.append(ti[k][:300])
    for e in (ti.get('edits') or [])[:3] if isinstance(ti.get('edits'), list) else []:
        if isinstance(e, dict):
            out.append(str(e.get('replace') or e.get('new_string') or '')[:200])
    return ' '.join(' '.join(x.split()) for x in out if x)[:700]


def open_ranker():
    """[순위 검색 열기] 색인이 없으면 만든다(기억 1,500개에 1.5초 - 처음 한 번). SQLite FTS5 가 없으면 None - 훅은 순위로 떠올리지 않는다"""
    try:
        import ranker
        r = ranker.Ranker(CX, ACTIVE, ranker.CHECK_SEC, LOG)
        return r if r.ok else None
    except Exception:
        return None


def near(sc, st, now, prompt, limit, need, skip):
    """[순위 떠올림] 최근 단계와 요청으로 순위를 매기고, 믿을 만한 것만 돌려준다 [(기억, 키워드, 맞은 낱말들, 믿음)]
    - 믿음은 지금 한 일(now)의 드문 낱말이 그 기억의 제목과 색인 줄에 얼마나 있나다. 문턱을 못 넘으면 아무것도 건네지 않는다
    """
    r = open_ranker()
    if r is None or not now:
        return []
    import ranker
    lay = ranker.layers_of(sc[1], sc[2])
    top = [x for x, _ in r.rank(lay, st.get('steps') or [], now, prompt, st.get('opened') or [], skip=skip, limit=NEAR_TOP)]
    conf = r.confidence(now, top)
    out = []
    for x in sorted((x for x in top if x in conf), key=lambda x: -conf[x][0]):
        if conf[x][0] >= need[0] and conf[x][1] >= need[1] and conf[x][2]:
            out.append((x, keyword(x), conf[x][2][:3], [round(v, 1) for v in conf[x][:2]] + [top.index(x)]))
    return out[:limit]


def trusted(kind, items, step, steps):
    """[단서로 찾은 기억 거르기] 단서 글자만 같고 하는 일이 다른 기억을 뺀다. 순위 검색을 못 쓰면 그대로 둔다"""
    need = CUE_NEED.get(kind)
    r = open_ranker() if need and items and step else None
    if r is None:
        return items
    q = ' '.join(steps[-3:] + [step]) if kind == 'error' else step
    conf = r.confidence(q, [x[0] for x in items])
    return [x for x in items if x[0] in conf and conf[x[0]][0] >= need]


def recall(slug, stack, kind, text, seen, path=None, root=None, new=None, old=None):
    """[떠올림 한 번]
    - 반환: (항목 [(기억 상대 경로, 키워드, 단서)], 쓴 단서)
    """
    exclude = set(x for x in (root or '').split('/') if x)
    if kind in ('read', 'edit'):
        cues = [(c, st) for c, st in path_cues(path) if c not in exclude]
        if kind == 'edit' and new:
            cues += api_cues(new, old, exclude)
    elif kind == 'bash':
        cues = bash_cues(text, exclude) + api_cues(text, '', exclude, calls=False)
    elif kind == 'error':
        cues = error_cues(text, exclude, root)
    else:
        return [], []
    if not cues:
        return [], []
    mem = Mem(slug, stack)
    cand = {}
    for c, st in cues:
        for body, tier, sc, line in mem.by_id(c, st in ('strong', 'plain'), st == 'api', st in ('plain', 'file')):
            key = (tier, -sc)
            if body not in cand or key < cand[body][0]:
                cand[body] = (key, line, c)
    if len(cand) > MAX_ITEMS.get(kind, 2):
        st = strength()
        today = time.strftime('%Y-%m-%d')
        for body in list(cand):
            last = (st.get(mem.ctx.rel(body)) or {}).get('last', '')
            if last:
                age = days_between(last, today)
                bonus = 2 if age <= 14 else (1 if age <= 45 else 0)
                key, line, cue = cand[body]
                cand[body] = ((key[0], key[1] - bonus), line, cue)
    items = []
    for body, (key, line, cue) in sorted(cand.items(), key=lambda kv: kv[1][0]):
        rel = mem.ctx.rel(body)
        if rel in seen:
            continue
        items.append((rel, keyword(rel), cue))
        if len(items) >= MAX_ITEMS.get(kind, 2):
            break
    return items, [c for c, _ in cues]


def strength():
    """[기억 강도] sleep 이 밤마다 집계한 {상대 경로: {shown, opened, grepped, last}}"""
    try:
        with open(os.path.join(CX, '.hippocampus', 'strength.json'), encoding='utf-8') as f:
            return json.load(f).get('memories') or {}
    except (IOError, OSError, ValueError):
        return {}


def days_between(a, b):
    try:
        import datetime
        return (datetime.date.fromisoformat(b[:10]) - datetime.date.fromisoformat(a[:10])).days
    except ValueError:
        return 9999


DATE_TAIL_RE = re.compile(r'-\d{4}-\d{2}-\d{2}$')


def keyword(rel):
    """[기억의 키워드] 기억 파일 이름(슬러그)에서 끝 날짜를 뗀 것 - 영어 kebab 문장이라 뜻이 읽히고, 기억마다 하나라
    recall.sh 로 찾으면 그 기억이 맨 위에 온다(색인 줄의 링크 대상에 그대로 있어 1순위 히트와 슬러그 가산을 받는다)
    """
    s = os.path.splitext(os.path.basename(rel))[0]
    return DATE_TAIL_RE.sub('', s) or s


def recall_cmd():
    """[세션이 기억을 펼칠 명령] bash <brain>/scripts/recall.sh"""
    return 'bash ' + shlex.quote(plat.norm(os.path.join(HERE, 'recall.sh')))


def remember_cmd():
    """[세션이 겪은 것을 표시할 명령] bash <brain>/scripts/remember.sh (--mark 와 함께 - 대화록에 표식만 남긴다)"""
    return 'bash ' + shlex.quote(plat.norm(os.path.join(HERE, 'remember.sh')))


def title(rel):
    """[기억의 결론 한 줄과 날짜] 본문 첫 제목 줄. 해마가 결론 문장으로 쓴다"""
    try:
        with open(os.path.join(CX, rel), encoding='utf-8', errors='replace') as f:
            head = f.read(2000)
    except OSError:
        head = ''
    t = next((x[2:].strip() for x in head.split('\n')[:8] if x.startswith('# ')), '') or keyword(rel).replace('-', ' ')
    m = DATE_TAIL_RE.search(os.path.splitext(rel)[0]) or re.search(r'\b20\d\d-\d\d-\d\d\b', head)
    day = m.group(0).lstrip('-') if m else ''
    return clip(t.replace('`', ''), TITLE_CHARS), '' if day and day in t[:TITLE_CHARS] else day


def stale():
    """[인용한 파일이 절반 넘게 사라진 기억] 밤 정리(check.py --anchors)가 남긴 목록"""
    try:
        with open(os.path.join(CX, '.hippocampus', 'stale.json'), encoding='utf-8') as f:
            return json.load(f).get('memories') or {}
    except (IOError, OSError, ValueError):
        return {}


def render(items, root=None, by='cue'):
    """[떠올림 글] 기억마다 결론 한 줄과 키워드, 날짜. 펼치는 명령은 세션 시작 안내에 있어 되풀이하지 않는다
    - by: cue = 단서가 그대로 맞은 기억, near = 지금 작업과 가까운 기억(순위)
    - root: 작업 폴더와 다른 프로젝트의 기억이면 그 루트 - 펼치는 명령을 함께 적는다
    """
    old = stale()
    if by == 'cue':
        cues = []
        for _, _, c in items:
            if c not in cues:
                cues.append(c)
        out = [L.t('recall') % ', '.join('`%s`' % c for c in cues[:4])]
    else:
        out = [L.t('recall_near')]
    for rel, kw, _ in items:
        t, day = title(rel)
        out.append('- %s (%s)' % (t, ', '.join(x for x in ('`%s`' % kw, day, L.t('recall_stale') if rel in old else '') if x)))
    if root:
        out.append(L.t('recall_open') % (recall_cmd() + ' --root ' + shlex.quote(root)))
    return '\n'.join(out)


# ---------------------------------------------------------------- 깨어남
def _read(p):
    try:
        with open(p, encoding='utf-8') as f:
            return f.read()
    except (IOError, OSError, UnicodeDecodeError):
        return ''


def _map(rel, limit, drop_cards=False):
    """[레이어 지도 하나]
    - INDEX 본문에서 제목 줄(#)과 빈 줄을 빼고, 단계 카드 절은 따로 보이므로 뺄 수 있다. 상한을 넘으면 줄 경계에서 자르고 전문 경로를 적는다
    """
    text = _read(os.path.join(CX, rel))
    out = []
    skip = False
    for line in text.splitlines():
        t = line.rstrip()
        if not t.strip() or t.startswith('# '):
            continue
        if t.startswith('## '):
            skip = drop_cards and 'phases/' in t or (drop_cards and '단계 카드' in t)
        if skip:
            continue
        if drop_cards and '](phases/' in t:
            continue
        if PROC_RE.search(t):
            if t.lstrip().startswith('>') or not LINK_RE.search(t):
                continue   # 절차 설명 줄
            t = re.sub(r'\s*-\s*P[0-5]\b[^\n]*$', '', t)   # 제목 줄 끝의 절차 설명만 자른다
        out.append(t)
    body = '\n'.join(out)
    if len(body) > limit:
        cut = body.rfind('\n', 0, limit)
        body = body[:cut if cut > limit // 2 else limit] + '\n' + L.t('full') % rel
    return body


def orient(row):
    """[깨어남 - 그 자리의 기억 지도]
    - 프로젝트 요지(registry 비고), 프로젝트,스택,공용 지도(INDEX, 레이어별 상한), 절차 기억(단계 카드) 줄
    - 링크는 각 지도 파일이 있는 폴더 기준이다
    """
    root, slug, stack, ver, note = row
    head = L.t('orient') % (slug, stack + ((' ' + ver.split(' ')[0]) if ver else ''), CX)
    out = [head]
    if note:
        out.append(L.t('note') % clip(re.sub(r'\s+', ' ', note.replace('**', '')), ORIENT_NOTE))
    full = ORIENT_MODE == 'full'
    out.append('- ' + L.t('legend') % (recall_cmd(), remember_cmd()))
    pm = _map('projects/%s/INDEX.md' % slug, 10 ** 6 if full else ORIENT_INDEX, True)
    if pm:
        out += [L.t('map_project') % ('projects/%s/INDEX.md' % slug), pm]
    if stack and stack not in ('-', '?'):
        sm = _map('stacks/%s/INDEX.md' % stack, 10 ** 6 if full else ORIENT_STACK, True)
        if sm:
            out += [L.t('map_stack') % ('stacks/%s/INDEX.md' % stack), sm]
    cm_ = _map('common/INDEX.md', 10 ** 6 if full else ORIENT_COMMON)
    if cm_:
        out += [L.t('map_common') % 'common/INDEX.md', cm_]
    cards = []
    for lay in (('stacks', stack), ('projects', slug)):
        if not lay[1] or lay[1] in ('-', '?'):
            continue
        for line in _read(os.path.join(CX, lay[0], lay[1], 'INDEX.md')).splitlines():
            if '](phases/' in line and line.lstrip().startswith(('-', '*')):
                cards.append('%s/%s: %s' % (lay[0], lay[1], gist(line, 200)))
    if cards:
        out.append(L.t('cards'))
        out += ['- ' + c for c in cards[:ORIENT_CARDS]]
    return '\n'.join(out)


def orient_none():
    """[등록 안 된 폴더의 깨어남] 기억이 있는 프로젝트 이름과 찾는 명령 한 줄. 기억이 없으면 빈 글"""
    names = [r[1] for r in registry() if os.path.isdir(os.path.join(CX, 'projects', r[1]))]
    if not names:
        return ''
    head = L.t('orient_none') % ('%s', recall_cmd())
    room = max(60, ORIENT_NONE - len(head))
    s = ''
    for i, n in enumerate(names):
        if len(s) + len(n) + 2 > room:
            s += ', +%d' % (len(names) - i)
            break
        s += (', ' if s else '') + n
    return head % s


# ---------------------------------------------------------------- 상태, 기록
def _safe(s):
    return ''.join(c for c in s if c.isalnum() or c in '-_.')[:120] or 'x'


def state_file(sid, agent):
    return os.path.join(STATE_DIR, _safe(sid + ('.' + agent if agent else '')) + '.json')


def load_state(p):
    try:
        with open(p, encoding='utf-8') as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get('seen'), list):
            return d
    except (IOError, OSError, ValueError):
        pass
    return {'seen': []}


def save_state(p, d):
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        tmp = '%s.%d.tmp' % (p, os.getpid())
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, p)
    except (IOError, OSError):
        pass


def log(rec):
    try:
        os.makedirs(ACTIVE, exist_ok=True)
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    except (IOError, OSError):
        pass


def sweep_old_states():
    try:
        now = time.time()
        for n in os.listdir(STATE_DIR):
            p = os.path.join(STATE_DIR, n)
            if now - os.path.getmtime(p) > 3 * 86400:
                os.remove(p)
    except OSError:
        pass


# ---------------------------------------------------------------- 훅
ZED_RE = re.compile(ED_SERVER + r'(\w+)$')   # ZEditor 도구 (MCP 서버 이름 editor, tb-editor, nstudio-dev 등)
ZED_READ = {'codetab_read', 'code_read', 'unity_read', 'file_read'}
ZED_EDIT = {'codetab_edit', 'code_write', 'code_apply', 'unity_write'}
ZED_CHECK = {'unity_compile', 'code_check'}


def mcp_text(r):
    """[MCP 도구 결과 → 글] 글, 내용 블록 목록, {content: [...]} 모두 받는다"""
    if isinstance(r, str):
        return r
    if isinstance(r, dict):
        if isinstance(r.get('content'), list):
            return mcp_text(r['content'])
        return json.dumps(r, ensure_ascii=False)
    if isinstance(r, list):
        return '\n'.join(x.get('text') or '' if isinstance(x, dict) else str(x) for x in r)
    return ''


def zed_path(cwd, ti):
    """[에디터 도구의 경로] 상대 경로는 작업 폴더 기준이다. 거기 없으면 위 폴더에서 찾는다 - 세션이 Unity 프로젝트의 하위 폴더에서 돌아도 경로는 Assets/ 로 온다"""
    p = ti.get('path') or ti.get('file') or ''
    if not isinstance(p, str) or not p or plat.is_abs(p) or not cwd:
        return p if isinstance(p, str) else ''
    cur = cwd
    for _ in range(6):
        if os.path.exists(os.path.join(cur, p)):
            return os.path.join(cur, p)
        up = os.path.dirname(cur)
        if up == cur:
            break
        cur = up
    return os.path.join(cwd, p)


def classify_zed(d, ev, name, ti):
    """[ZEditor 도구 → (사건 종류, 글, 경로, 새 내용, 옛 내용)]
    - tab_call 은 다른 탭의 도구를 감싼 것이다 - 안의 도구와 입력으로 바꿔 같은 규칙으로 본다(2026-12 대화록: 고치기 호출의 절반이 이 꼴이었다)
    - script_write 는 조사 코드라 새로 부르는 API 만, ui_edit 는 넣는 스프라이트, 머티리얼 파일만 단서로 쓴다(명령이 다루는 파일과 같다)
    """
    none = (None, None, None, None, None)
    if name == 'tab_call':
        name = str(ti.get('tool') or '').split('__')[-1]
        ti = ti.get('input') if isinstance(ti.get('input'), dict) else {}
    if ev == 'PreToolUse' and name in ZED_EDIT:
        p = zed_path(d.get('cwd') or '', ti)
        if not p:
            return none
        new = ti.get('content') if isinstance(ti.get('content'), str) else ''
        old = ''
        for x in ti.get('edits') or ti.get('items') or []:
            if isinstance(x, dict):
                new += '\n' + (x.get('replace') or x.get('new_string') or '')
                old += '\n' + (x.get('find') or x.get('old_string') or '')
        return 'edit', p, p, new[:8000], old[:8000]
    if ev == 'PreToolUse' and name == 'script_write' and isinstance(ti.get('code'), str):
        return 'edit', '', None, ti['code'][:8000], ''
    if ev == 'PreToolUse' and name == 'ui_edit' and isinstance(ti.get('ops'), list):
        fs = FILE_TOKEN_RE.findall(json.dumps(ti['ops'], ensure_ascii=False)[:20000])
        return ('bash', ' '.join(fs), None, None, None) if fs else none
    if ev == 'PostToolUse' and name in ZED_READ:
        p = zed_path(d.get('cwd') or '', ti)
        return ('read', p, p, None, None) if p else none
    if ev in ('PostToolUse', 'PostToolUseFailure') and name in ZED_CHECK:
        out = err_window(mcp_text(d.get('tool_response') if ev == 'PostToolUse' else d.get('error')))
        if is_error_output(out):
            return 'error', out, None, None, None
    return none


def classify(d):
    """[훅 입력 → (사건 종류, 글, 경로, 새 내용, 옛 내용)]
    - 해당 없으면 사건 종류가 None
    - ZEditor 도구는 classify_zed
    """
    ev = d.get('hook_event_name') or ''
    tool = d.get('tool_name') or ''
    ti = d.get('tool_input') or {}
    if tool.startswith('mcp__'):
        mt = ZED_RE.match(tool)
        return classify_zed(d, ev, mt.group(2), ti if isinstance(ti, dict) else {}) if mt else (None, None, None, None, None)
    if ev == 'PreToolUse':
        if tool == 'Bash':
            return 'bash', ti.get('command') or '', None, None, None
        p = ti.get('file_path') or ti.get('notebook_path') or ''
        new = ti.get('new_string') or ti.get('content') or ti.get('new_source') or ''
        old = ti.get('old_string') or ''
        for x in ti.get('edits') or []:
            if isinstance(x, dict):
                new += '\n' + (x.get('new_string') or '')
                old += '\n' + (x.get('old_string') or '')
        return 'edit', p, p, new[:8000], old[:8000]
    if ev == 'PostToolUse' and tool == 'Read':
        p = ti.get('file_path') or ''
        return 'read', p, p, None, None
    if ev == 'PostToolUseFailure' and tool == 'Bash' and not d.get('is_interrupt'):
        return 'error', err_window(d.get('error') or ''), None, None, None
    if ev == 'PostToolUse' and tool == 'Bash':
        out = bash_error_output(ti.get('command') or '', d.get('tool_response'))
        if out:
            return 'error', out, None, None, None
    return None, None, None, None, None


def bash_error_output(cmd, r):
    """[종료 코드 0 인데 에러를 낸 명령의 출력] `tsc | tail`, `|| true` 처럼 실패가 가려진 명령. 에러면 볼 범위의 글, 아니면 ''
    - 훅(PostToolUse Bash)과 재생 요약(replay.digest)이 같이 쓴다. 출력이 에러 형식 표에 맞을 때만
    - 기억을 여는 명령(recall.sh, cortex 경로)의 출력은 기억 본문이라 뺀다 - 본문 속 에러 문자열이 다시 에러로 들어가지 않게
    """
    if not isinstance(r, dict) or r.get('interrupted') or 'recall.sh' in cmd or '/cortex' in cmd or cortex_opens(cmd):
        return ''
    out = err_window((r.get('stdout') or '') + '\n' + (r.get('stderr') or ''))
    return out if is_error_output(out) else ''


MD_TOKEN_RE = re.compile(r'[^\s\'"`|;&<>()]+\.md\b')
DIR_TOKEN_RE = re.compile(r'[^\s\'"`|;&<>()=]*/cortex(?:/[^\s\'"`|;&<>()]*)?')


def cortex_opens(cmd):
    """[명령이 연 기억 본문 → cortex 상대 경로들]
    - 세션은 기억을 Read 보다 cat, sed, head, grep 으로 연다(2026-10-07 대화록 실측: Read 0건, 명령 수백 건). Read 만 세면 열람이 늘 0 이다
    - 명령에 이 cortex 경로가 있을 때만 본다. 본문 이름은 `$C/x.md` 처럼 변수를 거치거나 `cd <cortex 아래> && cat x.md` 처럼 이름만 오기도 해서
      cortex 경로 그대로 → 명령에 나온 cortex 폴더들 아래 → cortex 에 하나뿐인 이름 순으로 찾는다
    """
    marks = (CX, os.path.realpath(CX), os.path.basename(BRAIN) + '/cortex')
    if not any(m in cmd for m in marks):
        return []
    dirs = ['']
    for tok in DIR_TOKEN_RE.findall(cmd):
        m = re.search(r'/cortex((?:/[^/]+)*?)/?$', tok)
        if m and m.group(1).strip('/') not in dirs and os.path.isdir(os.path.join(CX, m.group(1).strip('/'))):
            dirs.append(m.group(1).strip('/'))
    dirs.sort(key=len, reverse=True)   # `$C/x.md` 의 C 는 모른다 - 깊은 폴더부터 맞춰 본다
    base = None
    out = []
    for tok in MD_TOKEN_RE.findall(cmd):
        if any(c in tok for c in '*?['):
            continue
        rel = None
        m = re.search(r'/cortex/(.+)$', tok)
        if m:
            rel = m.group(1) if os.path.isfile(os.path.join(CX, m.group(1))) else None
        else:
            name = re.sub(r'^(?:\$\{?\w+\}?/|\./)', '', tok)
            rel = next((os.path.normpath(os.path.join(d, name)) for d in dirs if os.path.isfile(os.path.join(CX, d, name))), None)
            if rel is None and '/' not in name:
                if base is None:
                    base = collections.defaultdict(list)
                    for dp, dn, fn in os.walk(CX):
                        dn[:] = [x for x in dn if x not in ('_archive', '.hippocampus', 'scripts')]
                        for f in fn:
                            base[f].append(os.path.relpath(os.path.join(dp, f), CX))
                cand = base.get(name, [])
                rel = cand[0] if len(cand) == 1 else None
        if rel and rel not in out:
            out.append(rel)
    return out


RECALL_SH_RE = re.compile(r'recall\.sh[\'"]?([^\n;&|)]*)')


def recall_opens(cmd, cwd):
    """[recall.sh 로 펼친 기억 → cortex 상대 경로들] 세션이 키워드를 펼치면 recall.sh 가 맨 위 기억 본문을 연다 - 이것도 열람이다
    - 인자마다 recall.sh 가 본문을 여는 히트 하나(nbsearch.render_name 과 같은 기준: 인덱스가 아닌 본문이 있는 첫 히트, 순위 2 이하)
    - 범위는 recall.sh 와 같다(search_scope: --root 또는 작업 폴더의 프로젝트, 등록 안 된 곳이면 모든 프로젝트)
    """
    import nbsearch as ns
    out = []
    for m in RECALL_SH_RE.finditer(cmd):
        try:
            args = shlex.split(m.group(1))
        except ValueError:
            args = m.group(1).split()
        root = cwd
        names = []
        i = 0
        while i < len(args):
            a = args[i]
            if a == '--root' and i + 1 < len(args):
                root = args[i + 1]
                i += 2
                continue
            if not ('>' in a or '<' in a or a.startswith('-')):   # 2>&1 같은 리다이렉트
                names.append(a)
            i += 1
        if not names:
            continue
        sc = search_scope(root)
        ctx = ns.Ctx(CX, sc[1], sc[2])
        for n in names:
            h = next((h for h in ns.find_hits(ctx, ns.clean_name(n)) if h.body is not None and not ctx.is_index_like(h.body)), None)
            if h is not None and h.tier <= ns.BODY_TIER_MAX and os.path.isfile(h.body):
                rel = ctx.rel(h.body)
                if rel not in out:
                    out.append(rel)
    return out


CONTROL_RE = re.compile(r'^/(?:brain(?::brain)?(?:\s+(?P<a>.*))?|claude-brain-(?P<b>[a-z]+)(?:\s+(?P<c>.*))?)$', re.I | re.S)
PRESETS = ('default', 'eco', 'quality')
MODELS = ('sonnet', 'opus', 'haiku')
EFFORTS = ('low', 'medium', 'high', 'xhigh', 'max', 'auto')


def _run(args, timeout=4):
    args = plat.argv(args)
    # 자식 출력은 UTF-8 이다 - Windows 의 시스템 코드 페이지로 풀면 한글, 일본어가 깨진다
    p = subprocess.run(args, capture_output=True, timeout=timeout, env=dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8'))
    return (p.stdout or p.stderr).decode('utf-8', 'replace').strip()


def control(prompt, cwd=''):
    """[/claude-brain-<명령> 또는 /brain <명령>] - 스크립트만 돌리면 되는 명령을 훅이 바로 처리하고 결과 글을 돌려준다. 그 밖이면 None
    - 바로 처리: status(인자 없는 /brain 포함), on, off, on here, off here, register, config [프리셋 | lang <언어>], model <이름>, effort <값>,
      stop, sleep, results, app(옛 이름 editor). cwd 는 훅 입력의 작업 폴더(here, register 가 쓴다)
    - None(모델이 처리): recall, remember, 모르는 명령 - 명령 파일이나 SKILL.md 가 받는다
    """
    mt = CONTROL_RE.match(prompt.strip())
    if not mt:
        return None
    if mt.group('b') is not None:
        w = [mt.group('b').lower()] + (mt.group('c') or '').lower().split()
    else:
        w = (mt.group('a') or '').lower().split() or ['status']
    cmd, args = w[0], w[1:]
    from cli_i18n import m   # 사람이 읽는 결과 글 - brain 언어로
    sh = 'bash'   # _run 과 plat.argv 가 Git Bash 와 / 경로로 바꾼다
    cfg = [sh, os.path.join(HERE, 'config.sh')]
    ctl = [sh, os.path.join(HERE, 'hippocampus-ctl.sh')]
    try:
        if cmd == 'status' and not args:
            return _run([sh, os.path.join(HERE, 'status.sh')])
        if cmd in ('on', 'off') and not args:
            return _run(cfg + [cmd]) or m('ctl.changed')
        if cmd in ('on', 'off') and args == ['here']:
            # 이 프로젝트만 쉬기/깨우기 - 전체 켜짐과 따로 .active/config 의 mute= 에 슬러그를 넣고 뺀다
            sc = scope(cwd)
            if not sc:
                return m('mu.none')
            _run(cfg + ['mute' if cmd == 'off' else 'unmute', sc[1]])
            return m('mu.off' if cmd == 'off' else 'mu.on', sc[1])
        if cmd == 'register' and not args:
            # 지금 등록 - 위로 가장 가까운 git 루트를 해마에게 맡긴다(밤의 자동 등록 조건을 기다리지 않는다)
            out = _run([sys.executable, os.path.join(HERE, 'register.py'), cwd or os.getcwd()], timeout=4)
            return out or m('rg.fail', '-')
        if cmd == 'config':
            if not args:
                return _run(cfg + ['show']) + '\n' + m('ctl.change')
            if len(args) == 1 and args[0] in PRESETS:
                return _run(cfg + ['preset', args[0]]) or m('ctl.changed')
            if len(args) == 2 and args[0] == 'lang' and args[1] in L.LANGS:
                return _run(cfg + ['lang', args[1]]) or m('ctl.changed')
            return m('ctl.usage', '/claude-brain-config [default | eco | quality | lang <ko|en|ja|zh>]')
        if cmd == 'model':
            if len(args) == 1 and args[0] in MODELS:
                return _run(cfg + ['model', args[0]]) or m('ctl.changed')
            return m('ctl.usage', '/claude-brain-model sonnet | opus | haiku')
        if cmd == 'effort':
            if len(args) == 1 and args[0] in EFFORTS:
                return _run(cfg + ['effort', args[0]]) or m('ctl.changed')
            return m('ctl.usage', '/claude-brain-effort low | medium | high | xhigh | max | auto')
        if cmd == 'stop' and not args:
            return _run(ctl + ['stop']) or m('hc.stop')
        if cmd in ('app', 'editor') and not args:
            # 서버는 세션과 무관한 프로세스로 뜨고 editor.sh 는 주소만 알리고 바로 끝난다(훅 제한 5초)
            return _run([sh, os.path.join(HERE, 'editor.sh')], timeout=4) or m('ctl.app_fail', plat.norm(os.path.join(HERE, 'editor.sh')))
        if cmd == 'results' and not args:
            return _run(ctl + ['results', '--brief'])
        if cmd == 'sleep' and not args:
            # 잠 주기는 몇 초를 넘길 수 있어 훅 제한 시간(5초) 안에 기다리지 않는다 - 세션과 무관한 프로세스로 띄우고 바로 돌아온다
            lg = os.path.join(CX, '.hippocampus', 'logs')
            os.makedirs(lg, exist_ok=True)
            with open(os.path.join(lg, 'sleep-manual.out'), 'a') as out:
                subprocess.Popen(plat.argv([sh, os.path.join(HERE, 'sleep.sh')]), stdin=subprocess.DEVNULL, stdout=out,
                                 stderr=subprocess.STDOUT, cwd=BRAIN, **plat.detach_kw())
            return m('ctl.sleep')
    except Exception as e:
        return m('ctl.error', e.__class__.__name__)
    return None


def enabled():
    """[brain 이 켜져 있나] - /brain off 가 .active/config 에 enabled=0 을 남긴다. 파일이 없으면 켜짐"""
    try:
        with open(os.path.join(BRAIN, '.active', 'config'), encoding='utf-8', errors='replace') as f:
            return not any(l.strip() == 'enabled=0' for l in f)
    except (OSError, ValueError):   # 깨진 설정 파일이면 켜진 것으로 본다(말없이 꺼지지 않게)
        return True


def muted():
    """[쉬는 프로젝트 슬러그] .active/config 의 mute=a,b - /claude-brain-off here 가 남긴다. 그 프로젝트에선 떠올림, 성격, 습관 줄이 모두 쉰다"""
    try:
        with open(os.path.join(BRAIN, '.active', 'config'), encoding='utf-8', errors='replace') as f:
            for line in f:
                if line.startswith('mute='):
                    return {x for x in line.strip()[5:].split(',') if x}
    except (OSError, ValueError):
        pass
    return set()


_GATE = {}   # PreToolUse 관문 결정(성격) - emit 이 떠올림과 함께 싣고, 떠올림이 없으면 main 이 따로 낸다


def emit(ev, text):
    o = {'hookEventName': ev, 'additionalContext': text}
    if _GATE:
        o.update(_GATE)
        _GATE.clear()
    print(json.dumps({'hookSpecificOutput': o}, ensure_ascii=False))


# ---------------------------------------------------------------- 성격 (persona.py)
def persona_of(slug):
    """[그 프로젝트의 성격 컴파일 결과] 없거나 꺼졌거나 읽기 오류면 None - 성격은 떠올림을 막지 않는다"""
    try:
        import persona
        return persona.compiled(slug)
    except Exception:
        return None


def gate(d, sid, agent):
    """[성격 관문 - PreToolUse]
    - 위험 명령(risky_ask), 요청의 첫 수정(first_edit_ask), 큰 변경(big_change_ask)은 사용자 확인(ask), 자율 3(deny_ask)은 질문 도구를 막는다
    - 신중 2(plan_first)는 요청의 첫 코드 수정을 한 번 막고(deny) 계획을 먼저 보이게 한다 - 사용자에게는 묻지 않는다
    - 코드 수정과 검증 명령을 세션 상태(pt)에 적는다 - Stop 검증 검사(verify_block)가 읽는다. 서브에이전트의 수정,검증도 메인 상태에 센다
    """
    sc = scope(d.get('cwd') or '')
    if sc is None:
        return
    pc = persona_of(sc[1])
    if not pc or not pc['gates']:
        return
    import persona
    g = pc['gates']
    tool = d.get('tool_name') or ''
    ti = d.get('tool_input') or {}
    if tool == 'AskUserQuestion':
        if g.get('deny_ask') and not agent:
            _GATE.update(permissionDecision='deny', permissionDecisionReason=L.t('gate_ask_deny'))
        return
    mp = state_file(sid, '')
    if tool == 'Bash':
        cmd = ti.get('command') or ''
        if g.get('verify_stop') and persona.is_verify(cmd, g.get('verify_re')):
            st = load_state(mp)
            st.setdefault('pt', {})['dirty'] = False
            save_state(mp, st)
        if g.get('risky_ask') and persona.is_risky(cmd):
            _GATE.update(permissionDecision='ask', permissionDecisionReason=L.t('gate_risky'))
        return
    p = ti.get('file_path') or ti.get('notebook_path') or ''
    if not persona.is_code(p) or p.startswith(TMP_PREFIX) or under(BRAIN, p):
        return
    st = load_state(mp)
    pt = st.setdefault('pt', {})
    if g.get('plan_first') and not agent and not pt.get('planned'):
        # 신중 2: 요청의 첫 코드 수정을 한 번 되돌려 계획을 먼저 보이게 한다. 수정은 일어나지 않았으니 파일, 검증 상태에는 세지 않는다
        pt['planned'] = True
        save_state(mp, st)
        _GATE.update(permissionDecision='deny', permissionDecisionReason=L.t('gate_plan'))
        return
    files = pt.setdefault('files', [])
    if p not in files:
        files.append(p)
    pt['dirty'] = True
    if not agent:
        if g.get('first_edit_ask') and not pt.get('asked_first'):
            pt['asked_first'] = True
            _GATE.update(permissionDecision='ask', permissionDecisionReason=L.t('gate_first'))
        elif g.get('big_change_ask') and len(files) > g['big_change_ask'] and not pt.get('asked_big'):
            pt['asked_big'] = True
            _GATE.update(permissionDecision='ask', permissionDecisionReason=L.t('gate_big') % g['big_change_ask'])
    save_state(mp, st)


def verify_block(d, sid):
    """[성격 검증 검사 - Stop] 꼼꼼 3: 이번 요청에서 코드를 고친 뒤 검증 명령이 없으면 한 번 되돌려 보낸다. 되돌릴 이유 글 또는 None"""
    sc = scope(d.get('cwd') or '')
    if sc is None:
        return None
    pc = persona_of(sc[1])
    if not pc or not pc['gates'].get('verify_stop'):
        return None
    mp = state_file(sid, '')
    st = load_state(mp)
    pt = st.get('pt') or {}
    if not pt.get('dirty') or pt.get('stop_blocked'):
        return None
    pt['stop_blocked'] = True
    st['pt'] = pt
    save_state(mp, st)
    return L.t('gate_verify') % len(pt.get('files') or [])


def hook():
    t0 = time.time()
    raw = sys.stdin.buffer.read().decode('utf-8', 'replace')   # Windows 의 시스템 코드 페이지로 읽으면 한글 요청이 깨진다
    if not raw.strip():
        return 0
    d = json.loads(raw)
    ev = d.get('hook_event_name') or ''
    if ev == 'UserPromptSubmit':
        r = control(d.get('prompt') or '', d.get('cwd') or '')
        if r:
            # caveman 처럼 제어 명령은 훅이 바로 처리하고 모델에는 넘기지 않는다(토큰 0). reason 은 사용자에게만 보인다
            print(json.dumps({'decision': 'block', 'reason': r}, ensure_ascii=False))
            return 0
    if not enabled():
        return 0
    sid = d.get('session_id') or ''
    agent = d.get('agent_id') or ''
    if not sid:
        return 0
    cwd0 = plat.norm(d.get('cwd') or '')
    if under(BRAIN, cwd0) or under(os.path.realpath(BRAIN), cwd0):
        return 0   # hippocampus 자신의 세션 - 떠올리지도, 열람으로 세지도 않는다(망각 판정이 흐려진다)
    q = muted()
    sc0 = scope(cwd0) if q else None
    rest_here = bool(sc0 and sc0[1] in q)   # 작업 폴더의 프로젝트가 쉬는 중(/claude-brain-off here)
    if rest_here and ev not in ('PreToolUse', 'PostToolUse', 'PostToolUseFailure'):
        return 0
    if agent and (d.get('agent_type') or '') in SUB_OFF:
        return 0   # 위치 찾기,안내 전용 서브에이전트 - 서브 안 도구 훅에도 agent_id, agent_type 이 온다(2026-09-29 실측)
    sp = state_file(sid, agent)
    if ev == 'SessionStart':
        src = d.get('source') or ''
        if src == 'compact':
            st = load_state(sp)
            st['seen'] = []
            st['opened'] = []
            st['chars'] = st['near'] = 0
            st['bash'] = 0
            st.pop('oriented', None)
            save_state(sp, st)
        sweep_old_states()
        row = scope(d.get('cwd') or '', full=True)
        if row is not None:
            st = load_state(sp)
            if src == 'resume' and st.get('oriented') == row[1]:
                return 0   # 이어 가기: 앞서 넣은 지도가 대화록에 남아 있다 (ZEditor 는 턴마다 --resume 으로 새 프로세스를 띄운다)
            st['oriented'] = row[1]
            save_state(sp, st)
            text = orient(row)
            pc = persona_of(row[1])
            if pc and pc['session']:
                text += '\n' + pc['session']
            log({'t': int(t0), 'sid': sid, 'ev': 'orient', 'slug': row[1], 'chars': len(text), 'ms': int((time.time() - t0) * 1000)})
            emit(ev, text)
        elif cwd0 and not plat.is_tmp(cwd0):
            # 등록 안 된 폴더(홈 등)에서 시작한 세션 - 지도 대신 기억이 있는 프로젝트와 찾는 법만 한 줄로 알린다
            st = load_state(sp)
            text = orient_none()
            if text and not (src == 'resume' and st.get('oriented') == '-'):
                st['oriented'] = '-'
                save_state(sp, st)
                log({'t': int(t0), 'sid': sid, 'ev': 'orient', 'slug': '-', 'chars': len(text), 'ms': int((time.time() - t0) * 1000)})
                emit(ev, text)
        return 0
    if ev == 'UserPromptSubmit':
        if agent:
            return 0
        sc = scope(d.get('cwd') or '')
        if sc is None:
            return 0
        pc = persona_of(sc[1])
        st = load_state(sp)
        if pc:
            st['pt'] = {}   # 요청마다 관문 상태(수정한 파일, 검증 여부, 이미 물었는지)를 새로 센다
        said = clean_prompt(d.get('prompt'))
        out = [pc['turn']] if pc and pc['turn'] else []
        if said:
            st['prompt'] = said[:800]
            if prompt_recall() and len(said) >= 8 and room(st, ''):
                got = near(sc, st, said, '', NEAR_PROMPT, NEED_PROMPT, set(st.get('seen') or []) | set(st.get('opened') or []))
                if got:
                    text = render([x[:3] for x in got], None, 'near')
                    note(st, 'prompt', got, text, sid, t0)
                    out.append(text)
        save_state(sp, st)
        if out:
            emit(ev, '\n'.join(out))
        return 0
    if ev == 'SubagentStart':
        row = scope(d.get('cwd') or '', full=True)
        if row is not None:
            emit(ev, L.t('sub') % (row[1], row[2], CX, recall_cmd()))
        return 0
    if ev in ('Stop', 'PreCompact', 'SessionEnd'):
        if not d.get('stop_hook_active'):
            blk = verify_block(d, sid) if ev == 'Stop' else None
            rest(d, ev != 'Stop')
            if blk:
                print(json.dumps({'decision': 'block', 'reason': blk}, ensure_ascii=False))
        return 0
    if ev == 'PreToolUse':
        if not rest_here:
            gate(d, sid, agent)
        if (d.get('tool_name') or '') == 'AskUserQuestion':
            return 0
    kind, text, path, new, old = classify(d)
    if kind is None:
        return 0
    if kind == 'bash':
        ops = cortex_opens(text)
        # recall.sh 는 세션이 기억을 직접 펼친 것이다 - 열람으로 세고(적중률), 그 명령으로는 더 떠올리지 않는다
        ops += [x for x in recall_opens(text, d.get('cwd') or '') if x not in ops] if 'recall.sh' in text else []
        opened(sp, sid, ops, t0)
        if ops or 'recall.sh' in text:
            return 0
    if kind in ('read', 'edit') and path:
        rp = os.path.realpath(path)
        if under(os.path.realpath(CX), rp) or under(CX, path):
            if kind == 'read':
                opened(sp, sid, [os.path.relpath(rp, os.path.realpath(CX))], t0)
            return 0
        # 임시 폴더라도 등록된 프로젝트 안의 파일이면 단서로 쓴다(프로젝트를 /tmp 아래에 둔 경우 - 2026-09-30 구현 시험에서 떠올림이 0 이 된 원인)
        if ((path.startswith(TMP_PREFIX) or (plat.WIN and under(_wintmp(), path))) and scope(path) is None) or under(BRAIN, path):
            if kind == 'read' or not new:
                return 0
            path = None   # 작업 폴더의 eval 코드 같은 임시 파일: 파일 이름은 단서가 아니고 새로 부르는 API 만 본다
    ti = d.get('tool_input') if isinstance(d.get('tool_input'), dict) else {}
    sc = event_scope(cwd0, path, ti.get('command') if isinstance(ti.get('command'), str) else None)
    if sc is None or sc[1] in q:
        return 0
    root, slug, stack = sc
    st = load_state(sp)
    seen = set(st.get('seen') or []) | set(st.get('opened') or [])
    tree = load_state(state_file(sid, '')) if agent else None
    step = step_of(d) if ev == 'PreToolUse' or kind == 'read' else ''
    here = scope(cwd0)
    far = None if here and here[1] == slug else root
    out = ''
    if room(st, agent, kind, tree):
        items, cues = recall(slug, stack, kind, text, seen, path, root, new, old)
        items = trusted(kind, items, step or step_of(d), st.get('steps') or [])
        if items:
            out = render(items, far)
            note(st, kind, [(rel, kw, [c], None) for rel, kw, c in items], out, sid, t0, cues)
        elif step and st.get('near', 0) < NEAR_CAP:
            # 글자가 그대로 맞는 단서가 없다 - 지금 하는 일과 가까운 기억을 순위로 찾는다
            got = near(sc, st, step, st.get('prompt') or '', NEAR_TOOL, NEED_TOOL, seen)
            if got:
                out = render([x[:3] for x in got], far, 'near')
                note(st, 'near', got, out, sid, t0)
                st['near'] = st.get('near', 0) + 1
    if step:
        st['steps'] = ((st.get('steps') or []) + [step])[-STEPS:]
    if out and agent:
        tree['sub_chars'] = tree.get('sub_chars', 0) + len(out)
        save_state(state_file(sid, ''), tree)
    if step or out:
        save_state(sp, st)
    if out:
        emit(ev, out)
    return 0


def room(st, agent, kind='', tree=None):
    """[더 떠올릴 여유] 세션(서브에이전트는 하나와 전체)의 항목 수, 글자 수, 명령 떠올림 상한"""
    cap_chars, cap_bash = (SUB_CHARS, SUB_BASH) if agent else (SESSION_CHARS, BASH_ITEMS)
    if len(st.get('seen') or []) >= SESSION_CAP or st.get('chars', 0) >= cap_chars:
        return False
    if kind == 'bash' and st.get('bash', 0) >= cap_bash:
        return False
    return not (agent and (tree or {}).get('sub_chars', 0) >= TREE_SUB_CHARS)


def note(st, kind, got, text, sid, t0, cues=None):
    """[떠올림을 상태와 기록에 남기기] got: [(기억, 키워드, 맞은 낱말들, 믿음)]"""
    st['seen'] = (st.get('seen') or []) + [x[0] for x in got]
    st['chars'] = st.get('chars', 0) + len(text)
    if kind == 'bash':
        st['bash'] = st.get('bash', 0) + len(got)
    st['last'] = got[0][0]
    rec = {'t': int(t0), 'sid': sid, 'ev': kind, 'cues': (cues or [c for x in got for c in x[2]])[:8], 'shown': [x[0] for x in got], 'chars': len(text)}
    if got[0][3]:
        rec['conf'] = [x[3] for x in got]
    rec['ms'] = int((time.time() - t0) * 1000)
    log(rec)


def opened(sp, sid, rels, t0):
    """[세션이 연 기억] 기록에 남기고 상태에도 둔다 - 이미 읽은 기억은 다시 떠올리지 않고, 함께 열리던 기억을 찾는 실마리가 된다"""
    if not rels:
        return
    for rel in rels:
        log({'t': int(t0), 'sid': sid, 'ev': 'open', 'body': rel})
    st = load_state(sp)
    st['opened'] = ([x for x in st.get('opened') or [] if x not in rels] + rels)[-40:]
    save_state(sp, st)


def prompt_recall():
    """[요청 시점 떠올림이 켜져 있나] .active/config 의 prompt_recall= (config.sh prompt on|off), 없으면 기본값"""
    try:
        with open(os.path.join(BRAIN, '.active', 'config'), encoding='utf-8', errors='replace') as f:
            for line in f:
                if line.startswith('prompt_recall='):
                    return line.strip()[14:] != '0'
    except (OSError, ValueError):
        pass
    return PROMPT_DEFAULT


def rest(d, force):
    """[쉬는 순간 - 깨어 있는 중 재생 띄우기]
    - 새로 쌓인 대화록이 작거나 간격 안이면 아무것도 안 한다(턴마다 부르므로 판정만 싸게). 재생은 분리된 프로세스라 세션을 기다리게 하지 않는다
    """
    tp = d.get('transcript_path') or ''
    cwd = d.get('cwd') or ''
    if not tp or not os.path.isfile(tp) or scope(cwd) is None:
        return
    try:
        with open(os.path.join(ACTIVE, 'replay-marks.json'), encoding='utf-8') as f:
            mk = json.load(f).get(tp) or {}
    except (IOError, OSError, ValueError):
        mk = {}
    if os.path.getsize(tp) - mk.get('pos', 0) < AWAKE_MIN_BYTES:
        return
    if not force and time.time() - mk.get('t', 0) < AWAKE_GAP:
        return
    args = [sys.executable, os.path.join(HERE, 'replay.py'), 'awake', '--transcript', tp, '--cwd', cwd, '--sid', d.get('session_id') or '']
    if force:
        args.append('--force')
    os.makedirs(ACTIVE, exist_ok=True)
    with open(os.path.join(ACTIVE, 'awake.err'), 'ab') as err:
        subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err, **plat.detach_kw())


def probe(argv):
    a = argv
    cwd = a[a.index('--cwd') + 1]
    kind = a[a.index('--event') + 1]
    text = ' '.join(a[a.index('--') + 1:]) if '--' in a else ''
    row = scope(cwd, full=True)
    if row is None:
        print('범위 밖:', cwd)
        return 0
    t0 = time.time()
    if kind == 'orient':
        o = orient(row)
        print(o)
        print('(%d자)' % len(o))
    else:
        items, cues = recall(row[1], row[2], kind, text, set(), text if kind in ('read', 'edit') else None, row[0],
                             text if kind == 'edit' else None)
        print('단서:', cues)
        if not items:
            got = near(row[:3], {}, text, '', NEAR_PROMPT, NEED_TOOL, set())
            print('순위:', [(x[1], x[2], x[3]) for x in got])
            print(render([x[:3] for x in got], None, 'near') if got else '(떠오른 기억 없음)')
        else:
            print(render(items))
    print('%.0f ms' % ((time.time() - t0) * 1000))
    return 0


def _utf8_out():
    """[표준 출력을 UTF-8 로] Windows 는 파이프 출력이 시스템 코드 페이지(cp1252, cp949 등)라 한글, 일본어를 쓰다 오류가 나거나 깨진다"""
    for f in (sys.stdout, sys.stderr):
        try:
            f.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, ValueError, OSError):
            pass


def main():
    _utf8_out()
    if len(sys.argv) > 1 and sys.argv[1] == 'probe':
        return probe(sys.argv[2:])
    if len(sys.argv) > 2 and sys.argv[1] in ('scope', 'search-scope'):
        sc = (scope if sys.argv[1] == 'scope' else search_scope)(os.path.abspath(sys.argv[2]))
        if sc:
            print('\t'.join(sc))
        return 0
    try:
        r = hook()
    except Exception:
        r = 0
    if _GATE:
        print(json.dumps({'hookSpecificOutput': dict(_GATE, hookEventName='PreToolUse')}, ensure_ascii=False))
    return r


if __name__ == '__main__':
    sys.exit(main())
