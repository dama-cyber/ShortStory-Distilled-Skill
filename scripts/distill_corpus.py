#!/usr/bin/env python3
"""全量短篇蒸馏卡：给每篇生成统一字段的结构化蒸馏结果。"""
import sys, os, re, json, glob, statistics as st
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loader import read_text
from corpus_io import clean
from distill_ext import extend

CHAP = re.compile(r'^\d{1,3}[.、]?$')
Q = set('“”「」『』')

GENRES = {
 '古言': ['皇帝','皇上','太后','皇后','王爷','摄政王','朝堂','赐婚','侯府','丞相','公主','军营','边关','女官','凤印','选秀','朝服','驸马','陛下','淑妃','东宫','摄政','将军','王府','御史','圣旨','后宫','嫔妃','贵妃','郡主','世子'],
 '校园': ['校霸','校草','校花','班主任','同桌','早恋','转学','月考','贴吧','运动会','早读','晚自习','高考','大学','宿舍','学长','学姐','课间','试卷','老师','学业'],
 '豪门': ['真千金','假千金','豪门','继承人','亲生父母','认亲','户口本','遗产','股东大会','家宴','股权','包厢','总裁','傅家','陆家','沈家','顾家','霍家','江家','苏家'],
 '职场': ['方案','合同','项目','竞标','总监','融资','甲乙方','项目组','年终奖','汇报','跳槽','上市','股份','合伙人','职场','办公室','入职','辞职','实习生','客户','公司','老板'],
 '穿书': ['穿书','系统','宿主','原主','原著','攻略','炮灰','读心术','心声','绑定','任务完成','任务奖励','剧情','男主','女主'],
 '甜宠': ['闪婚','契约婚姻','同居','领证','民政局','心动','暗恋','表白','宝宝','亲亲','追妻火葬场','未婚妻','新婚','枕边人','蓄谋','老公','老婆'],
 '悬疑': ['凶手','真相大白','警察','案卷','公安局','命案','刑事','案情','尸体','证据链','刑侦','复仇','报仇'],
 '病娇': ['病娇','占有欲','囚禁','禁欲','偏执','强制爱','疯子'],
 '婆媳': ['婆婆','媳妇','儿媳','嫂子','弟媳','扶弟魔','重男轻女','娘家','婆家','妯娌'],
 '亲情': ['亲妈','亲生父亲','我女儿','我儿子','单亲妈妈','拉扯大','生孩子','难产','月嫂','产房','小产'],
 '年代': ['八零','九零','七零','六零','供销社','生产队','工分','粮票','知青','铁饭碗','票证'],
 '玄学': ['道士','风水','命格','算命','符咒','转世','投胎','阴间','狐妖','妖王','借运'],
}

# 句功能标签（多标签命中）
FN = [
 ('身份锚点', r'(?:^|[，。“”])(?:我|她|他)(?:是|叫|做了\d+年|在[^，。]{1,8}干了\d+年)|身为|作为|当年我|从小我'),
 ('死亡重启', r'(死|猝死|咽气|葬礼|重生|回到[^，。]{1,6}岁|重活|重来|再次睁眼|活了两世|过两世|死过一次)'),
 ('极端数值', r'\d+[亿万千百天年个次遍桌口人岁]|九位数|倒数第|唯一|全世界|所有人都|没有一个|所有'),
 ('关系反转', r'(不是[^，。]{1,8}(?:而是|是)|竟(?:然|然是)|才(?:是|知道|明白)|原来是|才发现|没想到的是|谁能想到)'),
 ('逆向操作', r'(负了我|反杀|打脸|报仇|复仇|甩了|退婚|离婚|辞职|摆烂|不装了|摊牌|和离|休夫|抢回来|不伺候)'),
 ('悬念设问', r'(为什么|凭什么|怎么|谁|难道|什么时候|是谁|要不要|该不该|凭什么能)'),
 ('对话开场', r'^[“「『]'),
 ('时间锚点', r'(那天|这年|当年|那年|\d+年前|\d+个月前|深夜|凌晨|大年三十|除夕|春节|年夜饭那天|年前|年后)'),
 ('情绪代言', r'(我内心|我心想|我暗道|我简直|我当时就|忍不住|我差点|我想起|我明白|我终于)'),
 ('场景白描', r'.'),
]

