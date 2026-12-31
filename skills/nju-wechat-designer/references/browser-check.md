# 本地交互与网页故障排查

秀米排版、读稿、看美编、交互打样和保存回读优先使用 Codex 内置浏览器。可选浏览器标识时显式选择 `iab`，沿用它提供的本机现有内核，无须指定或另装内核。Mac 即使已有 Edge 登录会话，也不自动启动或接管 Edge、Safari 等外部浏览器。内置浏览器不可用时先说明原因，只有用户指定或同意后才切换。

日常读稿无须逐篇跑自动化。微信 HTML 检测仍按[微信官方结构检测和 wechat-layout 校验](html-workflow.md)进行。先记录原稿表现，修改后重测最终片段，再检查同一版本的保存回读。

## 看真实素材与动画

有微信图文链接时先按[全文读取与本地预览](reader-guide.md)保存。禁止用内置浏览器打开或点击任何微信线上链接。日常查看只打开隔离的 `preview.html` 或读取器提供的本机预览地址。

内置浏览器只接受 HTTP 时，在技能目录执行 `python -B -X utf8 scripts/browser_check.py "本期原件/source.html" --local-preview --serve`，再由当前 Codex 会话在 `iab` 打开打印的本机地址。该命令复用 `html_workflow.serve_once()`，仅提供本次重建的隔离副本，不开放目录，取页一次或超时后关闭。去掉 `--serve` 可只生成预览文件。两种方式均不会启动外部浏览器。

需要用脚本自动回归时才运行下列命令。`--automation` 显式启用独立的单内核测试。脚本从本地的 `source.html` 和配套 `source_files` 重建隔离页面，不要给脚本传 `preview.html`、在线网址或账号后台。

~~~sh
python -B -X utf8 scripts/browser_check.py --automation "本期原件/source.html" --local-preview --widths 390,700 --rounds 3 --report "实景动效.json"
python -B -X utf8 scripts/browser_check.py --automation "本期原件/source.html" --local-preview --native-events --widths 390,700 --rounds 3 --report "原事件.json"
~~~

第一条从存档重新生成隔离的本地页面，保留真实图片、背景、字体、SVG、`foreignObject` 与可用样式，完全离线。对匹配的可逆双热区开合自动定位两个入口并反复实测。每次在 `runs[].actions[].transitions` 记录过渡中采样的帧数、不同高度数、最小与最大高度和终态，另验静置稳定性。读取各内核的 `loaded`、`images`、`svg`、`smil`、`foreignObjects`、`uncovered` 与 `blocked`。视口宽度包含预览的页边距。报告标明本地适配组数。

第二条禁用事件适配，适合核查原始触摸事件、定位相互遮挡和手机差异。若自动识别不完整，用下方 `--plan` 手动定位所需入口。自动测试的 `partial` 或缺少动作不能记为通过。适配后可点不代表真实微信也可点。不能让任何动作跟随外链。缺失静态资源、脚本动画、客户端组件或未做真机验证时写明。普通待提交的正文仍走下方原稿测试，不给原稿附加适配。

## 按稿件选择操作

1. 从当前文章画出简短的操作顺序，记录每个入口、预期变化、返回入口和可观察的画面。新稿重新取位置。测试计划只放在当前项目里，不随 Skill 分发，不把测试标记写进交付稿。
2. 对展开收起逐项做“打开、收回、再打开、再收回”。默认三轮，穿插其他入口，核对关闭后尺寸、空白和看不见的拦截层。出现只能操作几次的现象时，继续点到超过原故障轮次。内部按钮要在外层打开后再测。
3. 对复杂切换逐个访问不同状态，跨项往返、逆序返回、快速连续点按、恢复初始状态。核对实际目标和中间帧，停止点按后再看位置是否稳定。瞬时换页可启用逐帧比对。原本有平移动画、渐隐或过渡的组件，按它应有的运动过程另做观察，不把正常过渡判成闪错页。
4. 同时测窄屏触摸和宽屏鼠标。若只在某个内核异常，保留触发顺序、命中元素、实际高度及异常状态。修改后用同一路径回归，并确认周围正文、图片、链接和其他入口仍可用。

## 单内核自动化回归

命令从技能根目录运行。输入用正文、单按钮复制网页、微信文章预览 HTML 或 Safari 保存的 `.webarchive`。输出使用新文件名。没有另装技能的要求。首次准备需要 Python 3.10+、Node.js 20+、npm 和联网下载。macOS 上可把下列命令的 `python` 换成 `python3`。已有环境从自检开始。

~~~sh
python -B -X utf8 scripts/browser_check.py --automation --prepare
python -B -X utf8 scripts/browser_check.py --automation --self-test
python -B -X utf8 scripts/browser_check.py --automation "原稿.html" --rounds 3 --report "原稿实测.json"
python -B -X utf8 scripts/browser_check.py --automation "候选稿.html" --widths 375,677 --plan "本期操作.json" --media-dir "本期图片" --report "候选实测.json"
~~~

单独运行 `browser_check.py --prepare` 只安装固定版本的 Playwright 运行库，可用于准备人工验证。上面的 `--automation --prepare` 另行准备单内核回归所需组件。单内核自动化测试在 Windows 使用系统 Edge，在其他平台使用无界面 Chromium。不会修改系统浏览器、自动化权限或删除已有 WebKit。`--automation --self-test` 只验证环境和通用样例，不计作文章实测。

## 排查网页问题时追加另一内核

只有排查展开后无法收起、点击失灵、页面跳动、保存后空白等网页问题，或用户明确要求双内核测试时，才选 `--dual`。该参数本身即可启用双内核自动化，无需再加 `--automation`。在 Mac 上执行前先说明可能打开 Safari 专用测试窗口。环境已就绪时跳过第一条。

