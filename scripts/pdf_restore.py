#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PDF 硬换行还原：把「每行固定 45 字」的抽取文本恢复成段落。

背景：D3 校准中发现 PDF demo 25 篇是按固定宽度硬换行的，行尾几乎不以句末标点结束
（实测 244 个非空行里只有 10 行以标点收尾，断行率 0.96）。这会让所有段落级指标失真——
「一字/两字独立成段」在 PDF demo 上命中 96%，纯系换行伪影，不是 AI 特征。

用法：
    from pdf_restore import restore_lines
    lines = restore_lines(raw_text)
"""
import re

CHAP = re.compile(r'^(第\s*\d+\s*章.*)$')
END = re.compile(r'[。！？…”」』）】]$')


def restore_lines(raw):
    """把硬换行文本还原成段落列表。保留章标题行。"""
    lines = [l.strip() for l in raw.split(chr(10)) if l.strip()]
    out, buf = [], ''
    for l in lines:
        if CHAP.match(l):
            if buf:
                out.append(buf); buf = ''
            out.append(l)
            continue
        if buf and len(l) <= 12 and END.search(l):
            out.append(buf); buf = ''
            out.append(l)
            continue
        buf += l
        if END.search(l):
            out.append(buf); buf = ''
    if buf:
        out.append(buf)
    return out