HOOK_FORM = [
 ('结果前置', ['关系反转', '极端数值', '情绪代言']),
 ('设定暴击', ['身份锚点', '极端数值', '死亡重启']),
 ('四拍递进', ['身份锚点', '死亡重启', '情绪代言']),
 ('对话切入', ['对话开场', '情绪代言']),
]

PAY = r'(打脸|翻车|真相|认出|掉马|暴露|反杀|离婚|退婚|辞职|开除|认亲|告白|表白|结婚|领证|分手|复合|复仇|报仇|原谅|道歉|签约|中标|录取|考上|第一|冠军|赢了|夺冠|慌|跪|哭|辞退|冻结|查封|判决|坐牢|净身出户|报警|进去|被查)'
ABUSE = r'(婆婆|亲妈|小三|出轨|吸血|啃老|偏心|重男轻女|虐待|打骂|甩锅|算计|挑拨|嫌|骂|吵|闹|抢|偷|骗|逼|压榨|羞辱|扔|推|扇|泼)'

MARK_LINE = re.compile(r'^[—\-=~【（\[「《]{0,3}\s*(全文完结|全文完|全书完|全文结束|完结|完|未完待续|END)\s*[—\-=~】）\]」》]{0,3}[。．.]?$')

END_MODE = [
 ('宣言新起点', r'(人生.{0,6}才刚刚开始|故事.{0,6}才刚刚开始|新的人生.{0,8}开始|才刚刚开始|才真正开始)'),
 ('圆满陈述', r'(过上了.{0,10}生活|幸福美满|幸福的生活|圆满|一家人.{0,8}幸福)'),
 ('展望光明', r'(阴霾.{0,4}散去|迎来.{0,8}曙光|充满希望|天光|皆大欢喜|雨过天晴|越来越好)'),
 ('冷硬宣示', r'(谁都别想.{0,8}做主|谁也别想|我说了算|由我说了算|不必再问)'),
 ('反转留白', r'(永远(也)?不会|未必|还不知道|谁知道|也许.{0,8}不是|早已)'),
 ('温情告别', r'(祝你幸福|真好[。！]|要幸福|愿你|祝福)'),
 ('动作收束', r'(转身|走了|关上门|关了门|放下|拿起|站起身|上了车|头也不回|松开|推开)'),
 ('追问留口', r'(能不能|可不可以|你会不会|要不要)'),
 ('讽刺反打', r'(或许?要疯了|我没疯|我(?:可)?不疯|真是.{0,6}好|可笑|讽刺)'),
 ('宣言回扣', r'(现在，我回来了|我此生|从今以后|我还要|轮到我|说到做到|绝不|我赢了|是我赢了)'),
 ('画面闭环', r'(那块|那个|那张|这枚|这本|这个|那件|这道|这束|这串|这把).{0,14}(还在|又|依旧|终于|重新|回到了)'),
 ('格言收束', r'(世上|这世道|命运|因果|天道|人这一辈子|有些事|有些话|没有谁)'),
 ('轻喜收束', r'(哈哈|笑起来|乐了|逗|居然|竟然还|没想到|偷笑)'),
 ('悬念留白', r'(很多年以后|多年以后|直到今天|也许|或许|谁知道|再也没|从此)'),
 ('寒暄收束', r'(好吃|再来|吃饭|别客气|慢走|留步|喝茶)'),
]

