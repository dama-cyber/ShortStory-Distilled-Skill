# ShortStory-Distilled-Skill

> 中文竖屏付费短故事（番茄短故事 / 知乎盐选系）写作与拆解 Skill。
> **全部参数基线来自 557 篇真实商业短故事的全量实测统计**（22 MB / 557 篇 / 逐篇蒸馏卡 + 逐篇深读），
> 不是经验值、不是拍脑袋、不是通用禁用词表。

## 这个 Skill 做什么

把「怎么写一篇能上架的竖屏短故事」拆成可执行的三层：

1. **参数基线**（照着写）——段均多少字、句长中位多少、对白段占几成、章末短句率、爽点间隔、付费卡点位置。
2. **决策表**（动笔前填）——开头成交 5 句 / 对白施压 4 句 / 章末落点 4 句，填不出来就别开写。
3. **机器闸门**（写完跑）——5 道脚本，把「像不像真人商业稿」和「有没有写完」变成可复现的判定。

## 快速使用

```bash
# 取题材文风基准卡（写前照着写）
python3 scripts/style_card.py --genre 婆媳

# 成稿体检：段长、句长、对白密度、章末悬念率（离群双侧判定）
python3 scripts/check_draft.py draft.txt --genre 古言

# AI 味自检：与 557 篇真人商业稿逐项对比
python3 scripts/check_ai_tells.py draft.txt

# 红线检查：元语言、半角引号、升华式收尾
python3 scripts/check_redlines.py draft.txt

# 结构闸门：结尾收束
python3 scripts/check_structure.py draft.txt

# 交付契约校验：字数/章节/引号/付费卡点/爽点双要素/完结标记/元语言
python3 scripts/check_contract.py draft.txt --contract references/templates/设定表.md

# 原创性自检：与语料做句段级雷同比对
python3 scripts/check_similarity.py draft.txt --corpus /path/to/corpus

# 单篇结构拆解 / 参照稿检索
python3 scripts/dissect.py some_story.txt
python3 scripts/find_ref.py --genre 职场 --hook 场景白描 --limit 20
```

主入口见 `SKILL.md`（含 15 条铁律与开写前七问）。

## 文件结构

```
ShortStory-Distilled-Skill/
├── SKILL.md                    # 主入口：15 条铁律 + 开写前七问 + 工作流
├── README.md                   # 本文件
├── LICENSE
├── data/                       # 结构化数据
│   ├── cards.part01~08.jsonl   # 557 篇蒸馏卡（27 字段，结构与参数层）
│   ├── ai_tells_rules.json     # AI 味规则表 85 项（A/E/B 三档）
│   ├── ai_tells_baseline.json  # AI 味基线（557 篇实测分位数）
│   ├── genre_playbooks.json    # 14 流派打法卡
│   └── style_cards.json        # 9 题材文风基准卡
├── references/                 # 方法与参数文档（31 篇）
│   ├── 工艺内核.md              # 钩子机制、章末手法、情绪引擎、收尾范式
│   ├── 写法决策表.md             # 动笔前填的四张表
│   ├── 题材打法库.md             # 14 流派打法卡
│   ├── 平台选题.md               # 五平台读者口味与避雷项
│   ├── 去AI味基线.md             # 85 项特征的语料实测频率与判读法
│   ├── 工具校准记录.md           # 7 项工具修复 + 7 条方法论
│   ├── 外部方法层提炼.md         # 外部项目判据的逐条实测与推翻记录
│   ├── 实战验证报告.md           # 实写两篇后的 9 条修订
│   ├── deepreads/              # 56 份逐篇深读报告（引用已脱敏）
│   └── templates/              # 设定表 / 节拍表
└── scripts/                    # 18 个可执行脚本
    ├── check_draft.py          # 成稿自检（17 项指标，离群双侧判定）
    ├── check_ai_tells.py       # AI 味自检（主判据＝语料偏离度）
    ├── check_redlines.py       # 红线与排版检查
    ├── check_structure.py      # 结构闸门（结尾收束）
    ├── check_contract.py       # 交付契约校验（8 项）
    ├── check_similarity.py     # 原创性自检
    ├── corpus_io.py            # 语料清洗层（含盗版水印/引流文案过滤）
    ├── pdf_restore.py          # PDF 硬换行段落还原
    ├── dissect.py              # 单篇结构拆解
    ├── find_ref.py             # 参照稿检索
    ├── style_card.py           # 题材文风基准卡
    ├── playbook.py             # 输出流派打法卡
    └── distill_corpus.py       # 语料→蒸馏卡管线（换语料照做）
```

## 版权与分发边界（重要）

本仓库公开的是**结构与参数层**：

- 557 篇语料是**已发表的商业稿**（含盗版采集站来源），其**正文原句受版权保护**。
- 因此本仓库**不含**语料原句：`data/cards.part01~08.jsonl` 保留 27 个结构字段（字数、章数、钩子形态、度量衡、物件链、
  爽点位置、节拍比例…），剥离了 `hook_sents` / `ending` / `chapters.first` / `chapters.last`；
  深读报告中的 812 条原句引用已替换为占位符。
- 原句层作为**补丁包**单独提供（不随本仓库分发）。

补丁包用法：

```bash
# 打印某篇完整卡（含原句）
python3 scripts/find_ref.py --show 《某篇》 --patch /path/to/patch/data/cards.jsonl

# 原创性自检（钩子撞车检测需要原句）
python3 scripts/check_similarity.py draft.txt --cards /path/to/patch/data/cards.jsonl
```

不给 `--patch` 时脚本不会崩：`--kw` 只在篇名里搜，`--show` 只打印结构并标注「原句见补丁包」。

**另需注意**：仓库中保留了 557 篇**作品标题**（`cards.part01~08.jsonl` 的 `name` 字段、`references/语料索引.md` 的篇名列）。
标题是作品的识别标识，用于检索与去重，不是正文内容。

## 这套方法最有价值的三个结论

1. **AI 味在当前样本下不可检测。** 把 AI 样本的排版差异（半角引号）归一后，AI 与真人在 85 项特征上
   分布完全重叠——100% 的 AI 样本落在真人分布范围内。此前「真人误判 0.14% / AI 命中 97%」的结果
   全部来自 markdown 排版差异，不是写作差异。所以 `check_ai_tells.py` **不再声称检测 AI**，
   只做两件可靠的事：挑出「稿件残留」（编辑痕迹），和指出「偏离真人商业稿多少」。
2. **对照样本的格式必须归一，否则你测的是排版不是写作。**（方法论第六条）
3. **外部项目的阈值不是通用的。** `novel-humanizer-zh`（MIT）的七条判据在我方语料上六条不成立，
   其中三条方向相反；唯一成立的破折号一条，外部给的阈值也会误伤 12.4% 的真人稿。
   （方法论第七条，详见 `references/外部方法层提炼.md`）

## 与本仓库同作者的其它项目

- `cognitive-novel-pmcsf` —— PMCSF 框架的中文短篇生成 Skill
- `Distilled-Novel-Toolbox` —— 网文写作工具箱
- `magic-distillation` —— 从说部文字中提取格调印记的蒸馏器

## 致谢

感谢真诚、友善、团结、专业的 [LinuxDo 社区](https://linux.do/latest)，让我学到很多 AI 相关的知识和玩法。

> LinuxDo — 学 AI，上 L 站

## License

MIT（见 `LICENSE`）。**但请注意**：本仓库的**参数与结构数据**来自已发表商业稿的实测统计，
不含其正文原句；分发与再创作请遵守上述版权边界。
