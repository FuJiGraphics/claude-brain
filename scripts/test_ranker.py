#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""순위 검색(ranker.py) 시험 - 임시 기억 저장소로 색인, 갱신, 순위, 믿음, 요청 정리를 본다

사용: python3 scripts/test_ranker.py
"""
import json
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ranker  # noqa: E402
import thalamus as T  # noqa: E402

MEM = [
    ('projects/shop', 'cart-coupon-button-gray-2026-10-01', "장바구니 '쿠폰 적용' - 쓸 쿠폰이 없으면 버튼을 회색으로 둔다", '회색 버튼, 쿠폰 없음, 적용 조건', 'CartPage 의 쿠폰 버튼은 쓸 수 있는 쿠폰이 없으면 회색이다.'),
    ('projects/shop', 'receipt-email-panel', '영수증 메일 미리보기 판은 기존 서식만 쓴다', 'ReceiptEmailPanel, 미리보기', '서식을 새로 만들지 않는다.'),
    ('projects/shop', 'session-token-mixup', '동시 접속 알림의 원인은 토큰 갱신 응답이 섞인 것이다', 'TokenRefresher, 병렬 갱신', '첫 화면에서 응답이 다른 요청으로 섞였다.'),
    ('projects/other', 'coupon-button-in-other-project', '다른 프로젝트의 장바구니 쿠폰 버튼', '쿠폰, 회색', '섞이면 안 된다.'),
    ('stacks/react', 'image-rect-scale', 'sprite sheet 의 image.rect 로 배율을 잡으면 엉뚱한 구역이 나온다', 'sourceRect, SpriteSheet', 'sourceRect 를 쓴다.'),
    ('common', 'review-fanout', '병렬 리뷰의 부분 실패는 완주로 위장한다', '팬아웃', '세션 한도를 본다.'),
]


def main():
    tmp = os.path.realpath(tempfile.mkdtemp(prefix='brain-rank-test-'))
    bad = 0

    def ok(name, good, more=''):
        nonlocal bad
        bad += not good
        print('%s %s%s' % ('ok ' if good else 'BAD', name, '' if good else '\n    %s' % (more,)))

    try:
        cx, act = os.path.join(tmp, 'cortex'), os.path.join(tmp, '.active')
        os.makedirs(act)
        idx = {}
        for lay, slug, title, line, body in MEM:
            d = os.path.join(cx, *lay.split('/'), 'lessons')
            os.makedirs(d, exist_ok=True)
            open(os.path.join(d, slug + '.md'), 'w', encoding='utf-8').write('# %s\n\n%s\n' % (title, body))
            idx.setdefault(lay, []).append('- [%s](lessons/%s.md) - %s' % (title, slug, line))
        for lay, ls in idx.items():
            open(os.path.join(cx, *lay.split('/'), 'lessons-index.md'), 'w', encoding='utf-8').write('\n'.join(ls) + '\n')
        now = int(time.time())
        log = [{'t': now - 9000, 'sid': 'a', 'ev': 'open', 'body': 'projects/shop/lessons/receipt-email-panel.md'},
               {'t': now - 8000, 'sid': 'a', 'ev': 'open', 'body': 'projects/shop/lessons/session-token-mixup.md'}]
        log += [{'t': now - 100 * i, 'sid': 's%d' % i, 'ev': 'bash', 'shown': ['stacks/react/lessons/image-rect-scale.md']} for i in range(1, 7)]
        lf = os.path.join(act, 'recall.log')
        open(lf, 'w', encoding='utf-8').write(''.join(json.dumps(x) + '\n' for x in log))
        r = ranker.Ranker(cx, act)
        ok('색인을 만들고 기억 수를 안다', r.ok and r.n == len(MEM), r.n if r.ok else 'FTS5 없음')
        lay = ranker.layers_of('shop', 'react')


        def top(q):   # 훅(thalamus.near)과 같은 방식: 융합 순위의 후보를 믿음 순으로
            c = [x for x, _ in r.rank(lay, now=q)]
            f = r.confidence(q, c)
            return sorted(c, key=lambda x: -f[x][0])

        got = top('장바구니에서 쿠폰이 없으면 버튼을 회색으로')
        ok('조사가 붙은 한국어 요청으로 맞는 기억이 맨 위', got[:1] == ['projects/shop/lessons/cart-coupon-button-gray-2026-10-01.md'], got)
        ok('다른 프로젝트의 기억은 나오지 않는다', not any(x.startswith('projects/other') for x in got), got)
        ok('식별자 조각으로도 찾는다(spriteSheet, image rect)', [x for x, _ in r.bm25('sprite sheet source rect', lay)][:1] == ['stacks/react/lessons/image-rect-scale.md'])
        c1 = r.confidence('장바구니 쿠폰 버튼 회색', got[:1])[got[0]][0]
        q2 = '점심 메뉴 추천 좀'
        c2 = max([v[0] for v in r.confidence(q2, top(q2)).values()] or [0])
        ok('무관한 글의 믿음은 0, 맞는 글은 그보다 크다', c2 == 0 and c1 > 2, (c1, c2))
        short, long_ = '쿠폰 버튼 회색', '쿠폰 버튼 회색 영수증 메일 미리보기 서식 토큰 갱신 응답 병렬 리뷰 실패'
        ok('weight is the most confidence can give, and grows with the words that some memory has', r.weight(short) >= r.confidence(short, got[:1])[got[0]][0] > 0 and r.weight(long_) > 2 * r.weight(short), (r.weight(short), r.weight(long_)))
        ok('영어 어간', [ranker.stem(w) for w in ('payments', 'retries', 'retrying', 'sessions', 'relational', 'is')] == ['payment', 'retri', 'retri', 'session', 'relat', 'is'])
        ok('문장 검색은 영어 변화형으로도 찾는다', [x for x, _ in r.search('how were the refreshers mixed', lay)][:1] == ['projects/shop/lessons/session-token-mixup.md'], r.search('how were the refreshers mixed', lay))
        ok('도구 단계는 어간으로 뭉치지 않는다', r.bm25('refreshers', lay) == [] and '~refresh' not in r.terms('TokenRefresher'))
        ok('영어 기능어만 있는 질문은 아무것도 찾지 않는다', r.search('what is the', lay) == [])
        ok('함께 열린 기억', [x for x, _ in r.together(['projects/shop/lessons/receipt-email-panel.md'], lay)] == ['projects/shop/lessons/session-token-mixup.md'])
        ok('여러 번 떠올려도 안 열린 기억을 안다', r.ignored(['stacks/react/lessons/image-rect-scale.md', got[0]]) == {'stacks/react/lessons/image-rect-scale.md'})
        p = os.path.join(cx, 'projects', 'shop', 'lessons', 'receipt-email-panel.md')
        open(p, 'w', encoding='utf-8').write('# 보물상자 개봉 연출은 삼단계다\n\n개봉 연출\n')
        os.remove(os.path.join(cx, 'common', 'lessons', 'review-fanout.md'))
        open(lf, 'a', encoding='utf-8').write(json.dumps({'t': now, 'sid': 'b', 'ev': 'open', 'body': got[0]}) + '\n')
        r = ranker.Ranker(cx, act)
        ok('바뀐 기억, 지운 기억, 새 기록만 다시 읽는다', r.n == len(MEM) - 1 and [x for x, _ in r.bm25('보물상자 개봉', lay)][:1] == ['projects/shop/lessons/receipt-email-panel.md']
           and r.used(lay)[0][0] == got[0], (r.n, r.used(lay)[:2]))
        ix = os.path.join(cx, 'projects', 'shop', 'lessons-index.md')
        s = open(ix, encoding='utf-8').read().replace('TokenRefresher', 'TokenRefresher, 우체통')
        open(ix, 'w', encoding='utf-8').write(s)
        r = ranker.Ranker(cx, act)
        ok('색인 줄만 바뀌어도 다시 넣는다', [x for x, _ in r.bm25('우체통', lay)] == ['projects/shop/lessons/session-token-mixup.md'])
        r.ok = False
        ok('FTS5 가 없을 때의 계산도 같은 기억을 맨 위에', [x for x, _ in r.search('쿠폰 버튼 회색', lay)][:1] == [got[0]])
        open(os.path.join(act, 'cache', 'rank.sqlite'), 'wb').write(b'not a database' * 100)
        for x in ('-wal', '-shm'):
            if os.path.exists(os.path.join(act, 'cache', 'rank.sqlite' + x)):
                os.remove(os.path.join(act, 'cache', 'rank.sqlite' + x))
        r = ranker.Ranker(cx, act)
        ok('깨진 색인 파일은 버리고 다시 만든다', r.ok and r.n == len(MEM) - 1, r.ok)
        # 요청에서 사용자의 말만
        p = T.clean_prompt('<current_tab id="3" title="x"/>\n<reply_language>ko</reply_language>\n[Previous turn stopped] The user stopped the previous turn themselves (it was not a connection error).\n[Current request]\n버튼 색 바꿔')
        ok('에디터 태그와 자동 문구를 뗀다', p == '버튼 색 바꿔', repr(p))
        ok('자동 알림은 빈 글', T.clean_prompt('<task-notification>\n<task-id>a</task-id></task-notification>') == '')
        ok('기억을 여는 명령은 문맥에 넣지 않는다', T.step_of({'tool_name': 'Bash', 'tool_input': {'command': 'bash x/recall.sh foo'}}) == '')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('실패 %d' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
