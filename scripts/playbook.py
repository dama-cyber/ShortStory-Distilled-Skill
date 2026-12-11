#!/usr/bin/env python3
"""流派打法卡输出：把 data/genre_playbooks.json 打成可打印的打法卡。

用法:
  python3 playbook.py                # 列出全部 14 个流派
  python3 playbook.py 追妻           # 输出最匹配的流派打法卡
  python3 playbook.py 追妻 --md      # 输出 markdown（可直接贴进文档）
"""
import os, sys, json, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', 'data', 'genre_playbooks.json')


def load():
    with open(DATA, encoding='utf-8') as f:
        return json.load(f)


def build_alias(pb):
    m = {}
    for g, e in pb.items():
        m[g] = g
        for a in e.get('aliases', []):
            m.setdefault(a, g)
    return m


def find(pb, key):
    key = key.strip()
    if key in pb:
        return key
    m = build_alias(pb)
    if key in m:
        return m[key]
    for g in pb:
        if key and key in g:
            return g
    return None


def card(e):
    g = e['genre']
    L = []
    a = L.append
    a('== %s ==' % g)
    a('平台: %s' % e.get('platforms', ''))
    a('别名: %s' % '、'.join(e.get('aliases', [])))
    a('')
    a('【主线走法】选一条，不混用')
    for i, x in enumerate(e.get('main_lines', []), 1):
        a('  %d. %s' % (i, x))
    a('')
    a('【可换花样】')
    for x in e.get('variations', []):
        a('  - %s' % x)
    a('')
    a('【开场】%s' % e.get('opening', ''))
    a('')
    a('【五段节拍】')
    for b in e.get('beats', []):
        a('  %s (%s) %s' % (b.get('seg'), b.get('range'), b.get('task')))
    m = e.get('measured') or {}
    fp = m.get('first_pay_med')
    if fp is not None:
        a('  实测首个明确兑现型爽点位置中位: %s%% (n=%s)' % (round(fp * 100, 1), m.get('first_pay_n')))
    a('')
    a('【导语套路】')
    for x in e.get('hook_patterns', []):
        a('  - %s' % x)
    a('')
    a('【桥段链】')
    for x in e.get('bridge_chain', []):
        a('  - %s' % x)
    a('')
    a('【付费卡点】')
    for x in e.get('paywall_points', []):
        a('  - %s' % x)
    a('')
    a('【毒点】写完逐条排查')
    for x in e.get('toxic_points', []):
        a('  - %s' % x)
    a('')
    ch = e.get('characters', {})
    if ch:
        a('【人物】')
        for k, label in [('protagonist', '主角'), ('antagonist', '反派'), ('voice', '口吻')]:
            if ch.get(k):
                a('  %s: %s' % (label, ch[k]))
        a('')
    a('【正文技巧】')
    for x in e.get('techniques', []):
        a('  - %s' % x)
    a('')
    if m:
        a('【实测参数】n=%s 字数中位=%s 章数=%s 段均=%s 对白率=%s 句长=%s 章末短句率=%s'
          % (m.get('n'), m.get('chars_med'), m.get('n_ch_med'), m.get('avg_para'),
             m.get('dlg'), m.get('sent'), m.get('short_end')))
        hf = m.get('hook_forms') or {}
        if hf:
            a('  钩子形态: ' + '、'.join('%s %s%%' % (k, round(v * 100, 1)) for k, v in sorted(hf.items(), key=lambda x: -x[1])))
        ob = m.get('objects') or []
        if ob:
            a('  核心道具: ' + '、'.join(ob))
        a('')
    a('【可迁移规律】')
    for x in e.get('lessons', []):
        a('  - %s' % x)
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('genre', nargs='?', help='流派名或别名（支持模糊匹配）')
    ap.add_argument('--md', action='store_true', help='输出 markdown')
    ap.add_argument('--list', action='store_true', help='只列出流派')
    args = ap.parse_args()
    pb = load()
    if args.list or not args.genre:
        for g, e in pb.items():
            m = e.get('measured') or {}
            fp = m.get('first_pay_med')
            print('%-12s n=%-4s 字数=%-6s 首爽点=%s' % (
                g, m.get('n', '-'), m.get('chars_med', '-'),
                '-' if fp is None else str(round(fp * 100, 1)) + '%'))
        return
    g = find(pb, args.genre)
    if not g:
        print('未匹配到流派。可用：' + '、'.join(pb.keys()))
        sys.exit(1)
    if args.md:
        e = pb[g]
        print('## %s' % g)
        print('')
        print(card(e))
    else:
        print(card(pb[g]))


if __name__ == '__main__':
    main()
