# 在本期自制画面上绑定选项与翻页

有多组可来回比较的内容时，可以自己创作入口图、翻页画面和选中标记。入口可以横向排列、错落分布或沿画面线索组织。程序只绑定点击、翻页、切换与复位。背景、标题、按钮造型、文字和各个位置都由本期决定。

先在纸上或工作区试画操作前后的画面。选择这种交互时，准备 2 至 6 组等页数的图片，每组 2 至 4 页。必要信息、跳转链接和署名常显。纪实稿须把切换区的小标题、说明、操作提示等放在独立的原生可编辑文字组件中，画面使用真实图片和无字图形。原创创意稿可把题字与提示随画面出图。

## 组装

上传本期素材到当前账号秀米图库。以下变量来自本期构图，所有画面与热区共用 1080 宽的画布。每个矩形按 `(左, 上, 宽, 高)` 记录，使用同一坐标系。

```python
from scripts import motion, native, selector

block = selector.selector(
    key, images, height=canvas_height,
    index=cover_art, entries=entry_boxes,
    controls=detail_art, panel=picture_box, back=return_box,
    groups=group_boxes, pages=page_boxes,
    group_mark=group_indicator, page_mark=page_indicator,
)
check = motion.audit(native.pack([block]))
```

- `images` 每行对应一组，每项是该页的图库地址。每组交互用不同的 `key`，整篇再做一次校验。
- `index` 是本期入口整图，`entries` 按分组顺序指定点击范围。入口图和内页底图 `controls` 的宽高比都应等于 1080 与 `height` 之比。
- `panel` 显示完整图片，轻点进入下一页。末页返回首页。`back` 回到入口。分组区 `groups` 按组数给出，页签区 `pages` 按每组页数给出。同屏的范围不能重叠，换屏后可以复用位置。
- `group_mark` 和 `page_mark` 可选，用本期自制的透明标记图指示当前位置。移动同一张标记图的各个框需等大。省略时让画面自身表现切换状态。可选 `paper` 为六位十六进制底色，默认透明。

## 复核

在手机宽度下打开第一项和最后一项，逐个点分组和页签，观察指示物与实际画面是否同步。连续翻页、切换分组、返回入口再进入，确认切换分组会回到新组第一页。检查纵向滚动和相邻链接。保存后重开秀米稿复验，离线校验无法确认图片可达或真机表现。
