#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""results.json 으로 README 차트(SVG)를 그린다. 언어 4개 x 밝은 화면, 어두운 화면. 사용: python3 chart.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PANELS = [('longmemeval', 'recall_all@5', 'LongMemEval-S', 'ICLR 2025'), ('locomo', 'recall@5', 'LoCoMo', 'ACL 2024'), ('kosqa', 'recall@5', 'Ko-StrategyQA', 'MTEB')]
TEXT = {
    'ko': {'title': '공개 데이터셋 검색 성능 (Recall@5, %)', 'sub': '질문의 근거가 상위 5개 안에 든 비율. 높을수록 좋음', 'none': '모델 없음', 'model': '임베딩 모델 필요',
           'rows': {'bm25': 'BM25 (공백 분리)', 'bm25-std': 'BM25 (형태소, 어간)', 'brain': 'brain', 'e5-small': 'e5-small (470MB)', 'bge-m3': 'bge-m3 (2.3GB)'}, 'q': '%s문항, %s', 'lang': ('영어', '영어', '한국어')},
    'en': {'title': 'Retrieval on public datasets (Recall@5, %)', 'sub': 'Share of the evidence found in the top 5. Higher is better', 'none': 'No model', 'model': 'Needs an embedding model',
           'rows': {'bm25': 'BM25 (whitespace)', 'bm25-std': 'BM25 (stemmed)', 'brain': 'brain', 'e5-small': 'e5-small (470 MB)', 'bge-m3': 'bge-m3 (2.3 GB)'}, 'q': '%s questions, %s', 'lang': ('English', 'English', 'Korean')},
    'ja': {'title': '公開データセットでの検索性能 (Recall@5, %)', 'sub': '質問の根拠が上位 5 件に入った割合。高いほど良い', 'none': 'モデル不要', 'model': '埋め込みモデルが必要',
           'rows': {'bm25': 'BM25 (空白区切り)', 'bm25-std': 'BM25 (形態素、語幹)', 'brain': 'brain', 'e5-small': 'e5-small (470MB)', 'bge-m3': 'bge-m3 (2.3GB)'}, 'q': '%s 問、%s', 'lang': ('英語', '英語', '韓国語')},
    'zh': {'title': '公开数据集检索性能 (Recall@5, %)', 'sub': '问题依据进入前 5 条的比例,越高越好', 'none': '无需模型', 'model': '需要嵌入模型',
           'rows': {'bm25': 'BM25 (按空格切分)', 'bm25-std': 'BM25 (词素, 词干)', 'brain': 'brain', 'e5-small': 'e5-small (470MB)', 'bge-m3': 'bge-m3 (2.3GB)'}, 'q': '%s 题, %s', 'lang': ('英语', '英语', '韩语')},
}
MODE = {'light': {'bg': '#ffffff', 'ink': '#191919', 'sub': '#666666', 'line': '#d9d9d6', 'hi': '#257de0', 'lo': '#b9b9b4'},
        'dark': {'bg': '#191919', 'ink': '#efefef', 'sub': '#9c9c9c', 'line': '#3a3a38', 'hi': '#338ced', 'lo': '#62625e'}}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Apple SD Gothic Neo','Malgun Gothic','Hiragino Sans','PingFang SC','Noto Sans CJK KR',Helvetica,Arial,sans-serif"
W, LEFT, PW, GAP, BAR = 780, 182, 172, 26, 16


def draw(res, t, c):
    out = []
    say = lambda x, y, s, size=12.5, fill=c['ink'], weight=400, anchor='start': out.append(   # noqa: E731
        '<text x="%.1f" y="%.1f" font-size="%s" font-weight="%d" fill="%s" text-anchor="%s">%s</text>' % (x, y, size, weight, fill, anchor, s))
    say(24, 32, t['title'], 17, weight=600)
    say(24, 53, t['sub'], 12.5, c['sub'])
    ys, y, line = {}, 122, []
    for name, group in ((t['none'], ('bm25', 'bm25-std', 'brain')), (t['model'], ('e5-small', 'bge-m3'))):
        say(24, y + 2, name, 11.5, c['sub'])
        y += 12
        for k in group:
            ys[k] = y
            say(24, y + BAR - 3.5, t['rows'][k], 13, weight=700 if k == 'brain' else 400)
            y += BAR + 11
        y += 17
    bottom = y - 22
    for n, (name, metric, label, venue) in enumerate(PANELS):
        x = LEFT + n * (PW + GAP)
        d = res['sets'][name]
        say(x, 86, '%s <tspan font-weight="400" fill="%s">(%s)</tspan>' % (label, c['sub'], venue), 13, weight=600)
        say(x, 102, t['q'] % (format(d['questions'], ','), t['lang'][n]), 11.5, c['sub'])
        line.append('<line x1="%d" x2="%d" y1="114" y2="%d" stroke="%s"/>' % (x, x, bottom, c['line']))
        for k, yy in ys.items():
            v = d['systems'][k][metric]['mean']
            w = max(6.0, (PW - 34) * v / 100)
            out.append('<path d="M%d %.1f h%.1f a4 4 0 0 1 4 4 v%d a4 4 0 0 1 -4 4 h-%.1f z" fill="%s"/>' % (x, yy, w - 4, BAR - 8, w - 4, c['hi'] if k == 'brain' else c['lo']))
            say(x + w + 6, yy + BAR - 3.5, '%.1f' % v, 12.5, weight=700 if k == 'brain' else 400)
    H = bottom + 16
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="%s">\n<rect width="100%%" height="100%%" fill="%s"/>\n%s\n</svg>\n'
            % (W, H, W, H, FONT.replace('"', "'"), c['bg'], '\n'.join(line + out)))


def main():
    res = json.load(open(os.path.join(HERE, 'results.json'), encoding='utf-8'))
    for lang, t in TEXT.items():
        for mode, c in MODE.items():
            with open(os.path.join(HERE, 'recall-%s-%s.svg' % (lang, mode)), 'w', encoding='utf-8') as f:
                f.write(draw(res, t, c))


if __name__ == '__main__':
    main()
