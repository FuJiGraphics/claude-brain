#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""영어 어간 - Porter(1980) 알고리즘. payments, payment, paying 을 같은 낱말로 찾게 한다. ranker.py 가 색인과 질의에 함께 쓴다.

LoCoMo 의 영어 낱말 11,044개에서 Snowball 의 porter 와 1개만 다르다(trekked). 의존 패키지를 늘리지 않으려고 직접 둔다.
"""
import re
from functools import lru_cache

STEP2 = (('ational', 'ate'), ('tional', 'tion'), ('enci', 'ence'), ('anci', 'ance'), ('izer', 'ize'), ('abli', 'able'), ('alli', 'al'), ('entli', 'ent'),
         ('eli', 'e'), ('ousli', 'ous'), ('ization', 'ize'), ('ation', 'ate'), ('ator', 'ate'), ('alism', 'al'), ('iveness', 'ive'), ('fulness', 'ful'),
         ('ousness', 'ous'), ('aliti', 'al'), ('iviti', 'ive'), ('biliti', 'ble'))
STEP3 = (('icate', 'ic'), ('ative', ''), ('alize', 'al'), ('iciti', 'ic'), ('ical', 'ic'), ('ful', ''), ('ness', ''))
STEP4 = ('ement', 'ance', 'ence', 'able', 'ible', 'ment', 'ant', 'ent', 'ism', 'ate', 'iti', 'ous', 'ive', 'ize', 'ion', 'al', 'er', 'ic', 'ou')


def _cons(w, i):
    if w[i] in 'aeiou':
        return False
    return w[i] != 'y' or i == 0 or not _cons(w, i - 1)


def _measure(s):
    return len(re.findall('v+c+', ''.join('c' if _cons(s, i) else 'v' for i in range(len(s)))))


def _vowel(s):
    return any(not _cons(s, i) for i in range(len(s)))


def _cvc(s):
    n = len(s)
    return n > 2 and _cons(s, n - 1) and not _cons(s, n - 2) and _cons(s, n - 3) and s[-1] not in 'wxy'


def _swap(w, table):
    for a, b in table:
        if w.endswith(a):
            return w[:-len(a)] + b if _measure(w[:-len(a)]) > 0 else w
    return w


@lru_cache(65536)
def stem(w):
    """[소문자 영어 낱말 하나의 어간]"""
    if len(w) <= 2:
        return w
    if w.endswith(('sses', 'ies')):
        w = w[:-2]
    elif w.endswith('s') and not w.endswith('ss'):
        w = w[:-1]
    cut = ''
    if w.endswith('eed'):
        if _measure(w[:-3]) > 0:
            w = w[:-1]
    elif w.endswith('ed') and _vowel(w[:-2]):
        cut = w[:-2]
    elif w.endswith('ing') and _vowel(w[:-3]):
        cut = w[:-3]
    if cut:
        w = cut
        if w.endswith(('at', 'bl', 'iz')):
            w += 'e'
        elif len(w) > 1 and w[-1] == w[-2] and _cons(w, len(w) - 1) and w[-1] not in 'lsz':
            w = w[:-1]
        elif _measure(w) == 1 and _cvc(w):
            w += 'e'
    if w.endswith('y') and _vowel(w[:-1]):
        w = w[:-1] + 'i'
    w = _swap(_swap(w, STEP2), STEP3)
    for a in STEP4:
        if w.endswith(a):
            s = w[:-len(a)]
            if _measure(s) > 1 and (a != 'ion' or s[-1:] in ('s', 't')):
                w = s
            break
    if w.endswith('e'):
        s = w[:-1]
        if _measure(s) > 1 or (_measure(s) == 1 and not _cvc(s)):
            w = s
    return w[:-1] if w.endswith('ll') and _measure(w) > 1 else w
