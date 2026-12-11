#!/usr/bin/env python3
"""WP4：给已有 cards.jsonl 追加 4 个扩展字段（role_pairs / reversal / pay_realize / info_release）。

原则：只加不改。原 23 个字段的值一律保留原样，保证主基线统计口径零变化。
用法：python3 upgrade_cards.py <cards.jsonl> <corpus_dir> <out.jsonl>
"""
import sys, os, re, json, glob

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from loader import read_text
from corpus_io import clean
from distill_ext import extend

CHAP = re.compile(r'^\d{1,3}[.、]?$')
NL = chr(10)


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


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else '/workspace/distill/cards.jsonl'
    corpus = sys.argv[2] if len(sys.argv) > 2 else '/workspace/corpus_all'
    out = sys.argv[3] if len(sys.argv) > 3 else src
    texts = {}
    for f in sorted(glob.glob(os.path.join(corpus, '*.txt'))):
        t, enc = read_text(f)
        texts[os.path.basename(f)[:-4]] = NL.join(clean(t))
    rows = []
    miss = 0
    for line in open(src, encoding='utf-8'):
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        body = texts.get(d['name'])
        if body is None:
            miss += 1
            rows.append(d)
            continue
        lines = body.split(NL)
        chs = chapters_of(lines)
        rows.append(extend(d, chs, body))
    with open(out, 'w', encoding='utf-8') as f:
        for d in rows:
            f.write(json.dumps(d, ensure_ascii=False) + '\n')
    print('cards: %d, missing corpus: %d' % (len(rows), miss))


if __name__ == '__main__':
    main()