# cf-rating-diary

一个用来撰写《XXX 上分日记》的 Claude Code skill：以锐评口吻复盘任意 Codeforces 选手自建号以来的 contest 历史，挖掘有节目效果的名场面（签到题翻车、单题反复提交不过、爆零、长期消失后回归还掉分等），并逐题拆解代码错在哪、正解是什么。

## 用法

把整个目录作为 skill 安装（放进 `~/.claude/skills/` 或项目 `.claude/skills/`），然后给出一个 handle：

> 给 walili 写一篇上分日记

或直接跑挖数据脚本：

```
python3 scripts/analyze.py <handle>
```

脚本只依赖 Python 标准库，输出写作所需的全部元数据切片（上分史、AC 率、签到命中率、单题反复提交 TOP、爆零场、消失时段、候选名场面时间线）。

## 工作流（两段式）

CF 的题面页和提交源码页都有反爬（Cloudflare / proof-of-work），API 也不含源代码。所以：

1. **脚本自动**抓提交元数据，定位名场面；
2. **人工粘贴**题面和选手代码（命名约定见 `SKILL.md`）；
3. 撰写者自己把题做一遍核对正解，再逐题拆解。

详细步骤、数据来源的可行性验证结论、写作风格要求都在 [`SKILL.md`](./SKILL.md)。

## 目录

```
SKILL.md                     流程与约定
scripts/analyze.py           素材挖掘脚本（CF 公开 API）
examples/walili_diary.md     成品参考文章
examples/walili_materials/   该文用到的题面与选手代码素材
```
