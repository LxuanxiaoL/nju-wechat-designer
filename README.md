# nju-wechat-designer

面向南京大学研究生会公众号的 Codex Skill。根据文案、图片和读者要做的事选择排版方式，在秀米制作并保存图文。也可完整读取往期文章，在本地检查排版、动画和交互。

## 1. 让 AI 帮你安装

在 Codex 中，**复制下面整段话发给 AI**，让它安装技能并运行自检。

```text
请使用 $skill-installer 从下面的 GitHub 目录安装 nju-wechat-designer。
https://github.com/LxuanxiaoL/nju-wechat-designer/tree/main/skills/nju-wechat-designer

安装参数为
--repo LxuanxiaoL/nju-wechat-designer --path skills/nju-wechat-designer --ref main

若直接下载失败，请改用 --method git 安装。
如果已经安装过，请先检查版本与本地修改，保留我的自定义内容。
安装完成后，进入安装目录运行 python -B -X utf8 scripts/selfcheck.py，
macOS 可用 python3。请告诉我安装位置、自检结果和还缺哪些依赖。
```

在下一轮对话输入 `$nju-wechat-designer`，看到同名技能后即可使用。如果没有显示，重新打开 Codex 或新建对话。安装源是 [skills/nju-wechat-designer](skills/nju-wechat-designer)，其中直接包含 `SKILL.md` 和四个配套目录。全文读取、微信结构检测和 wechat-layout 均已随包提供。

<details>
<summary>手动安装，适用于 Windows 和 macOS</summary>

