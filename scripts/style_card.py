#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""文风基准卡：写之前照着写，写之后照着查。

数据来自 557 篇真实商业竖屏短故事（data/style_cards.json），
按题材聚合：节奏参数、标点密度、称谓系统、常用物件、钩子形态分布、爽点位置。

用法：
    python3 style_card.py --genre 婆媳
    python3 style_card.py --list
    python3 style_card.py --genre 古言 --json
"""
import argparse, json, os, sys, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = os.path.join(HERE, '..', 'data', 'style_cards.json')


def fmt_pct(items):
    return '、'.join('%s(%d)' % (w, c) for w, c in items)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--genre')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--data', default=DEFAULT)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    if not os.path.exists(a.data):
        print('缺少 %s' % a.data, file=sys.stderr); sys.exit(2)
    D = json.load(open(a.data, encoding='utf-8'))
    G = D['genres']
    if a.list or not a.genre:
        print('可用题材（样本量）：')
        for g, v in sorted(G.items(), key=lambda x: -x[1]['n']):
            print('  %-6s n=%-4d 段均中位 %.1f  对白中位 %.2f  字数中位 %d' % (
                g, v['n'], v['rhythm']['avg_para'][1], v['rhythm']['dlg_ratio'][1], v['rhythm']['chars_med']))
        print('\n用法：python3 style_card.py --genre 婆媳')
        return
    if a.genre not in G:
        print('没有题材「%s」。可用：%s' % (a.genre, '、'.join(G)), file=sys.stderr)
        sys.exit(2)
    g = G[a.genre]
    r = g['rhythm']
    if a.json:
        print(json.dumps(g, ensure_ascii=False, indent=2))
        return
    print('=' * 58)
    print('文风基准卡：%s（样本 %d 篇真实商业短故事）' % (a.genre, g['n']))
    print('=' * 58)
    print('\n【节奏】')
    print('  总字数中位 %d ｜ 章数中位 %d ｜ 章均中位 %d' % (r['chars_med'], r['n_ch_med'], r['avg_ch_med']))
    print('  段均 P25/中位/P75 = %s' % ' / '.join(str(x) for x in r['avg_para']))
    print('  对白段比 P25/中位/P75 = %s' % ' / '.join(str(x) for x in r['dlg_ratio']))
    print('  句长中位 %d ｜ 句长 P90 %d ｜ 章末短句率中位 %.2f' % (r['sent_median'], r['sent_p90'], r['short_end_med']))
    print('  首个「明确兑现型」爽点位置中位 %.0f%%（严格口径，n=%s；宽松口径为 %.0f%%，两者不可混用）' % (
        (g.get('first_pay_pos_strict_med') or 0) * 100,
        g.get('first_pay_pos_strict_n', '-'),
        (g['first_pay_pos_med'] or 0) * 100))
    print('\n【标点密度】每千字')
    p = g['punct_per_1k']
    print('  感叹号 %.1f ｜ 问号 %.1f ｜ 省略号 %.1f ｜ 破折号 %.2f' % (
        p['excl'], p['quest'], p['ellipsis'], p['dash']))
    print('  （这是真实商业稿的水平，不是越少越好）')
    print('\n【称谓系统】写前定好，读者靠称谓变化感知关系变化')
    print('  ' + fmt_pct(g['titles']))
    print('\n【常用物件】该题材真实稿里反复出现的物')
    print('  ' + fmt_pct(g['objects']))
    print('\n【钩子形态分布】')
    print('  ' + '、'.join('%s %.0f%%' % (k, v * 100.0 / g['n']) for k, v in g['hook_forms']))
    print('\n【收尾形态】')
    print('  ' + '、'.join('%s %d 篇' % (k, v) for k, v in g['end_modes']))
    print('\n用法：开写前把本卡抄到草稿顶部；写完用 check_draft.py 核对节奏项，')
    print('      用 check_ai_tells.py 核对标点与套话项。')


if __name__ == '__main__':
    try:
        main()
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        sys.exit(0)
