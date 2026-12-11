#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 味自检：把草稿与「真实商业短故事」的 AI 味基线逐项对比。

规则表：data/ai_tells_rules.json（54 项，来自 SlopLint / story-deslop /
        oh-story-claudecode 的 check-ai-patterns.js / 短篇商业稿专有特征）
基线表：data/ai_tells_baseline.json（557 篇真实竖屏付费短故事实测分位数）

用法：
    python3 check_ai_tells.py draft.txt
    python3 check_ai_tells.py draft.txt --json
    python3 check_ai_tells.py draft.txt --rules ../data/ai_tells_rules.json

判定：
    强信号  基线零命中占比 ≥95%（真实短故事几乎不出现）而草稿命中 → 必须改
    严重    草稿 > P95    超纲  草稿 > P90    偏高  草稿 > P75
    反向    口语密度低于语料 P25 → 稿子过于书面/电报体（另一种 AI 味）
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEF_RULES = os.path.join(HERE, '..', 'data', 'ai_tells_rules.json')
DEF_BASE = os.path.join(HERE, '..', 'data', 'ai_tells_baseline.json')
# 口语密度 = 白话连接词 + 解释链
COLLOQUIAL_KEYS = ('colloquial_conn', 'reasoning_chain')


def load_json(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def split_spans(text):
    """拆成 (叙述部分, 对话部分)。台词里的对比句是正常口语，
    叙述里的对比句才是模板腔——基线与判定都按叙述口径。"""
    narr, dial = [], []
    for line in text.split('\n'):
        inq = False
        for ch in line:
            if ch in '“”「」『』"':
                inq = not inq
            (dial if inq else narr).append(ch)
        narr.append('\n'); dial.append('\n')
    return ''.join(narr), ''.join(dial)


def measure(text, rules):
    han = max(1, len(re.findall(r'[一-鿿]', text)))
    narr, _dial = split_spans(text)
    out = {}
    for k, r in rules.items():
        try:
            rx = re.compile(r['pattern'])
        except re.error:
            continue
        out[k] = len(rx.findall(narr)) * 1000.0 / han
    return out


def measure_dialogue(text, rules):
    _n, dial = split_spans(text)
    han = max(1, len(re.findall(r'[一-鿿]', text)))
    out = {}
    for k, r in rules.items():
        try:
            rx = re.compile(r['pattern'])
        except re.error:
            continue
        out[k] = len(rx.findall(dial)) * 1000.0 / han
    return out


def hits(text, pattern, limit=3):
    out = []
    try:
        rx = re.compile(pattern)
    except re.error:
        return out
    narr, _d = split_spans(text)
    for i, line in enumerate(narr.split('\n')):
        for m in rx.finditer(line):
            s = max(0, m.start() - 18)
            out.append((i + 1, line[s:m.end() + 18].strip()))
            if len(out) >= limit:
                return out
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('draft')
    ap.add_argument('--rules', default=DEF_RULES)
    ap.add_argument('--baseline', default=DEF_BASE)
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
    rules = load_json(a.rules)
    base = load_json(a.baseline)['features']
    rates = measure(text, rules)

    rows, score, must = [], 0.0, []
    for k, r in rules.items():
        b = base.get(k)
        if not b:
            continue
        rate = rates.get(k, 0.0)
        if rate <= 0:
            continue
        lvl = r.get('level', 3)
        if b['zero_ratio'] >= 0.95:
            verdict, w, ratio = '强信号', lvl * 0.8, 1.0
            must.append((r['name'], rate, b, k))
        elif rate > b['p95']:
            verdict = '严重'
            w = lvl
            ratio = min((rate - b['p95']) / max(b['p95'], 0.05) + 1, 3)
        elif rate > b['p90']:
            verdict = '超纲'
            w = lvl
            ratio = min((rate - b['p90']) / max(b['p90'], 0.05) + 1, 3)
        elif rate > b['p75']:
            verdict = '偏高'
            w = lvl * 0.3
            ratio = min((rate - b['p75']) / max(b['p75'], 0.05), 1)
        else:
            verdict, w, ratio = '正常', 0.0, 0.0
        score += w * ratio
        rows.append(dict(key=k, name=r['name'], level=lvl, rate=round(rate, 3),
                         median=b['median'], p90=b['p90'], p95=b['p95'],
                         zero_ratio=b['zero_ratio'], verdict=verdict,
                         fix=r.get('fix', ''), samples=hits(text, r['pattern'])))

    density = 100.0 * score / (score + 10.0)

    AI_EXCLUDE = {'ascii_quote'}
    # —— 主判据：语料偏离度（E 阶段重校准，2025-12）——
    # 每条命中特征按「它在真人语料里的稀缺度」加权：
    #   weight = 1 - zero_ratio（zero_ratio = 该特征在 557 篇真人商业短故事里的零命中占比）
    # 分数 = Σ (rate_k × weight_k)，rate 单位为每千字
    #
    # **这个分数不判 AI，只判「偏离真人商业稿多少」**（E 阶段实测结论）：
    #   · D2 用「A 类命中数」，随机搜索 300 组规则子集，找不到能同时做到
    #     「真人误判 ≤3% 且 AI 命中 ≥25%」的组合——命中条数在真人与 AI 之间高度重叠。
    #   · 改用稀有度加权后一度出现「真人误判 0.14% / AI 命中 97%」的漂亮结果，
    #     但把 AI 样本的半角引号归一为中文引号后，AI 中位分从 0.886 掉到 0.012，
    #     与真人（0.003）完全同分布，**100% 的 AI 样本落在真人分布范围内**。
    #     → 之前的判别力全部来自 markdown 排版差异，不是写作差异。
    #   · 结论：在格式受控后，AI 与真人在 84 项特征上不可区分。
    #     本工具因此**不再声称能检测 AI**，只做两件可靠的事：
    #       ① 稿件残留（E 类）：人工编辑痕迹 / 非成稿产物——可靠，必须清
    #       ② 语料偏离度（分数）：超出真人商业稿 P99 的部分——提示哪里写得像模板
    ZR_MIN = 0.90
    rarity = 0.0
    rarity_detail = []
    for k, r in rules.items():
        if k in AI_EXCLUDE:
            continue
        rate = rates.get(k, 0.0)
        if rate <= 0:
            continue
        b = base.get(k)
        if not b or b['zero_ratio'] < ZR_MIN:
            continue
        wgt = 1.0 - b['zero_ratio']
        rarity += rate * wgt
        rarity_detail.append((r['name'], round(rate, 3), b['zero_ratio'], k))
    rarity_detail.sort(key=lambda x: -x[1] * (1 - x[2]))
    # 阈值取自 557 篇真人语料的分布：P99=0.042，取其 1.2 倍与 6 倍
    RARITY_HI = 0.25
    RARITY_MID = 0.05
    if rarity >= RARITY_HI:
        level = '高'
    elif rarity >= RARITY_MID:
        level = '中'
    else:
        level = '低'

    # —— 主判据：A 类强信号命中数（2025 校准）——
    # 实测（真人 723 篇 vs AI 126 篇）：浓度分数几乎没有判别力
    # （真人中位 65 / AI 中位 85，62.5% 的真人稿会被误判为「高」），
    # 而「命中语料零命中特征的条数」判别极好。
    #
    # 信号分两类（signal 字段）：
    #   A 类 = 实测 AI 命中率显著高于真人（倍数 ≥5），用于判定
    #   B 类 = 真人商业稿里同样在用（如「心里暗道」「数字编号段落」），只作提示
    # 半角引号属排版问题，由 check_redlines 负责，不计入 AI 味。
    # —— 辅助分类（不参与判定，用于说明「命中了什么样的东西」）——
    #   A 类 = AI 文风：实测 AI 命中率显著高于真人 → 优先看这些
    #   E 类 = 成稿残留：人工编辑痕迹 / 非成稿产物 → 这不是 AI 腔，是稿子没清干净
    #   B 类 = 风格提示：真人商业稿里同样在用
    # 半角引号属排版问题，由 check_redlines 负责，不计入。
    AI_EXCLUDE = {'ascii_quote'}
    n_strong = sum(1 for _, _, _, k in must
                   if k not in AI_EXCLUDE and rules[k].get('signal', 'A') == 'A')
    n_b = sum(1 for _, _, _, k in must
              if k not in AI_EXCLUDE and rules[k].get('signal', 'A') == 'B')
    n_e = sum(1 for _, _, _, k in must
              if k not in AI_EXCLUDE and rules[k].get('signal', 'A') == 'E')

    dlg_rates = measure_dialogue(text, rules)
    coll = sum(rates.get(k, 0.0) for k in COLLOQUIAL_KEYS)
    coll_p25 = (base['colloquial_conn']['median'] + base['reasoning_chain']['median']) * 0.5
    low_colloquial = coll < coll_p25
    nums = rates.get('number', 0.0)
    # 数字密度改用「数+量词合计」口径（number_any）：原 number 规则只数阿拉伯数字，
    # 古言/年代题材全部用汉字数字，必然被误判为密度过低（真人稿触发率 57.5%）。
    nums_any = rates.get('number_any', 0.0)
    NUM_ANY_MIN = 5.0

    out = dict(draft=a.draft, density=round(density, 1), level=level,
               rarity=round(rarity, 4),
               rarity_detail=[dict(name=n, rate=rt, zero_ratio=zr) for n, rt, zr, _k in rarity_detail],
               must_fix=[dict(name=n, rate=round(rt, 3), zero_ratio=b['zero_ratio'],
                              signal=rules[k].get('signal', 'A'),
                              fix=rules[k].get('fix', '')) for n, rt, b, k in must],
               rows=[r for r in rows if r['verdict'] != '正常'],
               stats=dict(chars=len(re.findall(r'[一-鿿]', text)),
                          number_rate=round(nums, 2),
                          number_any_rate=round(nums_any, 2),
                          low_number=nums_any < NUM_ANY_MIN,
                          colloquial_rate=round(coll, 2), low_colloquial=low_colloquial,
                          dialogue_hits={k: round(v, 3) for k, v in dlg_rates.items()
                                         if v > 0 and rates.get(k, 0) == 0}),
               baseline_note=load_json(a.baseline)['meta'])
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return
    print('=' * 62)
    print('AI 味自检：%s' % a.draft)
    print('判定：%s｜ 语料偏离度 %.3f（真人语料 P99=0.042；高≥0.25 / 中≥0.05）｜ 纯汉字 %d' % (level, rarity, out['stats']['chars']))
    print('       辅助：A 类 AI 文风 %d 项 · E 类成稿残留 %d 项 · B 类提示 %d 项' % (n_strong, n_e, n_b))
    print('基线：%s' % out['baseline_note']['note'])
    print('=' * 62)
    e_items = [(n, rt, b, k) for n, rt, b, k in must
               if k not in AI_EXCLUDE and rules[k].get('signal', 'A') == 'E']
    a_items = [(n, rt, b, k) for n, rt, b, k in must
               if k not in AI_EXCLUDE and rules[k].get('signal', 'A') == 'A']
    b_items = [(n, rt, b, k) for n, rt, b, k in must
               if k not in AI_EXCLUDE and rules[k].get('signal', 'A') == 'B']
    if e_items:
        print('\n【稿件残留】%d 项——真人与 AI 稿里都罕见，说明是编辑痕迹或稿子没清干净，**不是 AI 腔**' % len(e_items))
        for n, rt, b, k in e_items:
            print('  - %s：%.2f/千字（语料零命中占比 %.0f%%）' % (n, rt, b['zero_ratio'] * 100))
            print('    改法：%s' % rules[k].get('fix', ''))
    if a_items:
        print('\n【AI 文风信号】%d 项——真人商业稿里几乎不出现，但 AI 稿高频出现' % len(a_items))
        for n, rt, b, k in a_items:
            print('  - %s：%.2f/千字（语料零命中占比 %.0f%%）' % (n, rt, b['zero_ratio'] * 100))
            print('    改法：%s' % rules[k].get('fix', ''))
    if b_items:
        print('\n【仅作提示】%d 项——真实商业短故事里同样在用，不是 AI 特征' % len(b_items))
        for n, rt, b, k in b_items:
            print('  - %s：%.2f/千字（语料零命中占比 %.0f%%）' % (n, rt, b['zero_ratio'] * 100))
    if must and not (e_items or a_items or b_items):
        print('\n【必须改】%d 项（真实商业短故事里几乎不出现）' % len(must))
        for n, rt, b, k in must:
            print('  - %s：%.2f/千字（语料零命中占比 %.0f%%）' % (n, rt, b['zero_ratio'] * 100))
            print('    改法：%s' % rules[k].get('fix', ''))
    warn = [r for r in rows if r['verdict'] in ('严重', '超纲', '偏高')]
    if warn:
        print('\n【超纲项】%d 项' % len(warn))
        for r in sorted(warn, key=lambda x: -x['rate'] / max(x['p90'], 0.01)):
            print('  - %s：%.2f/千字（语料中位 %.2f，P90 %.2f，%s）' % (
                r['name'], r['rate'], r['median'], r['p90'], r['verdict']))
            print('    改法：%s' % r['fix'])
            for ln, frag in r['samples']:
                print('      第%d行：…%s…' % (ln, frag))
    if low_colloquial:
        print('\n【反向提示】口语密度 %.2f/千字，低于真实短故事语料水平。' % coll)
        print('    真人写「但是」「因为」「这意味着」，AI 写得像提纲或电报体。')
    if nums_any < NUM_ANY_MIN:
        print('\n【反向提示】数字密度 %.2f/千字（数+量词合计），低于真实短故事语料下限（%.2f/千字 = 557 篇 P10）。' % (nums_any, NUM_ANY_MIN))
        print('    真人写「省了两个下午」「第三笔钱」「三十亩水田」，AI 写抽象判断。')
        print('    注：口径含汉字数字（三十亩 / 六百两），只数阿拉伯数字会把古言题材全部误判。')
    dhit = out['stats']['dialogue_hits']
    if dhit:
        print('\n【仅出现在台词里】%d 项（不算 AI 味，但可留意）' % len(dhit))
        for k, v in sorted(dhit.items(), key=lambda x: -x[1])[:6]:
            print('  - %s：%.2f/千字（台词口径）' % (rules[k]['name'], v))
    if rarity_detail:
        print('\n【语料偏离明细】按「出现频率 × 稀缺度」排序（贡献 = 频率 × (1 − 语料零命中占比)）')
        for n, rt, zr, _k in rarity_detail[:10]:
            print('  - %s：%.2f/千字 × 稀缺度 %.3f = %.3f' % (
                n, rt, 1 - zr, rt * (1 - zr)))
    print('\n说明：主判据是「语料偏离度」——命中特征按其在 557 篇真人商业短故事里的稀缺度加权求和')
    print('     （只计零命中占比 ≥90%% 的特征）。真人 723 篇：中位 0.003 / P99 0.042 / max 0.054。')
    print('     **本工具不检测 AI。** E 阶段实测：把 AI 样本的排版差异（半角引号）归一后，')
    print('     AI 与真人在 84 项特征上分布完全重叠——100% 的 AI 样本落在真人分布范围内。')
    print('     此前「真人误判 0.14% / AI 命中 97%」的结果来自 markdown 排版差异，不是写作差异。')
    print('     所以本工具做两件可靠的事：①挑出「稿件残留」（编辑痕迹，非成稿产物），')
    print('     ②指出哪些写法超出了真人商业稿的常见区间。**低分不等于「是人写的」。**')
    print('     判定按「叙述口径」统计（台词里的对比句不算），真实短故事叙述段的感叹号/问号')
    print('     本就偏少（语料中位 %.1f/%.1f 每千字），超标才需处理。'
          % (base['excl']['median'], base['quest']['median']))


if __name__ == '__main__':
    try:
        main()
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        sys.exit(0)
