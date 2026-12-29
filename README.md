# nju-wechat-designer

面向南京大学研究生会公众号的 Codex Skill。可用秀米制作正式纪实稿或原创手绘稿，读取往期文章的完整 HTML，并在本地检查排版、动画和交互。

## 1. 让 AI 帮你安装

在支持 Skills 的 Codex 中，复制下面整段话发给 AI 即可。**使用私有仓库时，你登录的 GitHub 账号需要有读取权限。** 请在本机完成 GitHub 登录，不要把密码、验证码或访问令牌发到对话里。

```text
请使用 $skill-installer 帮我安装这个 Codex Skill。

仓库 https://github.com/LxuanxiaoL/nju-wechat-designer
分支 main，安装路径为仓库根目录 .，Skill 名称为 nju-wechat-designer。
请使用 --repo LxuanxiaoL/nju-wechat-designer --path . --ref main --name nju-wechat-designer。
若直接下载失败，请用本机已有的 GitHub 权限和 --method git 安装。
如果已经安装过，请先检查版本与本地修改，保留我的自定义内容。
安装完成后，进入安装目录运行 python -B -X utf8 scripts/selfcheck.py，
macOS 可用 python3。请告诉我安装位置、自检结果和还缺哪些依赖。
```

在下一轮对话输入 `$nju-wechat-designer`，看到同名技能后即可使用。如果没有显示，重新打开 Codex 或新建对话。仓库根目录已经包含 [SKILL.md](SKILL.md)，安装时不需要再加一层同名目录。全文读取、微信结构检测和 wechat-layout 均已随包提供。

<details>
<summary>手动安装，适用于 Windows 和 macOS</summary>

使用已有仓库权限的 Git 环境。下面的命令适用于 PowerShell 和 macOS 终端，目标路径按默认的 Codex 目录填写。自定义了 `CODEX_HOME` 时，改用其中的 `skills` 目录。

```sh
git clone https://github.com/LxuanxiaoL/nju-wechat-designer.git "$HOME/.codex/skills/nju-wechat-designer"
cd "$HOME/.codex/skills/nju-wechat-designer"
python -B -X utf8 scripts/selfcheck.py
```

也可以在 GitHub 选择 **Code → Download ZIP**，解压后将含 `SKILL.md` 的文件夹改名为 `nju-wechat-designer`，放到 `~/.codex/skills/`。保留 `agents`、`assets`、`references` 与 `scripts` 四个子目录。已有同名目录时先检查差异，不要直接覆盖。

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

读取文章只需 Python 标准库。自动交互测试还需 Node.js 20+ 和 npm。Windows 使用系统 Edge 和 Playwright WebKit，macOS 使用系统 Safari 和 Chromium。首次准备会下载测试组件，详见[双内核测试说明](references/browser-check.md)。

```sh
python -B -X utf8 scripts/browser_check.py --prepare
python -B -X utf8 scripts/browser_check.py --self-test
python -B -X utf8 scripts/browser_check.py "../本期原件/source.html" --local-preview --widths 390,700 --rounds 3
```

- **找不到仓库或出现 404**　确认 GitHub 账号有仓库访问权限，且本机 Git 使用相同账号。
- **提示目录已存在**　安装器会保护已有文件。请让 AI 比较本地版本和远端 `main`，确认差异后再更新。
- **看到了验证页或临时链接失效**　改用已保存的文章 HTML、配套资源目录或 Safari 的 `.webarchive` 文件。
- **本地能点击，微信里表现不同**　用 `--native-events` 复测原始触摸事件，再对照同一版微信存稿。查看 `preview.json` 以确认哪些事件经过本地适配。

## 参考资料

- [Skill 入口与交付标准](SKILL.md)
- [全文读取、资源保存与本地预览](references/reader-guide.md)
- [HTML 联合检测和优化](references/html-workflow.md)
- [视觉与动效验收](references/review.md)

随包保留 [read-wechat-articles 的 MIT 许可](scripts/vendor/read_wechat_articles/LICENSE)、[wechat-layout 的 MIT 许可](scripts/vendor/wechat_layout/LICENSE)及微信结构检测器内附的第三方许可。品牌标识、关注码和样本资料请按各自授权范围使用。
