#!/usr/bin/env python3
"""成稿自检：核对段长、句长、对白密度、章末悬念率等硬指标。

用法:
  python3 check_draft.py draft.txt                # 文本报告
  python3 check_draft.py draft.txt --json         # JSON
  python3 check_draft.py draft.txt --genre 古言    # 按题材基线判定
  python3 check_draft.py draft.txt --auto-genre    # 按正文关键词自动识别题材

基线来自资料空间 557 篇短篇实测（references/题材配方表.md）。

判定分两层（2025 校准修订）：
  必须修  = 超出语料 P2/P98 离群区间 —— 真实商业稿里 2% 都不到，是真问题
  建议改  = 超出语料 P25 区间     —— 语料里的正常下四分位，属于风格选择

**为什么改**：初版把阈值定在 P25 附近，结果用 557 篇语料本身当基准，
会有 42.5% 的真实商业稿被判「必须修」——把正常写法当成了错误。
改用离群口径后，同一批语料的触发率降到 15.4%，判据才有意义。

跨语料验证（第三方 166 篇真实盐选长篇）：通用基线误报 45.2% → 离群口径 15.7%。
"""
import sys, os, re, json, argparse, statistics as st

CHAP = re.compile(r'^\d{1,3}[.、]?$')
Q = set('“”「」『』"')          # 半角双引号也算对白（排版问题由 check_redlines 单独报）

# 各题材基线（实测中位）。值：段均, 段均下限, 对白段比, 对白下限, 对白上限, 句长中位
G = {
    '通用':   dict(chars=10917, n_ch=10, avg_ch=1119, para=22.7, para_lo=18, dlg=0.32, dlg_lo=0.24, dlg_hi=0.55, sent=19, short_end=0.60, hook=63),
    '古言':   dict(chars=10937, n_ch=11, avg_ch=1147, para=23.7, para_lo=19, dlg=0.30, dlg_lo=0.22, dlg_hi=0.52, sent=20, short_end=0.60, hook=63),
    '职场':   dict(chars=10917, n_ch=10, avg_ch=1072, para=22.9, para_lo=18, dlg=0.40, dlg_lo=0.30, dlg_hi=0.58, sent=19, short_end=0.60, hook=61),
    '豪门':   dict(chars=10956, n_ch=9,  avg_ch=1509, para=23.4, para_lo=19, dlg=0.30, dlg_lo=0.22, dlg_hi=0.52, sent=19, short_end=0.40, hook=70),
    '校园':   dict(chars=12212, n_ch=15, avg_ch=860,  para=23.5, para_lo=19, dlg=0.30, dlg_lo=0.22, dlg_hi=0.52, sent=20, short_end=0.60, hook=60),
    '婆媳':   dict(chars=10288, n_ch=9,  avg_ch=1125, para=21.6, para_lo=17, dlg=0.40, dlg_lo=0.30, dlg_hi=0.59, sent=19, short_end=0.50, hook=63),
    '悬疑':   dict(chars=10217, n_ch=8,  avg_ch=1185, para=21.5, para_lo=17, dlg=0.40, dlg_lo=0.30, dlg_hi=0.58, sent=18, short_end=0.60, hook=64),
    '穿书':   dict(chars=10840, n_ch=5,  avg_ch=3116, para=20.1, para_lo=16, dlg=0.30, dlg_lo=0.22, dlg_hi=0.52, sent=18, short_end=0.20, hook=62),
    '甜宠':   dict(chars=11251, n_ch=5,  avg_ch=5364, para=23.5, para_lo=19, dlg=0.30, dlg_lo=0.22, dlg_hi=0.52, sent=18, short_end=0.10, hook=67),
    '亲情':   dict(chars=9598,  n_ch=8,  avg_ch=1246, para=18.4, para_lo=15, dlg=0.40, dlg_lo=0.30, dlg_hi=0.58, sent=17, short_end=0.80, hook=64),
    '玄学':   dict(chars=13989, n_ch=16, avg_ch=874,  para=21.1, para_lo=17, dlg=0.50, dlg_lo=0.38, dlg_hi=0.62, sent=19, short_end=0.80, hook=58),
    '病娇':   dict(chars=16382, n_ch=23, avg_ch=1217, para=22.5, para_lo=18, dlg=0.30, dlg_lo=0.22, dlg_hi=0.52, sent=20, short_end=0.50, hook=66),
}