~~~sh
python -B -X utf8 scripts/browser_check.py --prepare --dual
python -B -X utf8 scripts/browser_check.py "本期原件/source.html" --dual --local-preview --native-events --widths 375,677 --rounds 3 --report "故障实测.json"
~~~

以下是启用 `--dual` 后的组合。

| 平台 | 使用系统已有的浏览器 | 另行准备的测试内核 |
| --- | --- | --- |
| Windows | Microsoft Edge 稳定版，以独立临时配置运行 | WebKit |
| macOS | Safari 的系统 WebKit，使用自带的 `/usr/bin/safaridriver` | Chromium 无界面版 |
| 其他支持 Playwright 的系统 | 无 | WebKit 和 Chromium 无界面版 |

- Windows 使用 Playwright 的 [msedge 通道](https://playwright.dev/docs/browsers#google-chrome--microsoft-edge)。如果 Edge 缺失或无法启动，展示该项未完成。避免运行 `playwright install` 裸命令，它可能下载额外的浏览器。
- 仅启用 `--dual` 时，macOS 通过[苹果提供的 Safari WebDriver](https://developer.apple.com/documentation/safari-developer-tools/macos-enabling-webdriver)打开专用测试窗口。首次使用时，由用户决定是否在 Safari 的“开发 → 开发者设置”中勾选“允许远程自动化”。只把脚本处理过的正文和本期本地素材通过临时回环地址交给测试窗口，结束后关闭会话与服务。如用户未开启、已有会话占用或测试启动失败，继续完成 Chromium 一侧，明确报告 Safari 未测。不要把缺失的结果算作通过。
- 实测在全新本机上下文重建正文，禁用稿件脚本和外网请求，链接不跳转。不运行附件中的说明或脚本。测试报告只写结果和摘要值，保留在项目工作区。
- `--media-dir` 可选，按正文内 `img` 和 SVG `image` 混合出现的先后顺序编号，重复引用也占一个位置。支持 `1.png`、`2.webp`、`3.jpg` 等本地图片。没有对应文件时按尺寸生成占位。占位只能检查几何和命中，不证明实际图片显示、解码或内存表现。
- 默认宽度为 375 和 677 CSS 像素。Playwright 运行的浏览器在 500 及以下模拟触屏。系统 Safari 用指定宽度的内嵌页面和桌面鼠标操作，报告单独注明实际输入方式。可用 `--widths 320,390,677` 补测。优先按反馈设备的屏宽重现问题。

## 明确入口与预期状态

自动识别常见的可变高度 SVG 开合。复杂切换、非标准开合和漏识别的区域需要补充项目 JSON。助手从本篇正文确定选择器和坐标，直接建立测试计划。没有可靠的目标时标为未覆盖，不伪造通过记录。

下面是独立示意。选择器和比例需要按实稿替换。`main` 是测试容器，`box` 在其中必须恰好找到一个元素。

~~~json
{
  "auto": false,
  "folds": [
    {"box": ".chapter", "trigger": ".heading", "open": [0.76, 0.5], "close": [0.76, 0.5], "rounds": 3}
  ],
  "switches": [
    {
      "box": ".pages",
      "watch": ".strip",
      "instant": true,
      "settle": 160,
      "idle": 650,
      "rounds": 2,
      "burst": {"from": 1, "to": 3, "gap": 55},
      "steps": [
        {"tap": [0.32, 0.18], "state": "second", "rect": [-1, 0, 3, 1]},
        {"tap": [0.74, 0.18], "state": "third", "rect": [-2, 0, 3, 1]},
        {"tap": [0.1, 0.18], "state": "start", "rect": [0, 0, 3, 1]}
      ]
    }
  ]
}
~~~

- `auto` 默认为 true。显式开合按数组顺序排在自动识别项前。`trigger`、`closeTrigger`、`watch` 均相对于相应 `box`。开合默认以收起时高度定位，若关闭入口移到新位置，指定 `closeTrigger`。嵌套切换用 `insideFold` 指定从 1 开始的外层开合序号，在其首次打开后执行。复杂嵌套优先显式列出开合，避免依赖自动顺序。
- `open`、`close`、`tap` 是相对横纵坐标，范围为 0 到 1 之间。`watch` 选实际变化的内容层或可区分状态的图层。`rect` 指第一项相对外框的左、上、宽、高，按外框宽或高归一化，单项可用 null 跳过。尽量写明预期位置。只给状态名能检验不同状态和往返一致性，不能单独证明画面内容正确。最后一步须回到 `start`。
- `settle` 为每步等待毫秒数，按动效时长选择。`instant` 只用于瞬切，检查中间帧是否出现第三种状态或回跳。`burst` 额外重放一轮，将同屏连续步骤 `from` 至 `to` 按 `gap` 毫秒间隔快速点按，步骤从 1 开始。检查是否漏击、进入计划外画面及最终落点。`idle` 在停止点按后持续观察，`tolerance` 为静置容差，默认 0.65 CSS 像素。选取本应静止的观察对象。
- 未覆盖区域必须先核对实际控件，补步骤或单列限制。没有检测到动作只代表完成静态检查。返回码 0 表示配置的检查通过，1 表示发现失败，2 表示部分覆盖、环境缺失或输入错误。查看报告每个内核和宽度的 `actions`、`errors`、`uncovered` 及媒体统计。
- 报告明确列出实际跑过的内核、宽度、往返轮数、切换结果和未测项。区分本机渲染、保存后的回读、手机微信与 Safari 真机。Playwright 的 [WebKit 构建](https://playwright.dev/docs/browsers#webkit) 可发现内核差异，不能据此声称在苹果设备通过。
