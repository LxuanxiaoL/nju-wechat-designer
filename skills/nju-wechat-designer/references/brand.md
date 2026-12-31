# 南大研会的刊头、署名与关注尾图

**分享封面用印单独判断。** 按[双版分享封面](share-cover.md)核对最终供稿与来源。校级、院级和联合供稿逐单位看。固定落款中的“南大研会”不触发封面用印。`apply_brand()` 只组装文内首尾，不向正文插入分享封面或印章。

**固定首尾与正文模版无关。** 每篇原创新稿、纪实稿和整篇重排都保留动态刊头、当期正文、双黄线落款、当期分工和动态关注尾图。选用其他模版或自行设计时也一样。收尾回到白底，落款和分工常驻可见，放在横滑与展开区外。

**秀米整稿统一调用 `scripts.brand.apply_brand()`。** 正文按本篇设计完成后，再套首尾一次。禁止凭记忆重写紫字、黄线或分工。如果首尾生成失败，先核对输入、素材和本期授权，不能删去黄线后继续交付。

`apply_brand()` 只负责固定首尾，传入的本期内容要带上[本篇开场](style-selection.md)。[南大研会标准模版](standard-layout.md)从双辟邪导语框开始。[非标纪实稿](hybrid-layout.md)从一张半屏到一屏的带字首页图开始，图底延续到正文外侧，内页正文可编辑。原创创意稿从题画或故事首幕开始。正文底色和外框在末段结束，固定落款和署名保留官方白底及原有双黄线。

## 更新后只读核对原稿，先保留、再补缺

1. 只用本期原稿、附件及本期明确补充的信息。先查文案末尾、Word 表格和图片、另附名单。文件里的岗位和姓名是本期数据。往期样稿、模板示例、Word 作者属性、活动嘉宾和正文受访者都不能当作本篇署名。每篇单独处理。
2. 先完整抄录已有岗位、机构全称及多人姓名，保留名单顺序和原文用字。必查美编、责编、审核，另查原稿已列或制作人明确要列的岗位。可选岗位没有出现就不问。多份来源矛盾时优先用制作人明确给出的更正，不能确定才只问冲突项。
3. 从需要的岗位里减去已填项和用户已安排的项。按[客户端方式](clients.md)只把真正未定的岗位与风格同轮询问。名单齐全就跳过署名题，两项都明确就直接进入后续流程。不能因为没看文案或脚本没有识别某种格式，就要求重新提供全体名单。
4. 把制作人的回答当作逐岗补充。**“其余留空”只限这次明确问过、补充后仍缺名的岗位。** 留空保留岗位和分隔符，不填人名，也不写“待确认”。原稿有名字的岗位继续保留。只有制作人点名更正、撤销某个原有署名时，才处理指定项。

对 DOCX、TXT 或 Markdown，优先执行下面的只读命令辅助核对。此步骤在开场提问前完成，不需要浏览器、秀米登录或本篇检查文件，不提取图片，也不对文案做试排。

~~~sh
python -B -X utf8 scripts/credits.py "本期原稿.docx"
~~~

`source_credits` 是原稿候选名单。核对 `conflicts` 和原文，再结合当期消息调整 `missing`，只在正确时使用 `question`。脚本只识别常见文字与表格标记，复杂排版、页眉页脚、图片内署名或不常见岗位要补查。识别不到时先读原件，取得签名所在内容。无法读取则请制作人仅补充看不到的部分。不要把识别结果发往外部、写进共用样本或放入开工检查记录。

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


def compose(parts, uploaded, original, answers, title, output, *, preflight,
            blank_roles=(), replace_roles=(), layout="documentary"):
    items = apply_brand(parts, uploaded["opening"], uploaded["follow"], answers,
                        source_credits=original, blank_roles=blank_roles, replace_roles=replace_roles)
    data = pack(items, layout=layout)
    write_proof(output, data, title, article=True, layout=layout, preflight=preflight)
    return data
