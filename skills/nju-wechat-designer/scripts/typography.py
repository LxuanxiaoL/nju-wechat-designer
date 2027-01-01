"""首图与分享封面题字提示、纪实新闻稿文字规格和创意稿源稿字号换算。"""
from __future__ import annotations

import argparse
import colorsys
import math
import re


SIZES = {"body": 14, "caption": 12, "credits": 12}
LINE_HEIGHT = 2
TRACKING = "1px"

REVIEW_RULE = "排版检查只给建议，无须清零。为满足用户或本期文案的明确要求可直接破例，无需确认。其他情况默认遵守规则。AI 仅为美观考虑时，先尝试规则内的方案，确有必要破例须先询问用户，获明确同意后再实施。"

# Title provenance must be checked against the artwork. A news flag does not identify formal material.
TITLE_RULE = ("文内首图、横封和方封的主标题按稿件用途选字。"
              "仅会议记录、正式会议纪要及政治、法律等敏感题材的高度正式文稿用黑体或宋体。其余文稿的主标题字形必须生成，禁止直接套用系统自带字体。"
              "优先让生图模型直接生成字形。在标题清晰易读、符合稿件气质的前提下，尽量加入艺术效果，让字形与画面相互呼应。具体手法由排版者自行决定，不预设字体风格。")
HEADING_RULE = ("小标题可以用系统字体。每个小标题都要有独立题签，可用笔触、折角、镂空、插画围合或分隔线承托等手法，自由设计。"
                "小框或宽幅标题卡都可以。按构图自主选择左对齐或居中。同级尽量统一对齐、样式和复杂度，可换局部插画。纪实稿保留可编辑文字。")

# Minimum extra vertical spacing in CSS pixels. Independent of the news text profile.
PHOTO_GAPS = {("body", "photo"): 10, ("photo", "caption"): 5,
              ("caption", "body"): 5, ("caption", "photo"): 10}


def validate(news, layout):
    if type(news) is not bool:
        raise ValueError("news 只能为 true 或 false")
    if news and layout not in ("standard", "documentary"):
        raise ValueError("仅纪实新闻稿可启用 news。创意稿入图文字只参考显示字号")


def _no_gap(style):
    """Remove paragraph spacing without changing horizontal insets or frame padding."""
    result = {}
    for key, value in (style or {}).items():
        if key == "margin":
            parts = re.findall(r"[\w-]+\([^()]*\)|\S+", str(value))
            if len(parts) not in range(1, 5):
                raise ValueError("段落 margin 应有一至四个值")
            right = parts[1] if len(parts) > 1 else parts[0]
            result["marginLeft"] = parts[3] if len(parts) == 4 else right
            result["marginRight"] = right
        else:
            result[key] = value
    result.update(marginTop="0", marginBottom="0")
    return result


def news_styles(role, style=None, box=None):
    """Only for an individual text leaf, never a title, a group or a page."""
    text = _no_gap(style)
    text.update(fontSize=f"{SIZES[role]}px", lineHeight=LINE_HEIGHT, letterSpacing=TRACKING)
    if role != "body":
        text["textIndent"] = "0"
    return text, _no_gap(box)


def _luminance(rgb):
    def linear(value):
        value /= 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
    return sum(linear(c) * w for c, w in zip(rgb, (0.2126, 0.7152, 0.0722)))


def accent_ink(theme, background):
    """Preserve an already legible local accent. Darken only the foreground within its hue."""
    if not isinstance(theme, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", theme):
        raise ValueError("请给本段提供六位十六进制主题色")
    if background is None:
        # A gradient or image cannot be reduced to the colour of a surrounding frame.
        import warnings
        warnings.warn("开头或结尾部分的文字下方有复杂背景，请在实图逐处核对并按需加深本段主题色", stacklevel=2)
        return theme
    rgb = tuple(bytes.fromhex(theme[1:]))
    base = _luminance(background)

    def readable(ink):
        level = _luminance(ink)
        return (max(level, base) + .05) / (min(level, base) + .05) >= 4.5

    if readable(rgb):
        return theme
    # Decrease HSL lightness, keeping hue and saturation. Check the rounded display colour.
    h, light, saturation = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    for step in range(1, 101):
        values = colorsys.hls_to_rgb(h, light * (100 - step) / 100, saturation)
        darker = tuple(round(v * 255) for v in values)
        if readable(darker):
            return "#" + bytes(darker).hex().upper()
    raise ValueError("本段底色过深，同色系加深也难辨认。请先调浅文字衬底，再用本段主题色。")


def image_sizes(source_px, displayed_px):
    """Recommended em sizes in exported artwork, using its actual width in CSS pixels."""
    if (type(source_px) is not int or source_px <= 0 or
            type(displayed_px) not in (int, float) or
            not math.isfinite(displayed_px) or displayed_px <= 0):
        raise ValueError("请输入导出图的正整数像素宽度和手机上图片的实际正数显示宽度")
    scale = source_px / displayed_px
    return {role: max(1, math.floor(size * scale + .5)) for role, size in SIZES.items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description="创意稿入图文字的建议字号。输入图片宽度，勿重复乘屏幕像素比")
    parser.add_argument("source_px", type=int, help="导出图片宽度，单位为像素")
    parser.add_argument("displayed_px", type=float, help="手机中该图片的实际显示宽度，单位为 CSS px")
    args = parser.parse_args(argv)
    try:
        sizes = image_sizes(args.source_px, args.displayed_px)
    except (ValueError, OverflowError) as exc:
        parser.error(str(exc))
    print(f"建议在导出图上用正文 {sizes['body']} px、图注或署名 {sizes['caption']} px。"
          "标题另定，按实际画幅复看字形与断行。")


if __name__ == "__main__":
    main()