1. 在 GitHub 选择 **Code → Download ZIP** 并解压。也可以用 Git 克隆整个仓库。
2. 进入解压后的 `skills` 目录，将其中的 `nju-wechat-designer` 整个文件夹复制到本机的 Skills 目录。Windows 默认是 `%USERPROFILE%\.codex\skills\`，macOS 默认是 `~/.codex/skills/`。自定义了 `CODEX_HOME` 时，请使用该目录下的 `skills` 文件夹。已有同名目录时先检查差异，不要直接覆盖。
3. 确认安装路径是 `skills/nju-wechat-designer/SKILL.md`，同级还有 `agents`、`assets`、`references`、`scripts`。进入含 `SKILL.md` 的目录再运行自检。

```sh
python -B -X utf8 scripts/selfcheck.py
```

输出出现“离线检查通过”后，继续下方的第一次使用示例。macOS 可把 `python` 换为 `python3`。

</details>

## 2. 第一次怎么用

**使用前自动更新。** 开始一次读稿、检测或排版任务，或新排一篇、另起一版时，Codex 会先核对 GitHub 的 `main`。成功就继续。首次失败会等 2 秒再试一次。两次都失败后，agent 会[独立比对远端提交并自行拉取](skills/nju-wechat-designer/references/update.md)，需要更新就先校验再安装。只有两条路径都失败，才会说明原因并使用通过自检的本机版。若本机也不能通过自检，暂停依赖此 Skill 的操作。无需提供 GitHub 账号、文案或素材。

做新图文时，把文案、图片和当期署名发给 Codex 即可。**排版和预览优先用 Codex 内置浏览器，沿用它提供的本机内核。** 在 Mac 上，即使 Edge 已登录，也不会自动切到 Edge、Chrome 或 Safari。确认本篇方向后，Codex 会在内置浏览器里检查秀米登录。未登录时请在该标签登录，之后接着制作、保存和复查。内置浏览器无法完成某一步时，先说明原因，得到你同意再换用其他浏览器。只读微信文章或检查微信 HTML 无需登录秀米。

**两种稿型共用固定首尾。** 秀米整稿调用随附的 [`apply_brand()`](skills/nju-wechat-designer/references/brand.md)，按顺序放入动态刊头、正文、「南大研会」双黄线落款、当期分工与动态关注尾图。固定落款和署名始终保留官方白底。保存后重开，看左右两条 2 px 浅金黄线是否等长，中央紫字是否清晰。

**每篇纪实稿开排前，Codex 会弹出询问框，确认是否使用「南大研会标准模版」。** 在框里选择「使用南大研会标准模版」或「不使用，按本篇主题混合制作」并提交，当前任务就会接着排版，不用另发“继续”。批量稿按篇名分别选择。选用时，优先调用 [`standard_layout`](skills/nju-wechat-designer/scripts/standard_layout.py) 的导语、正文和分隔函数，沿用本号的双辟邪导语框、紫色细线和固定字级，按栏目安排正文。选不用时，AI 会结合秀米组件和本期题材设计正文。原创创意稿按题材自主设计。仅阅读旧文、排查页面问题或续改已经确认的同一版时不用重答。

**同题材也会逐篇重新设计。** 非标纪实稿和原创创意稿都会从本期文案、照片和场景中找灵感，给正文加一些自制小插画。小标题可以配一枚题花，也可以让插画从两边围住文字，或把标题排进自制小组件的留白里。即使你没指定，AI 也会主动探索适合本篇的摆法。用真实素材试出不同的构图与阅读节奏，再把最合适的一种贯穿整篇。即使连续做两篇运动会回顾，也要从各自最有表现力的细节出发。除非你指定沿用某版，不能只换照片、改颜色就沿用上一期。

```text
请用 $nju-wechat-designer 给附件里的文案排版。根据内容决定风格和秀米模板的使用范围。
保持全篇统一。纪实稿的本期文字都用原生可编辑组件，创意稿优先把文字排进图片。保存到秀米并复查，给我编辑链接，不要发布。
```

### 示例一　纪实稿 · 先确认本号标准模版

适合会议纪要、活动回顾等。重点是讲清现场发生了什么，让照片和图注准确对应。无论选标准模版、其他秀米模版，还是自行设计，本期标题、正文、图注、数据和署名都保留可编辑文字，不嵌进图片。原有校徽、证书和实拍中的字保留原样。

**南大研会标准模版最简约。** 所有自主设计都要比它丰富。非标纪实稿统一按[主题混合制作](skills/nju-wechat-designer/references/hybrid-layout.md)。可从秀米模版取结构，也能从头搭建。每个主体章节都用可编辑的文字框承载内容，配合题签、图注和有实际用途的小组件。

除标准模版外，正文和图注都不能直接放在无框白底上。可以使用有色纸面，也可以用彩色外框围住白色内页。只给整页换底色或只装饰导语都不够。

```text
使用 $nju-wechat-designer，把附件里的师生交流会回顾做成纪实稿。
开排前用 Codex 询问框让我选择是否使用「南大研会标准模版」，我提交选择后在本轮直接续排。
保留现场实拍，按开场、嘉宾分享、学生提问、合影组织正文，把照片与图注对齐。
如果我选不用，请从现场照片和发言内容里找设计灵感。试几种不同的构图，自己设计正文框和小组件，也可借用非会员能用的秀米组件。
用 apply_brand() 加入研会动态刊头、双黄线落款、美编、责编、审核和关注二维码。
缺少的署名先向我核实。保存为一篇新的秀米图文，给我编辑链接，不要发布。
```

### 示例二　原创创意稿 · 自主设计为主

从内容中找一个贯穿全文的创意，让读者打开、翻看、回到上文的动作也参与叙事。可用摄影、拼贴、图形、字体设计或手绘等手法。下面是一个新稿示例。

创意稿默认把标题、成段正文、对白和操作提示用确定的字体排进对应图片，减少不同手机上的字形和换行差异。保留文案与可编辑字层，按场景分图，在秀米里组装和绑定交互。图内文字不能直接选择复制，报名信息、署名和需要复制的内容可保留原生文字。

仅创意稿采用这些字形和色彩偏好。标题可以用艺术字、书法字，正文可用与画面呼应的彩色宋体或其他易读字体。主色优先中低饱和，春节等需要喜庆气氛的篇目可以用高饱和红。根据每篇的题材和可读性决定。

```text
使用 $nju-wechat-designer，把这组校园声音采访做成原创创意稿。
在秀米从空白画布开始，不套用整套样刊。可选用能换图换色的局部开合组件。
把一天的采访排成一台校园收音机。用实拍照片、时间刻度和自制的波形图形贯穿全文。
点选一个时段展开对应的故事，再点收起。标题、文本框、按钮和尾页沿用同一套设计。
保留采访原话和可编辑源稿，把题字、对白和正文随画面分段出图。用 apply_brand() 加入研会动态刊头、双黄线落款、当期署名和关注二维码。
检查每个时段是否能反复开合。保存为新秀米图文，给我编辑链接，不要发布。
```

两者都默认保存为可继续编辑的秀米图文，不依赖会员 HTML 导入。确认版式后，按本期文案和图片处理局部组件。

如果你维护过自用排版脚本，请按新版的[开合](skills/nju-wechat-designer/references/motion.md)、[局部放大](skills/nju-wechat-designer/references/gallery.md)和[翻页](skills/nju-wechat-designer/references/selector.md)示例传入本期素材与点击位置。原生文字使用本期指定的样式。旧脚本若依赖预设题头、图注或默认配色，需要调整。已保存的秀米图文不受影响。

### 更多可直接复制的提示词

| 任务 | 可以直接发给 Codex 的请求 |
| --- | --- |
| 批量阅读 | 使用 `$nju-wechat-designer`，按附件的公开文章清单逐篇读取。先试对应短链接，再试长链接。遇到微信验证时开独立窗口让我完成，验证后接着读。列出成功、重复和待补的文章。 |
| 文章分析 | 使用 `$nju-wechat-designer`，完整读取这篇公开微信文章 [换成文章链接]，保存本地动效预览，逐段分析布局、配色、字体、SVG 动画和点击区域。 |
| HTML 成稿 | 使用 `$nju-wechat-designer`，直接用 HTML 排版这份文案。运行两套检测，交付一个只有复制按钮和简短导入说明的网页。 |
| 保存后异常 | 使用 `$nju-wechat-designer`，比较附件中的原稿 HTML 和微信保存后的同版存稿，检查空白、裁切和点击失灵。请另存修正版，保留原件。 |
| 交互回归 | 使用 `$nju-wechat-designer`，用本地素材在两个浏览器内核复测开合三轮、快速切换、返回和静置抖动，分别报告原始事件与本地适配后的表现。 |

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

## 3. 文章读取和预览

微信文章由随附脚本先保存到本地。自带浏览器只打开隔离后的本地预览，不访问微信线上站点，也不点击页面内的微信外链。要看另一篇关联文章时，先单独保存目标文章，再预览它的本地副本。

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

读取文章和生成离线预览只需 Python 标准库。日常用 Codex 内置浏览器打开 `preview.html`，无需单独安装浏览器。下面的命令仅重建本地预览，不会打开外部浏览器。内置浏览器只接受 HTTP 时，在命令后加 `--serve`，让 Codex 在内置标签打开一次性本机地址。

```sh
python -B -X utf8 scripts/browser_check.py "../本期原件/source.html" --local-preview
```

只有需要独立自动化测试时才使用下面的命令，需 Node.js 20+ 和 npm。排查网页故障或明确要求双内核测试时，使用 `--dual` 代替 `--automation`，Windows 加用 Playwright WebKit，macOS 会使用系统 Safari 测试窗口。详见[本地测试说明](skills/nju-wechat-designer/references/browser-check.md)。

```sh
python -B -X utf8 scripts/browser_check.py --automation --prepare
python -B -X utf8 scripts/browser_check.py --automation --self-test
python -B -X utf8 scripts/browser_check.py --automation "../本期原件/source.html" --local-preview --widths 390,700 --rounds 3
```

- **下载失败或提示找不到技能**　确认分支为 `main`，路径为 `skills/nju-wechat-designer`。如果无法直接下载，可改用 `--method git` 或手动下载 ZIP。
- **提示目录已存在**　保留本机自定义内容。旧版缺少更新脚本时，由 agent 直接按[独立核对与恢复](skills/nju-wechat-designer/references/update.md)比对并拉取新版。
- **看到了验证页或临时链接失效**　改用已保存的文章 HTML、配套资源目录或 Safari 的 `.webarchive` 文件。
- **本地能点击，微信里表现不同**　用 `--native-events` 复测原始触摸事件，再对照同一版微信存稿。查看 `preview.json` 以确认哪些事件经过本地适配。

### 手动检查更新

在安装目录执行 `python -B -X utf8 scripts/update_skill.py` 可应用更新。加 `--check` 仅查询，退出码 0 表示无需更新，2 表示有更新待安装，1 表示自动核对失败。失败后由 agent 在独立目录拉取目标提交，使用 `scripts/recover_update.py` 核对并应用。该工具只读取本机文件。更新前核对发行清单、在临时目录自检，仅写入已安装的发行文件和 `CODEX_HOME/cache/nju-wechat-designer` 下的版本记录。不创建后台任务。

维护仓库时，将新增和删除的 Skill 文件纳入 Git 后，在仓库根目录运行 `python -B -X utf8 tools/refresh_release.py`，把生成的 `scripts/release.json` 和改动一起提交。这份清单用于首次运行时辨别本地修改。

## 参考资料

- [Skill 入口与交付标准](skills/nju-wechat-designer/SKILL.md)
- [全文读取、资源保存与本地预览](skills/nju-wechat-designer/references/reader-guide.md)
- [HTML 联合检测和优化](skills/nju-wechat-designer/references/html-workflow.md)
- [视觉与动效验收](skills/nju-wechat-designer/references/review.md)

随包保留 [read-wechat-articles 的 MIT 许可](skills/nju-wechat-designer/scripts/vendor/read_wechat_articles/LICENSE)、[wechat-layout 的 MIT 许可](skills/nju-wechat-designer/scripts/vendor/wechat_layout/LICENSE)及微信结构检测器内附的第三方许可。品牌标识、关注码和样本资料请按各自授权范围使用。