# 「必须修」硬阈值：全语料 P2 / P98（不分题材——分题材后每组样本太小，P1/P2 不可靠）
# 依据：557 篇实测的分位（analysis/gen_p1b.py）
OUTLIER_HARD = dict(para_lo=13.6, sent_lo=12, dlg_lo=0.172,
                   sentp90_hi=61, maxrun_hi=1619, short_end_lo=0.22)

# 离群阈值（按题材的 P5 / P95，来自 557 篇实测；analysis/gen_outlier_thresh.py 生成）
OUTLIER = {
    '通用': dict(para_lo=15.8, sent_lo=13, dlg_lo=0.206, sentp90_hi=50),
    '古言': dict(para_lo=15.9, sent_lo=14, dlg_lo=0.209, sentp90_hi=59),
    '职场': dict(para_lo=14.7, sent_lo=12, dlg_lo=0.234, sentp90_hi=54),
    '豪门': dict(para_lo=13.6, sent_lo=12, dlg_lo=0.202, sentp90_hi=48),
    '校园': dict(para_lo=15.5, sent_lo=13, dlg_lo=0.164, sentp90_hi=52),
    '婆媳': dict(para_lo=16.4, sent_lo=13, dlg_lo=0.231, sentp90_hi=56),
    '悬疑': dict(para_lo=12.1, sent_lo=11, dlg_lo=0.268, sentp90_hi=43),
    '穿书': dict(para_lo=16.1, sent_lo=15, dlg_lo=0.157, sentp90_hi=47),
    '甜宠': dict(para_lo=15.5, sent_lo=13, dlg_lo=0.198, sentp90_hi=49),
    '亲情': dict(para_lo=14.4, sent_lo=12, dlg_lo=0.273, sentp90_hi=37),
    '玄学': dict(para_lo=14.6, sent_lo=12, dlg_lo=0.161, sentp90_hi=41),
    '病娇': dict(para_lo=14.9, sent_lo=13, dlg_lo=0.209, sentp90_hi=26),
}


def read_text(path):
    d = open(path, 'rb').read()
    for enc in ('utf-8', 'gb18030', 'gbk'):
        try:
            return d.decode(enc)
        except Exception:
            pass
    return d.decode('utf-8', errors='ignore')


def chapters_of(lines):
    chs, cur = [], []
    for l in lines:
        if CHAP.match(l):
            chs.append(cur); cur = []
        else:
            cur.append(l)
    chs.append(cur)
    return [c for c in chs if c]


def sentences(text):
    # 句末标点 + 可选闭引号算一句
    return [s.strip() for s in re.split(r'(?<=[。！？])[”」』]?', text) if s.strip()]