MEASURE = [
 ('金额', r'(\d+(?:万|亿|千|百|块|元|毛))'),
 ('年限', r'(\d+年)'),
 ('次数', r'(第\d+次|\d+遍|\d+回)'),
 ('名次', r'(倒数第\d+|冠军|亚军|第一名|第[一二三四五六七八九十]名)'),
 ('病情', r'(绝症|癌症|白血病|昏迷|植物人|截肢|失明|瘫痪|肾衰竭|尿毒症|重症)'),
 ('任务', r'(任务|倒计时|期限|还剩\d+天|\d+天内)'),
 ('物件', r'(账本|房产证|录音笔|录音|监控|日记本|日记|流水单|流水|发票|合同|协议|证据|照片|玉佩|戒指|项链|钥匙|存折|银行卡|红包|请柬|请帖|病历|出院单|录取通知书|通知书|机票|户口本|身份证|遗嘱|借条|欠条)'),
 ('人数', r'(\d+桌|\d+口人|\d+个人|\d+个人)'),
]

OBJECTS = r'(账本|房产证|录音笔|录音|监控|日记本|日记|流水单|流水|发票|合同|协议|证据|照片|玉佩|戒指|项链|钥匙|存折|银行卡|红包|请柬|请帖|病历|出院单|录取通知书|通知书|机票|户口本|身份证|遗嘱|借条|欠条|礼金)'

def classify_genre(full):
    sc = {g: sum(full.count(w) for w in ws) for g, ws in GENRES.items()}
    top = sorted(sc.items(), key=lambda x: -x[1])
    if top[0][1] == 0:
        return '其他'
    if len(top) > 1 and top[1][1] > 0 and top[0][1] < top[1][1] * 1.5:
        return '混合'
    return top[0][0]

def sents(text):
    return [s.strip() for s in re.split(r'(?<=[。！？])[”」』]?', text) if s.strip()]

def title_form(name):
    core = name.strip('《》').strip()
    # 书名号/括号包裹 → IP 命名型
    if re.match(r'^[《（(]', name):
        return 'IP命名型'
    if core.endswith('？'):
        return '反问型'
    if re.search(r'\d', core):
        return '数字型'
    if re.match(r'^从.{1,10}到', core):
        return '身份跃迁型'
    # 受虐反击：被/让/遭 + 后续反击动词
    if re.match(r'^(被|让|遭|受)', core) and re.search(r'(我|她|他|反|打脸|悔|掀|怼|收拾|痛快|清醒)', core):
        return '受虐反击型'
    if '让我' in core or '让我' in core:
        return 'X让我Y型'
    if re.match(r'^我(?!的)', core):
        return '第一人称型'
    if re.match(r'^(他|她)', core):
        return '第三人称型'
    if re.search(r'[，,、]', core):
        return '并列短语型'
    if re.search(r'(嫡女|庶女|重生|穿书|军婚|年代|宫斗|宅斗|追妻|火葬场|读心|心声|系统|团宠|虐渣|打脸)', core):
        return '标签词型'
    if len(core) <= 8:
        return '名词短语型'
    return '其他'

