<h1 align="center">brain</h1>
<p align="center"><b>自动为 Claude Code 送上所需记忆的轻量 RAG</b></p>

<p align="center">
  <a href="README.md">English</a> | <a href="README.ko.md">한국어</a> | <a href="README.ja.md">日本語</a> | <b>简体中文</b>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-CC%20BY--ND%204.0-lightgrey.svg" alt="CC BY-ND 4.0"></a>
  <a href="https://claude.com/claude-code"><img src="https://img.shields.io/badge/Claude%20Code-Skill-d97757?logo=anthropic&logoColor=white" alt="Claude Code skill"></a>
  <img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20(beta)%20%7C%20Linux-lightgrey" alt="platforms">
  <img src="https://img.shields.io/badge/lang-ZH%20%7C%20EN%20%7C%20KO%20%7C%20JA-blue" alt="languages">
</p>

<p align="center">
  <a href="https://cdn.jsdelivr.net/gh/FuJiGraphics/claude-brain@media/brain-promo-zh-720p.mp4">
    <img src="https://raw.githubusercontent.com/FuJiGraphics/claude-brain/media/brain-promo-zh-preview.gif" alt="brain 应用预览" width="720">
  </a>
  <br><sub>▶ <a href="https://cdn.jsdelivr.net/gh/FuJiGraphics/claude-brain@media/brain-promo-zh-720p.mp4">观看视频</a>(画面中的项目和记忆是为演示制作的)</sub>
</p>

开始新会话时,Claude Code 几乎不知道你们在上一个会话里一起弄清楚的事情。上周找到的 bug 原因、两个月前定下的规则,都得重新解释一遍。

brain 会从对话中挑出这些内容保存下来。当 Claude 打开相关文件、执行命令或遇到错误时,brain 会**找到匹配的记忆,把一两行放进上下文**。不需要你要求它去搜索。

```
[记忆] 与 `PaymentClient` 匹配的记忆:
- 支付重试会复用幂等键 - 新建一个会导致重复扣款 (`payment-retry-reuses-key`, 2026-10-01)
```

- **自动注入。** 每次读取、编辑、执行命令、报错和提交请求时,钩子都会搜索。没有匹配的记忆就什么都不加。
- **轻量。** 不需要嵌入模型、向量数据库、服务器,想起记忆时也不调用 API。只搜索一个 SQLite 文件,每次钩子耗时的中位数为 68ms。
- **自动积累。** 后台代理只从对话记录中挑出纠正、决定和费力找到的原因写下来,并在每晚合并重复的记忆。
- **属于你自己。** 记忆是你电脑上的 Markdown 文件,可以在应用里阅读和修改。

## 安装

```bash
git clone --single-branch https://github.com/FuJiGraphics/claude-brain.git ~/.claude/skills/brain
bash ~/.claude/skills/brain/scripts/install.sh
```

然后在你工作的项目文件夹里,对 Claude Code 输入一次 `/claude-brain-register`。这个项目就会开始积累记忆,之后照常使用即可。

## 这是怎样的 RAG

RAG(检索增强生成)是先搜索所需资料,再放进模型输入的方式。brain 把它精简成了适合编程会话的形式。

| 步骤 | 常见的 RAG | brain |
|---|---|---|
| 资料 | 按固定长度切分的文档片段 | 从对话中提取的记忆。每条只有一个结论,标题就是结论 |
| 索引 | 嵌入 + 向量数据库 | 一个 SQLite FTS5 文件。标题、索引行(症状、标识符、同义词)和正文的权重不同 |
| 查询 | 用户的问题 | 正在进行的工作:文件名、错误码、API 名、最近 6 次工具操作、请求 |
| 排序 | 向量相似度 | 先看完全匹配的线索,没有时用 RRF 融合 BM25、使用历史和一起打开过的记忆 |
| 注入 | 靠前片段的全文 | 只有一行结论(约 150 字)。需要依据时由 Claude 打开正文 |
| 没有把握时 | 仍然放入靠前的结果 | 什么都不放 |

韩语会去掉助词,英语按词干匹配,`PaymentClient` 这样的标识符也会拆成 `payment` 和 `client` 来找。记忆追加在对话之后,因此不会破坏提示词缓存(安装后 7 个会话的缓存命中率为 98.0%)。

## 基准测试

### 1. 检索性能:三个公开数据集

