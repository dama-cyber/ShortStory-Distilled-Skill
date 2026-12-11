#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""原创性自检：把草稿与语料做「句段级雷同」比对。

用法：
    python3 check_similarity.py draft.txt --corpus /path/to/corpus_dir
    python3 check_similarity.py draft.txt --cards ../data/cards.jsonl
    python3 check_similarity.py draft.txt --corpus DIR --json

判定口径（工程化近似，非法律结论）：
  1) 连续雷同：语料中存在与草稿完全相同的 >=N 字连续片段（默认 12 字）
  2) 近似雷同：片段间字符 8-gram Jaccard >= 阈值（默认 0.55）视为疑似改写
  3) 钩子/标题撞车：草稿首 5 句与语料标题/钩子的相似度排名

风险分级：
  高 = 存在完全相同长片段，或标题近乎照抄
  中 = 多处近似雷同（疑似改写）
  低 = 仅统计性相似（题材/节拍相同，属正常）
"""
import argparse
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))


def load_corpus(dirpath):
    texts = {}
    for fn in sorted(os.listdir(dirpath)):
        if not fn.lower().endswith('.txt'):
            continue
        raw = open(os.path.join(dirpath, fn), 'rb').read()
        for enc in ('utf-8', 'gb18030', 'gbk'):
            try:
                texts[fn[:-4]] = raw.decode(enc)
                break
            except Exception:
                continue
    return texts


def norm(s):
    s = unicodedata.normalize('NFKC', s)
    return re.sub(r'\s+', '', s)


def han(s):
    return ''.join(ch for ch in s if '\u4e00' <= ch <= '\u9fff')


def grams(s, n=8):
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def jacc(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a) + len(b) - len(a & b))


# 口语高频短语：出现频次极高、无独创性，不作为「疑似改写」证据
COMMON_SET = {
    '为什么你告诉我为什么', '你这是什么意思', '你到底想干什么', '我不相信你',
    '你怎么能这样对我', '我知道了', '你给我说清楚', '这不可能是真的',
    '你说什么你什么意思', '我跟你说过多少次了', '你别再装了行不行',
}


def is_common(s):
    return s in COMMON_SET or len(s) < 10


def split_segments(text):
    parts = re.split(r'(?<=[。！？!?…])|\n+', text)
    return [p.strip() for p in parts if p and p.strip()]


def contains_long_sub(hay, needle, minlen):
    if len(needle) < minlen:
        return None
    anchor = needle[:minlen]
    start = hay.find(anchor)
    while start != -1:
        best = ''
        for L in range(minlen, len(needle) + 1):
            if hay[start:start + L] == needle[:L]:
                best = hay[start:start + L]
            else:
                break
        if len(best) >= minlen:
            return best
        start = hay.find(anchor, start + 1)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('draft')
    ap.add_argument('--corpus', help='语料目录（.txt）')
    ap.add_argument('--cards', default=None,
                    help='蒸馏卡路径；不给则自动读 ../data/cards.part*.jsonl（分片）或 cards.jsonl')
    ap.add_argument('--minlen', type=int, default=12)
    ap.add_argument('--thresh', type=float, default=0.55)
    ap.add_argument('--top', type=int, default=10)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    raw = open(a.draft, 'rb').read()
    draft = None
    for enc in ('utf-8', 'gb18030', 'gbk'):
        try:
            draft = raw.decode(enc)
            break
        except Exception:
            continue
    if draft is None:
        print('无法解码草稿', file=sys.stderr)
        sys.exit(2)

    dsegs = [han(s) for s in split_segments(draft)]
    dsegs = [s for s in dsegs if len(s) >= 8]
    title = norm(draft.split('\n')[0]).strip()

    report = {'draft': a.draft, 'level': '低', 'exact_hits': [], 'near_hits': [],
              'title_hook': [], 'stats': {}}

    if a.corpus and os.path.isdir(a.corpus):
        corpus = load_corpus(a.corpus)
        for name, txt in corpus.items():
            ctext_han = han(norm(txt))
            for s in dsegs:
                hit = contains_long_sub(ctext_han, s, a.minlen)
                if hit:
                    report['exact_hits'].append({'corpus': name, 'length': len(hit),
                                                'draft_seg': s[:60], 'corpus_seg': hit[:60]})
                    break

        dseg_grams = [(s, grams(s)) for s in dsegs]
        for name, txt in corpus.items():
            csegs = [s for s in (han(x) for x in split_segments(txt)) if len(s) >= 8]
            if not csegs:
                continue
            idx = {}
            cg = []
            for i, cs in enumerate(csegs):
                g = grams(cs)
                cg.append(g)
                for x in g:
                    idx.setdefault(x, []).append(i)
            scored = []
            for ds, dg in dseg_grams:
                cnt = {}
                for x in dg:
                    for i in idx.get(x, ()):
                        cnt[i] = cnt.get(i, 0) + 1
                best = 0.0
                bs = ''
                for i, c in cnt.items():
                    if c < 3:
                        continue
                    j = jacc(dg, cg[i])
                    if j > best:
                        best = j
                        bs = csegs[i]
                if best >= a.thresh and not is_common(ds):
                    scored.append((best, ds, bs))
            scored.sort(reverse=True)
            for j, ds, cs in scored[:a.top]:
                report['near_hits'].append({'corpus': name, 'jaccard': round(j, 3),
                                            'draft_seg': ds[:60], 'corpus_seg': cs[:60]})
        report['stats']['corpus_files'] = len(corpus)

    card_files = []
    if a.cards:
        card_files = [a.cards]
    else:
        import glob as _glob
        card_files = sorted(_glob.glob(os.path.join(HERE, '..', 'data', 'cards.part*.jsonl')))
        if not card_files:
            _single = os.path.join(HERE, '..', 'data', 'cards.jsonl')
            if os.path.exists(_single):
                card_files = [_single]
    if card_files:
        cards = []
        for cf in card_files:
            cards += [json.loads(l) for l in open(cf, encoding='utf-8') if l.strip()]
        dhook = dsegs[:5]
        for c in cards:
            ct = norm(c.get('name', ''))
            jt = jacc(grams(ct), grams(title)) if len(title) >= 4 and len(ct) >= 4 else 0.0
            hook_hits = []
            for hs in (c.get('hook_sents') or []):
                h = han(norm(hs))
                if len(h) < 8:
                    continue
                for ds in dhook:
                    j = jacc(grams(h), grams(ds))
                    if j >= 0.5:
                        hook_hits.append((round(j, 3), ds, h))
            if jt >= 0.45 or hook_hits:
                report['title_hook'].append({
                    'corpus': c.get('name'), 'title_jaccard': round(jt, 3),
                    'hook_hits': [{'jaccard': j, 'draft': d, 'corpus': o} for j, d, o in hook_hits]})

    ex = len(report['exact_hits'])
    nh = len(report['near_hits'])
    th = len(report['title_hook'])
    if ex > 0 or any(x['title_jaccard'] >= 0.7 for x in report['title_hook']):
        level = '高'
    elif nh >= 3 or th >= 3:
        level = '中'
    else:
        level = '低'
    report['level'] = level
    report['stats'].update({'draft_segments_checked': len(dsegs),
                            'exact_hit_count': ex, 'near_hit_count': nh,
                            'title_hook_count': th})

    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    print('=' * 60)
    print('原创性自检：%s' % a.draft)
    print('风险等级：%s' % level)
    print('=' * 60)
    print('检查句段 %d 条' % len(dsegs))
    print()
    print('【完全雷同】%d 处' % ex)
    for h in report['exact_hits'][:a.top]:
        print('  - %s（%d字）' % (h['corpus'], h['length']))
        print('    草稿：%s' % h['draft_seg'])
        print('    语料：%s' % h['corpus_seg'])
    if ex == 0:
        print('  （无）')
    print()
    print('【近似雷同/疑似改写】%d 处' % nh)
    for h in sorted(report['near_hits'], key=lambda x: -x['jaccard'])[:a.top]:
        print('  - %s  J=%.2f' % (h['corpus'], h['jaccard']))
        print('    草稿：%s' % h['draft_seg'])
        print('    语料：%s' % h['corpus_seg'])
    if nh == 0:
        print('  （无）')
    print()
    print('【标题/钩子撞车】%d 篇' % th)
    for h in report['title_hook'][:a.top]:
        print('  - %s  标题J=%.2f' % (h['corpus'], h['title_jaccard']))
        for hh in h['hook_hits']:
            print('      钩子J=%.2f  草稿：%s' % (hh['jaccard'], hh['draft']))
            print('                语料：%s' % hh['corpus'])
    if th == 0:
        print('  （无）')
    print()
    if level == '高':
        print('结论：必须改写——存在完全相同或近乎照抄的表述/标题。')
    elif level == '中':
        print('结论：建议改写——多处疑似沿用语料句式或钩子。')
    else:
        print('结论：未见显著雷同。题材与节拍同属公有套路，不构成抄袭。')
    print('提醒：本工具只做「文本雷同」筛查，桥段/设定层面的实质性相似需人工判断。')


if __name__ == '__main__':
    main()
