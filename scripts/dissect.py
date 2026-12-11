#!/usr/bin/env python3
"""短篇小说结构拆解器
从一篇短篇 txt 抽取：章节骨架、钩子、爽点位、收尾、句长/对白参数、钩子句式标签。
用法: python3 dissect.py <file.txt> [--json]
"""
import sys, os, re, json, argparse, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loader import read_text
from corpus_io import clean

CHAP = re.compile(r'^\d{1,3}[.、]?$')
Q = set('“”「」『』')

HOOK_RULES = [
    ('死亡/重生', r'(死|猝死|咽气|葬礼|重生|回到.{1,6}岁|重活|重来一次|再次睁眼)'),
    ('身份反差', r'(公主|将军|皇帝|太后|皇后|校霸|校草|真千金|假千金|豪门|集团|首富|影帝|影后|大佬|总裁|摄政王|殿下|嫡女|庶女|侧妃|太子)'),
    ('极端数值', r'(\d+亿|\d+万|九位数|第一|唯一|全部|全世界|所有人都|没有一个)'),
    ('逆向操作', r'(负了我|反杀|打脸|报仇|复仇|甩了|退婚|离婚|辞职|摆烂|不装了|摊牌)'),
    ('悬念设问', r'(为什么|凭什么|怎么|谁|难道|什么时候|是谁|要不要)'),
    ('对话开场', r'^[“「『]'),
    ('时间锚点', r'^(这|那)?(天|年|个月|周|年前|三年前|十年|深夜|凌晨)'),
]

PAY = re.compile(
    r'(打脸|翻车|真相|认出|掉马|暴露|反杀|离婚|退婚|辞职|开除|退学|认亲|告白|表白|结婚|领证|分手|复合|复仇|报仇|原谅|道歉|签约|中标|录取|考上|第一|冠军|赢了|夺冠|慌|跪|哭|扇|打脸现场)'
)


def chapters_of(lines):
    chs, cur = [], []
    for l in lines:
        if CHAP.match(l):
            chs.append(cur)
            cur = []
        else:
            cur.append(l)
    chs.append(cur)
    return [c for c in chs if c]


def hook_labels(text):
    return [lab for lab, pat in HOOK_RULES if re.search(pat, text)][:3]


def dissect(path):
    t, enc = read_text(path)
    lines = clean(t)
    chs = chapters_of(lines)
    prose = [p for c in chs for p in c]
    full = '\n'.join(prose)
    chlens = [sum(len(p) for p in c) for c in chs]
    sents = [s for s in re.split(r'[。！？]+', full) if s.strip()]
    slen = sorted(len(s) for s in sents) or [0]
    dlg = sum(1 for p in prose if any(c in Q for c in p))
    hook = chs[0][:5] if chs else []
    beats = []
    for i, c in enumerate(chs):
        hits = PAY.findall('\n'.join(c))
        if hits:
            beats.append({'chapter': i + 1, 'hits': hits[:6]})
    ends = [c[-1] for c in chs[1:] if c]
    short_ends = sum(1 for e in ends if len(e) <= 25)
    return {
        'file': os.path.basename(path),
        'title': next((l for l in lines if len(l) > 4), ''),
        'n_chapters': len(chs),
        'total_chars': sum(chlens),
        'avg_chapter_chars': round(sum(chlens) / max(len(chs), 1)),
        'avg_para_chars': round(sum(chlens) / max(len(prose), 1), 1),
        'dialogue_line_ratio': round(dlg / max(len(prose), 1), 3),
        'sentence_len_median': st.median(slen),
        'sentence_len_p90': slen[int(len(slen) * 0.9)],
        'hook_labels': hook_labels(' '.join(hook)),
        'hook_paragraphs': hook,
        'hook_chars': sum(len(p) for p in hook),
        'chapter_lengths': chlens,
        'payoff_points': beats,
        'chapter_end_short_ratio': round(short_ends / max(len(ends), 1), 3),
        'ending_paragraphs': chs[-1][-3:] if chs else [],
    }


def render(d):
    L = []
    L.append('# 拆解：' + d['file'])
    L.append('')
    L.append('- 规模：%d 章 / %d 字 / 章均 %d 字 / 段均 %s 字' % (d['n_chapters'], d['total_chars'], d['avg_chapter_chars'], d['avg_para_chars']))
    L.append('- 语言：对白段占比 %s ｜ 句长中位 %s 字 ｜ P90 %s 字' % (d['dialogue_line_ratio'], d['sentence_len_median'], d['sentence_len_p90']))
    L.append('- 开篇钩子标签：%s（钩子五段共 %d 字）' % (' / '.join(d['hook_labels']) or '未命中', d['hook_chars']))
    L.append('- 章末短句收束率：%s' % d['chapter_end_short_ratio'])
    L.append('')
    L.append('## 开篇钩子')
    for p in d['hook_paragraphs']:
        L.append('> ' + p)
    L.append('')
    L.append('## 章节骨架')
    for i, l in enumerate(d['chapter_lengths']):
        marks = ','.join(b['hits'][:4] for _ in [])
        L.append('- 第 %d 章：%d 字' % (i + 1, l))
    L.append('')
    L.append('## 爽点/转折章位')
    for b in d['payoff_points']:
        L.append('- 第 %d 章：%s' % (b['chapter'], '、'.join(b['hits'])))
    L.append('')
    L.append('## 收尾')
    for p in d['ending_paragraphs']:
        L.append('> ' + p)
    return '\n'.join(L)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    d = dissect(a.file)
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=2))
    else:
        print(render(d))