def analyze(path):
    t = read_text(path)
    lines = [l.strip() for l in t.replace('\r\n', '\n').split('\n')]
    lines = [l for l in lines if l]
    chs = chapters_of(lines)
    prose = [p for c in chs for p in c]
    full = '\n'.join(prose)
    chlens = [sum(len(p) for p in c) for c in chs]
    ss = sentences(full)
    slen = sorted(len(s) for s in ss) or [0]
    dlg = sum(1 for p in prose if any(c in Q for c in p))
    ends = [c[-1] for c in chs[1:] if c]
    short_ends = sum(1 for e in ends if len(e) <= 25)
    run = mx = 0
    for p in prose:
        if any(c in Q for c in p):
            run = 0
        else:
            run += len(p)
            mx = max(mx, run)
    dlg_sents = [s for s in ss if s[:1] in ('“', '「', '『', '"')]
    nar_sents = [s for s in ss if s not in dlg_sents]
    # 对白条数与长度分布（语料实测：条数中位 177，≤12 字占 35.4%，≥45 字占 5.6%）
    _dl = [s.strip().strip('“”「」『』').strip() for s in dlg_sents]
    _dl = [s for s in _dl if s]
    _dlen = [len(s) for s in _dl]
    # 重复段落检测（F 阶段新增）：整段照抄最常见于「分章时把上一章结尾又贴一次」，
    # 任何闸门都不报错，但读者一眼就能看出来。语料里重复段落极少。
    _seen = {}
    for _ci, _c in enumerate(chs):
        for _p in _c:
            _k = _p.strip()
            if len(_k) >= 15:
                _seen.setdefault(_k, []).append(_ci)
    dup_paras = [(k, v) for k, v in _seen.items() if len(v) > 1]
    return dict(
        dup_paras=dup_paras, n_dup_paras=len(dup_paras),
        total_chars=sum(chlens), n_ch=len(chs),
        avg_ch=round(sum(chlens) / max(len(chs), 1)),
        avg_para=round(sum(chlens) / max(len(prose), 1), 1),
        dlg_ratio=round(dlg / max(len(prose), 1), 3),
        max_narr_run_chars=mx,
        sent_median=st.median(slen), sent_p90=slen[int(len(slen) * 0.9)],
        short12_ratio=round(sum(1 for s in ss if len(s) <= 12) / max(len(ss), 1), 3),
        dlg_sent_median=st.median([len(s) for s in dlg_sents]) if dlg_sents else 0,
        nar_sent_median=st.median([len(s) for s in nar_sents]) if nar_sents else 0,
        dlg_sent_ratio=round(len(dlg_sents) / max(len(ss), 1), 3),
        short_end_ratio=round(short_ends / max(len(ends), 1), 3),
        n_sent=len(ss), n_ends=len(ends),
        excl=full.count('！'), ques=full.count('？'), ell=full.count('…'),
        chapter_lengths=chlens,
        hook=chs[0][:3] if chs else [],
        hook_chars=sum(len(p) for p in (chs[0][:3] if chs else [])),
        first_dialogue_pos=next((i for i, p in enumerate(prose) if any(c in Q for c in p)), -1),
        n_dlg=len(_dlen),
        dlg_short12=round(sum(1 for x in _dlen if x <= 12) / max(len(_dlen), 1), 3),
        dlg_long45=round(sum(1 for x in _dlen if x >= 45) / max(len(_dlen), 1), 3),
        full=full,
    )


