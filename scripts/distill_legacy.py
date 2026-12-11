#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第二批（老论坛连载）语料的筛查与异体裁蒸馏。

与主语料严格分离：
  A 档：内容合规且可做写法拆解 -> 生成完整蒸馏卡
  B 档：内容受限（情色/性描写） -> 只做参数统计，不做写法拆解
  C 档：违规或无分析价值（涉未成年/乱伦/性虐/论坛元信息） -> 整篇排除
输出不并入 data/cards.jsonl，不参与主基线的任何统计。
"""
import sys, os, re, json, glob, statistics as st
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from corpus_io_legacy import clean, read_text
from distill_corpus import (GENRES, FN, HOOK_FORM, PAY, ABUSE, MARK_LINE, END_MODE,
                            MEASURE, OBJECTS, classify_genre, sents, title_form)

# ---- 三档判定（人工阅读 + 关键词抽查后确定） ---------------------------
TIER_A = [
    '他说他恨我（如果你哭，我也会跟着流泪之第一辑）～陶金梦',
    '太子传',
    '苏小二BY小花花',
    '“阴”盛“阳”衰',
    '千军戏by焰剑',
]
TIER_B = [
    '他与那女孩（全）作者：刀柴',
    '王的男人(原著)',
    '女警花关莹_【作者：哈哈呵呵哦】【上】',
    'KB案件纪实——医院kb绑架案【完结】作者：siwamahua（丝袜马华）',
    '爱与欲（01－02） - powered by Discuz!',
]
TIER_MAIN = ['替全楼交十年公摊，我取消拆迁']
TIER_C = [
    '未成年之欲', '气质高雅的大学教师妈妈（1-3）',
    '前世今生之妈妈王可儿（01）【作者：比】',
    '爱脸红的岳母（02）【作者：绝非韩寒】', '爱脸红的岳母（04）【作者：绝非韩寒】',
    '爱脸红的岳母（06）【作者：绝非韩寒】', '爱脸红的岳母（11）【作者：绝非韩寒】',
    '爱脸红的岳母（13）【作者：绝非韩寒】',
    '爱的伊甸园（爱的豹豹特典）', '特典 小狼回娘家',
    '往日', '暧昧朋友【24P】【作者：不详】【完】',
    '跆拳道女孩的调教（01）【作者：meizhizuxia】',
    '跆拳道女孩的调教（02）【作者：meizhizuxia】',
    '跆拳道女孩的调教（03）【作者：meizhizuxia】',
    '女白领的天体生活（18） 作者：fiona6699',
    '女白领的天体生活（19）【作者：fiona6699】',
    'Ｂ区警察分局日记（01）【作者：zjzhujs】',
    '王小龙的复仇之徐浩美母的沦', '碎肉', '千树万树梨花开',
]
C_REASON = {
    '王小龙的复仇之徐浩美母的沦': '情色、乱伦暗示',
    '千树万树梨花开': '含强暴情节描写',
    '未成年之欲': '涉未成年人的性描写',
    '气质高雅的大学教师妈妈（1-3）': '涉未成年人的性描写、乱伦题材',
    '前世今生之妈妈王可儿（01）【作者：比】': '乱伦/性描写',
    '爱的伊甸园（爱的豹豹特典）': '兽化性描写、涉未成年暗示',
    '特典 小狼回娘家': '兽化性描写',
    '往日': '含 H 性描写',
    '暧昧朋友【24P】【作者：不详】【完】': '情色',
    '王小龙的复仇之徐浩美母的沦': '情色、乱伦暗示',
    '碎肉': '性虐待与性描写',
    'KB案件纪实——医院kb绑架案【完结】作者：siwamahua（丝袜马华）': '情色',
    '女白领的天体生活（18） 作者：fiona6699': '情色',
    '女白领的天体生活（19）【作者：fiona6699】': '情色',
    '跆拳道女孩的调教（01）【作者：meizhizuxia】': '性虐待调教题材',
    '跆拳道女孩的调教（02）【作者：meizhizuxia】': '性虐待调教题材',
    '跆拳道女孩的调教（03）【作者：meizhizuxia】': '性虐待调教题材',
    '爱与欲（01－02） - powered by Discuz!': '论坛元信息帖，无正文分析价值',
    'Ｂ区警察分局日记（01）【作者：zjzhujs】': '涉未成年性场景',
}
for _k in ['爱脸红的岳母（02）【作者：绝非韩寒】', '爱脸红的岳母（04）【作者：绝非韩寒】',
           '爱脸红的岳母（06）【作者：绝非韩寒】', '爱脸红的岳母（11）【作者：绝非韩寒】',
           '爱脸红的岳母（13）【作者：绝非韩寒】']:
    C_REASON[_k] = '乱伦题材 + 性描写'

# 老论坛章节标记
CHAP_LEGACY = re.compile(
    r'^(第[一二三四五六七八九十百千零〇\d]+[章卷回节篇集]'
    r'|[（(][一二三四五六七八九十百零〇\d]+[）)]'
    r'|[壹贰叁肆伍陆柒捌玖拾佰仟]{1,4}[、.．]?\s*$'
    r'|\d{1,3}[.、]\s*$'
    r'|【.+?】$)')


def split_chapters(lines):
    chs, cur = [], []
    for l in lines:
        if CHAP_LEGACY.match(l.strip()) and len(l) < 24:
            if cur:
                chs.append(cur)
            cur = [l]
        else:
            cur.append(l)
    if cur:
        chs.append(cur)
    return [c for c in chs if len(c) > 1]


def distill(name, lines):
    chs = split_chapters(lines)
    prose = [p for c in chs for p in c]
    full = '\n'.join(prose)
    chars = sum(len(p) for p in prose)
    ss = sents(full)
    slen = sorted(len(s) for s in ss) or [0]
    dlg_p = sum(1 for p in prose if any(c in '“”「」『』' for c in p))
    ends = [c[-1] for c in chs[1:] if c]
    short_ends = sum(1 for e in ends if len(e) <= 25)

    hook_sents = ss[:5]
    hook_tags = []
    for s in hook_sents:
        hits = [lab for lab, pat in FN if lab != '场景白描' and re.search(pat, s)]
        hook_tags.append(hits if hits else ['场景白描'])
    tagset = set(t for ts in hook_tags for t in ts)
    hook_form, best = '场景白描', 0
    for form, need in HOOK_FORM:
        n = sum(1 for x in need if x in tagset)
        if n > best:
            best, hook_form = n, form

    chapter_rows = []
    for i, c in enumerate(chs):
        body = '\n'.join(c)
        tags = []
        if i == 0:
            tags.append('钩子')
        if re.search(PAY, body):
            tags.append('爽点')
        if re.search(ABUSE, body):
            tags.append('虐点')
        if i == len(chs) - 1:
            tags.append('收尾')
        chapter_rows.append(dict(no=i + 1, chars=sum(len(p) for p in c), paras=len(c),
                                  first=(c[0][:36] if c else ''), last=(c[-1][:40] if c else ''),
                                  last_len=len(c[-1]) if c else 0, tags=tags))

    measures = []
    for lab, pat in MEASURE:
        hits = re.findall(pat, full)
        if hits:
            measures.append((lab, len(hits), str(hits[0])[:18]))
    measures.sort(key=lambda x: -x[1])
    objc = Counter(re.findall(OBJECTS, full))
    has_mark = any(MARK_LINE.match(l.strip()) for l in prose[-14:])
    substantive = [l for l in prose if not MARK_LINE.match(l.strip())]
    last_line = substantive[-1] if substantive else ''
    end_mode = '其他'
    if has_mark:
        end_mode = '完结标记'
    else:
        for lab, pat in END_MODE:
            if re.search(pat, last_line):
                end_mode = lab
                break
    cn = len(re.findall(r'[一-鿿]', full))
    return dict(name=name, genre=classify_genre(full), title_form=title_form(name),
                chars=chars, cn_chars=cn, punct_ratio=round(1 - cn / max(chars, 1), 3),
                n_ch=len(chs), avg_ch=round(chars / max(len(chs), 1)),
                avg_para=round(chars / max(len(prose), 1), 1),
                dlg_ratio=round(dlg_p / max(len(prose), 1), 3),
                sent_median=st.median(slen), sent_p90=slen[int(len(slen) * 0.9)],
                short_end=round(short_ends / max(len(ends), 1), 3),
                hook_form=hook_form, hook_tags=hook_tags, hook_sents=hook_sents[:5],
                chapters=chapter_rows,
                pay_chapters=[c['no'] for c in chapter_rows if '爽点' in c['tags']],
                abuse_chapters=[c['no'] for c in chapter_rows if '虐点' in c['tags']],
                measures=measures[:4],
                objects=[(o, n) for o, n in objc.most_common(6) if n >= 3],
                end_mode=end_mode, ending=substantive[-3:] if substantive else [])


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else '/workspace/distill/legacy'
    os.makedirs(os.path.join(outdir, 'cards'), exist_ok=True)
    cards, params_b, report = [], [], []
    for f in sorted(glob.glob('/workspace/corpus_new/*.txt')):
        name = os.path.basename(f)[:-4]
        t, enc = read_text(f)
        lines = clean(t)
        if name in TIER_MAIN:
            report.append(dict(name=name, tier='M', reason='与主语料现有篇目内容完全重复（MD5 一致），已在 557 篇基线内', lines=len(lines)))
            continue
        tier = 'A' if name in TIER_A else ('B' if name in TIER_B else 'C')
        if tier == 'C':
            report.append(dict(name=name, tier='C', reason=C_REASON.get(name, '内容违规'), lines=len(lines)))
            continue
        if len(lines) < 40:
            report.append(dict(name=name, tier='C', reason='清洗后正文不足 40 行', lines=len(lines)))
            continue
        d = distill(name, lines)
        d['tier'] = tier
        d['enc'] = enc
        if tier == 'A':
            cards.append(d)
        else:
            params_b.append({k: d[k] for k in ('name', 'genre', 'chars', 'n_ch', 'avg_ch',
                                               'avg_para', 'dlg_ratio', 'sent_median',
                                               'sent_p90', 'short_end', 'hook_form', 'end_mode')})
        report.append(dict(name=name, tier=tier, chars=d['chars'], n_ch=d['n_ch'],
                           avg_para=d['avg_para'], dlg_ratio=d['dlg_ratio'], lines=len(lines)))
    with open(os.path.join(outdir, 'cards_legacy.jsonl'), 'w', encoding='utf-8') as f:
        for d in cards:
            f.write(json.dumps(d, ensure_ascii=False) + '\n')
    json.dump(params_b, open(os.path.join(outdir, 'params_tierB.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    json.dump(report, open(os.path.join(outdir, 'screening.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    for d in cards:
        L = ['# ' + d['name'], '',
             '- 题材：%s ｜ 标题句型：%s ｜ %d 字 / %d 章 / 章均 %d' % (d['genre'], d['title_form'], d['chars'], d['n_ch'], d['avg_ch']),
             '- 段均 %s ｜ 对白段比 %s ｜ 句长中位 %s ｜ 章末短句率 %s' % (d['avg_para'], d['dlg_ratio'], d['sent_median'], d['short_end']),
             '- 钩子形态：%s ｜ 收尾形态：%s' % (d['hook_form'], d['end_mode']),
             '- 度量衡候选：%s' % ('、'.join('%s(%s×%d)' % (m[0], m[2], m[1]) for m in d['measures']) or '未识别'),
             '', '## 开篇五句', '']
        for i, s in enumerate(d['hook_sents']):
            tag = '/'.join(d['hook_tags'][i]) if i < len(d['hook_tags']) else ''
            L.append('%d. **[%s]** %s' % (i + 1, tag, s))
        L += ['', '## 章节骨架', '', '| 章 | 字数 | 段 | 功能 | 首句 | 末句 |', '|---|---|---|---|---|---|']
        for c in d['chapters']:
            L.append('| %d | %d | %d | %s | %s | %s |' % (c['no'], c['chars'], c['paras'], '/'.join(c['tags']) or '-', c['first'], c['last']))
        L += ['', '## 收尾', '']
        for p in d['ending']:
            L.append('> ' + p)
        open(os.path.join(outdir, 'cards', d['name'] + '.md'), 'w', encoding='utf-8').write('\n'.join(L))
    print('A档蒸馏卡:', len(cards), '| B档参数:', len(params_b), '| 报告条目:', len(report))


if __name__ == '__main__':
    main()
