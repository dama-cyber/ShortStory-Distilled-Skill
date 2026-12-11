#!/usr/bin/env python3
"""蒸馏卡扩展字段（WP4）：只增不改，供 distill_corpus.py 调用。"""
import re

NL = chr(10)

REL_PAIRS = [
    ('夫妻', r'丈夫|老公|妻子|老婆|太太|结婚|离婚|婚姻'),
    ('婆媳', r'婆婆|儿媳|媳妇|女婿|岳母|婆婆'),
    ('母子', r'妈妈|母亲|女儿|闺女|我妈|她妈'),
    ('父子', r'爸爸|父亲|儿子|爹'),
    ('兄妹', r'哥哥|弟弟|姐姐|妹妹|兄长'),
    ('祖孙', r'奶奶|爷爷|外婆|外公|孙子|孙女|重孙'),
    ('亲戚', r'舅舅|阿姨|姑姑|叔叔|伯伯|婶婶|表哥|表姐|亲戚'),
    ('职场', r'同事|领导|老板|总监|客户|下属|上司|团队|项目组'),
    ('同学师生', r'同学|班主任|老师|导师|学长|学姐|同班'),
    ('朋友', r'闺蜜|兄弟|朋友|好友|死党'),
    ('恋人未满', r'暗恋|表白|追求|前男友|前女友|白月光|替身|暧昧'),
    ('身世', r'认亲|亲生|抱错|调包|真假千金|私生女|遗嘱|继承'),
]

REVERSALS = [
    ('身份反转', r'(原来是|竟是|其实是|没想到(的是|他|她)|谁知|身份(暴露|揭穿|揭晓)|竟然就是|才发现.{0,6}就是)'),
    ('关系反转', r'(反倒是|却(是|成了)|不料|谁知.{0,8}(才|却)|被反噬|反扑)'),
    ('认知反转', r'(我(才|终于)?明白|这才(明白|知道)|原来.{0,6}(才|竟)|当我(以为|发现))'),
    ('立场反转', r'(倒戈|反水|叛变|背叛了我|反噬)'),
    ('证据反转', r'(录音(里|中)|监控(里|中)|亲子鉴定|遗嘱(上)?写)'),
    ('时间反转', r'(重生|回到|前世|上一世|重活一次|死而复生)'),
]

PAY_REALIZE = r'(打脸|翻车|真相大白|认出|掉马|暴露身份|反杀|净身出户|被开除|被辞退|判决|坐牢|被查|冻结|赔了|跪下|哭着求|服软|后悔莫及|追悔|悔疯|当场|众人面前)'
HINT = r'(不对劲|奇怪|怎么会|为什么|偏偏|不声不响|偷偷|瞒|隐瞒|秘密|有些事|那年|以前|从前)'
REVEAL = r'(原来|真相|这才|终于明白|被揭穿|暴露|露馅|发现了|摊牌|说出)'


def role_pairs(full):
    out = []
    for name, pat in REL_PAIRS:
        n = len(re.findall(pat, full))
        if n >= 2:
            out.append([name, n])
    out.sort(key=lambda x: -x[1])
    return out[:5]


def reversal_info(chs, full):
    total = max(len(full), 1)
    acc = []
    offset = 0
    for i, c in enumerate(chs):
        body = NL.join(c)
        for t, pat in REVERSALS:
            m = re.search(pat, body)
            if m:
                pre_chars = len(re.sub(r'\s', '', body[:m.start()]))
                acc.append([t, i + 1, round((offset + pre_chars) / total, 3), m.group(0)])
        offset += len(body)
    seen = set()
    ded = []
    for x in acc:
        if x[0] in seen:
            continue
        seen.add(x[0])
        ded.append(x)
    return ded


def pay_realize(chs):
    marks = []
    for i, c in enumerate(chs):
        if re.search(PAY_REALIZE, NL.join(c)):
            marks.append(i + 1)
    # 与 analysis/beat_pos.py 严格口径一致：章节数 <3 的不计入（单章长文无节拍意义）
    if not marks or len(chs) < 3:
        first = None
    else:
        first = round(marks[0] / len(chs), 3)
    return {'chapters': marks, 'first_pos': first, 'count': len(marks)}


def info_release(chs):
    hint = reveal = payout = None
    for i, c in enumerate(chs):
        body = NL.join(c)
        n = i + 1
        if hint is None and re.search(HINT, body):
            hint = n
        if reveal is None and re.search(REVEAL, body):
            reveal = n
        if payout is None and re.search(PAY_REALIZE, body):
            payout = n
    n_ch = max(len(chs), 1)
    return {
        'hint_ch': hint, 'reveal_ch': reveal, 'payout_ch': payout,
        'hint_pos': None if hint is None else round(hint / n_ch, 3),
        'reveal_pos': None if reveal is None else round(reveal / n_ch, 3),
        'payout_pos': None if payout is None else round(payout / n_ch, 3),
    }


def extend(base, chs, full):
    out = dict(base)
    out['role_pairs'] = role_pairs(full)
    out['reversal'] = reversal_info(chs, full)
    out['pay_realize'] = pay_realize(chs)
    out['info_release'] = info_release(chs)
    return out