我们用长期记忆检索中常用的 [LongMemEval](https://arxiv.org/abs/2410.10813)(ICLR 2025)和 [LoCoMo](https://aclanthology.org/2024.acl-long.747)(ACL 2024),以及韩语检索任务 [Ko-StrategyQA](https://huggingface.co/datasets/mteb/Ko-StrategyQA)(MTEB)来测量。所有方法使用相同的文档、相同的问题和相同的评分代码。

<p align="center">
<picture><source media="(prefers-color-scheme: dark)" srcset="benchmarks/public/recall-zh-dark.svg"><img src="benchmarks/public/recall-zh-light.svg" alt="公开数据集检索性能 - 与下表数值相同" width="780"></picture>
</p>

| Recall@5 (%) | 所需模型 | LongMemEval-S<br>419 题 | LoCoMo<br>1,535 题 | Ko-StrategyQA<br>592 题 |
|---|---|---|---|---|
| BM25,按空格切分(LongMemEval 官方基线) | 无 | 74.2 | 29.4 | 38.7 |
| BM25,标准预处理(词素、词干) | 无 | 87.6 | 52.9 | 61.9 |
| **brain** | 无 | **87.6** | **52.5** | **61.9** |
| multilingual-e5-small | 470MB | 90.2 | 48.5 | 76.2 |
| bge-m3 | 2.3GB | 89.7 | 45.6 | 81.5 |

- **不用模型,就达到经过标准预处理的 BM25 的水平。** 比 LongMemEval 官方代码的 BM25 基线高 13.4 个百分点,在 LoCoMo 上高 23.1 个百分点,在韩语上高 23.2 个百分点。每次查询耗时 0.4 到 5.3 ms。
- **与嵌入模型相比,结果因数据而异。** 在两个英语长期记忆数据集上 brain 并不逊色:LoCoMo 上比 e5-small 高 4.0 个百分点,比 bge-m3 高 6.9 个百分点,LongMemEval 上的差距在误差范围内。相反,在韩语百科知识问题(Ko-StrategyQA)上嵌入模型高出 14 到 20 个百分点。当问题和文档用词不同时,语义检索更有优势。
- 即便如此,brain 仍然不用嵌入模型,因为用真实编程记录比较时收益很小:所需记忆进入前 5 条的比例从 31.8% 升到 34.7%,没有达到事先定下的采用标准(+5 个百分点)。

<details><summary>测量方法、95% 置信区间与局限</summary>

- LongMemEval 移植了官方检索评估代码的评分方式,列出的是依据会话**全部**进入前 5 条的比例(recall_all@5)。按其他工具常用的"至少一个进入"(recall_any@5)计算,brain 为 95.9%。
- LoCoMo 以对话轮次为单位,去掉了没有答案的问题(类别 5)。Ko-StrategyQA 从 9,251 篇文档中查找。
- 这些是**检索**性能,不能与其他工具公布的回答准确率相比。
- 测量时只给 brain 原文,没有给它实际使用时才有的结论标题、索引行和使用历史。
- 英语词干处理是看到本测试的首次结果之后加入的。加入之前的数值为 LongMemEval 84.0、LoCoMo 44.7、Ko-StrategyQA 61.9。因此两个英语数值可能比在全新数据上略好。
- 自行测量:先运行 `python3 benchmarks/public/public_eval.py --get`,再运行 `python3 benchmarks/public/public_eval.py`。完整的表格和区间见 [`benchmarks/public`](benchmarks/public)。
</details>

### 2. 编程任务:有记忆与没有记忆

在一个小型 Python 项目上准备 4 个任务,用 3 个模型(Haiku、Sonnet、Opus)各运行两次,开启和关闭共 48 次。由脚本评分(2026-12-22)。

| 任务 | 没有 brain | 有 brain | 每次费用 |
|---|---|---|---|
| 决定只存在于过去对话中的任务(2 个) | 通过 0 / 12 | **通过 12 / 12** | $0.055 → $0.060 |
| 不需要记忆的任务 | 通过 6 / 6 | 通过 6 / 6 | $0.045 → $0.050 |
| 保存的记忆已经过时且错误的任务 | 通过 3 / 6 | 通过 4 / 6 | $0.050 → $0.076 |

第一行是特意设计成"没有记忆就解不出来"的任务。它不代表代码质量普遍提高,而是看所需的记忆能否及时想起并被用上。另外两行用来观察副作用:不需要记忆时没有影响结果,记忆过时时通过数也没有减少,不过为了核实过时的记忆,费用增加了 50%。原始数据:[`coding-ab.json`](benchmarks/2026-12-22/coding-ab.json)

<details><summary>在真实项目中把同一功能做两遍的结果(2026-09-30,2 例)</summary>

模型(Sonnet 5.5)、请求和起始提交都相同,一次用 brain,一次不用。两个 Opus 5.5 评审模型在不知道哪一方是哪一方的情况下评分。

| | 案例 1:转盘小游戏 | 案例 2:弹珠小游戏 |
|---|---|---|
| 评审分数(满分 50,两次平均) | **brain 34** / 不用 29 | **brain 30.5** / 不用 22 |
| 用时 | 9.9 分钟 / 6.9 分钟 | 13.9 分钟 / 4.7 分钟 |
| 费用(按 API 价格) | $2.98 / $1.96 | $3.37 / $1.12 |

差异来自代码和文档里都没有的知识。使用 brain 的一方遵守了两个月前在对话中定下的规则(表格数据以 TSV 交付),并避开了两个已知的坑。代价是时间为 1.4 到 3.0 倍,费用为 1.5 到 3.0 倍。只有 2 例,请当作早期信号看待。原始数据:[`results.json`](benchmarks/2026-09-30/results.json)
</details>

### 3. 会用多少 token

**brain 不是节省 token 的工具。** 它会多用一点 token,换来不再重复同样的解释和同样的错误。

| 测量项 | 数值 |
|---|---|
| 会话所用 token 中记忆的占比 | 中位数 5.6%,约 25,000 token(作者 14 天,211 个会话) |
| 上述 48 次测试的费用差 | 合计 $1.23 → $1.47(+19%) |
| 负责积累记忆的后台代理 | 约占全部 token 的 1.2%(作者 7 天) |
| 如果把记忆全部放进去 | 881 条记忆约 179 万 token,上下文放不下 |

在会话中也能随时看到本次会话用了多少 token,以及记忆占了多少(见下面的[会话内的记忆面板](#panel))。

### 4. 用真实工作记录测量

重放作者最近 30 天的对话记录测得(2026-12-22)。对话记录不公开,但测量代码在 [`benchmarks/replay`](benchmarks/replay),可以用自己的记录测量。

| 测量项 | 数值 |
|---|---|
| 想起的记忆与当前工作相关的比例(455 条,由 Haiku 判断) | 请求 87%,排序检索 78%,命令 78%,读取文件 70%,编辑 61%,错误 52% |
| 所需记忆进入排序前 10 条的比例(505 例) | 47.7% |
| 每次钩子耗时 | 中位数 68ms,95% 在 119ms 以内 |
| 会话打开的记忆中,brain 事先已经想起的比例 | 20.3%(未达到 25% 的目标) |

相关比例是用加入英语词干处理之前的版本判断的。加入之后,想起的记忆有 91% 相同。

## 和其他方法有什么不同

最大的区别在于记忆**在什么时候、由谁判断**进入上下文。以下根据 2026 年 10 月各项目的官方文档整理。

| | 谁来写记忆 | 怎样被想起 | 整理与遗忘 | 存放位置 |
|---|---|---|---|---|
| **brain** | 后台代理从对话记录中提取(+ 用户反馈) | **按文件、命令、错误自动想起**,在需要的那一刻 | 每晚合并、收起、统计使用次数、检查链接 | 本地 Markdown |
| `CLAUDE.md` / rules | 用户(或在要求时由 Claude) | 会话开始时整个载入 | 无 | 本地文件 |
| Claude Code 自动记忆 | 会话中由 Claude | 启动时载入 `MEMORY.md` 开头,主题文件在 Claude 读取时 | 接近上限时提示整理 | 本地 |
| [claude-mem](https://github.com/thedotmack/claude-mem) | 钩子收集,工作进程总结 | 启动时注入最近的会话,用 MCP 搜索 | 文档中没有 | 本地 SQLite |
| [Mem0 MCP](https://docs.mem0.ai/platform/mem0-mcp) | 代理调用 `add_memory` | 需要代理主动搜索 | 开源版只会添加 | 云端或自托管 |
| [Basic Memory](https://github.com/basicmachines-co/basic-memory) | 代理通过 MCP 写笔记 | 需要代理主动搜索 | 手动 | 本地 Markdown |
| [MCP memory 服务器](https://github.com/modelcontextprotocol/servers/tree/main/src/memory) | 代理创建实体 | 需要代理读取或搜索 | 无 | 本地 JSONL |

<details><summary>其他编辑器的记忆功能(Cline、Cursor、Windsurf、Copilot)</summary>

| | 谁来写记忆 | 怎样被想起 | 整理与遗忘 | 存放位置 |
|---|---|---|---|---|
| [Cline Memory Bank](https://docs.cline.bot/customization/memory-bank) | 说 "update memory bank" 时由 Cline | 每次任务读取全部文件 | 无 | 项目 Markdown |
| [Cursor rules](https://cursor.com/docs/context/rules) | 用户(自动记忆在 2.1 中移除) | 始终、按描述、按 glob | 无 | 项目、控制台 |
| [Windsurf memories](https://docs.devin.ai/desktop/cascade/memories) | Cascade 自动写 | Cascade 判断相关时 | 文档中没有 | 本地 |
| [Copilot Memory](https://docs.github.com/en/copilot/concepts/agents/copilot-memory) | Copilot,并附上引用依据 | 使用前用当前分支验证 | 28 天不用即过期 | GitHub 服务器 |
</details>

- **每个会话都需要的少数几条规则**:最适合放在 `CLAUDE.md`,请与 brain 一起使用。
- **很难全部写下来的成百上千个坑和决定**:由 brain 负责。
- **多个工具或多个人共用的记忆**:Mem0、Basic Memory 更合适。brain 只在一台机器上、只配合 Claude Code 工作。

<a name="panel"></a>
## 会话内的记忆面板

安装后,新会话的输入框上方会显示两行。终端和 Claude 桌面应用的 Code 标签页使用同样的界面。

```
记忆已开启 - shop 128 个 - 本次会话 443k 词元,记忆占 25k (5.6%)        [ 关闭 ] [ 面板 ]
刚想起的记忆 +118 词元: 支付重试会复用幂等键
```

- **关闭、开启**:点击后立即生效。对正在休息的项目,[开启] 只唤醒该项目。
- **词元(token)**:始终显示本次会话的用量(新输入 + 输出)和记忆所占的部分,每次想起记忆时显示该记忆的词元数。记忆所占部分按字数估算,统计本身不消耗词元。
- **面板**:显示本次会话想起的记忆及其正文、记忆搜索、词元明细、海马状态和 7 天用量。也可以用 `/brain-panel` 打开。
- 需要支持插件界面的 Claude Code(已在 2.1.354 上确认)。只在这台电脑上运行的会话中显示,云端会话中不显示。不需要的话,请用 `install.sh --no-panel` 安装。

## brain 应用

输入 `/claude-brain-app` 会打开一个手机形状的小窗口。这台电脑以外无法访问。

<p align="center">
  <img src="https://raw.githubusercontent.com/FuJiGraphics/claude-brain/media/brain-shots-zh.png" alt="brain 应用画面 - 项目的大脑、大白话解释、提问" width="100%">
</p>

- **大白话解释**:把 AI 写的简短笔记讲成一句话摘要、为什么记住、什么时候想起。
- **反馈**:点"对,没错"、"变了"、"很重要"、"不再需要"中的一个,再从信箱寄出,海马核实后会修改。
- **提问**:只根据项目的记忆回答,并附上所依据的记忆。
- **喂食、大脑整理**:直接告诉它必须记住的内容,或者让它整理变重的索引。
- **会成长的大脑**:记忆越多,就会从蛋长成宝宝、小朋友、大人、贤者。
- **其他**:海马日志、沉睡的记忆和归档、按项目休息、本周用量、备份。

应用不会直接修改记忆文件。所有请求都会进入海马的任务队列,修改记忆文件的只有海马。

## 命令

大多数命令由钩子直接处理,不消耗 token。

| 命令 | 作用 |
|---|---|
| `/claude-brain-app` | 打开 brain 应用 |
| `/claude-brain-status` | 开关状态、海马的任务与失败、上次夜间整理、最近的回忆、本周用量 |
| `/claude-brain-register` | 立即登记当前项目 |
| `/claude-brain-on`、`/claude-brain-off` | 开启或关闭 brain。后面加 `here` 只对当前项目生效 |
| `/claude-brain-remember <内容>` | 直接告诉它要记住的内容 |
| `/claude-brain-recall <名称>...` | 按文件、符号、API、错误或症状查找记忆 |

<details><summary>其余命令</summary>

| 命令 | 作用 |
|---|---|
| `/claude-brain-config [default\|eco\|quality]` | 选择海马的模型:Sonnet medium / Sonnet low / Opus high。也可以用 `lang zh` 这样切换语言 |
| `/claude-brain-model`、`/claude-brain-effort` | 分别设置海马的模型和 effort |
| `/claude-brain-sleep` | 立即运行夜间整理 |
| `/claude-brain-results` | 查看海马做了什么 |
| `/claude-brain-stop` | 当前任务完成后停止海马 |
| `/claude-brain-update` | 获取新版本(记忆保持不变) |
| `/claude-brain-backup` | 把记忆备份成一个 zip |
| `/claude-brain-run-bench [low\|medium\|high] [recall\|encode]` | 在干净环境中运行回忆和存储基准测试,报告放在桌面(几十分钟) |
</details>

## 费用与隐私

- **回忆**:不会另外调用 API。会话开始时加入项目记忆地图(平均约 3,700 字),工作中加入记忆的一行结论(每个会话平均约 2,900 字,上限 9,000 字)。
- **积累**:海马每个任务运行一次 `claude -p`(默认 Sonnet 5.5,effort medium)。在演示用的记忆库上每个任务为 0.05 到 0.13 美元(按 API 价格)。用 `/claude-brain-config eco` 可以减少。
- **应用的 AI 功能**:调用 Claude Haiku,每次约 0.002 到 0.004 美元。
- 如果你用的是 Pro 或 Max 订阅,这些金额是用量的参考,不是收费。用了多少可以在 `/claude-brain-status` 查看。
- **隐私**:记忆文件只保存在这台电脑上。不过 Claude 会话、海马和应用调用 Claude 时,相关的记忆内容会放进提示词发送到 Anthropic API。海马在需要核实时可能会搜索或读取网页。每天检查一次新版本(`git fetch`),在 `~/.claude/skills/brain/.active/config` 里写上 `update_check=0` 即可关闭。
- **权限**:海马不经确认提示直接运行。git 写操作、`rm`、`sudo` 和修改设置文件都被拒绝规则挡住。详见[海马的权限](#hippocampus-permissions)。

## 安装会做什么、更新、备份

在 Windows 上请用 Git Bash 安装。重复运行结果也一样,修改过的设置文件会备份为 `<文件>.brain-bak-<时间>`。

1. 在 `~/.claude/settings.json` 中注册 brain 的钩子,不会动其他钩子。brain 的钩子不会挡住工具调用。
2. 在状态栏末尾加上 `[BRAIN]` 标记,原来的状态栏保持不变。
3. 在 `~/.claude/CLAUDE.md` 中加一行,说明 `[记忆]` 消息是什么。没有这一行时,Claude 会把记忆当成来历不明的文字而忽略。
4. 安排每天 04:30 运行夜间整理(macOS 用 launchd,Windows 用任务计划程序)。Linux 请自己把 `scripts/sleep.sh` 加到 cron。
5. 创建 `/claude-brain-*` 命令,并根据系统语言设置语言。
6. 把记忆面板(`brain-panel`)安装为 Claude Code 插件。

**登记项目**:brain 只在登记过的项目中工作。最近 7 天内有 3 个以上会话、10 个以上请求的 git 文件夹,每晚会自动登记一个。想马上开始,请输入 `/claude-brain-register`。

**更新**:`/claude-brain-update` 会获取新版本并重新运行安装。如果有你自己改过的文件,它不会覆盖,而是停下来告诉你。

**备份与迁移**:`/claude-brain-backup` 把记忆打包成一个 zip,保存在 `~/Downloads`。在新电脑上安装 brain 后,运行 `bash ~/.claude/skills/brain/scripts/backup.sh restore <zip 路径>`。那台电脑上原有的记忆会移到 `.active/before-restore-<时间>/`。

**卸载**:`bash ~/.claude/skills/brain/scripts/install.sh --uninstall` 会移除钩子、状态栏标记、CLAUDE.md 中的一行、命令和夜间整理计划,并停止海马。在你删除文件夹之前,记忆会一直保留。

<details><summary>2026 年 10 月 5 日之前安装的(只需一次)</summary>

旧版本把记忆文件夹(`cortex/`)的一部分交给 git 管理,所以 `git pull` 会因冲突而停止。只需运行一次下面的命令,就能在保留记忆的同时换到新的结构。

```bash
cd ~/.claude/skills/brain
cp -R cortex .active/cortex-backup          # 先把记忆复制一份
git checkout -- cortex && git pull          # 获取新版本
cp -R .active/cortex-backup/. cortex/       # 把记忆放回原处
bash scripts/install.sh
```

之后用 `/claude-brain-update` 更新就可以了。
</details>

## 常见问题

**只用 `CLAUDE.md` 不够吗?** 对少数几条规则来说它最合适。但它每次都整个载入,要人自己写,也不会自行整理。brain 只取出与当前文件或错误有关的内容。

**Claude Code 的自动记忆可以开着吗?** 建议在 `~/.claude/settings.json` 中加入 `"autoMemoryEnabled": false` 关闭它,因为过时的笔记可能与 brain 的新记忆冲突。已有的笔记可以用 `python3 ~/.claude/skills/brain/scripts/import_memory.py` 交给海马,海马会过滤重复和过时的内容,原文件保持不变。

**记忆错了怎么办?** 在应用里打开那条记忆,点"变了",写下现在的情况,再从信箱寄出。每条记忆都带有核实日期,与当前代码不一致时始终以当前代码为准。

**记忆会不会无限增长?** 每晚合并重复的记忆,45 天(决定和坑为 120 天)没有使用的记忆会被收起。不会删除,收起的记忆仍然可以搜索到。

**只想在某个项目里关闭。** 在那个文件夹里输入 `/claude-brain-off here`,或者在面板里关闭。记忆保持不变。

**团队可以共用吗?** 目前还不行。记忆分别保存在每台机器上。

**在 Cursor 或 Codex 里能用吗?** 不能。它建立在 Claude Code 的钩子之上。

**支持哪些语言?** 应用、命令结果、安装提示和会话中的文字支持中文、英文、韩文和日文。记忆以对话所用的语言积累。可以用 `/claude-brain-config lang en` 这样的命令切换语言。

**能看到会话里放入了什么吗?** 可以在面板和 `/claude-brain-status` 中查看,`~/.claude/skills/brain/.active/recall.log` 保留全部记录。

## 需要了解的地方

- 测量来自一个人的项目(macOS,主要是 Unity/C# 和 VS Code 扩展)。错误按各语言的格式表识别(tsc、MSVC、C#、gcc、clang、swift、javac、Rust、Go、Python、Node、vitest、jest、Java、Kotlin、Ruby、PHP);加了 `| tail` 而以退出码 0 结束的命令,只要输出符合这些格式也算作错误。按打开或修改的文件名回忆的部分与语言无关;命令中的文件能识别常见语言的源码和配置文件扩展名。API 名能识别像 `PaymentClient.Charge(` 这样以大写字母开头的点号写法,以及正在修改的代码里像 `chargeCard(`、`charge_card(`、`Vec::with_capacity(`、`http.HandleFunc(` 这样由两个以上单词组成的函数名。像 `charge.ts` 这样只由一个常见英文单词构成的文件名,只有当这个词出现在项目或技术栈记忆的文件名或标题中时才作为线索。
- Windows 支持目前是测试版。路径、钩子、任务计划程序和应用都已移植并检查过,但还没在真实的 Windows 机器上充分使用。遇到问题的话,欢迎提 Issue 告诉我们。
- 搜索需要词语匹配。用与记忆完全不同的词来问,可能找不到(见上面的 Ko-StrategyQA 结果)。
- 会多用一些时间和 token。比起一次性的脚本,在持续数周以上的项目中收益更大。
- 海马是在你电脑上无人监督运行的代理。虽然设有拒绝规则,如果你不放心,可以把 `scripts/hippocampus-perm.mode` 改成 `acceptEdits`。不过这样海马就无法写入记忆文件,brain 也就不再学习新东西(回忆照常可用)。

## 工作原理

名字借用了大脑的结构。

| 部件 | 在人的大脑里 | 在这个技能里 |
|---|---|---|
| **cortex** | 大脑皮层,巩固后的长期记忆 | Markdown 记忆库。分为 `common/`、`stacks/<技术栈>/`、`projects/<项目>/` 三层,每层有轻量的索引和记忆正文 |
| **thalamus** | 丘脑,筛选感觉并送到意识 | 钩子。把和当前文件、命令、错误相关的记忆交出去,会话开始时展开项目地图 |
| **hippocampus** | 海马,形成新记忆 | 后台的 `claude -p` 工作进程,也是唯一写入 cortex 的角色,负责登记、记录、重放和整理 |
| **sleep** | 睡眠,巩固并遗忘 | 每晚统计使用次数、遗忘、重放剩下的对话、从搜索失败中学习、整理、检查 |

```
[回忆 - 会话内]
工具调用 ─ 钩子 ─▶ thalamus ─▶ cortex 中相关的记忆 ─▶ [记忆] 消息进入会话

[记录 - 会话外]
回合结束、压缩之前、会话结束 ─▶ thalamus ─▶ 重放(清醒时) ──────────┐
每天 04:30 ─▶ sleep ─▶ 重放、搜索失败学习、整理 ─────────────────┴─▶ 队列 ─▶ hippocampus ─▶ cortex
```

Claude Code 本来就会保存的对话记录,充当了短期记忆。同一段对话只处理一次。

<details><summary><b>回忆 - thalamus</b></summary>

钩子挂在 SessionStart、UserPromptSubmit、PreToolUse(Edit、Write、MultiEdit、NotebookEdit、Bash)、PostToolUse(Read、Bash)、PostToolUseFailure(Bash)、SubagentStart、Stop、PreCompact、SessionEnd 上,只在 `cortex/registry.md` 登记过的项目里生效。

| 钩子事件 | 线索 |
|---|---|
| SessionStart | 项目要点、项目的 `INDEX.md`(上限 3,000 字)、技术栈和公共索引(分别 2,000 字、1,200 字)、流程记忆的行 |
| UserPromptSubmit | 只有当请求中的少见词与记忆的标题和索引行明显重合时才回忆,最多 2 条。关闭: `config.sh prompt off` (`/claude-brain-*` 命令也在这里处理) |
| PostToolUse (Read、Bash) | 打开的文件名、以退出码 0 结束的命令输出中的错误 |
| PreToolUse (Edit、Write、MultiEdit、NotebookEdit) | 要修改的文件名、编辑内容中新出现的 API 名 |
| PreToolUse (Bash) | 命令读写的文件名、命令里代码的 API 名 |
| PostToolUseFailure (Bash) | 从各语言错误格式中提取的文件、错误代码、被引用的标识符、异常名,以及项目内栈帧的文件 |
| SubagentStart | 工作文件夹所属的项目,以及说明 `[记忆]` 是什么的一行 |
| Stop、PreCompact、SessionEnd | 不回忆;如果新的对话片段很突出,就开始重放 |

- 没有相关记忆时什么都不输出。每条记忆以一行结论加关键词(文件名)和日期送达(每条约 150 字),依据和正文由会话用 `recall.sh <关键词>` 展开。每次最多 1 到 2 条(Bash 为 1 条),每个会话上限 40 条或 9,000 字(会话开始时的地图另算)。
- 没有逐字匹配的线索时,排名搜索(`ranker.py`)以最近 6 个工具步骤和请求为上下文,选出最接近的一条记忆。它把标题、索引行、正文加权的 BM25 与使用记录、一起打开过的记忆的排名融合(RRF),不够可信时什么都不给。每个会话最多 5 次。索引是一个 SQLite FTS5 文件,不使用外部服务。
- 引用的代码文件一半以上已消失的记忆会标上 `可能已过时`。
- 如果一条线索同时命中 4 条以上不同的记忆,就视为太常见,只保留文件名中带有这条线索的记忆。
- 阈值由重放对话记录确定。我们用 Haiku 判定了 455 条没有用于确定阈值的回忆,与当前工作相关的比例为: 排名回忆 78%、命令 78%、打开文件 70%、编辑 61%、错误 52%、请求 87%(2026-12-22,`benchmarks/replay`)。"不行"之类的结论和命令中的 CLI 名称相关性低,不作为线索。
</details>

<details><summary><b>记录、睡眠与遗忘</b></summary>

| | 清醒时 | 睡眠 |
|---|---|---|
| 开始 | 回合结束、压缩之前、会话结束时在后台开始 | 每天 04:30;错过的话在醒来后补一次;用 `/claude-brain-sleep` 可立即运行 |
| 对象 | 上次处理位置之后新积累的对话片段 | 清醒时没能处理的片段 |
| 条件 | 4,000 字节以上、突出度 6 以上(压缩之前和会话结束时为 3 以上)。同一份记录 20 分钟一次(压缩之前和会话结束时除外),整体每小时 4 次 | 突出度 6 以上,取最高的 4 个 |

突出度的计分:用户纠正 3、表示决定的说法 3、要求记住 5、权限被拒 2、工具失败 1(最多 5)、反复调查 1(最多 3)、请求有 5 个以上时加 1。纠正、决定和要求记住都能识别中文、英文、韩文和日文的说法。

会话可以用 `remember.sh --mark "<内容>"` 把经历中值得记住的内容标记在对话记录里(会话开始时的说明会提到)。标记留在对话记录中,所以会随重放位置一起移动;有标记的片段不论分数都会交给海马。重放摘要会在每个失败的命令(包括被 `| tail` 掩盖的失败)后附上从错误中提取的线索(错误代码、被引用的名称、文件),并在同一命令之后无错误结束时写明这一事实。海马据此把调查到的事实和陷阱按症状、原因、修复、锚点、依据几栏简短记录,并把之后会话会看到的症状写进索引行。

睡眠按以下顺序进行:统计使用次数和搜索失败、遗忘、重放剩下的片段(最多 4 个)并登记 1 个活跃的未登记项目、从搜索失败中学习、整理 3 个片段(按最久没整理的顺序,其中一个名额优先给引用的代码文件已消失的记忆最多的片段)、检查。创建 `scripts/sleep.conf` 并写上 `FORGET_DAYS=60` 这样的行,就能修改默认值。

一条记忆在最后一次使用后过了 45 天(包含决定、坑、事故的记忆为 120 天),它的索引行会移到 `dormant.md`。正文仍然保留,可以搜索到;再次被使用时会回到原来的索引。海马在整理中舍弃的记忆会移到 `_archive/`,可以从应用的归档里找回。不会彻底删除任何东西。
</details>

<a name="hippocampus-permissions"></a>
<details><summary><b>海马的权限</b></summary>

> [!IMPORTANT]
> 海马默认不经确认提示直接运行(`scripts/hippocampus-perm.mode` 中的 `bypassPermissions`)。把 brain 放在 `~/.claude/skills/` 下时,记忆文件夹也在那下面,而 Claude Code 把 `.claude/` 当作受保护的路径,每次编辑都要确认。海马是非交互式的 `claude -p`,没有人可以确认。

- 这个设置只作用于海马进程,你自己的会话权限保持不变。
- 工具只限于 Read、Write、Edit、Grep、Glob、Bash、WebFetch、WebSearch,不接入 MCP 服务器和其他技能。
- git 写操作(`commit`、`push`、`checkout`、`reset` 等)、`rm`、`sudo`、`find -delete`,以及修改其他技能、`settings.json`、`CLAUDE.md`、`hooks/`,都由拒绝规则挡住。在这个模式下拒绝规则依然有效。
- 想关掉的话,运行 `echo acceptEdits > ~/.claude/skills/brain/scripts/hippocampus-perm.mode`。之后写入记忆都会被拒绝(`denied`),只留下判定结果,brain 也不再学习新东西。
</details>

<details><summary><b>设计背后的测量</b></summary>

| 事实 | 依据 |
|---|---|
| 写成命令口吻的钩子文字被怀疑是提示词注入,没有被遵守 | 在 Claude Code 2.1.283 上隔离运行,2026-09-29 |
| 没有 `CLAUDE.md` 里的那一行时,`[记忆]` 被当作来历不明的文字忽略 | 同一天 |
| "修改前先查笔记"的强制规则,在 6,300 次 Edit/Write 中有 20%、在 893 次 Bash 写入中有 32% 没有被遵守 | 拆分前结构的拦截记录 |
| 需要会话主动要求才会运行的整理,实际上从没运行过(队列 668 个任务中记录 322、整理 0) | 拆分前结构的队列记录 |
| 应用调用 Haiku 时,开启思考需 38 秒、0.024 美元,关闭后 6 秒、0.004 美元 | 2026-10-05 |
</details>

<details><summary><b>目录结构与运行要求</b></summary>

```
brain/
├── SKILL.md, commands/        # 控制面板、/claude-brain-* 命令模板
├── agents/hippocampus.md      # 海马的指南
├── scripts/                   # thalamus.py(钩子)、ranker.py, nbsearch.py(搜索)、hippocampus-*.sh、sleep.sh、install.sh、
│                              # update.py、backup.py、register.py、stem.py(英语词干)、lang.py、cli_i18n.py、plat.py …
├── mods/brain-panel/          # 会话内的记忆面板 (Claude Code 插件,后端是 scripts/panel.py)
├── editor/                    # brain 应用 (server.py + web/)
├── seed/cortex/               # 首次安装时使用的记忆库骨架
├── promo/                     # 宣传视频和截图工具(虚构的演示大脑)
├── cortex/                    # 记忆(在这台电脑上成长,不由 git 管理)
└── .active/                   # 运行时状态(不由 git 管理)
```

| | |
|---|---|
| Claude Code | 2.1.28x 或更高(在 2.1.283 上验证) |
| Python | 3.7 或更高(`python3`、`python`、`py` 之一) |
| `claude` CLI | 需要在 PATH 中(海马和应用会调用它) |
| Shell | bash 3.2 或更高;Windows 使用 Git Bash |
| 应用窗口 | Chrome(macOS、Linux)或 Edge(Windows)的应用模式,没有的话用默认浏览器 |
| 系统 | macOS(开发和测量的环境)、Windows(测试版)、Linux(可运行,夜间整理用 cron) |
</details>

## 许可证

[CC BY-ND 4.0](LICENSE)(署名-禁止演绎 4.0 国际)。Copyright (c) 2026 Cheol Jin Choi (FuJiGraphics).

| 项目 | 内容 |
|---|---|
| 商业使用 | 可以。在公司工作中或付费服务里使用都没问题 |
| 分享、再分发 | 保持原样即可 |
| 分发修改版 | 修改过或截取部分的版本不能分发 |
| 署名 | 请注明作者、仓库地址(https://github.com/FuJiGraphics/claude-brain)和许可证 |

如果想分发修改版,请另外联系作者。在你电脑上积累的记忆属于你自己,与本许可证无关。
