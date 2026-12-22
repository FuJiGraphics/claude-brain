#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""spend.py 시험 - 지어낸 대화록으로 토큰 합계, 기억의 몫, 이어 읽기를 본다. 사용: python3 scripts/test_spend.py"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spend  # noqa: E402

bad = 0


def ok(name, good, got=None):
    global bad
    bad += not good
    print(('  ok   ' if good else '  실패 ') + name + ('' if good else '  -> %s' % (got,)))


def hook(ev, text):
    return {'type': 'attachment', 'attachment': {'type': 'hook_additional_context', 'hookEvent': ev, 'content': [text]}}


def reply(i, new, reuse, out, tool=None):
    c = [{'type': 'tool_use', 'id': 'u%s' % i, 'name': 'Bash', 'input': {'command': tool}}] if tool else [{'type': 'text', 'text': 'x'}]
    return {'type': 'assistant', 'message': {'id': 'm%s' % i, 'content': c, 'usage': {'input_tokens': 0, 'cache_creation_input_tokens': new, 'cache_read_input_tokens': reuse, 'output_tokens': out}}}


def result(i, text):
    return {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': 'u%s' % i, 'content': [{'type': 'text', 'text': text}]}]}}


def tok(n):
    return int(round(n * spend.PER_CHAR))


def main():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 's1.jsonl')

        def write(rows, mode='a', end='\n'):
            with open(p, mode, encoding='utf-8') as f:
                f.write('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + end)
        write([hook('SessionStart', '[기억] ' + 'a' * 995)], 'w')
        ok('응답이 없으면 아직 모른다', spend.summary('s1', p, d) is None)
        write([reply(1, 20000, 0, 100, 'bash x/recall.sh coupon'), reply(1, 20000, 0, 100, 'bash x/recall.sh coupon'), result(1, 'b' * 2000), reply(2, 1500, 20000, 50)])
        s = spend.summary('s1', p, d)
        ok('같은 응답의 여러 줄은 한 번만 센다', (s['new'], s['reuse'], s['out'], s['total']) == (21500, 20000, 150, 21650), s)
        ok('시작 지도와 연 기억', (s['map'], s['open'], s['recall'], s['again']) == (tok(1000), tok(2000), 0, 0), s)
        ok('컨텍스트는 마지막 응답 기준', s['ctx'] == 21500, s)
        write([hook('PreToolUse', '[기억] ' + 'c' * 95), hook('PreToolUse', '다른 훅의 글'), dict(hook('PreToolUse', '[기억] 서브'), isSidechain=True)])
        s = spend.summary('s1', p, d)
        ok('떠올림만 더하고 다른 훅, 서브에이전트는 뺀다', (s['recall'], s['last']) == (tok(100), tok(100)), s)
        held = tok(1000) + tok(2000)
        write([reply(3, 23000, 0, 10)])
        s = spend.summary('s1', p, d)
        ok('캐시가 식으면 앞서 들어 있던 기억만 다시 쓴 것으로 센다', s['again'] == held, s)
        ok('몫 = 기억 / (새 입력 + 출력)', s['share'] == round(100.0 * s['mine'] / s['total'], 1) and s['mine'] == held * 2 + tok(100), s)
        write([{'type': 'system', 'subtype': 'compact_boundary'}])
        ok('압축하면 컨텍스트에 든 기억이 비고 합계는 남는다', (lambda x: x['held'] == 0 and x['mine'] == s['mine'])(spend.summary('s1', p, d)))
        write([reply(4, 700, 0, 5)], end='')
        ok('덜 적힌 마지막 줄은 다음에 읽는다', spend.summary('s1', p, d)['new'] == s['new'])
        write([], end='\n')
        s = spend.summary('s1', p, d)
        ok('이어 읽은 합계 = 처음부터 센 합계', s == spend.summary('s1', p, os.path.join(d, 'other')) and s['new'] == 45200, s)
        write([reply(9, 10, 0, 1)], 'w')
        ok('대화록이 새로 쓰이면 처음부터 다시 센다', spend.summary('s1', p, d)['new'] == 10)
        ok('이상한 세션 id 는 찾지 않는다', spend.transcript('../x') == '' and spend.transcript('') == '')
    ok('짧은 표기', [spend.short(x) for x in (0, 940, 5230, 9960, 182400, 999600, 3400000)] == ['0', '940', '5.2k', '10k', '182k', '1.0M', '3.4M'], [spend.short(x) for x in (0, 940, 5230, 9960, 182400, 999600, 3400000)])
    print('\n실패 %d' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
