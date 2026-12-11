#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""短篇交付契约检查：把「设定表 + 节拍表」承诺的东西，和正文实际写出来的东西对账。

用法：
    python3 check_contract.py draft.txt --contract 设定表.md --beats 节拍表.md
    python3 check_contract.py draft.txt --contract 设定表.md --genre 婆媳
    python3 check_contract.py draft.txt --contract 设定表.md --json

检查项（每项都有明确的语料/经验依据）：
    字数区间      设定表声明 vs 正文实际
    平台版式      章节标记与引号（按目标平台）
    付费卡点位置  正文里首个明确兑现型爽点的全文位置，应落在 32%~44%
    爽点双要素    每个爽点章附近应有「物证」与「一句台词」
    结尾形态      应有完结标记，且不以新闻/判决书/鸡汤收尾
    元语言        叙述正文不得出现
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CHAP = re.compile(r'^\s*(#{1,3}\s*)?(第\s*[0-9一二三四五六七八九十百千]+\s*[章节]|\d{1,3}\s*[.、]?|###\s*\d+)\s*$')
Q = set('“”「」『』"')
PAY_STRONG = re.compile(r'(打脸|翻车|真相大白|认出|掉马|暴露身份|反杀|净身出户|被开除|被辞退|判决|坐牢|被查|冻结|赔了|跪下|哭着求|服软|后悔莫及|追悔|悔疯|当场|众人面前)')
PHYSICAL = re.compile(r'(账本|房产证|录音笔|录音|监控|日记|流水|发票|合同|协议|证据|照片|玉佩|戒指|项链|钥匙|存折|银行卡|红包|请柬|病历|通知书|机票|户口本|身份证|遗嘱|借条|欠条|礼金|账单|缴费单|截图|工牌|名片|快递单)')
END_NEWS = re.compile(r'(新闻|报道|媒体|记者|刊登|头条|法院宣判|被判处|锒铛入狱)')
END_SOUL = re.compile(r'(这一刻.{0,6}(终于|才)|从此以后|一切.{0,6}都结束了|新的(篇章|旅程|人生)|命运.{0,6}齿轮|这就是.{1,10}意义)')
META = re.compile(r'(本章|上一章|这一章|下一章|前文|后文|伏笔|细纲|大纲)')
MARK = re.compile(r'^\s*[-—~【\[（(《\s]*(全文完结|全文完|全书完|本卷完|完结|完|END)')

PLATFORM_FORMAT = {
    '知乎盐言': {'quotes': '「」', 'mark': 'numdot'},
    '番茄': {'quotes': '“”', 'mark': 'hashch'},
    '七猫': {'quotes': '“”', 'mark': 'hashch'},
    '黑岩': {'quotes': '“”', 'mark': 'hashch'},
    '点众': {'quotes': '“”', 'mark': 'hashdot'},
    '小程序': {'quotes': '“”', 'mark': 'hashdot'},
    '未定': {'quotes': '“”', 'mark': 'numdot'},
}


def read(path):
    raw = open(path, 'rb').read()
    for enc in ('utf-8', 'gb18030', 'gbk'):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode('utf-8', errors='replace')


def parse_contract(text):
    """从设定表里抽取 key: value 行。"""
    c = {}
    for line in text.split('\n'):
        line = line.strip()
        if line.startswith('- ') and '：' in line:
            k, v = line[2:].split('：', 1)
            c[k.strip()] = v.strip()
        elif '：' in line and line.startswith('#'):
            k, v = line.lstrip('# ').split('：', 1)
            c[k.strip()] = v.strip()
    return c


