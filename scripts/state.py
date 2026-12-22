#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""brain 상태 읽기 - 앱(editor/server.py)과 세션 안 패널(scripts/panel.py)이 같은 수치를 보이도록 설정, 해마, 적중률을 한 곳에서 읽는다.

전부 읽기만 한다. 설정을 바꾸는 일은 config.sh 가 한다.
명령행: state.py hooks <settings.json>   걸린 훅이 지금 코드(thalamus.HOOKS)보다 오래됐으면 빠진 수를 출력한다(status.sh 가 쓴다)
"""
import datetime
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BRAIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import lang as LANG  # noqa: E402
import plat  # noqa: E402
import recall_stats  # noqa: E402

LOGIN_RE = re.compile(r'login reached its time limit|failed to authenticate|please run /login|not logged in|oauth token (?:has )?expired', re.I)


def read(p, limit=None):
    try:
        with open(p, encoding='utf-8', errors='replace') as f:
            return f.read(limit) if limit else f.read()
    except (IOError, OSError):
        return ''


def read_json(p, default=None):
    try:
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except (IOError, OSError, ValueError):
        return default


def config(active, hc):
    """[설정과 마지막 밤 정리] .active/config 의 값과 기본값"""
    c = {}
    for line in read(os.path.join(active, 'config')).splitlines():
        if '=' in line:
            k, v = line.split('=', 1)
            c[k.strip()] = v.strip()
    last = read(os.path.join(hc, 'sleep', 'last')).strip()
    return {'enabled': c.get('enabled', '1') != '0', 'lang': c.get('lang') if c.get('lang') in LANG.LANGS else 'ko',
            'model': c.get('hippocampus_model', 'claude-sonnet-5-5'),
            'effort': c.get('hippocampus_effort', 'medium'), 'born': read(os.path.join(active, 'brain-born')).strip(),
            'last_sleep': int(last) if last.isdigit() else 0,
            'sleep_summary': read(os.path.join(hc, 'sleep', 'last-summary.txt')).strip()[:300],
            'mute': [x for x in c.get('mute', '').split(',') if x], 'update': update_info(active), 'version': code_version()}


def update_info(active):
    """[새 버전] 밤 정리(update.py check)가 남긴 .active/update-available: <변경 수>\t<최근 제목>\t<시각>"""
    v = read(os.path.join(active, 'update-available')).strip().split('\t')
    return {'n': int(v[0]), 'subject': v[1] if len(v) > 1 else ''} if v and v[0].isdigit() and int(v[0]) > 0 else None


def code_version():
    """[지금 코드 버전] git HEAD 의 짧은 해시(.git 을 직접 읽는다 - git 을 부르지 않는다). 모르면 빈 글"""
    g = os.path.join(BRAIN, '.git')
    head = read(os.path.join(g, 'HEAD')).strip()
    if head.startswith('ref: '):
        ref = head[5:]
        v = read(os.path.join(g, *ref.split('/'))).strip()
        if not v:
            for line in read(os.path.join(g, 'packed-refs')).splitlines():
                if line.endswith(' ' + ref):
                    v = line.split(' ')[0]
        head = v
    return head[:7] if re.match(r'^[0-9a-f]{7,40}$', head or '') else ''


def worker(hc):
    """[해마가 지금 하는 일] 잠금, 큐 길이, 로그인 필요 여부만 본다(끝난 일의 요약은 hippo 가 읽는다)"""
    lock = os.path.join(hc, 'lock')
    pid = read(os.path.join(lock, 'pid')).strip()
    alive = bool(pid) and plat.pid_alive(pid)
    logs = sorted(glob.glob(os.path.join(hc, 'logs', '*.log')), key=lambda p: os.path.getmtime(p))[-1:]
    tail = read(logs[0])[-3000:] if logs else ''
    queue = sorted(glob.glob(os.path.join(hc, 'queue', '*.json')))
    return {'alive': alive, 'pid': pid if alive else '', 'current': read(os.path.join(lock, 'current')).strip() if alive else '',
            'queue_files': queue, 'login': bool(queue) and not alive and bool(LOGIN_RE.search(tail)),
            'stopping': alive and os.path.exists(os.path.join(hc, 'stop'))}


def hippo(hc):
    """[해마 상태 전체] 큐와 끝난 일 200건의 요약까지"""
    w = worker(hc)
    results = []
    for p in sorted(glob.glob(os.path.join(hc, 'done', '*.json')))[-200:]:
        if p.endswith('.request.json'):
            continue
        r = read_json(p, {}) or {}
        rq = read_json(p[:-5] + '.request.json', {}) or {}
        summ = (r.get('summary') or '').strip()
        results.append({'id': r.get('id') or os.path.basename(p), 'status': r.get('status') or '?',
                        'finished': (r.get('finished_at') or '')[:19], 'mode': rq.get('mode') or '',
                        'slug': rq.get('slug') or '', 'caller': rq.get('caller') or '',
                        'first': next((x for x in summ.splitlines() if x.strip()), '')[:200], 'summary': summ[:3000]})
    queued = []
    for p in w['queue_files']:
        r = read_json(p, {}) or {}
        queued.append({'id': os.path.basename(p)[:-5], 'mode': r.get('mode'), 'slug': r.get('slug'), 'caller': r.get('caller'),
                       'slice': ((r.get('payload') or {}).get('slice') or {}).get('id', '')})
    return {'alive': w['alive'], 'pid': w['pid'], 'current': w['current'], 'queue': queued,
            'processing': len(glob.glob(os.path.join(hc, 'processing', '*.json'))), 'results': results, 'stopping': w['stopping'], 'login': w['login']}


_STATS = {'sig': None, 'data': None}


def stats(cx, active):
    """[기억 강도와 적중] 떠올림 기록(.active/recall.log)을 바로 센다
    - 밤 잠이 쓰는 strength.json 은 잠을 거른 밤(맥이 꺼져 있던 밤)이 있으면 낡아서, 새 프로젝트의 활용도가 0 으로 보였다
    - 기록이 바뀌었을 때만 다시 센다. 떠올림 기록이 없으면(데모 뇌) strength.json 으로
    """
    log = os.path.join(active, 'recall.log')
    if not os.path.isfile(log):
        return {'memories': (read_json(os.path.join(cx, '.hippocampus', 'strength.json'), {}) or {}).get('memories') or {}, 'hits': {}}
    cut = (datetime.date.today() - datetime.timedelta(days=14)).isoformat()
    sig = [cut]
    for p in [log] + glob.glob(os.path.join(active, '*.checks.log')) + glob.glob(os.path.join(active, 'legacy', '*.checks.log')):
        try:
            sig.append((p, os.path.getsize(p), os.path.getmtime(p)))
        except OSError:
            pass
    if _STATS['sig'] != sig:
        _STATS['data'] = recall_stats.collect(cx, active, cut)
        _STATS['sig'] = sig
    return _STATS['data']


def hooks_missing(settings):
    """[빠진 훅 수] settings.json 에 걸린 brain 훅을 지금 코드의 목록과 견준다. 코드만 새로 받고 install.sh 를 안 돌리면 새 도구에서 떠올림이 안 돈다"""
    from thalamus import HOOKS
    hooks = (read_json(settings, {}) or {}).get('hooks') or {}
    have = set()
    for ev, groups in hooks.items():
        for g in groups if isinstance(groups, list) else []:
            if any('scripts/thalamus.py' in (h.get('command') or '') for h in g.get('hooks') or []):
                have.add((ev, g.get('matcher') or None))
    return sum(1 for ev, m in HOOKS if (ev, m or None) not in have)


def settings_path():
    return os.path.join(os.path.expanduser(os.environ.get('CLAUDE_CONFIG_DIR') or '~/.claude'), 'settings.json')


if __name__ == '__main__':
    if sys.argv[1:2] == ['hooks']:
        print(hooks_missing(sys.argv[2] if len(sys.argv) > 2 else settings_path()))
    else:
        print(__doc__)
        sys.exit(2)