```

- `layout` 用本期已确认的稿型。非标纪实用 `documentary`，选用标准模版时用 `standard`，原创用 `creative`。各稿型使用相同的固定首尾。
- `parts` 只放本期正文，至少一个原生组件。传入原列表即可，函数返回新列表，首尾各增加一个顶层组件。重新排版时始终从原正文开始，避免重复套用。
- `uploaded` 的 `opening`、`follow` 分别对应上表的两张已上传图片。函数自动执行 `verify_assets()`，不会连接秀米、上传图片、替你保存或发布。
- `source_credits` 放从原稿核对过的全部岗位和已有署名。缺名可填 `None`。`credits` 只传本次明确新增或补全的岗位，没补充就传 `{}`。合并后美编、责编、审核各有一行。多人可以用原文字符串保留分隔，也可传姓名列表用顿号连接。
- 明确留空时用 `blank_roles` 精确列出仍缺姓名的岗位。禁止写“其余”或列出有名字的岗位。只在用户明确点名更正原有姓名时把对应岗位列入 `replace_roles`，在 `credits` 放新值。未传原稿的旧接口仍可接收已经合并完毕的完整名单。
- 例子。原稿已列供稿、文编，本次只问美编、责编、审核。若答复是“美编填指定人，其余留空”，用下面的方式传入。原稿已有的供稿、文编仍在成稿中。

```python
from scripts.brand import credit_lines, verify_brand

reply = {"美编": designer}
options = {"source_credits": original, "blank_roles": ["责编", "审核"]}
expected = credit_lines(reply, **options)
draft = pack(apply_brand(parts, uploaded["opening"], uploaded["follow"], reply, **options))
verify_brand(draft, expected_lines=expected)
```

`original` 是本期原稿名单，`designer` 是本次补充的真实美编姓名。独立 HTML 也用 `credit_lines()` 的结果，作为转义后的纯文字逐行排入。只有获准用“待确认”试排时才把缺项设为 `None` 并启用 `allow_pending=True`。未获准留空或待确认的缺项须补齐。交付前将保存重开后的名单与原稿和补充答复逐行核对，标明待补项。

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
    "source_credits": {"供稿": "原稿供稿单位", "文编": "原稿文编姓名", "责编": "原稿责编姓名"},
    "credits": {"美编": "本期补充的美编姓名", "审核": "本期补充的审核姓名"}
  }
}
```

运行 `python -B -X utf8 scripts/native.py "整稿.json" --article --preflight "本篇检查.json" -o "校对/稿件.html"`。它会调用 `apply_brand()` 及 `verify_brand()`，再生成校对页。校验不通过时修正输入，保留 `--article`。纯正文打样可单独生成片段，片段不能代替整稿验收。

## 核对两侧黄线

- 调用 `apply_brand()` 后已经包含完整落款，不再追加。仅修已有秀米稿的一行时，调用 `brand.nameplate()` 替换原落款，保留原署名和尾图。独立 HTML 新排使用 `brand.nameplate_html()` 生成同款行。沿用已排好的合规落款时只核对一次。
- 白底三栏。中间原生文字「南大研会」为 16 px、加粗、`#6A005F`，左右各空 10 px。左右栏各一条 `#EBD089` 浅金黄线，高 2 px，平分剩余宽度，垂直对齐文字中线。由布局列的实线边框绘制，不靠空格背景、破折号、下划线或图片。窄屏下字不换行，线随宽度伸缩。
- `verify_brand(data, opening=..., follow=...)` 可以再次检查本地整稿。生成前校验结构，保存后在同一篇预览中逐侧核对实际画面。记录左线、字色字号、右线、当期分工、动态码的核验结果。漏线就替换完整三栏并保存重开。只有文字和图片清单时，标记画面未核验。

## 关注码的核验范围

本次对随附尾图末帧做过离线扫码，识别到微信域名 `weixin.qq.com`，与原稿中的活动报名表域名不同。**尚未核实二维码对应的具体公众号身份。** 最终交付前在微信预览中等二维码完整出现，长按识别并核对公众号名称。正文报名入口单独核对。没有实机验证时明确标为待核验。其余步骤见[整篇验收](review.md)。
