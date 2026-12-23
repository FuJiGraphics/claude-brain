#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""thalamus 훅 전체 시험 - 임시 brain 과 기억 저장소를 만들어 실제 사건 순서대로 훅을 불러 본다(예외를 삼키지 않는다)

사용: python3 scripts/test_hook.py
- 훅은 실제로는 예외를 조용히 삼킨다(세션을 막지 않으려고). 그래서 함수가 빠지는 회귀를 단위 시험만으로는 놓친다 - 여기서는 hook() 을 직접 부른다
"""
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    tmp = os.path.realpath(tempfile.mkdtemp(prefix='brain-hook-test-'))
    bad = 0
    try:
        brain = os.path.join(tmp, 'brain')
        shutil.copytree(HERE, os.path.join(brain, 'scripts'), ignore=shutil.ignore_patterns('__pycache__'))
        ws = os.path.join(tmp, 'proj')
        os.makedirs(os.path.join(ws, 'src'))
        cx = os.path.join(brain, 'cortex')
        os.makedirs(os.path.join(cx, 'projects', 'proj', 'lessons'))
        os.makedirs(os.path.join(cx, 'common'))
        open(os.path.join(cx, 'registry.md'), 'w', encoding='utf-8').write(
            '| 경로 | 슬러그 | 스택 | 버전 | 비고 |\n|---|---|---|---|---|\n| %s | proj | - | - | 시험 프로젝트 |\n' % ws)
        open(os.path.join(cx, 'projects', 'proj', 'INDEX.md'), 'w', encoding='utf-8').write(
            '# proj\n\n## lessons - [lessons-index.md](lessons-index.md)\n')
        open(os.path.join(cx, 'common', 'INDEX.md'), 'w', encoding='utf-8').write('# common\n')
        lessons = [('payment-gateway-retry-doubles-charge-2026-10-01', 'PaymentGateway 재시도가 결제를 두 번 한다', 'payment_gateway.py'),
                   ('ts-lib-generated-by-build-wasm', 'TS2307 ../gen/ts-lib.ts 는 build:wasm 이 만든다', 'type-check')]
        idx = ['# lessons', '']
        for slug, title, kw in lessons:
            open(os.path.join(cx, 'projects', 'proj', 'lessons', slug + '.md'), 'w', encoding='utf-8').write('# %s\n\n본문\n' % title)
            idx.append('- [%s](lessons/%s.md) - %s' % (title, slug, kw))
        open(os.path.join(cx, 'projects', 'proj', 'lessons-index.md'), 'w', encoding='utf-8').write('\n'.join(idx) + '\n')
        sys.path.insert(0, os.path.join(brain, 'scripts'))
        import thalamus as T

        def hook(ev):
            ev.setdefault('session_id', 's1')
            ev.setdefault('cwd', ws)
            sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps(ev).encode('utf-8')), encoding='utf-8')
            buf = io.StringIO()
            old = sys.stdout
            sys.stdout = buf
            try:
                T.hook()   # 예외가 그대로 올라온다
            finally:
                sys.stdout = old
            o = buf.getvalue().strip()
            return json.loads(o.splitlines()[-1])['hookSpecificOutput'].get('additionalContext', '') if o else ''

        cases = [
            ('세션 시작: 지도와 recall.sh, remember.sh --mark 안내', {'hook_event_name': 'SessionStart', 'source': 'startup'},
             lambda o: 'recall.sh' in o and '--mark' in o),
            ('짧은 대답에는 떠올리지 않는다', {'hook_event_name': 'UserPromptSubmit', 'prompt': 'ㅇㅇ 진행해'}, lambda o: o == ''),
            ('자동 알림에는 떠올리지 않는다', {'hook_event_name': 'UserPromptSubmit', 'session_id': 'p0',
                                              'prompt': '<task-notification><result>PaymentGateway retry charge</result></task-notification>'}, lambda o: o == ''),
            ('요청이 기억의 결론과 뚜렷이 겹치면 떠올린다', {'hook_event_name': 'UserPromptSubmit', 'session_id': 'p2',
                                                  'prompt': '<reply_language>ko</reply_language>\nPaymentGateway 재시도가 결제를 두 번 하는 문제가 다시 나왔어, 원인 찾아 줘'},
             lambda o: 'PaymentGateway 재시도가 결제를 두 번 한다' in o and '가까운 기억' in o),
            ('같은 기억을 두 번 떠올리지 않는다', {'hook_event_name': 'UserPromptSubmit', 'session_id': 'p2',
                                          'prompt': 'PaymentGateway 재시도가 결제를 두 번 하는 문제가 다시 나왔어, 원인 찾아 줘'}, lambda o: o == ''),
            ('a short request that mostly matches a memory recalls it', {'hook_event_name': 'UserPromptSubmit', 'session_id': 'p3', 'prompt': 'PaymentGateway 재시도 왜 이래?'},
             lambda o: 'payment-gateway-retry-doubles-charge' in o),
            ('무관한 요청에는 떠올리지 않는다', {'hook_event_name': 'UserPromptSubmit', 'session_id': 'p1', 'prompt': '점심 메뉴 추천 좀 해 줄 수 있을까'}, lambda o: o == ''),
            ('파일 열람: 결론 한 줄과 키워드, 날짜', {'hook_event_name': 'PostToolUse', 'tool_name': 'Read',
                                        'tool_input': {'file_path': os.path.join(ws, 'src', 'PaymentGateway.py')}},
             lambda o: 'PaymentGateway 재시도가 결제를 두 번 한다 (`payment-gateway-retry-doubles-charge`, 2026-10-01)' in o and 'recall.sh' not in o),
            ('종료 코드 0 에러 출력: 오류 코드로 떠올림', {'hook_event_name': 'PostToolUse', 'tool_name': 'Bash',
                                              'tool_input': {'command': 'pnpm type-check | tail'},
                                              'tool_response': {'stdout': "src/type-check.ts(12,27): error TS2307: Cannot find module '../gen/ts-lib.ts'",
                                                                'stderr': '', 'interrupted': False}},
             lambda o: '`ts-lib-generated-by-build-wasm`' in o),
            ('recall.sh 로 펼침: 떠올림 없이 열람 기록', {'hook_event_name': 'PreToolUse', 'tool_name': 'Bash',
                                               'tool_input': {'command': 'bash %s/scripts/recall.sh payment-gateway-retry-doubles-charge' % brain}},
             lambda o: o == ''),
            ('ZEditor codetab_read (탭 폴더 기준 상대 경로): 키워드', {'hook_event_name': 'PostToolUse', 'tool_name': 'mcp__editor__codetab_read',
                                                         'tool_input': {'path': 'src/PaymentGateway.py'}, 'session_id': 'z1'},
             lambda o: '`payment-gateway-retry-doubles-charge`' in o),
            ('ZEditor unity_compile 출력 속 에러: 오류 코드로 떠올림', {'hook_event_name': 'PostToolUse', 'tool_name': 'mcp__editor__unity_compile',
                                                         'tool_input': {}, 'session_id': 'z2',
                                                         'tool_response': [{'type': 'text', 'text': "src/type-check.ts(12,27): error TS2307: Cannot find module '../gen/ts-lib.ts'"}]},
             lambda o: '`ts-lib-generated-by-build-wasm`' in o),
            ('ZEditor tab_call 로 감싼 codetab_read: 안의 도구로 본다', {'hook_event_name': 'PostToolUse', 'tool_name': 'mcp__editor__tab_call', 'session_id': 'z4',
                                                         'tool_input': {'tab': 'tab3', 'tool': 'codetab_read', 'input': {'path': 'src/PaymentGateway.py'}}},
             lambda o: '`payment-gateway-retry-doubles-charge`' in o),
            ('ZEditor tab_call 로 감싼 codetab_edit, 다른 서버 이름(tb-editor)', {'hook_event_name': 'PreToolUse', 'tool_name': 'mcp__tb-editor__tab_call', 'session_id': 'z5',
                                                         'tool_input': {'tab': 'tab3', 'tool': 'codetab_edit', 'input': {'path': 'src/PaymentGateway.py', 'edits': [{'find': 'a', 'replace': 'b'}]}}},
             lambda o: '`payment-gateway-retry-doubles-charge`' in o),
            ('ZEditor 하위 폴더에서 돌아도 프로젝트 기준 경로를 푼다', {'hook_event_name': 'PostToolUse', 'tool_name': 'mcp__nstudio-dev__code_read', 'session_id': 'z6',
                                                         'cwd': os.path.join(ws, 'src'), 'tool_input': {'file': 'src/PaymentGateway.py'}},
             lambda o: '`payment-gateway-retry-doubles-charge`' in o),
            ('에디터가 아닌 MCP 도구는 지나감', {'hook_event_name': 'PostToolUse', 'tool_name': 'mcp__other__code_read', 'session_id': 'z7',
                                                 'tool_input': {'path': 'src/PaymentGateway.py'}}, lambda o: o == ''),
            ('등록 안 된 폴더에서 시작: 프로젝트 목록 한 줄', {'hook_event_name': 'SessionStart', 'source': 'startup', 'session_id': 'h1', 'cwd': '/Users/nobody'},
             lambda o: 'proj' in o and 'recall.sh' in o and len(o) <= 420 + len(brain)),
            ('등록 안 된 폴더에서 프로젝트 파일 열람: 그 프로젝트의 기억 + --root', {'hook_event_name': 'PostToolUse', 'tool_name': 'Read', 'session_id': 'h1', 'cwd': '/Users/nobody',
                                                                'tool_input': {'file_path': os.path.join(ws, 'src', 'PaymentGateway.py')}},
             lambda o: '`payment-gateway-retry-doubles-charge`' in o and '--root ' + ws in o),
            ('명령 속 절대 경로로 프로젝트를 정한다', {'hook_event_name': 'PreToolUse', 'tool_name': 'Bash', 'session_id': 'h2', 'cwd': '/Users/nobody',
                                                 'tool_input': {'command': 'sed -n 1,20p "%s/src/PaymentGateway.py"' % ws}},
             lambda o: '`payment-gateway-retry-doubles-charge`' in o),
            ('등록 안 된 곳의 파일은 지나감', {'hook_event_name': 'PostToolUse', 'tool_name': 'Read', 'session_id': 'h3', 'cwd': '/Users/nobody',
                                              'tool_input': {'file_path': '/Users/nobody/PaymentGateway.py'}}, lambda o: o == ''),
            ('ZEditor 모르는 도구는 지나감', {'hook_event_name': 'PostToolUse', 'tool_name': 'mcp__editor__ui_tree', 'tool_input': {'path': 'src/PaymentGateway.py'}, 'session_id': 'z3'},
             lambda o: o == ''),
            ('이어 가기(resume): 이미 깨운 세션은 지도를 다시 넣지 않음', {'hook_event_name': 'SessionStart', 'source': 'resume'}, lambda o: o == ''),
            ('새 세션의 이어 가기는 지도를 넣음', {'hook_event_name': 'SessionStart', 'source': 'resume', 'session_id': 'r2'}, lambda o: 'recall.sh' in o),
            ('서브에이전트 시작 줄', {'hook_event_name': 'SubagentStart', 'agent_id': 'a1', 'agent_type': 'general-purpose'},
             lambda o: 'recall.sh' in o and '--mark' not in o),
        ]
        for name, ev, ok in cases:
            try:
                out = hook(dict(ev))
                good = ok(out)
            except Exception as e:
                out, good = '%s: %s' % (e.__class__.__name__, e), False
            bad += not good
            print('%s %s%s' % ('ok ' if good else 'BAD', name, '' if good else '\n    ' + out[:300]))
        read_ev = {'hook_event_name': 'PostToolUse', 'tool_name': 'Read', 'tool_input': {'file_path': os.path.join(ws, 'src', 'PaymentGateway.py')}}
        conf = os.path.join(brain, '.active', 'config')
        for n, (name, body, want) in enumerate([('꺼짐이면 떠올리지 않는다', 'enabled=0', False), ('쉬는 프로젝트는 떠올리지 않는다', 'mute=proj', False),
                                                ('다시 켜면 바로 떠올린다', 'enabled=1', True)]):
            open(conf, 'w', encoding='utf-8').write(body + '\n')
            good = bool(hook(dict(read_ev, session_id='c%d' % n))) == want
            bad += not good
            print('%s %s' % ('ok ' if good else 'BAD', name))
        ask = {'hook_event_name': 'UserPromptSubmit', 'prompt': 'PaymentGateway 재시도가 결제를 두 번 하는 문제가 다시 나왔어, 원인 찾아 줘'}
        open(conf, 'w', encoding='utf-8').write('enabled=1\nprompt_recall=0\n')
        good = hook(dict(ask, session_id='c4')) == ''
        open(conf, 'w', encoding='utf-8').write('enabled=1\n')
        good = good and hook(dict(ask, session_id='c5')) != ''
        bad += not good
        print('%s 요청 시점 떠올림만 끌 수 있다' % ('ok ' if good else 'BAD'))
        os.makedirs(os.path.join(cx, '.hippocampus'), exist_ok=True)
        json.dump({'memories': {'projects/proj/lessons/%s.md' % lessons[0][0]: ['Gone.cs']}}, open(os.path.join(cx, '.hippocampus', 'stale.json'), 'w', encoding='utf-8'))
        good = '낡음 가능' in hook(dict(read_ev, session_id='c6'))
        bad += not good
        print('%s 인용한 파일이 사라진 기억에는 표시를 붙인다' % ('ok ' if good else 'BAD'))
        items = [('projects/proj/lessons/%s.md' % lessons[0][0], 'k', 'c')]
        good = T.trusted('edit', items, 'src/PaymentGateway.py 결제 재시도', []) == items and T.trusted('edit', items, 'src/Other.py 메뉴 글꼴', []) == []
        bad += not good
        print('%s 단서 글자만 같고 하는 일이 다르면 건네지 않는다' % ('ok ' if good else 'BAD'))
        # 훅 매처: 걸려야 할 도구와 걸리면 안 되는 도구
        import re
        fire = lambda ev, tool: any(e == ev and (m is None or re.search(m if m.startswith('^') else '^(?:%s)$' % m, tool)) for e, m in T.HOOKS if m != '*')   # noqa: E731
        good = (fire('PreToolUse', 'mcp__editor__codetab_edit') and fire('PreToolUse', 'mcp__tb-editor__tab_call') and fire('PostToolUse', 'mcp__nstudio-dev__code_read')
                and fire('PreToolUse', 'Edit') and not fire('PreToolUse', 'mcp__other__codetab_edit') and not fire('PostToolUse', 'mcp__editor__ui_tree') and not fire('PreToolUse', 'TodoWrite'))
        bad += not good
        print('%s 훅 매처가 에디터 파일 도구만 잡는다' % ('ok ' if good else 'BAD'))
        # 등록 안 된 폴더의 직접 검색은 모든 프로젝트, brain 폴더 아래(해마)는 공용 층만
        good = T.search_scope('/Users/nobody')[1] == 'proj' and T.search_scope(cx)[1] == '?' and T.search_scope(ws)[0] == ws
        bad += not good
        print('%s 직접 검색의 범위' % ('ok ' if good else 'BAD'))
        # 해마 데몬: 로그인 만료 문구는 실패가 아니라 보류로 본다
        sh = open(os.path.join(HERE, 'hippocampus-daemon.sh'), encoding='utf-8').read()
        rx = re.compile(re.search(r'grep -qiE "([^"]+)" "\$log" 2>/dev/null; then\n    nd=', sh).group(1), re.I)
        good = bool(rx.search('Failed to authenticate: this login reached its time limit and cannot be renewed. Run `claude auth login`')) and not rx.search('기록 2건, 병합 1건')
        bad += not good
        print('%s 로그인 만료는 보류로 되돌린다' % ('ok ' if good else 'BAD'))
        log = open(os.path.join(brain, '.active', 'recall.log'), encoding='utf-8').read()
        good = '"ev": "open"' in log and 'payment-gateway-retry-doubles-charge' in log
        bad += not good
        print('%s recall.sh 로 펼친 기억이 열람으로 기록됨' % ('ok ' if good else 'BAD'))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('실패 %d' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