def check(d, genre='通用'):
    """返回 (issues, warns)。

    issues = 超出语料 P5/P95 离群区间（真问题，必须改）
    warns  = 超出语料 P25 区间（风格选择，建议改）
    """
    b = G.get(genre, G['通用'])
    o = OUTLIER.get(genre, OUTLIER['通用'])
    issues, warns = [], []

    # 段落均字数：离群 vs 风格
    if d['avg_para'] < OUTLIER_HARD['para_lo']:
        issues.append('段落过碎：均 %.1f 字（语料 P2 为 %.1f）—— 远低于真实商业短故事，碎句过多，竖屏阅读会散'
                      % (d['avg_para'], OUTLIER_HARD['para_lo']))
    elif d['avg_para'] < b['para_lo']:
        warns.append('段落偏碎：均 %.1f 字（题材基线 %.1f，下限 %.0f；语料 P5 为 %.1f）'
                     % (d['avg_para'], b['para'], b['para_lo'], o['para_lo']))
    elif d['avg_para'] > b['para'] * 1.6:
        issues.append('段落偏长：均 %.1f 字（基线 %.1f，上限约 %.0f）' % (d['avg_para'], b['para'], b['para'] * 1.6))
    elif d['avg_para'] > b['para'] * 1.3:
        warns.append('段落略长：均 %.1f 字（基线 %.1f）' % (d['avg_para'], b['para']))

    # 句长：离群 vs 风格
    if d['sent_median'] < OUTLIER_HARD['sent_lo']:
        issues.append('句子过短：中位 %.0f 字（语料 P2 为 %.0f）—— 碎句太多，读起来像流水账'
                      % (d['sent_median'], OUTLIER_HARD['sent_lo']))
    elif d['sent_median'] < b['sent'] * 0.75:
        warns.append('句子偏短：中位 %.0f 字（基线 %.0f）—— 可考虑合并短句' % (d['sent_median'], b['sent']))
    elif d['sent_median'] > b['sent'] * 1.4:
        issues.append('句子偏长：中位 %.0f 字（基线 %.0f）—— 应拆成更短的短句' % (d['sent_median'], b['sent']))
    elif d['sent_median'] > b['sent'] * 1.2:
        warns.append('句子略长：中位 %.0f 字（基线 %.0f）' % (d['sent_median'], b['sent']))

    if d['sent_p90'] > OUTLIER_HARD['sentp90_hi']:
        issues.append('长句过多：P90 达 %d 字（语料 P98 为 %d 字）' % (d['sent_p90'], OUTLIER_HARD['sentp90_hi']))
    elif d['sent_p90'] > 60:
        warns.append('长句偏多：P90 达 %d 字（语料 P95 为 %d 字）' % (d['sent_p90'], o['sentp90_hi']))

    # 对白段占比：离群 vs 风格
    if d['dlg_ratio'] > b['dlg_hi']:
        issues.append('对白过密：对白段占比 %.2f（上限 %.2f）—— 大量对白要压成间接叙述，否则像剧本不像小说'
                      % (d['dlg_ratio'], b['dlg_hi']))
    elif d['dlg_ratio'] < OUTLIER_HARD['dlg_lo']:
        issues.append('对白不足：对白段占比 %.2f（语料 P2 为 %.2f）—— 通篇几乎没有台词，像说明文'
                      % (d['dlg_ratio'], OUTLIER_HARD['dlg_lo']))
    elif d['dlg_ratio'] < b['dlg_lo']:
        warns.append('对白偏少：对白段占比 %.2f（题材基线 %.2f）' % (d['dlg_ratio'], b['dlg']))

    # 连续纯叙述（语料 P95 = 1289 字）
    if d['max_narr_run_chars'] > OUTLIER_HARD['maxrun_hi']:
        issues.append('连续纯叙述达 %d 字未出现对白（语料 P98 为 1619 字）' % d['max_narr_run_chars'])
    elif d['max_narr_run_chars'] > 691:
        warns.append('连续纯叙述达 %d 字未出现对白（语料 P75 为 691 字）' % d['max_narr_run_chars'])

    if d['first_dialogue_pos'] > 10 and d['first_dialogue_pos'] >= 0:
        warns.append('前 %d 段无对白（实测 P90 为第 10 段）' % d['first_dialogue_pos'])

    # 章末短句率（语料 P5 = 0.30，n_ch>=4 的篇目中位 0.69）
    if d['n_ch'] >= 4 and d['n_ends'] >= 3:
        if d['short_end_ratio'] < OUTLIER_HARD['short_end_lo']:
            issues.append('章末悬念不足：短句收束率 %.2f（语料 P2 为 0.22）' % d['short_end_ratio'])
        elif d['short_end_ratio'] < 0.45:
            warns.append('章末悬念偏弱：短句收束率 %.2f（语料 P10 为 0.40）' % d['short_end_ratio'])

    if d['n_ch'] >= 3 and d['total_chars'] < 8000:
        warns.append('篇幅偏短：%d 字（题材基线约 %d）' % (d['total_chars'], b['chars']))

    if d['n_ch'] >= 4 and d['avg_ch'] > b['avg_ch'] * 2.0:
        warns.append('章均偏长：%d 字（基线 %d）' % (d['avg_ch'], b['avg_ch']))

    if d['n_ch'] >= 3:
        if d['hook_chars'] > 120:
            warns.append('钩子偏长：前三段 %d 字（语料中位 63、P75 79 字）' % d['hook_chars'])
        if d['hook_chars'] < 30:
            warns.append('钩子偏短：前三段仅 %d 字，可能不足以立住冲突' % d['hook_chars'])

    # 重复段落（必须修）：整段照抄 = 分章时把上一章结尾又贴了一次
    if d.get('n_dup_paras'):
        _ex = d['dup_paras'][0][0][:26]
        issues.append('重复段落 %d 处（如「%s……」在第 %s 章各出现一次）—— 读者一眼看出，分章时把上一章结尾贴了两遍'
                      % (d['n_dup_paras'], _ex,
                         '、'.join(str(i + 1) for i in d['dup_paras'][0][1])))

    if d['nar_sent_median'] > 34:
        warns.append('叙述句偏长：中位 %d 字（语料 19 字）—— 叙述应短于对白以外的长段' % d['nar_sent_median'])

    # 对白长度分布（语料：≤12 字占 35.4%，≥45 字占 5.6%，P90 0.169）
    if d['n_dlg'] >= 20:
        if d['dlg_long45'] > 0.194:
            issues.append('对白过长：≥45 字的长对白占 %.1f%%（语料 P97 为 19.4%%）—— 高压场面里长句会把张力说散'
                          % (d['dlg_long45'] * 100))
        elif d['dlg_long45'] > 0.127:
            warns.append('对白偏长：≥45 字的长对白占 %.1f%%（语料 P90 为 12.7%%）' % (d['dlg_long45'] * 100))
        if d['dlg_short12'] < 0.256:
            warns.append('对白偏碎：≤12 字的短对白仅占 %.1f%%（语料 P25 为 25.6%%）—— 全是长句会像剧本不像小说'
                         % (d['dlg_short12'] * 100))

    return issues, warns
