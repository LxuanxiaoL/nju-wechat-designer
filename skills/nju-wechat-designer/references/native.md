# 秀米原生图文操作

本流程适用于目前验证过的秀米网页版图文编辑器。优先使用正常界面。不同浏览器的自定义剪贴板能力不同，页面变化时以实际可见结果为准。

换电脑或移交给其他美编时，将 nju-wechat-designer 整个目录连同 scripts、assets、references、agents 一起保留。在技能目录运行 `python -B -X utf8 scripts/selfcheck.py` 可离线核对笔记、动图与交互组件。文案和照片在开稿时提供。成员各自登录秀米，各自上传本期素材。按当前账号实际权限制作。

## 1　先确认登录，再制作图文

- 优先用 Codex 内置浏览器提供的本机内核，能指定浏览器标识时明确选 `iab`。从内置浏览器已有的秀米标签开始，找不到就在其中新开。Mac 不自动打开或接管 Edge、Chrome、Safari 等外部浏览器，即使那里已登录。内置浏览器确实不可用时先说明，换浏览器前须有用户指定或同意。
- 先查看内置浏览器中的秀米页面。能正常进入账号的「我的图文」或目标稿件的编辑器，就直接继续。公开预览可见不代表已登录。
- 若出现登录页、登录弹窗或登录失效提示，保留当前页面，暂停秀米操作，提示用户“请先在Codex 内置浏览器的当前标签里登录秀米，登录完成后告诉我，我会接着排版。”不要索取密码、验证码或登录票据。
- 用户登录后，重新检查「我的图文」或目标编辑器。中途掉线时先核对原稿编号和最近保存的内容，再从中断处继续，避免重复建稿或覆盖已有修改。

### 新建图文，按模式制作

- 确认本篇方向后，从秀米「我的图文」新建，核对画布、分组与标题。只修改本次新建或用户明确指定的稿件。记录系统分配的编辑链接。空稿也可能自动保存为“草稿”，不要反复新建。
- **纪实稿**在建稿或选模版前，用 [Codex 询问框](../SKILL.md) 逐篇确认是否使用 [南大研会标准模版](standard-layout.md)，收到选择后在本轮续排。选用时用本期图库里的通用装饰、基础布局和可编辑文字搭原有栏目，按需找局部组件。这个名称指本号版式，无需账号中预存同名样刊。不使用时，一律按[混合制作](hybrid-layout.md)做足每章正文框与主题组件。可选秀米结构或完全自制。选其他秀米模版时，在「样刊模板」看整体节奏，再在「图文模板」里检索，核对角标、权限与标题图框的风格。
- **纪实稿全部路径都保留原生文字。** 标题、正文、题签、数字、图注、操作提示、落款与署名用秀米可编辑组件，不随图导出。选到带固定示例字样的图片，替换为干净底图与独立文字组件。保留实拍、证书和标识里的既有字样。用自适应高度的布局容器承载文字框，在容器上设置底色、边线和内边距。框内放可编辑文字组件，检查最长段落换行后边框能随内容增高。
- **原创创意稿**先确定画面与动作，再到「图文模板」检索所需的小组件。可从空白画布自制，也可为现有开合、切换或横滑结构换图换色。按[创意稿文字入图](direction.md)将题字、连续正文、提示和交互状态分别随画面出图。优先在秀米中组合分图、设置真实动作和跳转。需可编辑的例外信息另设文字组件。先完成一章，确认入口、触发、反馈、复位和字图边距，再复用本期做法。若制作人要求完全自制，使用基础文字、图片、布局、分组与自制 SVG。
- 在「我的图库」点可见的上传按钮。文件选择器支持多选时一次上传已选定素材，确认上传成功、文件名和预览，再选封面与正文插图。不要把私有草稿链接、临时预览票据或本机文件路径写进文章。模板需付费、会员升级、打开授权等额外操作时先换无需这些条件的方案。

当前账号图库中的实际地址才可作为自己上传的图片来源。其他账号预览中的素材即使能看，也可能无法保存。对获准使用的素材，用原文件上传后，按图像内容和文件名一一核对并替换引用。不要猜测账号路径。遇到“数据出错”先核对跨账号图片和失效素材。不要反复提交。每张有跳转的图片只在组件级设置一次 link，避免 img1 再套一个相同链接。核对预览中的链接个数、顺序与目标地址。

## 2　准备重复版块

短稿的正文可逐项编辑。**整稿首尾统一按[固定首尾](brand.md)调用 `apply_brand()`，不要在正文中手写落款或署名。** 下方 JSON 只演示单个正文片段。大量同构图文需要批量制作时使用 `scripts/native.py`，只依赖 Python 3.10 以上标准库。脚本只在本地生成校对页，不会联网、读取登录信息、写秀米或发布。不要把校对页作为成稿交给用户。小例中的短文由示例作者提供，实际使用时换成用户原稿。

