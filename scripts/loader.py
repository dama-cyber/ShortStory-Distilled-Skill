import os, glob, re, json, statistics as st
from collections import Counter

def read_text(path):
    d = open(path, 'rb').read()
    for enc in ('utf-8', 'gb18030', 'gbk'):
        try:
            return d.decode(enc), enc
        except Exception:
            continue
    return d.decode('utf-8', errors='ignore'), 'ignore'

def load_corpus(dirpath='/workspace/corpus'):
    out = []
    for f in sorted(glob.glob(os.path.join(dirpath, '*.txt'))):
        t, enc = read_text(f)
        t = t.replace('\r\n', '\n').replace('\r', '\n')
        out.append(dict(file=os.path.basename(f), name=os.path.basename(f)[:-4], enc=enc, text=t))
    return out
