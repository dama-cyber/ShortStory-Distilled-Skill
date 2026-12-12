#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""短篇红线检查：出版/投稿前必须过的一关。

阈值全部来自 557 篇真实商业竖屏短故事实测（见 references/短篇商业化参数.md）：
    元语言残留   语料 2.9% 篇目命中  → 硬错
    半角双引号   语料 3.8% 篇目命中  → 硬错
    升华式收尾   语料 0.4% 篇目命中  → 硬错
    巧合收尾     语料 0.9% 篇目命中  → 警告
    新闻/判决书交代结局 语料 8.6% 篇目命中 → 警告
    AI 套名      语料 7.2% 篇目命中  → 仅提示（真实短篇也在用，不必回避）
    分章标记     语料 76.9% 篇目有，且多为「1.」独占一行

用法：
    python3 check_redlines.py draft.txt
    python3 check_redlines.py draft.txt --json
"""
import argparse, json, re, sys, unicodedata

HARD_META = [
    ('元语言：本章/上一章/下一章', r'(本章|上一章|这一章|下一章|上章|下章)'),
    ('元语言：前文/后文', r'(前文|后文)'),
    ('元语言：伏笔/细纲/大纲/读者', r'(伏笔|细纲|大纲|读者)'),
]
META_SAFE_CTX = r'(主角|反派|男主|女主|读者群)'

PLACEHOLDER = [
    ('占位符/未完成标记', r'(TODO|FIXME|待补充|此处待填|占位符|未完待续|待写|\(略\)|（略）)'),
    ('括号省略', r'[（(][^）)]{0,10}(?:省略|略去|略过|下略)[^）)]{0,6}[）)]'),
    ('AI 自指', r'作为一个(AI|人工智能|大语言模型|智能助手|聊天助手|语言模型)'),
    ('生成拒绝语', r'我(无法|不能)(继续(写|创作|生成)|创作|续写|完成(这个|本)?章)'),
    ('乱码字符', r'�'),
]

END_NEWS = re.compile(r'(新闻|报道|媒体|记者|刊登|头条|法院宣判|被判处|锒铛入狱|因.{1,8}罪被)')
END_SOUL = re.compile(r'(这一刻.{0,6}(终于|才)|从此以后|一切.{0,6}都结束了|新的(篇章|旅程|人生)|命运.{0,6}齿轮|这就是.{1,10}意义)')
COINCIDE = re.compile(r'(恰巧|正好那天|偏偏那天|就在这时|同一时间)')
AI_NAMES = ['陆砚深', '林晚', '顾沉舟', '陆珩', '沈聿', '苏晚', '江予', '温以宁',
            '霍沉', '谢辞', '裴景', '楚言', '傅斯年', '宋知意', '厉沉川']
CHAPMARK = re.compile(r'^\s*(#{1,3}\s*)?(第\s*[0-9一二三四五六七八九十百千]+\s*[章节]|\d{1,3}\s*[.、]?|###\s*\d+)\s*$')
QUOTE_CHARS = '“”「」『』'


def norm(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('draft')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    raw = open(a.draft, 'rb').read()
    text = None
    for enc in ('utf-8', 'gb18030', 'gbk'):
        try:
            text = raw.decode(enc); break
        except Exception:
            continue
    if text is None:
        text = raw.decode('utf-8', errors='replace')
    lines = text.split('\n')
    body_lines = [l for l in lines if l.strip() and not CHAPMARK.match(l.strip())]
    body = '\n'.join(body_lines)
    tail = '\n'.join(lines[-25:])
    findings = []

    def add(level, kind, msg, where=None):
        findings.append(dict(level=level, kind=kind, message=msg, where=where))

    for name, pat in HARD_META:
        for i, l in enumerate(body_lines, 1):
            for m in re.finditer(pat, l):
                ctx = l[max(0, m.start() - 14):m.end() + 14]
                if re.search(META_SAFE_CTX, l[max(0, m.start() - 3):m.end() + 3]):
                    continue
                add('必须改', name, '叙述正文里出现元语言，读者会出戏：…%s…' % ctx.strip(),
                    '第%d行' % i)
    for name, pat in PLACEHOLDER:
        for i, l in enumerate(lines, 1):
            if re.search(pat, l):
                add('必须改', name, l.strip()[:40], '第%d行' % i)
    for i, l in enumerate(lines, 1):
        if '"' in l or "'" in l:
            add('必须改', '半角引号', l.strip()[:40], '第%d行' % i)
    # markdown 排版残留（F 阶段新增）：正文稿里出现 **强调**、# 标题、> 引用、- 列表、表格线，
    # 是从 markdown 稿直接复制过来没清干净，读者端会原样显示符号。
    for i, l in enumerate(lines, 1):
        s = l.strip()
        if not s:
            continue
        if re.search(r'\*\*[^*]+\*\*|__[^_]+__', s):
            add('必须改', 'markdown 强调残留', '正文里出现 **加粗** 标记：%s' % s[:36], '第%d行' % i)
        elif re.match(r'^#{1,6}\s+\S', s) and not CHAPMARK.match(s):
            add('必须改', 'markdown 标题残留', '正文里出现 # 标题行：%s' % s[:36], '第%d行' % i)
        elif re.match(r'^>\s+\S', s):
            add('必须改', 'markdown 引用残留', '正文里出现 > 引用行：%s' % s[:36], '第%d行' % i)
        elif re.match(r'^[-*+]\s+\S', s):
            add('必须改', 'markdown 列表残留', '正文里出现 - 列表行：%s' % s[:36], '第%d行' % i)
        elif s.count('|') >= 2 and re.match(r'^\|?[^|]*\|', s):
            add('必须改', 'markdown 表格残留', '正文里出现表格行：%s' % s[:36], '第%d行' % i)
    if END_SOUL.search(tail):
        add('必须改', '升华式收尾', '结尾是总结/鸡汤腔，语料里只有 0.4% 的真实短篇这么收',
            '结尾段')
    if END_NEWS.search(tail):
        add('建议改', '新闻/判决书交代结局', '语料里 8.6% 的真实短篇这么收，属少数派写法',
            '结尾段')
    if COINCIDE.search(tail):
        add('建议改', '巧合收尾', '语料里只有 0.9% 的真实短篇用巧合收尾', '结尾段')
    hits = [n for n in AI_NAMES if n in body]
    if hits:
        add('提示', '常见套名', '出现 ' + '、'.join(hits) +
            '（真实短篇语料里 7.2% 的篇目也用这类名字，不算硬伤，但换一组更有辨识度）')
    chapmarks = [l for l in lines if CHAPMARK.match(l.strip())]
    if not chapmarks:
        add('提示', '无分章标记', '语料里 76.9% 的篇目有分章标记（多为「1.」独占一行）；'
            '整篇不分章也可以，但要确认平台版式要求')
    else:
        bad = [l for l in chapmarks if not re.match(r'^\s*(\d{1,3}\s*[.、]?|#{1,3}\s*第\s*[0-9一二三四五六七八九十百千]+\s*章)\s*$', l.strip())]
        if bad:
            add('建议改', '分章标记格式', '语料里主流是「1.」「2.」独占一行；异常样例：%s' % bad[0].strip()[:20])
    multi = [l for l in body_lines if l.count('“') + l.count('「') >= 2]
    if multi:
        add('建议改', '一段多句台词', '语料里含 2 个以上引号对的段落只占 1.8%%，且都是词组'
            '而非连排台词：%s' % multi[0].strip()[:36])
    # 相邻重复段
    seq = [norm(l) for l in body_lines if len(norm(l)) >= 8]
    for i in range(len(seq) - 1):
        if seq[i] == seq[i + 1]:
            add('建议改', '相邻重复段', '连续两段内容相同：%s' % seq[i][:26])
            break
        if len(seq[i]) >= 12 and seq[i] in seq[i + 1]:
            add('建议改', '相邻重复段', '后一段包含前一段内容：%s' % seq[i][:26])
            break

    hard = [f for f in findings if f['level'] == '必须改']
    warn = [f for f in findings if f['level'] == '建议改']
    info = [f for f in findings if f['level'] == '提示']
    out = dict(draft=a.draft, hard=hard, warn=warn, info=info,
               verdict='不通过' if hard else ('建议修改' if warn else '通过'))
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return
    print('=' * 60)
    print('短篇红线检查：%s' % a.draft)
    print('结论：%s（必须改 %d，建议改 %d，提示 %d）' % (out['verdict'], len(hard), len(warn), len(info)))
    print('=' * 60)
    for level, group in (('必须改', hard), ('建议改', warn), ('提示', info)):
        if not group:
            continue
        print('\n【%s】%d 项' % (level, len(group)))
        for f in group:
            print('  - [%s] %s' % (f['kind'], f['message']))
            if f['where']:
                print('      %s' % f['where'])
    if not findings:
        print('\n未发现红线问题。')


if __name__ == '__main__':
    try:
        main()
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        sys.exit(0)