```json
{
  "title": "四季校园",
  "layout": "documentary",
  "blocks": [
    {"type":"text","lines":"校园的来信","style":{"fontSize":"22px","color":"#47685b","textAlign":"center","fontWeight":"bold"},"box":{"backgroundColor":"#e2eee5","padding":"18px 12px"}},
    {"type":"group","style":{"backgroundColor":"#fdf5ec","border":"1px solid #648274","padding":"18px"},"items":[
      {"type":"text","lines":["晚风吹过操场，","梧桐叶落在信纸上。"],"style":{"textAlign":"center"}},
      {"type":"text","lines":"← 左滑翻页","style":{"color":"#705644","fontSize":"13px","textAlign":"right"}},
      {"type":"slides","pages":[["一月，第一封信。"],["二月，第一次回信。"]]}
    ]}
  ]
}
```

在技能目录执行。工作目录只放本稿的校对页，选一个空闲端口。校对页确认读完后停止该临时服务。

```console
# 正文片段试排
python -X utf8 scripts/native.py "本期.json" -o "校对/片段.html"
# 整稿需在 JSON 顶层提供本期 brand，自动调用 apply_brand()
python -X utf8 scripts/native.py "整稿.json" --article -o "校对/稿件.html"
python -m http.server 8787 --bind 127.0.0.1 --directory "校对"
```

先创建输出目录，输出文件须为新文件。只绑定本机，别把整个工作区提供给服务。对文字中的尖括号等，脚本按纯文字处理。用户提供的原始 HTML 可做校对和数据提取，不要执行其中的脚本。

| type | 数据字段 | 用法 |
| --- | --- | --- |
| text | lines 字符串或分行数组，link 可选 | 用户文字自动转义，保留分行，正文和图注可独立编辑。 |
| picture | src 为已上传秀米图片的公开 HTTPS 地址，link 可选 | 使用原图或动图。图片点击动作在编辑器里单独核对。 |
| crop | src、size 和 rect，link 可选 | 在原图视口内显示片段。size 为原宽高，rect 为左上角横坐标、纵坐标、宽、高。两者按同一比例。它会保留整张底图，只适合底图全部内容都可用于本稿的情况。 |
| group | items 为版块列表 | 页面底色、内边距和留白用这一层。 |
| row | columns 是 1–3 个版块列表，可加等长 columnStyles | 给定列宽时合计 100%。标题与图注别压在极窄列里。 |
| slides | pages 的每一项是一整页的版块列表，至少两页 | 横滑内不要再套横滑。页码、提示与内容保持一致。 |

除 crop 外可加 box 表示整体外框。除 crop 和 row 外可加 style 表示文字、图片或组的样式。键名用 camelCase，间距与字号带单位，行高用数字。脚本校验字段，禁止在样式内引用外部资源。常用布局可以在本期脚本中直接导入 text、picture、crop、wrap、row、slides、pack、inventory、write_proof。每次独立创建组件，避免多处共享相同标识。

### 非标稿的正文组件与校对

按[混合制作指南](hybrid-layout.md)先选语义结构，再组合 [hybrid_layout.py](../scripts/hybrid_layout.py) 里的函数。组件都是秀米原生数据，标题、正文和图注能改字。以下函数接收当期文案和已经上传的真实照片。只在题材对应时使用。

```python
from scripts import body_layout, hybrid_layout as design, native

def athletics(number, heading, paragraphs, photo, legend, kind):
    # route 对应定向路线，run 对应跑道，court 对应羽毛球
    parts = [
        design.sport_heading(number, heading, kind),
        design.frame([
            design.body(paragraphs),
            native.picture(photo, box={"padding": "10px 0 0"}),
            design.sport_caption(legend, kind),
        ], paper="#fff9e9", rule="#b95436", weight="1px 1px 1px 4px"),
    ]
    body_layout.check_native(native.pack(parts), article=False).require()
    return parts
```

- 其他题材用 `frame(items, paper=..., rule=..., weight=..., padding=...)` 组织正文与图片，`caption(lines, paper=..., ink=...)` 接到图下。宪法日 W19 可用 `paper="#ffffff", rule="#b91718", weight="5px 1px 1px"`，W37 可用 `paper="#ffffff", rule="#4d62b1", weight="1px"`。先选真实题签和实用小组件，保留本篇自己的图文节奏。
- 专访按人排可用 `profile(number, name, portrait, affiliation, keyword, paragraphs)`。按问题排，题签单独放一次，随后每人调用 `answer(identity, avatar, paragraphs, index=i, photo=..., legend=...)`，顺序从 0 起。头像宜用正方形，现场照可省略。姓名、问题与身份用原文。纸色轮换、左右页耳和图文组合属于同一套设计。
- 组装整稿前按文案核对文字、图片、链接和图注对应关系。JSON 的 `layout` 与 `blocks` 同级。原生整稿默认 `documentary`，选用标准模版才传 `standard`，原创传 `creative`。Python 用 `native.write_proof(output, data, title, article=True, layout=layout)`。整稿先校验固定首尾，再查正文。片段可显式指定类型试查。
- 独立复查用 `python -B -X utf8 scripts/body_layout.py 组件.json --layout documentary`。组件文件是 `native.pack` 的结果，未套首尾时加 `--fragment`。也能输入已保存的正文 HTML。数字按有效文字段计数，单段内多层着色只计一次。检查透明叠层下的实际底色、局部框和小字。遇图片内字、渐变、嵌套图层和外部样式须看实图，不能靠结构结果判断美观或代替保存复核。

