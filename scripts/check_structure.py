#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""结构闸门：把 D4 阶段 116 篇实读的结论中「能可靠机器判定」的那部分做成检查项。

已实现的检查项（实测可靠）：
  (1) 结尾收束：末句长度 + 收束标点
      阈值来自 723 篇真人商业短故事实测——末句长度 P50=15 / P90=31 / P95=40；
      68% 以句号收；82% 在 25 字内；「>40 字且不以句号收」仅占 1.5%。
      D4 实读 116/116 篇的结尾由一个短句或一个物件动作收束。

**未实现**（实测词表法无区分度，不做假检查）：
  · 开头三要素（身份 + 反常动作 + 具体代价）——真人口腔中「反常标记词」只出现 4%、
    首段含动作动词只 17%，词表法无法判定；只报告形式特征供人工判断。
  · 撤服务动作 / 物件链回收——见 references/工具校准记录.md 第九节。

用法：
    python3 check_structure.py draft.txt
    python3 check_structure.py draft.txt --json
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from loader import read_text
from corpus_io import clean

NL = chr(10)

# 完结标记 / 水印 / 作者署名行——不是正文，跳过
MARK = re.compile(r'(全文完|全书完|本卷完|完结|已完结|^完|^END|番外.*完|^—|^——|作者署名|作者[:：]|'
                  r'^公[+/]众|公众号|淘宝|红包到手|^《完》|^【完|^（完|^-完|^\d+\s*$|^作者|文/|'
                  r'本书|本书由|更多资源|请加入|加入书架|推荐票|章节报错|手机版|txt下载|记住本书|'
                  r'看书请记得|微信公众号|微信号|详情请咨询|请加入上家)')

# 章节标记行（纯数字序号 / 第N章 / 【标题】）
CHAPTER_LINE = re.compile(r'^(\d{1,3}[.、]?|第\s*[0-9一二三四五六七八九十百千]+\s*[章节節]|【[^】]{1,20}】|#{1,3}\s*)$')

# 身份线索（用于报告，不用于判定）
IDENT = re.compile(r'(我|她|他|我们|他们|女人|男人|妻子|丈夫|婆婆|妈妈|母亲|爸爸|父亲|女儿|儿子|姐姐|妹妹|哥哥|弟弟|老板|经理|总监|总裁|老师|医生|护士|律师|会计|助理|实习生|同事|闺蜜|室友|前任|未婚妻|未婚夫|皇后|公主|将军|王爷|世子|陛下|夫人|小姐|少爷)')

# 具体代价：数字 + 量词，或任意数字（用于报告）
NUMBER = re.compile(r'([0-9０-９一二三四五六七八九十百千万亿两]+[ ]*(万|块|元|万元|亿|岁|年|个|次|米|斤|两|刀|成))')
AMOUNT = re.compile(r'[0-9０-９]')

# 结尾判定阈值（来自 723 篇真人商业短故事实测）
END_LEN_HARD = 60     # 末句长度「必须改」上限（真人触发率 0.3%，离群）
END_LEN_SOFT = 36     # 末句长度「建议改」上限（真人触发率 5.0%）


def prose_tail(lines):
    """取真正的最后一句正文（跳过完结标记、水印、作者署名行）。"""
    buf = []
    for l in reversed(lines):
        s = l.strip()
        if not s:
            continue
        if MARK.search(s):
            continue
        if s in ('…', '—', '-', '□', '\u00a0', '&nbsp;'):
            continue
        if re.fullmatch(r'[\s\u00a0&#\w]{0,12}', s):
            continue
        buf.append(s)
        if len(buf) >= 2:
            break
    if not buf:
        return ''
    txt = NL.join(reversed(buf))
    sents = [s.strip() for s in re.split(r'(?<=[。！？…”」』])', txt) if s.strip()]
    return sents[-1] if sents else ''


