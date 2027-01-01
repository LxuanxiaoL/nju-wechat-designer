# nju-wechat-designer · 南大研会图文设计

给南京大学研究生会的美编使用。把文案、照片和署名交给 AI，制作并保存可继续编辑的秀米图文，导入拼接长图作为封面，另交拼图、横封和方封。也可单独读往期文章、检测微信 HTML、排查动效或保存后空白。各客户端共用同一份设计规范、案例库、脚本与素材。默认保存草稿，不发布。

## 1. 安装与首次调用

**只选你正在用的客户端。** 复制对应的安装指令交给 AI，或按下方命令手动安装。需要本地文件和运行 Python 3.10+ 的权限。安装、更新和自检只用 Python 标准库，基本安装不需要 Node.js、生图密钥或秀米会员。安装不会代你登录或配置其他客户端。

| 客户端 | 默认个人安装位置 | 新对话如何指定技能 |
| --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `~/.agents/skills/nju-wechat-designer/`，兼容 `$CODEX_HOME/skills/` 和已有的 `~/.codex/skills/` | `$nju-wechat-designer` |
| [Antigravity](https://antigravity.google/docs/skills/) | `~/.gemini/config/skills/nju-wechat-designer/`，也识别共享目录 `~/.agents/skills/` | `/nju-wechat-designer` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/nju-wechat-designer/`，支持 `CLAUDE_CONFIG_DIR` | `/nju-wechat-designer` |
| [WorkBuddy 桌面端](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market) | `~/.workbuddy/skills/nju-wechat-designer/`，也可上传单技能 ZIP | 在新任务里说「请使用 nju-wechat-designer 技能」 |

`~` 是你的用户主目录，Windows 对应 `%USERPROFILE%`。源文件在 [skills/nju-wechat-designer](skills/nju-wechat-designer)。安装后，`SKILL.md` 应直接位于技能目录下，与 `agents`、`assets`、`references`、`scripts` 同级。请保留这四个目录。下文针对本机执行环境，云端会话未必能访问电脑上的安装、素材和登录状态。

### Codex

**让 AI 自行安装**

~~~text
请为当前 Codex 安装 nju-wechat-designer。先检查已有安装，有同名副本时保留本地修改，按技能的更新流程核对版本。
新装请用 $skill-installer 从 https://github.com/LxuanxiaoL/nju-wechat-designer/tree/main/skills/nju-wechat-designer 安装。
参数为 --repo LxuanxiaoL/nju-wechat-designer --path skills/nju-wechat-designer --ref main，下载失败再试 --method git。
若无此安装器，请取仓库 main 到临时目录，在仓库根目录运行 python -B -X utf8 skills/nju-wechat-designer/scripts/install.py codex。
在安装目录运行 python -B -X utf8 scripts/selfcheck.py，macOS 可用 python3。告诉我实际路径和检查结果。
~~~

**第一次使用**　新建对话或重启客户端，输入下面的请求。制作时优先用 Codex 内置浏览器。

~~~text
$nju-wechat-designer 把附件的校园活动回顾排成一篇新的秀米图文。更新后先读原稿署名，再用同一组询问框让我选标准模版或主题混合制作，只补问缺少的署名。收到答复后再查秀米，保存后重开复查，不发布。
~~~

### Antigravity

**让 AI 自行安装**

~~~text
请为当前 Antigravity 安装 nju-wechat-designer。将 https://github.com/LxuanxiaoL/nju-wechat-designer 的 main 下载或克隆到临时目录。
在仓库根目录运行 python -B -X utf8 skills/nju-wechat-designer/scripts/install.py antigravity。
已有同名副本时先识别实际加载的目录，按更新流程保留本地改动，不装第二份。
进入安装目录运行 python -B -X utf8 scripts/selfcheck.py，macOS 可用 python3。报告目录和自检结果。
~~~

**第一次使用**　在本机 App、IDE 或 CLI 输入下面的请求。App 优先用内置浏览器。若 IDE 或 CLI 需要连接外部 Chrome，会先确认能否使用。[浏览器说明](https://antigravity.google/docs/browser/)

~~~text
/nju-wechat-designer 根据附件做一期校园摄影创意稿。用实拍和原创线稿贯穿全文，设计一处可反复开合的内容，保存为新秀米图文并复查。
~~~

在 [Antigravity 排版](skills/nju-wechat-designer/references/antigravity.md)时，AI 负责复制、切回本篇、点击正文并先主动尝试粘贴。成功后直接检查画布、保存和重开。只有失败且确认没有插入时，才会请你在秀米正文粘贴一次。正常流程无需你在本地核对页试粘。

若同一台电脑已有 Codex 副本，也可按 [Antigravity 的目录发现说明](https://antigravity.google/docs/customization-discovery/) 在 `~/.gemini/config/skills.json` 的 `entries` 中加入 `{"path":"~/.codex/skills","include_only":["nju-wechat-designer"]}`。只合并这一项，保留原配置。已能从 `~/.agents/skills/` 发现时无需配置。

### Claude Code

**让 AI 自行安装**

~~~text
请在当前 Claude Code 的个人技能目录安装 nju-wechat-designer。把 https://github.com/LxuanxiaoL/nju-wechat-designer 的 main 取到临时目录。
在仓库根目录运行 python -B -X utf8 skills/nju-wechat-designer/scripts/install.py claude-code。
尊重 CLAUDE_CONFIG_DIR。若已有同名技能，请保留自定义文件并走已有副本的更新流程。
从安装目录运行 python -B -X utf8 scripts/selfcheck.py，macOS 可用 python3。报告实际路径和检查结果。
~~~

**第一次使用**　在交互式会话中输入下面的请求。若命令未出现，可运行 `/reload-skills` 或新开会话。进入秀米需要可用且已获准的浏览器，例如 [Claude Code 的 Chrome 集成](https://code.claude.com/docs/en/chrome)。只跑本地脚本不会自行打开 Chrome。

~~~text
/nju-wechat-designer 对照我给的两份 HTML，找出保存后丢失的图片、样式或点击动作，保留原文件，生成修正版并说明哪些检查实际跑过。
~~~

### WorkBuddy

**让 AI 自行安装**　适合能在本机运行命令的桌面会话。以下指令让 AI 处理公开仓库的本地文件。WorkBuddy 的市场搜索只安装已上架技能，本项目无需上架。[技能管理说明](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)

~~~text
请为 WorkBuddy 安装本地自定义技能 nju-wechat-designer。将 https://github.com/LxuanxiaoL/nju-wechat-designer 的 main 取到临时目录。
在仓库根目录执行 python -B -X utf8 skills/nju-wechat-designer/scripts/install.py workbuddy。已有同名技能时先保留本地修改并按更新流程处理。
若环境只允许界面导入，请改用 python -B -X utf8 skills/nju-wechat-designer/scripts/install.py workbuddy --zip nju-wechat-designer.zip，在可写目录生成新包并给我路径。已有同名文件时换新文件名。
macOS 可用 python3。安装后在技能目录运行 python -B -X utf8 scripts/selfcheck.py，检查是否出现在已安装技能中。若仅完成打包，明确告诉我还要导入。
~~~

**手动导入**　已有单技能 ZIP 时，打开「专家·技能·连接器 → 技能 → 添加技能 → 上传技能」，选择包含一个 `nju-wechat-designer/` 文件夹的 ZIP。在「已安装」确认开关打开，再新建任务。GitHub 的整仓库 ZIP 需要先解压再打包，不能直接上传。也可以单独压缩 `skills` 里的 `nju-wechat-designer` 文件夹。[本地技能与迁移说明](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/FAQ)

**第一次使用**　直接在新任务中点名技能。若要操作秀米，优先用右侧内置浏览器，首次配置见「设置 → 智能体 → 浏览器操控」。[WorkBuddy 浏览器说明](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Right-Sidebar)

~~~text
请使用 nju-wechat-designer 技能，把附件做成研会活动预告。更新后先读原稿末尾和表格，再在同一轮让我选择是否使用标准模版，只问仍缺的署名。收到答复后再用内置浏览器核实秀米登录，受阻就当场告诉我，不要自行改交 HTML。若我选不用，请从照片细节设计题花、正文框和图注。用内置浏览器保存到秀米，不发布。
~~~

**仅 WorkBuddy**　[桌面端实操补充](skills/nju-wechat-designer/references/workbuddy.md)说明本次会话怎样找到连接器、如何处理标题已变却截不到画面、点击超时或输入框只显示已有值。Windows 系统文件窗口不出现在网页中时，可先用随包助手只读检查。其他客户端不用操作这些入口。

### Windows 豆包工作

本机已用豆包工作内置浏览器排版时，在任务里点名 `nju-wechat-designer`。已通过 Git 克隆完整仓库的，直接使用内层 `skills/nju-wechat-designer/SKILL.md`，按[克隆副本说明](skills/nju-wechat-designer/references/update.md)更新，勿另装同名副本。

制作秀米整稿时，标题和摘要仍用浏览器填写。正文用[豆包工作桌面粘贴](skills/nju-wechat-designer/references/doubaowork.md)。确认本篇原生格式后，由已获准的桌面控制绑定当前窗口，单击正文并确认焦点，发送一次系统级 `Ctrl+V`，回读结果并释放控制。发现组件增加、部分正文或状态不明时禁止重贴。仅在桌面控制不可用且确认未插入时请用户手动粘贴一次。脚本自身不发送按键。

### 手动安装或只在一个项目里使用

在 GitHub 选择 **Code → Download ZIP** 并解压，或用 `git clone --depth 1 --branch main https://github.com/LxuanxiaoL/nju-wechat-designer.git`。进入含 `README.md` 的仓库根目录，从下表选择一条命令。Windows 上的 `python` 可换成 `py -3`，macOS 和 Linux 通常用 `python3`。

| 目标 | 只运行本行 | 加 `--project "已有项目根目录"` 后的相对位置 |
| --- | --- | --- |
| Codex | `python -B -X utf8 skills/nju-wechat-designer/scripts/install.py codex` | `.agents/skills/` |
| Antigravity | `python -B -X utf8 skills/nju-wechat-designer/scripts/install.py antigravity` | `.agents/skills/` |
| Claude Code | `python -B -X utf8 skills/nju-wechat-designer/scripts/install.py claude-code` | `.claude/skills/` |
| WorkBuddy | `python -B -X utf8 skills/nju-wechat-designer/scripts/install.py workbuddy` | `.workbuddy/skills/`，也识别[已有的开发项目目录](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Project) `.codebuddy/skills/` |

- **先看位置**　给任一命令加 `--dry-run`，只检查文件并显示目标。配置了 `CODEX_HOME` 或 `CLAUDE_CONFIG_DIR` 时，使用对应目录下的 `skills`。Codex 自带安装器通常使用 `~/.codex/skills/`。在无自定义目录的电脑上，随包脚本会优先复用已有副本，全新安装才使用表中的默认路径。不要在同一客户端可见的位置重复安装。
- **只有单技能 ZIP**　解压后进入带 `SKILL.md` 的目录，把表中脚本路径缩短为 `scripts/install.py`。若只需生成供 WorkBuddy 上传的单技能包，在仓库根目录运行 `python -B -X utf8 skills/nju-wechat-designer/scripts/install.py workbuddy --zip nju-wechat-designer.zip`。指定未占用的文件名，输出目录要已存在。
- **验证**　安装器会校验发行清单，先在临时目录做离线自检，再安装。到打印出的技能目录运行以下命令。第一条应显示「离线检查通过」，第二条应返回一条标准模版案例。脚本自检不代表客户端已加载，也不代表真实秀米稿已保存。

~~~sh
python -B -X utf8 scripts/selfcheck.py
python -B -X utf8 scripts/examples.py --primary --style 南大研会标准模版 --limit 1
~~~

## 2. 制作流程与示例

**先检查更新。** 每项新任务、每篇新稿或另起一版前，AI 按技能入口检查 GitHub 的 `main`。第一次失败后等 2 秒再试一次。两次失败后由 AI [独立比对并拉取](skills/nju-wechat-designer/references/update.md)。两条路径都失败时，告知原因，只可用通过自检的本机版。批量稿逐篇检查，同一篇续改不反复检查。

**先读文案，再只问缺项。** 所有客户端在更新后都会先核对本期文案、Word 末尾和表格、另附名单及消息。未定风格和缺失署名在[同一轮](skills/nju-wechat-designer/references/clients.md)询问。原稿已有的岗位、单位和姓名直接保留，名单齐全就跳过署名题。

1. **风格**　纪实稿逐篇选「南大研会标准模版」或「按本篇主题混合制作」。原创创意稿可以指定参考风格，也可以交给 AI 自主设计。
2. **文末署名**　只补问美编、责编、审核中缺少的项，以及本期已列出但未填的其他岗位。不要求重新填写整份名单。比如原稿已有供稿和文编，你在补问中答“美编填指定人，其余留空”，成稿保留原有供稿、文编，补入美编，只把尚缺的责编和审核姓名留空。若只缺审核，就只问审核。详见[原稿署名与补充答复的合并规则](skills/nju-wechat-designer/references/brand.md)。

**收到答复后再查秀米。** AI 会调用当前客户端的内置浏览器，进入「我的图文」或指定稿件。若未登录，会请你在当前标签登录。核实可编辑画布和保存入口后才开始制作，包括本地试排。只交付 HTML 的新稿也先确认风格和名单，跳过秀米检查。同篇同版续排沿用答复，纯读稿和技术排障不问。

**WorkBuddy 没找到浏览器时会主动复查。** 首次工具列表缺少浏览器、没有现成标签或缺少 Playwright，都不能直接判定没有内置浏览器。AI 会再次查找浏览器操控能力并尝试连接。若仍无法操作，会说明已做的检查和受阻步骤，登录状态记为未核实。需要配置时，入口在「设置 → 智能体 → 浏览器操控」。需要外部浏览器时先征得同意，Mac 上不会自动打开或接管独立浏览器。[各客户端的开工检查](skills/nju-wechat-designer/references/clients.md)

**所有调用本技能的 AI 都要处理首帧延迟。** Codex、Antigravity、Claude Code、WorkBuddy 和其他客户端刚打开秀米或切换页面时，若截图暂不可用、仍显示旧画面或加载页，AI 会[先核对原标签和可见控件](skills/nju-wechat-designer/references/clients.md)，在同一标签间隔重试截图。确认画布可编辑后可以继续基于控件的操作，排版效果仍需看到实际画面才能验收。[新建和上传](skills/nju-wechat-designer/references/native.md)没有立即反馈时，先查新标签、已有草稿或文件选择器，避免重复点击。

**遇到阻碍先暂停。** 没有取得浏览器控制、需要登录或目标稿只读时，AI 会立即告诉你，恢复后接着做。不会擅自改交本地 HTML、压缩图片包，或把替换图库地址、设置跳转留给你。仅在你明确要求 HTML、本地稿、只读或检测时才跳过秀米。公众号后台与秀米是两个独立环境，无需为了排秀米稿先登录公众号后台。

秀米整稿写出本地校对页之前，`native.py` 会检查[本篇开工记录](skills/nju-wechat-designer/references/native.md)。程序只检验记录是否完整且对应本稿，浏览器操作与保存后的复查由当前客户端实际执行。

**模型不能生图也能排版。** 技能不捆绑生图模型或 API。优先检查会话里有没有可用的生图工具。即使文字模型不能出图，只要宿主提供了可调用的图像工具，仍可生成插画和主标题字形。WorkBuddy 的[生图入口](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Design-Idea)和具体会话的调用权限需分别确认。没有生图工具时，AI 仍可用照片、授权素材、自绘 SVG 线稿、题花和秀米组件做完整设计。需要特定生成画面时会列出缺图和要求。看图、上传和保存分别取决于当前会话的能力。

**纪实稿按本篇选择制作。** 选用标准模版时优先调用 [standard_layout](skills/nju-wechat-designer/scripts/standard_layout.py) 的导语、正文框和分隔函数。选「不使用」时按本期内容混合制作。原创创意稿自主设计。只读旧文、排查页面问题或续改同一版时不用重答。

**两种稿型共用固定首尾。** 秀米整稿调用随附的 [`apply_brand()`](skills/nju-wechat-designer/references/brand.md)，按顺序放入动态刊头、正文、「南大研会」双黄线落款、当期分工与动态关注尾图。固定落款和署名始终保留官方白底。保存后重开，看左右两条 2 px 浅金黄线是否等长，中央紫字是否清晰。

**正文小标题可以用系统字体，同级尽量共用一套题签。** 每个小标题都要有独立设计。除了边框、底色或条带，还可以[用笔触托字、插画围合、留白塑形，或让标题嵌在分隔线和页签中](skills/nju-wechat-designer/references/direction.md#小标题与正文插画)。可自创新做法，无需额外套框。纪实稿的小标题保留可编辑文字。框形、字体、配色、留白和插画位置尽量保持一致，装饰复杂度也要统一。可随章节更换小插画和编号，长标题自然换行、框高随之调整。不同层级可用繁简区分主次。标准模版沿用对应层级的题签。保存后逐个检查，再按层级并排比较，包括横滑和展开后的标题。

小标题可以左对齐或居中，既能用随字宽的小签，也能用接近整栏的宽幅标题卡。由 AI 按本篇内容与构图选择，同级尽量统一。卡内可组合小插画、原稿已有的时间地点与标题，长标题按语义换行。

**排版检查仅供参考，无须清零。** 为满足用户或本期文案的明确要求可直接破例，无需确认。其余情况默认遵守规则。AI 可自由选择规则允许的构图。若仅为美观确有必要破例，AI 会先通过询问框说明位置、原因和守规方案，获明确同意后再实施。未同意就按原规则排。排版提示不会进入正文，错漏、遮字、交互失效和保存异常仍需处理。

**开头和结尾部分也要有画面。** 非标纪实稿和原创创意稿会把首图中的元素带进导语，在结尾部分用变化后的图形或小景呼应开场。中段的页边、图注和章节过渡也有本期设计的细节。背景保持统一，图案和色块有疏有密，避免从头到尾只有同色空底和重复的框。固定白底落款与标准模版保持原样。

**同题材也会逐篇重新设计。** 非标纪实稿和原创创意稿都会从本期文案、照片和场景中找灵感，为正文多画应景的小插画，制作配套的小组件。即使你没指定，AI 也会主动探索适合本篇的摆法。用真实素材试出不同的构图与阅读节奏，再把最合适的一种贯穿整篇。即使连续做两篇运动会回顾，也要从各自最有表现力的细节出发。除非你指定沿用某版，不能只换照片、改颜色就沿用上一期。

```text
请用 nju-wechat-designer 技能给附件里的文案排版。更新后先读原稿，保留已有署名，同轮只问未定风格和缺项，再核实秀米登录。
保持全篇统一。纪实稿保留可编辑正文，非标首页的标题随插画一起出图。创意稿优先把文字排进图片。保存到秀米并复查，给我编辑链接，不要发布。
```

### 示例一　纪实稿 · 先确认本号标准模版

适合会议纪要、活动回顾等。重点是讲清现场发生了什么，让照片和图注准确对应。纪实稿仅将非标文内首页的主副标题固化在图中。标准模版的标题以及各类纪实稿的章节标题、导语、正文、图注、数据和署名都保留可编辑文字。原有校徽、证书和实拍中的字保留原样。

**所有纪实稿的导语和正文都按自然段排版。** 每段首行缩进两个汉字（`2em`），居中段落不缩进。续行回到文字栏左缘。标题、图注、题签和署名沿用各自的对齐方式。

**仅纪实新闻稿统一字号与间距**，标准模版和非标设计均适用。根据当期稿件内容判断，预告、招募等其他体裁不因使用纪实模版就套用。

| 文字 | 字号 | 行高 | 字距 | 段前、段后 |
| --- | --- | --- | --- | --- |
| 导语、正文、结语 | 14 px | 2 倍（28 px） | 1 px | 0 |
| 图注、文末分工署名 | 12 px | 2 倍（24 px） | 1 px | 0 |

标题和题签按原层级设计，「南大研会」保留双黄线与 16 px 紫字。秀米排版计划在顶层写 `"news": true`，HTML 检查在 `--layout standard` 或 `--layout documentary` 后加 `--news`。

**保留文案中的加粗。** 加粗用色沿用排版的分区。开头和结尾部分各自可以包含多个自然段或文字框，每处加粗都取所在段落的主题色，南大研会标准模版用研会紫 `#6A005F`。颜色与文字下方的实际底色相同或接近时，取同色系更深的色阶。中间段落只加粗，不改字色。Word 可直接保留行内粗体片段，其他文案按[秀米组件说明](skills/nju-wechat-designer/references/native.md)标记。保存并重开后对照原文复查。

**图文上下留白按相邻元素设置下限。** 标准、非标和创意稿遇到下列组合都执行。按手机阅读尺寸计算额外的竖向间距，可随构图、照片比例和阅读节奏加大。已有留白足够就保留，只补不足的部分。

| 上一项 | 紧接的下一项 | 最小额外间距 |
| --- | --- | --- |
| 正文 | 实拍图片 | 10 px |
| 实拍图片 | 图注 | 5 px |
| 图注 | 下一段正文 | 5 px |
| 图注 | 下一张实拍图片 | 10 px |

同一处只计一次。把间距放在相邻组件之间，不用空行，不改变新闻稿文字段前段后为 0 的规则。图注要能看出属于哪张照片，同组图注和照片宜比两组照片之间靠得更近。秀米原生组件用 `native.photo()` 标注实拍，保存后可按[实测方法](skills/nju-wechat-designer/references/review.md)逐一复核。

**[南大研会标准模版](skills/nju-wechat-designer/references/standard-layout.md)的简约体现在细线和留白上。** 小标题要有独立的紫色题签，可以按栏目自行设计，同一级的样式保持一致。每组正文使用白底极简文本框，去掉淡紫铺底。同一节的文字、配图与图注可以共框。大段内容、连续多段和结语都要有框。

**所有稿型的正文栏均居中占所在文本框净宽的 90%。** 扣除边线后两侧各留 5%。只限制框内图片，普通单图与正文左右对齐，小图可以更窄。把图文放在同一个 90% 内容栏里，栏内图片设为 100% 即可。框外独立图片、首图、连续拼图和官方首尾保留各自宽度。

**排版要求以谁为准？** 你在本次对话里提出的明确要求和交付的当期文案，优先于 Skill 默认规则、模板和往期样例。你后来更正的部分按更正执行。其他部分才由 AI 按稿型自主设计。

**横图如何排？** 如果你在消息或本期文档中写明“这四张排成四宫格”，即使全是 16∶9 的横图，也会按原定顺序排成静态两行两列。仅有四张照片不会自动推定为四宫格。未指定排法时，两张宽大于高的配图禁止静态左右并排。默认上下排，也可以做成真正能左右滑动的图组，优先一屏一张。标准模版、非标纪实稿和原创创意稿都执行。

**读者怎样知道哪里可以点？** 每张有链接的图、每个可点击的卡片或文字链接，都要有明确指向该处的插画箭头，或“点击图片查看原文”“点此报名”等清楚的文字。滑动与点击分别提示。保存后按[组图与链接验收](skills/nju-wechat-designer/references/review.md#组图与链接逐项验收)逐个复查。

**南大研会标准模版最简约。** 所有自主设计都要比它丰富。非标纪实稿统一按[主题混合制作](skills/nju-wechat-designer/references/hybrid-layout.md)。可从秀米模版取结构，也能从头搭建。每个主体章节都用可编辑的文字框承载内容，配合题签、图注和有实际用途的小组件。

**首图和分享封面的标题怎么做？** 文内首图、横版和方版分享封面沿用同一套主标题字形。仅会议记录、正式会议纪要及政治、法律等敏感题材的高度正式文稿用黑体或宋体。**其余文稿的主标题字形必须生成，禁止直接套用系统自带字体。** 在标题清晰易读、符合稿件气质的前提下，尽量加入艺术效果，让字形与画面相互呼应。具体手法由排版者自行决定，不预设字体风格。

可以让模型随画面生成主标题，也可单独生成字形，逐字校对后按各版比例重新构图。标题的轮廓、色彩和留白都可以参与构图。字形本身已有表现力时无需叠加特效。标准模版只对两版分享封面执行这项要求。正文小标题仍可用系统字体，正文、图注和署名沿用原规范。详见[首图与分享封面题字](skills/nju-wechat-designer/references/direction.md#首图与分享封面题字)。

**点进文章，刊头后先看到什么？** 标准模版沿用双辟邪紫框导语。非标纪实稿首页优先用扁平插画或手绘，也可从[首页画法](skills/nju-wechat-designer/references/hybrid-layout.md#首页可以怎么画)中自由选用或组合手账拼贴、线描淡彩、剪纸、双色套印、简洁拟物等手法。标题放在首图中间区域，避开顶部和底部。具体画什么、怎么布局由 AI 结合当期文案自由设计。标题和插画合成一张半屏到一屏的首页图，上传秀米「我的图库」后通栏插入。优先低饱和主色，让图的下缘和左右下角自然接到正文两侧底色。标题在不同手机上随图缩放，改字时从分层源稿重新导出替换。秀米的文章标题栏仍正常填写，文内不再叠加标题组件。封面和首段导语都不用实拍，现场照片放在导语之后的对应段落。分享列表的横封和固定刊头都另算。原创创意稿可以让题画、故事首幕或互动入口兼作开场，按叙事安排高度。[往期稿的三种开场](skills/nju-wechat-designer/references/style-selection.md)可供对照。

**非标纪实稿的前言尽量和正文用不同版式。** 用封面下缘的颜色和画面细节承接导语。如果边框会切断画面，就让文字直接落在连续的有色底上，两侧留足空间。从第一节开始再用完整的主题文字框。标准模版保留双辟邪导语框。

**有结语就单独排。** 结语与开场呼应，沿用全文的颜色与字形，重新安排插画、文字和留白。末章正文框到此结束，结语之后再接双黄线落款与署名。没有结语的原稿不额外补写。

**只有非标纪实稿要求框外露底。** 先通栏铺一层主题底色，再放内收的正文内页，边线可选，框内另留文字间距。例如 375 px 栏宽里，92% 宽的内页为 345 px，左右各露出 15 px 主题底色。扣掉两侧各 1 px 的框线，净宽为 343 px，正文和框内单图均为 308.7 px。AI 负责在手机宽度的预览里核对封面和两层间距，保存后再看一次。

非标稿的正文和图注不能直接放在无框白底上。可以使用有色纸面，也可以用彩色外框围住白色内页。只给整页换底色或只装饰导语都不够。

```text
使用 nju-wechat-designer 技能，把附件里的师生交流会回顾做成纪实稿。
更新后先读本期文案里的署名，再同轮让我选择是否使用「南大研会标准模版」，有缺项时只问具体缺项。我答复后再检查秀米。
保留现场实拍，按开场、嘉宾分享、学生提问、合影组织正文，把照片与图注对齐。
如果我选不用，请从活动主题和发言中找灵感，把标题和插画合成一张半屏到一屏的首页图，上传秀米。主色尽量低饱和，图底与正文两侧底色自然连在一起。前言顺着封面收边，必要时去框，导语之后再放实拍。正文框外露出主题底色，框内另留文字间距。自己设计小组件，也可借用非会员能用的秀米组件。
用 apply_brand() 加入研会动态刊头、双黄线落款、美编、责编、审核和关注二维码。
保留原稿已有署名，按岗位合并本期补充。保存为一篇新的秀米图文，给我编辑链接，不要发布。
```

### 示例二　原创创意稿 · 自主设计为主

从内容中找一个贯穿全文的创意，让读者打开、翻看、回到上文的动作也参与叙事。可用摄影、拼贴、图形、字体设计或手绘等手法。下面是一个新稿示例。

创意稿的开场题字按首图规则设计。成段正文、对白和操作提示用确定的字体排进对应图片，减少不同手机上的字形和换行差异。保留文案与可编辑字层，按场景分图，在秀米里组装和绑定交互。图内文字不能直接选择复制，报名信息、署名和需要复制的内容可保留原生文字。

创意稿里的入图正文与对白优先按手机显示约 14 px 设计，图注和画面内署名约 12 px。标题按构图设计，间距灵活安排。可在技能目录运行 `python scripts/typography.py 1080 360`，把导出图宽和手机上的图片实际宽度换成当期数值。本例中正文建议用 42 px，图注用 36 px，缩小后分别约为 14 px 和 12 px。

创意稿的章节题签按本篇视觉风格设计，正文可用与画面呼应的彩色宋体或其他易读字体。主色优先中低饱和，春节等需要喜庆气氛的篇目可以用高饱和红。根据每篇的题材和可读性决定。

```text
使用 nju-wechat-designer 技能，把这组校园声音采访做成原创创意稿。
风格按下文执行，更新后先读原稿署名，有缺项才问。确认后再查秀米，从空白画布开始，不套用整套样刊。可选用能换图换色的局部开合组件。
把一天的采访排成一台校园收音机。用实拍照片、时间刻度和自制的波形图形贯穿全文。
点选一个时段展开对应的故事，再点收起。标题、文本框、按钮和尾页沿用同一套设计。
保留采访原话和可编辑源稿，把题字、对白和正文随画面分段出图。用 apply_brand() 加入研会动态刊头、双黄线落款、当期署名和关注二维码。
检查每个时段是否能反复开合。保存为新秀米图文，给我编辑链接，不要发布。
```

两者都默认保存为可继续编辑的秀米图文，不依赖会员 HTML 导入。确认版式后，按本期文案和图片处理局部组件。

如果你维护过自用排版脚本，请按新版的[开合](skills/nju-wechat-designer/references/motion.md)、[局部放大](skills/nju-wechat-designer/references/gallery.md)和[翻页](skills/nju-wechat-designer/references/selector.md)示例传入本期素材与点击位置。原生文字使用本期指定的样式。旧脚本若依赖预设题头、图注或默认配色，需要调整。已保存的秀米图文不受影响。

### 更多可直接复制的提示词

| 任务 | 调用技能后可以直接发给 AI 的请求 |
| --- | --- |
| 批量阅读 | 按附件的公开文章清单逐篇读取。先试对应短链接，再试长链接。遇到微信验证时开独立窗口让我完成，验证后接着读。列出成功、重复和待补的文章。 |
| 文章分析 | 完整读取这篇公开微信文章 [换成文章链接]，保存本地动效预览，逐段分析布局、配色、字体、SVG 动画和点击区域。 |
| HTML 成稿 | 直接用 HTML 排版这份文案。运行两套检测，交付一个只有复制按钮和简短导入说明的网页。 |
| 保存后异常 | 比较附件中的原稿 HTML 和微信保存后的同版存稿，检查空白、裁切和点击失灵。请另存修正版，保留原件。 |
| 交互回归 | 用本地素材在两个浏览器内核复测开合三轮、快速切换、返回和静置抖动，分别报告原始事件与本地适配后的表现。 |

### 怎样选美编和动效

[美编与动效选用指南](skills/nju-wechat-designer/references/style-selection.md) 归纳了本批 57 篇中的 39 篇主样本。其余 14 篇外部来源稿和 4 篇来源待辨稿单列。原文笔记区分实际看到的效果与下次制作建议。

[非标正文参考](skills/nju-wechat-designer/references/hybrid-layout.md)另收 45 篇，包含原标为「模板为主」的 16 篇、「混合制作」的 27 篇和新增的 2 篇系列专访。这个集合与主样本有交集。案例记录当时的做法，供比较阅读顺序、视觉层次和操作体验。题材标签只用于检索。

[南大研会标准模版](skills/nju-wechat-designer/references/standard-layout.md) 从两篇国奖琅琊榜、平台公报、喜报、提案办理报告会和获奖作品展示中提取共用的版式和装饰。附带双辟邪、双徽、圆徽分隔、两枚旗面遮罩和横纹纸底。使用时上传所需原件到本期秀米账号图库，正文保持可编辑。无需预存同名样刊。

| 旧稿的阅读目标 | 当时采用的做法 | 可以查的案例 |
| --- | --- | --- |
| 明确会议议题、报告和后续进展 | 主画面、议程框与圆徽分隔，报告重点直接可读 | W24 |
| 介绍研究生、回应同学诉求 | 人物卡和分节题签，或校区目录与逐条回复 | W02、W50、W30 |
| 公布获奖成果、按类别导览作品 | 喜报先给数字与证书，导览按奖项配作品名与封面入口 | W17、W09 |
| 招募、逛活动、看活动现场 | 项目图解、摊位索引、分项目横滑各有用途 | W25、W22、W13 |
| 按人物或按问题编排系列专访 | 一人一词配大幅人像，或让同题回答依次落在三色文件夹内 | I01、I02 |
| 让读者参与故事 | 打开磁带、点按接收消息、揭晓一个回答 | W04、W18、W14 |
| 以照片和插画讲校园故事 | 颜料引出同色实拍，或在不动的纸框里切换新旧照片 | X04、X07 |

在技能根目录可按文案目的、风格或动作查询，全部离线。`--primary` 只选本批 39 篇主样本，`--verified` 包括已核全文的历史案例和新增专访，默认都排除转载和归属待辨的稿件。

```sh
python -B -X utf8 scripts/examples.py --primary --style 南大研会标准模版 --limit 6
python -B -X utf8 scripts/examples.py --style 非标范例
python -B -X utf8 scripts/examples.py --style 非标参考 --list
python -B -X utf8 scripts/examples.py --style 专访双篇
python -B -X utf8 scripts/examples.py --primary --style 校园影像
python -B -X utf8 scripts/examples.py --primary --motion 逐句
python -B -X utf8 scripts/examples.py --primary W25 W22 W13
python -B -X utf8 scripts/examples.py --primary W08 X03 W49
```

最后一组可以看到点开之后的步骤。W08 先进入空书阁，再逐轮出现对白。X03 先展开任务，再点建筑看叶色变化。W49 从侧签进入不同照片页。笔记会标明动作时序、固定的画面元素、本地适配及未能稳定复现的行为。仓库保留公开文章地址和编排笔记，现场截图和本地网页留在本地。

### 每篇收尾的双版分享封面

每篇完整图文另交付 **900 × 383 横封、383 × 383 方封和 1283 × 383 拼图**。横版在左、方版在右。两版独立构图，标题置于各自画面中间。标准模版按首图的美术要求另行创作，非标纪实稿和原创创意稿延续文内首图的风格。

原创创意稿都使用[南大研会印章原件](skills/nju-wechat-designer/assets/nju-seal.jpg)。纪实稿只在供稿或来源含“南大研会”“南大研究生会”“南京大学研会”“南京大学研究生会”时使用，后面接部门或中心都可以。学院研会单独供稿不加。AI 结合两张构图选择一个 38–50 px 的印章尺寸，两版共用。印章水平居中，完整落在画面顶边下方、标题文字上方。AI 根据两版留白各自决定高度，顶距可相同也可不同。拼图上应有两枚等大的印章或完全无章。

AI 按[双版封面流程](skills/nju-wechat-designer/references/share-cover.md)核对来源、用印和拼接。环境中已有 Pillow 时可直接导出三张 PNG。没有 Pillow 时可用内置浏览器离线合成并下载。**秀米稿只把 1283 × 383 拼图导入秀米，选作本篇封面。** 需要裁切时横版取左、方版取右。保存后重开同一篇核对封面。两张单图不另上传，三张分享图都不插入正文。文内首图仍按稿型正常制作和上传。

**最终仍直接交付拼图、横版和方版三份 PNG**，每张提供一个文件或下载链接。只做 HTML 时无需操作秀米。

## 3. 文章读取和预览

微信文章由随附脚本先保存到本地。所有客户端的浏览器工具只打开隔离后的本地微信预览，不访问微信线上站点，也不点击页面内的微信外链。要看另一篇关联文章时，先单独保存目标文章，再预览它的本地副本。

| 想做什么 | 查看哪个文件 |
| --- | --- |
| 看排版、动图、展开和切换 | 打开 `preview.html`，可以单文件离线预览 |
| 查原始结构和保存前后差异 | 以文本形式查看 `source.html` 和 `body.html`，保留 `source_files/` 配套资源 |
| 查字体、布局、动画和触发关系 | 查看 `layout.json`、`effects.json` 和 `article.json` |
| 查缺图、未复现资源和事件适配 | 查看 `preview.json` |

原网页脚本不会在预览中执行。部分微信客户端专属组件需要真机核对。预览文件只用来看效果，回贴时使用单独交付的复制页。原始网页、临时链接、素材缓存和工作稿应留在仓库外。

短地址由微信单独提供，不能截取长链接得到。已知同篇两个地址时先试短链接，无法核对正文再用长链接。把同篇两条公开地址放在文本同一行，以空格隔开，每行一篇。也可用下面的单篇与批量命令。

~~~sh
python -B -X utf8 scripts/read_article.py "同篇短地址" --alternate "同篇公开长地址" --out-dir "单篇原件" --preview --fetch-assets
python -B -X utf8 scripts/read_batch.py "清单.txt" --out-dir "阅读记录"
python -B -X utf8 scripts/read_batch.py "清单.txt" --out-dir "阅读记录" --resume
~~~

默认不弹窗。只有你希望亲自验证时才在命令末尾加 `--manual-verify`，由脚本在微信要求验证时打开一个独立临时窗口。验证未通过可以直接改读本人保存的网页。详见[读取、来源核对与续读说明](skills/nju-wechat-designer/references/reader-guide.md)。

## 4. 运行环境与常见问题

日常使用直接向 AI 提需求。下面的命令供手动验证，在技能根目录使用 Python 3.10 或更高版本执行。macOS 可用 `python3`。

```sh
python -B -X utf8 scripts/selfcheck.py
python -B -X utf8 scripts/read_article.py "https://mp.weixin.qq.com/s/替换为文章标识" --out-dir "../本期原件" --preview --fetch-assets
```

读取文章和生成离线预览只需 Python 标准库。日常优先用当前客户端的内置浏览器打开 `preview.html`，无需单独安装浏览器。下面的命令仅重建本地预览，不会打开外部浏览器。内置浏览器只接受 HTTP 时，在命令后加 `--serve`，在获准的浏览器中打开一次性本机地址。

```sh
python -B -X utf8 scripts/browser_check.py "../本期原件/source.html" --local-preview
```

只有需要独立自动化测试时才使用下面的命令，需 Node.js 20+ 和 npm。排查网页故障或明确要求双内核测试时，使用 `--dual` 代替 `--automation`，Windows 加用 Playwright WebKit，macOS 会使用系统 Safari 测试窗口。详见[本地测试说明](skills/nju-wechat-designer/references/browser-check.md)。

```sh
python -B -X utf8 scripts/browser_check.py --automation --prepare
python -B -X utf8 scripts/browser_check.py --automation --self-test
python -B -X utf8 scripts/browser_check.py --automation "../本期原件/source.html" --local-preview --widths 390,700 --rounds 3
```

- **下载失败或提示找不到技能**　确认分支为 `main`，路径为 `skills/nju-wechat-designer`。可改用 Git 克隆或下载仓库 ZIP。请检查「已安装」开关、当前工作区和技能目录层级。
- **提示目录已存在**　保留本机自定义内容。旧版缺少更新脚本时，由 agent 直接按[独立核对与恢复](skills/nju-wechat-designer/references/update.md)比对并拉取新版。
- **看到了验证页或临时链接失效**　改用已保存的文章 HTML、配套资源目录或 Safari 的 `.webarchive` 文件。
- **本地能点击，微信里表现不同**　用 `--native-events` 复测原始触摸事件，再对照同一版微信存稿。查看 `preview.json` 以确认哪些事件经过本地适配。

### 各客户端共用的图文与秀米工具

不需要额外安装技能。由 AI 按[素材整理与组件回读](skills/nju-wechat-designer/references/xiumi-transfer.md)选择操作，在本期目录存放文稿，运行命令时使用技能根目录和真实的本期文件路径。

- `scripts/credits.py` 在提问前只读核对 DOCX、TXT 或 Markdown 的署名候选项。图片、复杂表格和本期消息还要对照原文检查。
- `scripts/manuscript.py` 按原稿顺序整理 DOCX 段落、表格、图片和 ZIP 照片。相同图片可在多处使用，保留对应位置。只需 Python 标准库。
- `scripts/xiumi_bridge.py --reader` 在本机读取主动粘贴的秀米组件，把实际图库地址与本次上传的文件相互核对。缺失或有歧义的图片仍要在图库确认。
- 各客户端在秀米粘贴前都要先**单击本篇画布的正文输入区**，确认焦点再粘贴一次。遇到超时先核实画布内容，避免重复插入。
- `scripts/xiumi_bridge.py` 接受 `--plan` 或 `--paper`。Antigravity 加 `--client antigravity`，由 AI 先尝试粘贴并在秀米直接验收。Windows 豆包工作加 `--client doubaowork`，其余客户端默认在本机核对页复制和核验。保存后重开同一篇并检查窄屏效果。
- [WorkBuddy](skills/nju-wechat-designer/references/workbuddy.md) 等使用本机 Windows 与 Chromium 的客户端，遇到网页复制故障时可选 [`--clipboard direct`](skills/nju-wechat-designer/references/xiumi-transfer.md)。它会替换当前系统剪贴板，仅在允许时使用。直写成功后先在本机页核对，豆包工作在逐字节回读一致时可省去这次试粘。失败可回到同页的复制按钮。只检查编码用 `--dry-run`，不改剪贴板。

### 手动检查更新

在安装目录执行 `python -B -X utf8 scripts/update_skill.py` 可应用更新。加 `--check` 仅查询，退出码 0 表示无需更新，2 表示有更新待安装，1 表示自动核对失败。失败后由 agent 在独立目录拉取目标提交，使用 `scripts/recover_update.py` 核对并应用。该工具不联网，只在带有已核实的归档参数时写入。更新前核对发行清单、在临时目录自检，只修改当前安装的受管文件和版本记录。原有 Codex 副本沿用其配置目录的缓存，其他副本按安装路径分别记录在 `~/.cache/nju-wechat-designer/installs/`。不创建后台任务。

维护仓库时，将新增和删除的 Skill 文件纳入 Git 后，在仓库根目录运行 `python -B -X utf8 tools/refresh_release.py`，把生成的 `skills/nju-wechat-designer/scripts/release.json` 和改动一起提交。这份清单用于首次运行时辨别本地修改。

## 参考资料

- [Skill 入口与交付标准](skills/nju-wechat-designer/SKILL.md)
- [全文读取、资源保存与本地预览](skills/nju-wechat-designer/references/reader-guide.md)
- [HTML 联合检测和优化](skills/nju-wechat-designer/references/html-workflow.md)
- [视觉与动效验收](skills/nju-wechat-designer/references/review.md)
- [分享封面与用印](skills/nju-wechat-designer/references/share-cover.md)

随包保留 [read-wechat-articles 的 MIT 许可](skills/nju-wechat-designer/scripts/vendor/read_wechat_articles/LICENSE)、[wechat-layout 的 MIT 许可](skills/nju-wechat-designer/scripts/vendor/wechat_layout/LICENSE)及微信结构检测器内附的第三方许可。品牌标识、关注码和样本资料请按各自授权范围使用。
