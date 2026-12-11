import os, re, glob
from loader import read_text

_P = [
    r'公\s*/?\s*主\s*/?\s*号', r'西\s*图\s*澜', r'书\s*坊', r'闲\s*闲',
    r'[━—═]{3,}',
    r'来源来自网络', r'内容版权归作者所有', r'请麻烦通知我们及时删除',
    r'本书来自', r'本书由', r'如不慎该文本侵犯', r'请于下载后.{0,6}小时内删除',
    r'https?://\S+', r'www\.\S+',
    r'免费小说', r'仅供.{0,8}学习', r'请支持正版', r'加入书架', r'推荐票',
    r'章节报错', r'手机版', r'txt下载', r'记住本书', r'看书请记得',
    r'微信公众号', r'微信号', r'更多资源请加入', r'详情请咨询', r'请加入上家',
    r'本文档只用作读者试读欣赏', r'想看最新完结小说', r'想看流行小说',
    r'想看最新电影', r'想看VIP热门电影', r'知乎盐选', r'备案号',
    r'仅供.{0,10}品鉴', r'★+', r'※', r'◇', r'#{4,}',
    r'[▓█]{2,}', r'本书推荐票', r'最近书荒', r'剧荒', r'看看别人都下了些什么',
    # 盗版站防盗水印（含大量零宽/装饰字符与「找书机器人」话术）
    r'防[\s·*]*盗[\s·*]*印', r'找[丶\s*]*书[\s·*]*机[\s·*]*器[\s·*]*人',
    r'不[\s·*]*踩[\s·*]*坑', r'选[\s·*]*它[\s·*]*就[\s·*]*对[\s·*]*了',
    r'稳[\s·*]*稳[\s·*]*哒', r'稳[\s·*]*定[\s·*]*靠[\s·*]*谱',
    # 盗版站引流文案（网盘售卖合集）——E 阶段实测：557 篇里 242 篇含此类段落，
    # 且常位于文末，导致「末句」判据完全失真（239 篇的末句其实是广告）。
    r'应广大读者要求', r'本店已推出小说合集', r'仅需\s*9\.9\s*元',
    r'购买后进网盘群', r'每天更新小说在群文件', r'合集包含\d*本',
    r'打开淘宝app首页搜索', r'红包到手',
    r'[\u2460-\u24FF]',
]
BOILER = re.compile('|'.join(_P))
_DASH_ONLY = re.compile(r'^[━—═\-=~*_\s.]{6,}$')
_PURE_CN = re.compile(r'^[一-鿿]{2,8}$')


def clean(t):
    out = []
    for l in t.replace('\r\n', '\n').split('\n'):
        l = l.strip()
        if not l or BOILER.search(l) or _DASH_ONLY.match(l):
            continue
        l = re.sub(r'^[\uFEFF\u200b]+', '', l).rstrip('^').strip()
        if not l:
            continue
        if _PURE_CN.match(l) and not re.search(r'[。！？：，、“」』]', l):
            continue
        out.append(l)
    return out


def corpus(dirpath='/workspace/corpus_all'):
    res = []
    for f in sorted(glob.glob(os.path.join(dirpath, '*.txt'))):
        t, enc = read_text(f)
        lines = clean(t)
        if len(lines) >= 40:
            res.append((os.path.basename(f)[:-4], lines, enc))
    return res
