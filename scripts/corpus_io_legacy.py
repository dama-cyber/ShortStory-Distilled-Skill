# -*- coding: utf-8 -*-
"""老论坛（2004-2016 BBS/Discuz）文本的读取与清洗。

与 corpus_io.py 分开：老论坛的水印、论坛导航、章节元信息与竖屏短故事完全不同，
若混入主语料清洗规则会污染已交叉验证过的基线。
"""
import os
import re

# ---- 编码修复 ----------------------------------------------------------
def recover(raw):
    """返回 (text, enc)。可处理 UTF-8 / GB18030 / GBK / Big5 /
    'Big5 被误当 GBK 解码后又存进 UTF-16' 这类二次损坏。"""
    for enc in ('utf-8', 'gb18030', 'gbk', 'big5'):
        try:
            t = raw.decode(enc)
        except Exception:
            continue
        if len(t) < 50:
            continue
        head = t[:3000]
        han = sum(1 for c in head if '\u4e00' <= c <= '\u9fff')
        if han > len(head) * 0.3:
            return t, enc
    for cont in ('utf-16', 'utf-16-le', 'utf-16-be'):
        try:
            t = raw.decode(cont)
        except Exception:
            continue
        if len(t) < 50 or '\ufffd' in t:
            continue
        for src in ('big5', 'gbk', 'gb18030'):
            try:
                rec = t.encode('gb18030', errors='strict').decode(src, errors='strict')
            except Exception:
                continue
            head = rec[:3000]
            han = sum(1 for c in head if '\u4e00' <= c <= '\u9fff')
            if han > len(head) * 0.4:
                return rec, cont + '+' + src
    return raw.decode('utf-8', errors='replace'), 'replace'


def read_text(path):
    return recover(open(path, 'rb').read())


# ---- 老论坛水印 / 导航清洗 ---------------------------------------------
_BOILER = [
    r'予人玫瑰', r'手留余香', r'TXT文学打包区', r'色中色', r'sexinsex',
    r'https?://', r'www\.', r'^\s*<[a-zA-Z/]', r'^\s*\[/?[a-zA-Z]',
    r'发表于第?一?会?所', r'发表于', r'点击[:：]', r'字数[:：]\s*\d+',
    r'^\s*\[?楼主\]?', r'^\s*【?楼主', r'上一主题', r'下一主题',
    r'powered by Discuz', r'Discuz!', r'琅環福地', r'海岸线之文学天地',
    r'^\s*頭狼', r'^\s*退出\s*\|', r'^\s*短消息', r'控制面板', r'站内搜索',
    r'^\s*注册', r'^\s*发贴', r'^\s*积分', r'原创作者',
    r'27txt', r'书香之家', r'小说阅读网', r'欢迎光临',
    r'（?连载\s*\d+', r'^\s*\*\*\*+\s*$', r'^\s*＝{3,}', r'^\s*－{3,}',
    r'本文由.{0,12}私藏', r'版权归作者所有', r'请阅读完毕后\s*\d+\s*小时',
    r'请及时购买正版', r'手机版', r'章节报错', r'求收藏', r'求推荐票',
    r'评论', r'评分', r'沙发', r'置顶', r'加精', r'此主题',
    r'^\s*[（(]待续[.）)]*\s*$', r'^\s*[（(]待续\s*$',
    r'密\s*码[:：]', r'验证码', r'游客来访', r'CRAWL BY',
    r'您的支持', r'是我发帖的动力', r'金币\s*\+\d', r'转帖分享', r'红包献上',
    r'观阴大士', r'联合征文', r'下载次数', r'正文记录版权', r'尽快登陆',
    r'^\s*\d{4}年\d{1,2}月\d{1,2}日\s',
    r'^\s*第[一二三四五六七八九十]+章?\s*$',
]
BOILER = re.compile('|'.join(_BOILER))
_DASH_ONLY = re.compile(r'^[\s\*\-—＝=_~·\.]{4,}$')
_HTMLISH = re.compile(r'<[^>]{2,}>')
_META_PAREN = re.compile(r'^（[^）]{0,20}(连载|完结|作者|字数)[^）]{0,20}）$')


def clean(t):
    out = []
    for l in t.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        l = l.strip()
        if not l:
            continue
        if _HTMLISH.search(l) and len(_HTMLISH.findall(l)) >= 1:
            l = _HTMLISH.sub('', l).strip()
            if not l:
                continue
        if BOILER.search(l) or _DASH_ONLY.match(l) or _META_PAREN.match(l):
            continue
        l = re.sub(r'^[\uFEFF\u200b\s]+', '', l)
        l = re.sub(r'[　\xa0]+', ' ', l)
        l = re.sub(r'\s{2,}', ' ', l).strip()
        if not l or len(l) < 2:
            continue
        out.append(l)
    return out


def corpus(dirpath='/workspace/corpus_new'):
    res = []
    for f in sorted(os.listdir(dirpath)):
        if not f.lower().endswith('.txt'):
            continue
        p = os.path.join(dirpath, f)
        t, enc = read_text(p)
        lines = clean(t)
        if len(lines) >= 40:
            res.append((f[:-4], lines, enc))
    return res