def distill(name, lines):
    chs, cur = [], []
    for l in lines:
        if CHAP.match(l):
            chs.append(cur); cur = []
        else:
            cur.append(l)
    chs.append(cur)
    chs = [c for c in chs if c]
    prose = [p for c in chs for p in c]
    full = '\n'.join(prose)
    chars = sum(len(p) for p in prose)
    ss = sents(full)
    slen = sorted(len(s) for s in ss) or [0]
    dlg_p = sum(1 for p in prose if any(c in Q for c in p))
    ends = [c[-1] for c in chs[1:] if c]
    short_ends = sum(1 for e in ends if len(e) <= 25)

    hook_sents = ss[:5]
    hook_tags = []
    for s in hook_sents:
        hits = [lab for lab, pat in FN if lab != '场景白描' and re.search(pat, s)]
        hook_tags.append(hits if hits else ['场景白描'])
    tagset = set(t for ts in hook_tags for t in ts)
    hook_form = '场景白描'
    best = 0
    for form, need in HOOK_FORM:
        n = sum(1 for x in need if x in tagset)
        if n > best:
            best = n; hook_form = form

    chapter_rows = []
    for i, c in enumerate(chs):
        body = '\n'.join(c)
        tags = []
        if i == 0: tags.append('钩子')
        if re.search(PAY, body): tags.append('爽点')
        if re.search(ABUSE, body): tags.append('虐点')
        if i == len(chs) - 1: tags.append('收尾')
        chapter_rows.append(dict(
            no=i + 1, chars=sum(len(p) for p in c), paras=len(c),
            first=(c[0][:36] if c else ''), last=(c[-1][:40] if c else ''),
            last_len=len(c[-1]) if c else 0, tags=tags))

    measures = []
    for lab, pat in MEASURE:
        hits = re.findall(pat, full)
        if hits:
            measures.append((lab, len(hits), str(hits[0])[:18]))
    measures.sort(key=lambda x: -x[1])
    objc = Counter(re.findall(OBJECTS, full))
    obj_chain = [(o, n) for o, n in objc.most_common(6) if n >= 3]
    tail = prose[-6:] if prose else []
    has_mark = any(MARK_LINE.match(l.strip()) for l in prose[-14:])
    substantive = [l for l in prose if not MARK_LINE.match(l.strip())]
    last_line = substantive[-1] if substantive else ''
    end_mode = '其他'
    if has_mark:
        end_mode = '完结标记'
    else:
        for lab, pat in END_MODE:
            if re.search(pat, last_line):
                end_mode = lab; break

    cn_chars = len(re.findall(r'[一-鿿]', full))
    base = dict(
        name=name, genre=classify_genre(full), title_form=title_form(name),
        chars=chars, cn_chars=cn_chars, punct_ratio=round(1 - cn_chars / max(chars, 1), 3),
        n_ch=len(chs), avg_ch=round(chars / max(len(chs), 1)),
        avg_para=round(chars / max(len(prose), 1), 1),
        dlg_ratio=round(dlg_p / max(len(prose), 1), 3),
        sent_median=st.median(slen), sent_p90=slen[int(len(slen) * 0.9)],
        short_end=round(short_ends / max(len(ends), 1), 3),
        hook_form=hook_form, hook_tags=hook_tags, hook_sents=hook_sents[:5],
        chapters=chapter_rows,
        pay_chapters=[c['no'] for c in chapter_rows if '爽点' in c['tags']],
        abuse_chapters=[c['no'] for c in chapter_rows if '虐点' in c['tags']],
        measures=measures[:4], objects=obj_chain,
        end_mode=end_mode, ending=substantive[-3:] if substantive else [],
    )
    return extend(base, chs, full)

def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else '/workspace/distill'
    os.makedirs(os.path.join(outdir, 'cards'), exist_ok=True)
    allcards = []
    for f in sorted(glob.glob('/workspace/corpus_all/*.txt')):
        t, enc = read_text(f)
        lines = clean(t)
        if len(lines) < 40:
            continue
        name = os.path.basename(f)[:-4]
        d = distill(name, lines)
        allcards.append(d)
    with open(os.path.join(outdir, 'cards.jsonl'), 'w', encoding='utf-8') as f:
        for d in allcards:
            f.write(json.dumps(d, ensure_ascii=False) + '\n')
    for d in allcards:
        L = ['# ' + d['name'], '',
             '- 题材：%s ｜ 标题句型：%s ｜ %d 字 / %d 章 / 章均 %d' % (d['genre'], d['title_form'], d['chars'], d['n_ch'], d['avg_ch']),
             '- 段均 %s ｜ 对白段比 %s ｜ 句长中位 %s ｜ 章末短句率 %s' % (d['avg_para'], d['dlg_ratio'], d['sent_median'], d['short_end']),
             '- 钩子形态：%s ｜ 收尾形态：%s' % (d['hook_form'], d['end_mode']),
             '- 度量衡候选：%s' % ('、'.join('%s(%s×%d)' % (m[0], m[2], m[1]) for m in d['measures']) or '未识别'),
             '- 反复物件：%s' % ('、'.join('%s×%d' % (o, n) for o, n in d['objects']) or '无'),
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
    print('cards:', len(allcards))
    json.dump(allcards, open(os.path.join(outdir, 'cards.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

if __name__ == '__main__':
    main()