def head_lines(lines, n=12):
    out = []
    for l in lines:
        s = l.strip()
        if not s:
            continue
        if MARK.search(s) or CHAPTER_LINE.match(s):
            continue
        out.append(s)
        if len(out) >= n:
            break
    return out


def analyze(path):
    raw, enc = read_text(path)
    lines = clean(raw)
    if not lines:
        return dict(error='清洗后为空')
    head = head_lines(lines)
    head3 = NL.join(head[:3])
    tail = prose_tail(lines)
    first = head[0] if head else ''

    has_ident = bool(IDENT.search(head3))
    has_number = bool(NUMBER.search(head3)) or bool(AMOUNT.search(head3))
    first_len = len(first)
    tail_len = len(tail)
    tail_dot = tail.endswith('。')
    tail_quote = bool(re.search(r'[”」』]', tail))

    issues = []
    warns = []

    # 结尾判定（唯一可靠的结构项）
    if tail_len > END_LEN_HARD:
        issues.append('末句 %d 字，超过真人语料离群线（%d 字，723 篇里仅 0.3%% 超过）——D4 实读 116/116 篇的结尾由一个短句或一个物件动作收束' % (tail_len, END_LEN_HARD))
    elif tail_len > END_LEN_SOFT:
        warns.append('末句 %d 字偏长（真人语料 P90 = 30 字）' % tail_len)
    if tail and not tail_dot and not tail.endswith('”') and not tail.endswith('」') and not tail.endswith('！') and not tail.endswith('？'):
        warns.append('末句不以句号/引号收束（语料中 93% 以句号或引号收，但也有 6.6% 不是——属风格选择）')
    if tail and tail_len > 25 and re.search(r'(从此以后|余生|一生|命运|时光|岁月|新的篇章)', tail):
        warns.append('末句是总结升华式收束——D4 实读：结尾应落在物件动作上，不是情绪宣言')

    # 开头：只报形式特征，不判定
    if first_len > 60:
        warns.append('开头首段 %d 字偏长（语料首段 P75 = 35 字），读者在第一屏可能没进入冲突' % first_len)

    return dict(draft=path, n_lines=len(lines),
                head_first=first, head_len=first_len,
                head_has_ident=has_ident, head_has_number=has_number,
                tail=tail, tail_len=tail_len, tail_dot=tail_dot,
                tail_quote=tail_quote,
                must_fix=issues, suggest=warns,
                verdict='必须改' if issues else ('建议改' if warns else '通过'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('draft')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    d = analyze(a.draft)
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=2))
        return
    print('=' * 62)
    print('结构闸门：%s' % a.draft)
    print('结论：%s（必须改 %d 项，建议改 %d 项）' % (d['verdict'], len(d['must_fix']), len(d['suggest'])))
    print('=' * 62)
    if d['must_fix']:
        print(chr(10) + '【必须改】%d 项' % len(d['must_fix']))
        for x in d['must_fix']:
            print('  - %s' % x)
    if d['suggest']:
        print(chr(10) + '【建议改】%d 项' % len(d['suggest']))
        for x in d['suggest']:
            print('  - %s' % x)
    print(chr(10) + '【开头首段】%d 字（形式参考，不作判定）' % d['head_len'])
    print('  %s' % d['head_first'][:60])
    print('  前 3 段：含身份 %s ｜ 含具体代价 %s' % ('有' if d['head_has_ident'] else '缺', '有' if d['head_has_number'] else '缺'))
    print(chr(10) + '【末句】%d 字' % d['tail_len'])
    print('  %s' % d['tail'][:60])
    print('  以句号收 %s ｜ 含对白引号 %s' % ('是' if d['tail_dot'] else '否',
          '是' if d['tail_quote'] else '否'))
    print(chr(10) + '说明：判据来自 D4 阶段 116 篇实读（references/深读补充发现D4.md），')
    print('     阈值来自 723 篇真人商业短故事实测。')


if __name__ == '__main__':
    try:
        main()
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        sys.exit(0)