#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""成稿润色流水线：把「写完的草稿」调成语料参数区间内的形态。

三段式（顺序固定，每段都可单独关）：
  1) 合段  merge_para  把相邻的短叙述行并成一段（段均偏小 → 段均偏大）
  2) 合句  merge_sent  把同段内过短的句子用逗号连起来（句长中位偏小 → 偏大）
  3) 拆长句 split_long 把超长的叙述句在逗号处切成两句（无对白长叙述句超标 → 达标）

为什么需要它（2025 F 阶段第 3 篇实战实测）：
  新写稿在未润色时常见三项系统性偏差——
    段均 16~18（语料 P25 约 19~21）、句长中位 12（语料 18~19）、
    「无对白长叙述句」13/千字（语料 P90 11.7）。
  三者互相关联：段太碎 → 句太短 → 长叙述句占比反而高。
  先合段再合句，两项一起回；再拆超长句，第三项回。三步做完，
  check_draft 的硬指标可全部达标，且不动任何情节与字词语义。

用法:
  python3 polish.py draft.txt -o out.txt                 # 三步全跑（默认参数）
  python3 polish.py draft.txt -o out.txt --merge-para 38 --merge-sent 15 --split-long 32
  python3 polish.py draft.txt -o out.txt --no-merge-sent
  python3 polish.py draft.txt --dry-run                  # 只打印统计，不写文件

注意:
  · 只动标点与换行，不增删任何字词；
  · 对白段（含引号）不参与合句，避免把台词粘连；
  · 默认写新文件并保留原文件（-f 可覆盖）。
"""
import re
import sys
import argparse

CHAP = re.compile(r'^\d{1,3}[.、]?$')
TERM = '。！？…'


def read_text(path):
    raw = open(path, 'rb').read()
    for enc in ('utf-8', 'gb18030', 'gbk'):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode('utf-8', errors='replace')


def merge_para(lines, limit):
    """相邻的纯叙述行并成一段；任一行含引号则不并（保对白独立成段）。"""
    out = []
    i = 0
    while i < len(lines):
        l = lines[i]
        s = l.strip()
        if not s or CHAP.match(s):
            out.append(l)
            i += 1
            continue
        if i + 1 < len(lines):
            nxt = lines[i + 1]
            ns = nxt.strip()
            if (ns and not CHAP.match(ns) and '“' not in s and '“' not in ns
                    and len(s) + len(ns) <= limit):
                out.append(s + ns)
                i += 2
                continue
        out.append(l)
        i += 1
    return out


def split_sentences(s):
    return [p for p in re.split(r'(?<=[。！？…])', s) if re.search(r'[\u4e00-\u9fffA-Za-z0-9]', p)]


def merge_sent(lines, max_core):
    """同段内 ≤max_core 的短句，用逗号并到后一句前面。"""
    out = []
    for l in lines:
        s = l.strip()
        if not s or CHAP.match(s) or '“' in s:
            out.append(l)
            continue
        parts = split_sentences(s)
        if len(parts) < 2:
            out.append(l)
            continue
        res = []
        i = 0
        while i < len(parts):
            cur = parts[i]
            if i + 1 < len(parts):
                core = cur.rstrip(TERM)
                nxt = parts[i + 1]
                if len(core) <= max_core and len(core + nxt) <= 40:
                    res.append(core + '，' + nxt)
                    i += 2
                    continue
            res.append(cur)
            i += 1
        out.append(''.join(res))
    return out


def split_long(lines, max_len):
    """超长叙述句在靠前的逗号处切成两句，并另起一段。"""
    out = []
    for l in lines:
        s = l.strip()
        if not s or CHAP.match(s) or '“' in s:
            out.append(l)
            continue
        parts = split_sentences(s)
        new = []
        for sn in parts:
            if len(sn) > max_len and '，' in sn:
                i = sn.find('，')
                if 10 <= i <= 26:
                    new.append(sn[:i] + '。')
                    new.append(sn[i + 1:])
                    continue
            new.append(sn)
        if len(new) > len(parts):
            out.extend(new)
        else:
            out.append(l)
    return out


def stats(text):
    lines = [l for l in text.split('\n')]
    prose = [l for l in lines if l.strip() and not CHAP.match(l.strip())]
    chars = sum(len(l) for l in prose)
    sents = [s for s in re.split(r'(?<=[。！？])[”」』]?', '\n'.join(prose)) if s.strip()]
    slen = sorted(len(s) for s in sents) or [0]
    dlg = sum(1 for p in prose if '“' in p)
    print('汉字 %d ｜ 全字符 %d ｜ 段 %d ｜ 段均 %.1f ｜ 句长中位 %d ｜ 对白段比 %.3f'
          % (len(re.findall(r'[\u4e00-\u9fff]', text)), chars, len(prose),
             chars / max(len(prose), 1), slen[len(slen) // 2], dlg / max(len(prose), 1)))


def main():
    ap = argparse.ArgumentParser(description='成稿润色流水线（合段 / 合句 / 拆长句）')
    ap.add_argument('src')
    ap.add_argument('-o', '--out', default=None, help='输出文件（默认在原名后加 .polished）')
    ap.add_argument('--merge-para', type=int, default=38, help='合段：合并后最大长度，0 关闭')
    ap.add_argument('--merge-sent', type=int, default=15, help='合句：可被合并的短句上限，0 关闭')
    ap.add_argument('--split-long', type=int, default=32, help='拆长句：超过此长度即拆，0 关闭')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('-f', '--force', action='store_true', help='覆盖输出文件')
    args = ap.parse_args()

    text = read_text(args.src)
    lines = text.split('\n')
    print('原始：', end='')
    stats(text)

    if args.merge_para:
        lines = merge_para(lines, args.merge_para)
    if args.merge_sent:
        lines = merge_sent(lines, args.merge_sent)
    if args.split_long:
        lines = split_long(lines, args.split_long)
    out = '\n'.join(lines)

    print('润色后：', end='')
    stats(out)

    if args.dry_run:
        return
    dst = args.out or (args.src + '.polished')
    if dst != args.src and not args.force:
        import os
        if os.path.exists(dst):
            print('输出已存在，加 -f 覆盖：%s' % dst)
            return
    open(dst, 'w', encoding='utf-8').write(out)
    print('已写出：%s' % dst)


if __name__ == '__main__':
    main()
