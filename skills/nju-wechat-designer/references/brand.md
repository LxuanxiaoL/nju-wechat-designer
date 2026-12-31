# 南大研会的刊头、署名与关注尾图

**固定首尾与正文模版无关。** 每篇原创新稿、纪实稿和整篇重排都保留动态刊头、当期正文、双黄线落款、当期分工和动态关注尾图。选用其他模版或自行设计时也一样。收尾回到白底，落款和分工常驻可见，放在横滑与展开区外。

**秀米整稿统一调用 `scripts.brand.apply_brand()`。** 正文按本篇设计完成后，再套首尾一次。禁止凭记忆重写紫字、黄线或分工。如果首尾生成失败，先核对输入、素材和本期授权，不能删去黄线后继续交付。

`apply_brand()` 只负责固定首尾，传入的本期内容要带上[本篇开场](style-selection.md)。[南大研会标准模版](standard-layout.md)从双辟邪导语框开始。[非标纪实稿](hybrid-layout.md)从一张半屏到一屏的带字首页图开始，图底延续到正文外侧，内页正文可编辑。原创创意稿从题画或故事首幕开始。正文底色和外框在末段结束，固定落款和署名保留官方白底及原有双黄线。

**文末名单在开场收集。** 新稿、整篇重排或另起一版，在更新后与风格一起[同轮询问](clients.md)，收到答复再核实秀米。已有本期名单只问缺项。排到结尾时核对当期分工与姓名，沿用开场答复。

## 先核对原件，再上传

在技能目录执行 `python -X utf8 scripts/brand.py`。也可在 Python 中调用 `verify_assets()`。两种方式均离线核对两份随附 GIF 的文件签名、画布尺寸和完整文件的 SHA-256。文件缺失或被转码时停止。核对结果不代表上传后的文件仍然相同。

| 位置 | 本地原件 | 规格 | 预览核对 |
|---|---|---|---|
| 第一块 | [刊头](../assets/nju-opening.gif) | 896 × 320，77 帧 | 看完一轮，确认校景、标识、人物与比例。 |
| 最后一块 | [关注尾图](../assets/nju-follow.gif) | 900 × 666，297 帧 | 等到二维码出现，确认没有裁切、遮挡或串入活动报名码。 |

在本期使用的秀米账号中把原始 GIF 上传到「我的图库」。逐一预览动画，取对应图片的公开 HTTPS 地址。换账号时重新上传并重新核对。不要填编辑链接、预览票据、其他账号的图库地址或本机路径。若本期指定了新版本，先按当期文件另行核验，不把旧版校验结果用于新版。

## 在 Python 中组装

确认风格和署名后按[开工检查](native.md)实查浏览器与秀米，将本篇检查文件路径传入 `preflight`。下例还需要本期的正文组件列表、图库地址字典和确认过的分工字典。示例按技能目录导入，使用 Python 3.10 或以上版本。

```python
from scripts.brand import apply_brand
from scripts.native import pack, write_proof


def compose(parts, uploaded, credits, title, output, *, preflight, layout="documentary"):
    items = apply_brand(parts, uploaded["opening"], uploaded["follow"], credits)
    data = pack(items)
    write_proof(output, data, title, article=True, layout=layout, preflight=preflight)
    return data
```

- `layout` 用本期已确认的稿型。非标纪实用 `documentary`，选用标准模版时用 `standard`，原创用 `creative`。各稿型使用相同的固定首尾。
- `parts` 只放本期正文，至少一个原生组件。传入原列表即可，函数返回新列表，首尾各增加一个顶层组件。重新排版时始终从原正文开始，避免重复套用。
- `uploaded` 的 `opening`、`follow` 分别对应上表的两张已上传图片。函数自动执行 `verify_assets()`，不会连接秀米、上传图片、替你保存或发布。
- `credits` 用普通字典，按插入顺序每岗一行。必须分别列出美编、责编、审核。按实际分工在前面列供稿或来源、策划、文案、摄影、制图、制作等适用岗位。每个岗位填确认的姓名或单位，多人可传字符串列表，程序用顿号连接。请逐一核对当期名单，程序只能排除常见占位写法，不能证明署名真实。

只有用户已明确同意先试排，才可以将缺失的岗位值设为 `None` 或“待确认”，并显式开启下列选项。三项必填岗位仍须逐项列出。

```python
draft = pack(apply_brand(
    parts, uploaded["opening"], uploaded["follow"],
    {"美编": None, "责编": None, "审核": None},
    allow_pending=True,
))
```

已知岗位仍填真实署名。交接时列出待确认项，发布前补齐并关闭试排选项，重新从原正文生成和核对。

## 从 JSON 组装整稿

在 [原生组件](native.md) 的 JSON 顶层添加 `brand`，与 `blocks` 同级。把下列说明文字替换为本期已核对的地址及分工。只有获准试排时才添加 `"allow_pending": true`，将未知姓名设为 `null`。

```json
{
  "title": "本期标题",
  "layout": "documentary",
  "blocks": [{"type":"group","items":["这里替换为本期图文和主题组件"],
              "style":{"backgroundColor":"#ffffff","border":"1px solid #4d62b1","padding":"16px"}}],
  "brand": {
    "opening": "本期图库中的刊头 HTTPS 地址",
    "follow": "本期图库中的关注尾图 HTTPS 地址",
    "credits": {"美编": "本期美编", "责编": "本期责编", "审核": "本期审核"}
  }
}
```

运行 `python -B -X utf8 scripts/native.py "整稿.json" --article -o "校对/稿件.html"`。它会调用 `apply_brand()` 及 `verify_brand()`，再生成校对页。校验不通过时修正输入，保留 `--article`。纯正文打样可单独生成片段，片段不能代替整稿验收。

## 核对两侧黄线

- 调用 `apply_brand()` 后已经包含完整落款，不再追加。仅修已有秀米稿的一行时，调用 `brand.nameplate()` 替换原落款，保留原署名和尾图。独立 HTML 新排使用 `brand.nameplate_html()` 生成同款行。沿用已排好的合规落款时只核对一次。
- 白底三栏。中间原生文字「南大研会」为 16 px、加粗、`#6A005F`，左右各空 10 px。左右栏各一条 `#EBD089` 浅金黄线，高 2 px，平分剩余宽度，垂直对齐文字中线。由布局列的实线边框绘制，不靠空格背景、破折号、下划线或图片。窄屏下字不换行，线随宽度伸缩。
- `verify_brand(data, opening=..., follow=...)` 可以再次检查本地整稿。生成前校验结构，保存后在同一篇预览中逐侧核对实际画面。记录左线、字色字号、右线、当期分工、动态码的核验结果。漏线就替换完整三栏并保存重开。只有文字和图片清单时，标记画面未核验。

## 关注码的核验范围

本次对随附尾图末帧做过离线扫码，识别到微信域名 `weixin.qq.com`，与原稿中的活动报名表域名不同。**尚未核实二维码对应的具体公众号身份。** 最终交付前在微信预览中等二维码完整出现，长按识别并核对公众号名称。正文报名入口单独核对。没有实机验证时明确标为待核验。其余步骤见[整篇验收](review.md)。
