#!/usr/bin/env python3
"""按参数检索语料参照稿（基于全量 557 篇蒸馏卡）。

用法:
  python3 find_ref.py --genre 古言 --hook 设定暴击
  python3 find_ref.py --genre 校园 --measure 金额 --sort 字/爽点
  python3 find_ref.py --kw 校霸 --limit 10
  python3 find_ref.py --genre 职场 --show 《某篇》     # 打印该篇完整卡

数据: ../data/cards.part*.jsonl（分片存放，每行一篇；单文件超 500KB 时按行序切片）

**版权说明**：公开版 cards.jsonl 只保留结构与参数（字数/章数/钩子形态/度量衡/物件链/爽点位置等），
不含语料原文句（hook_sents / ending / chapters.first / chapters.last）。
原句属受版权保护的商业稿正文，通过**补丁包**单独提供：

  python3 find_ref.py --show 《某篇》 --patch /path/to/cards-full.jsonl

不给 --patch 时：--kw 只在篇名里搜（原文关键词不可检索），
--show 只打印参数与结构，标注「原句见补丁包」。
"""
import sys, os, json, argparse, re

HERE = os.path.dirname(os.path.abspath(__file__))
CARDS = os.path.join(HERE, '..', 'data', 'cards.jsonl')


def _card_files():
    """优先读分片 cards.part*.jsonl（行序拼回），否则读单文件 cards.jsonl。"""
    import glob
    parts = sorted(glob.glob(os.path.join(HERE, '..', 'data', 'cards.part*.jsonl')))
    if parts:
        return parts
    single = os.path.join(HERE, '..', 'data', 'cards.jsonl')
    return [single] if os.path.exists(single) else []


def load(patch=None):
    out = []
    for cf in _card_files():
        with open(cf, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
    if patch and os.path.exists(patch):
        full = {}
        with open(patch, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    d = json.loads(line)
                    full[d.get('name')] = d
        for c in out:
            src = full.get(c.get('name'))
            if src:
                for k in ('hook_sents', 'ending'):
                    if k in src:
                        c[k] = src[k]
                for i, ch in enumerate(c.get('chapters', [])):
                    if i < len(src.get('chapters', [])):
                        for k in ('first', 'last'):
                            if k in src['chapters'][i]:
                                ch[k] = src['chapters'][i][k]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--genre')
    ap.add_argument('--hook')
    ap.add_argument('--end')
    ap.add_argument('--measure')
    ap.add_argument('--object')
    ap.add_argument('--kw', help='篇名或正文关键词')
    ap.add_argument('--min-chars', type=int)
    ap.add_argument('--max-chars', type=int)
    ap.add_argument('--min-ch', type=int)
    ap.add_argument('--sort', default='chars', help='chars / n_ch / avg_para / dlg_ratio')
    ap.add_argument('--limit', type=int, default=20)
    ap.add_argument('--patch', help='补丁包 cards-full.jsonl 路径（含语料原句；不给则仅检索结构与参数）')
    ap.add_argument('--show', help='打印指定篇名的完整卡')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    cards = load(a.patch)

    if a.show:
        for c in cards:
            if a.show in c['name']:
                print('# ' + c['name'])
                print('- 题材 %s ｜ 标题句型 %s ｜ %d 字 / %d 章 / 章均 %d' % (
                    c['genre'], c['title_form'], c['chars'], c['n_ch'], c['avg_ch']))
                print('- 段均 %s ｜ 对白段比 %s ｜ 句长中位 %s ｜ 章末短句率 %s' % (
                    c['avg_para'], c['dlg_ratio'], c['sent_median'], c['short_end']))
                print('- 钩子形态 %s ｜ 收尾形态 %s' % (c['hook_form'], c['end_mode']))
                print('- 度量衡：%s' % ('、'.join('%s(%s×%d)' % (m[0], m[2], m[1]) for m in c['measures']) or '—'))
                print('- 物件链：%s' % ('、'.join('%s×%d' % (o, n) for o, n in c['objects']) or '—'))
                print()
                hs = c.get('hook_sents')
                print('## 开篇五句')
                if hs:
                    for i, s in enumerate(hs):
                        tag = '/'.join(c['hook_tags'][i]) if i < len(c.get('hook_tags', [])) else ''
                        print('%d. [%s] %s' % (i + 1, tag, s))
                else:
                    print('（原句见补丁包；本卡仅提供结构标签）')
                    for i, tags in enumerate(c.get('hook_tags', [])):
                        print('%d. [%s]' % (i + 1, '/'.join(tags)))
                print()
                print('## 章节骨架')
                for ch in c['chapters']:
                    print('| %d | %d字 | %s | %s | %s |' % (ch['no'], ch['chars'],
                        '/'.join(ch['tags']) or '-',
                        ch.get('first', '（见补丁包）'), ch.get('last', '（见补丁包）')))
                print()
                print('## 收尾')
                if c.get('ending'):
                    for p in c['ending']:
                        print('> ' + p)
                else:
                    print('（原句见补丁包）')
                return
        print('未找到：' + a.show)
        return

    res = cards
    if a.genre:
        res = [c for c in res if c['genre'] == a.genre]
    if a.hook:
        res = [c for c in res if c['hook_form'] == a.hook]
    if a.end:
        res = [c for c in res if c['end_mode'] == a.end]
    if a.measure:
        res = [c for c in res if any(m[0] == a.measure for m in c['measures'])]
    if a.object:
        res = [c for c in res if any(a.object in o for o, _ in c['objects'])]
    if a.kw:
        k = a.kw
        res = [c for c in res if k in c['name']
               or any(k in h for h in c.get('hook_sents', []))
               or any(k in (ch.get('first') or '') + (ch.get('last') or '') for ch in c.get('chapters', []))]
    if a.min_chars:
        res = [c for c in res if c['chars'] >= a.min_chars]
    if a.max_chars:
        res = [c for c in res if c['chars'] <= a.max_chars]
    if a.min_ch:
        res = [c for c in res if c['n_ch'] >= a.min_ch]
    res.sort(key=lambda c: -c.get(a.sort, 0) if a.sort != 'dlg_ratio' else -c['dlg_ratio'])
    res = res[:a.limit]

    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return

    print('命中 %d 篇' % len(res))
    print('| 篇名 | 题材 | 字数 | 章 | 章均 | 段均 | 对白 | 钩子 | 收尾 | 度量衡 |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for c in res:
        ms = '、'.join(m[0] for m in c['measures'][:2]) or '—'
        print('| %s | %s | %d | %d | %d | %s | %s | %s | %s | %s |' % (
            c['name'].replace('|', '／'), c['genre'], c['chars'], c['n_ch'], c['avg_ch'],
            c['avg_para'], c['dlg_ratio'], c['hook_form'], c['end_mode'], ms))


if __name__ == '__main__':
    main()