def render(d, issues, warns, genre):
    b = G.get(genre, G['通用'])
    o = OUTLIER.get(genre, OUTLIER['通用'])
    L = ['# 成稿自检（基线：%s）' % genre, '']
    L.append('| 指标 | 实测 | 题材基线 | 离群区间(P5/P95) |')
    L.append('|---|---|---|---|')
    rows = [
        ('总字数', d['total_chars'], b['chars'], '—'),
        ('章节数', d['n_ch'], b['n_ch'], '—'),
        ('章均字数', d['avg_ch'], b['avg_ch'], '—'),
        ('段落均字数', d['avg_para'], b['para'], '≥%.1f' % OUTLIER_HARD['para_lo']),
        ('对白段占比', d['dlg_ratio'], b['dlg'], '≥%.3f' % OUTLIER_HARD['dlg_lo']),
        ('连续纯叙述最长', d['max_narr_run_chars'], '≤691 字', '—'),
        ('首句对白位置', d['first_dialogue_pos'] if d['first_dialogue_pos'] >= 0 else '无', '≤10 段', '—'),
        ('句长中位', d['sent_median'], b['sent'], '≥%d' % OUTLIER_HARD['sent_lo']),
        ('句长 P90', d['sent_p90'], 37, '≤%d' % OUTLIER_HARD['sentp90_hi']),
        ('≤12字句占比', d['short12_ratio'], '0.29', '—'),
        ('对白句占比', d['dlg_sent_ratio'], '0.19', '—'),
        ('叙述句中位', d['nar_sent_median'], 19, '—'),
        ('章末短句率', d['short_end_ratio'], b['short_end'], '—'),
        ('对白条数', d['n_dlg'], '中位 177', '—'),
        ('≤12字对白占比', d['dlg_short12'], '0.354', '≥0.256'),
        ('≥45字对白占比', d['dlg_long45'], '0.056', '≤0.194'),
        ('钩子前三段字数', d['hook_chars'], b['hook'], '—'),
    ]
    for name, got, base, outl in rows:
        L.append('| %s | %s | %s | %s |' % (name, got, base, outl))
    L.append('')
    if issues:
        L.append('## 必须修（%d）' % len(issues))
        for i in issues:
            L.append('- [ ] ' + i)
        L.append('')
    if warns:
        L.append('## 建议改（%d）' % len(warns))
        for i in warns:
            L.append('- [ ] ' + i)
        L.append('')
    if not issues and not warns:
        L.append('全部硬指标达标。')
        L.append('')
    L.append('> 判定口径：必须修 = 超出语料 P2/P98 离群区间（真实商业稿里 2% 都不到）； 建议改 = 超出题材 P25 区间（风格选择，不是错误）。')
    L.append('')
    L.append('## 开篇钩子')
    for p in d['hook']:
        L.append('> ' + p)
    return '\n'.join(L)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--genre', default='通用')
    ap.add_argument('--auto-genre', action='store_true', help='按正文关键词自动识别题材')
    a = ap.parse_args()
    d = analyze(a.file)
    genre = a.genre
    if a.auto_genre:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from distill_corpus import classify_genre
            g = classify_genre(d['full'])
            if g in G:
                genre = g
        except Exception:
            pass
    issues, warns = check(d, genre)
    if a.json:
        print(json.dumps(dict(metrics={k: v for k, v in d.items() if k != 'full'},
                             issues=issues, warnings=warns, genre=genre),
                         ensure_ascii=False, indent=2))
    else:
        print(render(d, issues, warns, genre))