## 3　将原生组件放进秀米

若浏览器工具支持自定义剪贴板，可照下面使用。只在本机校对页主动展开“查看原生组件数据”，读取页面呈现的 JSON。先核对版本、顶层数量、首尾文案和链接。不要从不明来源粘贴组件，不要复制账号元数据。只使用图文组件这一项。下面的 sheet 为校对页，editor 为已确认的秀米新稿页。

```js
await sheet.playwright.getByText('查看原生组件数据',{exact:true}).click()
const shown = sheet.playwright.locator('pre')
await shown.waitFor({state:'visible'})
const paper = JSON.parse(await shown.textContent({timeoutMs:5000}))
if (paper.version !== 5 || paper.type !== 'paper' || paper.category !== 'comp' || !paper.slices?.length) throw Error('核对原生组件格式')
const mimeType = 'application/xiumi-comps; category=paper.comp'
```

回到编辑器，在空稿上按 Escape 退出文本光标模式，确认焦点位于画布所在的 BODY，或在本期稿上明确定位插入点。已选块未必会被粘贴替换。不要在有他人内容的页面用全选删除。确认目标和内容后再粘贴。

```js
await editor.clipboard.write([{entries:[{mimeType,text:JSON.stringify(paper)}]}])
// 普通粘贴。根据本机平台选一条，使用当前工具支持的按键名称。
await editor.pressKey(null,'Meta+v')     // macOS
// await editor.pressKey(null,'Control+v') // Windows
```

回看首尾及可编辑文本。纪实稿抽查标题、内文、图注与署名能否直接进入文本编辑。创意稿按分图与文案的对应关系逐张核对图内文字，不能只看剪贴板里的文本数。浏览器若不识别该格式或粘贴只出现代码，撤回本次操作，在同一内置浏览器中按原生组件结构分组插入。不要因此切换浏览器。保留已生成的完整三栏落款及线条。按所选方案继续替换同系列图框或使用自制组件。卡顿先看实际版块数，不要连按。仅在已核对的本期稿里用 Escape、全选、复制来回读，或复制明确选定的一组原生组件。在原界面内保留所用模板的归属信息和权限。不要把秀米模板源文件或其他剪贴板条目打包分发。

```js
const entry = (await editor.clipboard.read()).flatMap(x => x.entries).find(x => x.mimeType === mimeType)
const actual = entry?.text ? JSON.parse(entry.text) : null
```

核对文字或链接时忽略编辑器重建的组件编号，不忽略文字、标点、顺序、媒体调用和目标地址。查看链接配置可以验证目标匹配。未点开目的页面时，报告“已核对地址”，不能声称所有跳转成功。

## 4　动效和首尾

- 使用 [互动组件](motion.md) 组装可重复展开、带图标题和自动整页对齐的活动卡，单独验收每个状态。任何组件若依赖手机触摸，另查普通点击是否有效，避免把触摸专属效果当成桌面已验证。
- 先裁切再测原文链接。带链接的内图要在独立的列中按“原图宽度 ÷ 裁切区宽度”放大，外层只负责裁切。旧版仅负边距的关联图片在重新打开后可能缩成细线。新脚本已分层。通过图框宽度、高度和原始宽高比复核每张图。
- [研会首尾](brand.md) 只套用一次。整稿复用 `brand.apply_brand()`，仅修复落款时复用 `brand.nameplate()`，不手写替代。图片文件是随技能提供的原件，每个秀米账号使用自己的图库链接。保存本期稿之后才返回编辑链接。

## 5　保存与复验

先核正文选区，再核标题、摘要、横封。预览中查看首屏、最密页、横滑中间页、尾页，试一次正向与回看。留意正文显示宽度、字体替代、图像是否出界、会员提示、动画是否播放。在同一个内置浏览器中保存并重开同一编号。打开窄屏预览，逐侧看「南大研会」两条黄线与紫色字是否同时可见、等长且居中。缺线就替换整行后重存复查。若原稿发生并发改动，先核对变动，再合并本次工作。交付该编辑链接，不附临时预览凭据。
