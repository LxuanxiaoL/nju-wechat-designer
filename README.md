# nju-wechat-designer

面向南京大学研究生会公众号的 Codex Skill。可用秀米制作正式纪实稿或原创手绘稿，读取往期文章的完整 HTML，并在本地检查排版、动画和交互。

## 1. 让 AI 帮你安装

在支持 Skills 的 Codex 中，**复制下面整段话发给 AI 即可**。这是公开仓库，正常下载无需登录 GitHub，也无需提供访问令牌。

```text
请使用 $skill-installer 从下面的 GitHub 目录安装 nju-wechat-designer。
https://github.com/LxuanxiaoL/nju-wechat-designer/tree/main/skills/nju-wechat-designer

安装参数为
--repo LxuanxiaoL/nju-wechat-designer --path skills/nju-wechat-designer --ref main

若直接下载失败，请使用 --method git 从公开仓库安装。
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

把下面的示例和本期文案、照片一起发给 Codex。新做图文默认在秀米保存草稿，按本期需求选择正式纪实或原创手绘。只分析往期文章、只检查 HTML 时直接说明任务即可。

```text
使用 $nju-wechat-designer，为附件中的活动回顾做正式纪实版。
请在秀米中找一套适合高校活动的同系列模板，主色用南大紫，保留现场照片。
附上研会动态刊头、落款、美编、责编、审核和关注二维码。
缺少的署名先向我核实。保存为一篇新的秀米图文，给我编辑链接，不要发布。
```

**做秀米稿时**，在本机浏览器登录自己的秀米账号。告诉 AI 希望使用的模板、主色、必须保留的文字、配图顺序与署名。团队有非会员时可以明确要求使用免费组件。手绘版可补充纸张质感、人物形象、用色和希望保留的互动。

### 更多可直接复制的提示词

| 任务 | 可以直接发给 Codex 的请求 |
| --- | --- |
| 手绘策划 | 使用 `$nju-wechat-designer`，按原创手绘风格为这份文案设计一套统一的插图和交互，保留刊头、署名与关注码。 |
| 文章分析 | 使用 `$nju-wechat-designer`，完整读取这篇公开微信文章 [换成文章链接]，保存本地动效预览，逐段分析布局、配色、字体、SVG 动画和点击区域。 |
| HTML 成稿 | 使用 `$nju-wechat-designer`，直接用 HTML 排版这份文案。运行两套检测，交付一个只有复制按钮和简短导入说明的网页。 |
| 保存后异常 | 使用 `$nju-wechat-designer`，比较附件中的原稿 HTML 和微信保存后的同版存稿，检查空白、裁切和点击失灵。请另存修正版，保留原件。 |
| 交互回归 | 使用 `$nju-wechat-designer`，用本地素材在两个浏览器内核复测开合三轮、快速切换、返回和静置抖动，分别报告原始事件与本地适配后的表现。 |

## 3. 文章读取和预览

微信文章由随附脚本先保存到本地。自带浏览器只打开隔离后的本地预览，不访问微信线上站点，也不点击页面内的微信外链。要看另一篇关联文章时，先单独保存目标文章，再预览它的本地副本。

| 想做什么 | 查看哪个文件 |
| --- | --- |
| 看排版、动图、展开和切换 | 打开 `preview.html`，可以单文件离线预览 |
| 查原始结构和保存前后差异 | 以文本形式查看 `source.html` 和 `body.html`，保留 `source_files/` 配套资源 |
| 查字体、布局、动画和触发关系 | 查看 `layout.json`、`effects.json` 和 `article.json` |
| 查缺图、未复现资源和事件适配 | 查看 `preview.json` |

原网页脚本不会在预览中执行。部分微信客户端专属组件需要真机核对。预览文件只用来看效果，回贴时使用单独交付的复制页。原始网页、临时链接、素材缓存和工作稿应留在仓库外。

## 4. 运行环境与常见问题

日常使用直接向 AI 提需求。下面的命令供手动验证，在技能根目录使用 Python 3.10 或更高版本执行。macOS 可用 `python3`。

```sh
python -B -X utf8 scripts/selfcheck.py
python -B -X utf8 scripts/read_article.py "https://mp.weixin.qq.com/s/替换为文章标识" --out-dir "../本期原件" --preview --fetch-assets
```

读取文章只需 Python 标准库。自动交互测试还需 Node.js 20+ 和 npm。Windows 使用系统 Edge 和 Playwright WebKit，macOS 使用系统 Safari 和 Chromium。首次准备会下载测试组件，详见[双内核测试说明](skills/nju-wechat-designer/references/browser-check.md)。

```sh
python -B -X utf8 scripts/browser_check.py --prepare
python -B -X utf8 scripts/browser_check.py --self-test
python -B -X utf8 scripts/browser_check.py "../本期原件/source.html" --local-preview --widths 390,700 --rounds 3
```

- **下载失败或提示找不到技能**　确认分支为 `main`，路径为 `skills/nju-wechat-designer`。如果无法直接下载，可改用 `--method git` 或手动下载 ZIP。
- **提示目录已存在**　安装器会保护已有文件。请让 AI 比较本地版本和远端 `main`，确认差异后再更新。
- **看到了验证页或临时链接失效**　改用已保存的文章 HTML、配套资源目录或 Safari 的 `.webarchive` 文件。
- **本地能点击，微信里表现不同**　用 `--native-events` 复测原始触摸事件，再对照同一版微信存稿。查看 `preview.json` 以确认哪些事件经过本地适配。

## 参考资料

- [Skill 入口与交付标准](skills/nju-wechat-designer/SKILL.md)
- [全文读取、资源保存与本地预览](skills/nju-wechat-designer/references/reader-guide.md)
- [HTML 联合检测和优化](skills/nju-wechat-designer/references/html-workflow.md)
- [视觉与动效验收](skills/nju-wechat-designer/references/review.md)

随包保留 [read-wechat-articles 的 MIT 许可](skills/nju-wechat-designer/scripts/vendor/read_wechat_articles/LICENSE)、[wechat-layout 的 MIT 许可](skills/nju-wechat-designer/scripts/vendor/wechat_layout/LICENSE)及微信结构检测器内附的第三方许可。品牌标识、关注码和样本资料请按各自授权范围使用。