def parse_range(v):
    m = re.findall(r'(\d{3,6})', v or '')
    if len(m) >= 2:
        return int(m[0]), int(m[1])
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('draft')
    ap.add_argument('--contract')
    ap.add_argument('--beats')
    ap.add_argument('--genre')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    text = read(a.draft)
    lines = [l.strip() for l in text.replace('\r\n', '\n').split('\n')]
    body = [l for l in lines if l and not CHAP.match(l)]
    han = ''.join(c for c in text if '\u4e00' <= c <= '\u9fff')
    contract = parse_contract(read(a.contract)) if a.contract else {}
    platform = contract.get('目标平台', '未定')
    checks, hard = [], 0

    def add(level, name, detail):
        nonlocal hard
        checks.append(dict(level=level, name=name, detail=detail))
        if level == '必须改':
            hard += 1

    # 1) 字数
    lo, hi = parse_range(contract.get('目标字数', ''))
    if lo and hi:
        ok = lo <= len(han) <= hi
        add('通过' if ok else '必须改', '字数区间',
            '实际 %d 字，约定 %d-%d 字' % (len(han), lo, hi))
    elif contract:
        add('提示', '字数区间', '设定表未填目标字数')

    # 2) 章节标记与引号
    fmt = PLATFORM_FORMAT.get(platform, PLATFORM_FORMAT['未定'])
    marks = [l for l in lines if CHAP.match(l)]
    if marks:
        if fmt['mark'] == 'numdot' and not all(re.match(r'^\s*\d{1,3}\s*[.、]?\s*$', m) for m in marks):
            add('建议改', '章节标记格式', '平台「%s」主流是「1.」独占一行，样例：%s' % (platform, marks[0][:16]))
        else:
            add('通过', '章节标记格式', '共 %d 个标记' % len(marks))
    else:
        add('提示', '章节标记', '无分章标记（语料里 28% 的篇目整篇不分章）')

    # 3) 引号
    half = text.count('"')
    if half:
        add('必须改', '引号规范', '半角双引号 %d 个，平台「%s」应用 %s' % (half, platform, fmt['quotes']))
    else:
        add('通过', '引号规范', '无半角双引号')

    # 4) 付费卡点位置（严格兑现口径）
    chs, cur = [], []
    for l in lines:
        if CHAP.match(l):
            if cur:
                chs.append(cur)
            cur = []
        else:
            cur.append(l)
    if cur:
        chs.append(cur)
    chs = [c for c in chs if c]
    if len(chs) >= 3:
        total = sum(len(''.join(x for x in c if '\u4e00' <= x <= '\u9fff')) for c in chs)
        first = None
        for i, c in enumerate(chs):
            if PAY_STRONG.search('\n'.join(c)):
                cum = sum(len(''.join(x for x in cc if '\u4e00' <= x <= '\u9fff'))
                          for cc in chs[:i + 1])
                first = cum / max(1, total)
                break
        if first is None:
            add('建议改', '付费卡点', '全文没有检出明确兑现型爽点（打脸/判决/认出/反杀…）')
        else:
            ok = 0.32 <= first <= 0.44
            add('通过' if ok else '建议改', '付费卡点位置',
                '首个明确兑现型爽点落在全文 %.1f%%，约定区间 32%%-44%%' % (first * 100))
    else:
        add('提示', '付费卡点', '章节少于 3 节，无法计算位置')

    # 5) 爽点双要素
    pay_idx = [i for i, c in enumerate(chs) if PAY_STRONG.search('\n'.join(c))]
    if pay_idx:
        missing = []
        for i in pay_idx:
            seg = '\n'.join(chs[i])
            has_obj = bool(PHYSICAL.search(seg))
            has_dlg = any(ch in Q for ch in seg)
            if not (has_obj and has_dlg):
                missing.append('第%d节（物证%s / 台词%s）' % (i + 1,
                                 '有' if has_obj else '无', '有' if has_dlg else '无'))
        if missing:
            add('必须修' if False else '建议改', '爽点双要素',
                '物证 + 一句台词 未同时满足：%s' % '；'.join(missing[:5]))
        else:
            add('通过', '爽点双要素', '%d 个爽点章全部具备' % len(pay_idx))

    # 6) 结尾
    tail = '\n'.join(lines[-25:])
    if MARK.match(lines[-1]) or any(MARK.match(l) for l in reversed(lines[-8:])):
        add('通过', '完结标记', '结尾有显式完结标记（语料 70.4% 的篇目如此）')
    else:
        add('建议改', '完结标记', '结尾没有完结标记')
    if END_SOUL.search(tail):
        add('必须改', '结尾形态', '结尾是升华/鸡汤腔（语料仅 0.4%% 如此）')
    elif END_NEWS.search(tail):
        add('建议改', '结尾形态', '结尾用新闻/判决书交代结局（语料 8.6%% 如此）')
    else:
        add('通过', '结尾形态', '结尾以具体画面收束')

    # 7) 元语言
    metas = [l for l in body if META.search(l)]
    if metas:
        add('必须改', '元语言', '叙述正文出现元语言 %d 处：%s' % (len(metas), metas[0][:30]))
    else:
        add('通过', '元语言', '叙述正文干净')

    out = dict(draft=a.draft, platform=platform, chars=len(han),
               hard=hard, checks=checks,
               verdict='不通过' if hard else '通过')
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return
    print('=' * 60)
    print('交付契约检查：%s' % a.draft)
    print('平台：%s ｜ 实际 %d 字' % (platform, len(han)))
    print('结论：%s（必须改 %d 项）' % (out['verdict'], hard))
    print('=' * 60)
    for c in checks:
        print('  [%s] %s：%s' % (c['level'], c['name'], c['detail']))


if __name__ == '__main__':
    try:
        main()
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        sys.exit(0)
