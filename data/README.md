# 全量蒸馏卡（557 篇）

> `cards.jsonl` 每行一篇，字段说明如下。

| 字段 | 含义 |
|---|---|
| `name` | 篇名 |
| `genre` | 题材（关键词投票，混合=多标签接近） |
| `title_form` | 标题句型 |
| `chars / n_ch / avg_ch` | 字数 / 章数 / 章均字数 |
| `avg_para` | 段落均字数 |
| `dlg_ratio` | 对白段占比（含引号的段占比） |
| `sent_median / sent_p90` | 句长中位 / P90 |
| `short_end` | 章末短句收束率（≤25字） |
| `hook_form` | 钩子形态：场景白描/设定暴击/结果前置/对话切入 |
| `hook_tags` | 前 5 句逐句功能标签 |
| `hook_sents` | 前 5 句原文 |
| `chapters` | 逐章：章号/字数/段数/功能标签/首句/末句/末句字数 |
| `pay_chapters` | 强爽点所在章号 |
| `abuse_chapters` | 强虐点所在章号 |
| `measures` | 度量衡候选：类型/命中数/样例 |
| `objects` | 反复出现的物件链（≥3 次） |
| `end_mode` | 收尾形态 |
| `ending` | 结尾三段原文 |
| `role_pairs` | **（WP4 新增）** 角色关系对：[[类型, 次数], ...]，12 类关系 |
| `reversal` | **（WP4 新增）** 反转：[[类型, 章号, 相对位置, 关键词], ...]，6 型，每型取最早一次 |
| `pay_realize` | **（WP4 新增）** 严格口径爽点兑现：{chapters, first_pos, count} |
| `info_release` | **（WP4 新增）** 信息释放三段边界：{hint_ch, reveal_ch, payout_ch, *_pos} |

字段完整规格见 `references/拆解字段说明.md`。**注意两套爽点口径**：`pay_chapters`（宽松，中位 0.114）
与 `pay_realize.first_pos`（严格，中位 0.357）不可混用。

## 用途

- 写新故事前，按题材检索同赛道参照稿（genre + hook_form + end_mode 组合）
- 拆解某篇：读 `cards/<篇名>.md`
- 校准参数：对照 `references/全量规律.md` 的分位数

## 第二语料集

- `cards_legacy.jsonl`：第二批筛出的 5 篇旧论坛异体裁短篇，字段同 cards.jsonl，另有 tier 字段。
  这些篇目**不并入主基线**，仅用于对照与技法提炼。

## 主语料口径提醒

- `cards.jsonl` 的 chars 为全字符数，cn_chars 为纯汉字数，punct_ratio 为标点占比。
- 所有基线分位数、题材基线、钩子形态分布只统计 cards.jsonl。
