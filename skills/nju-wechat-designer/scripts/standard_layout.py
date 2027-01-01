"""南大研会标准模版的通用原件和秀米可编辑组件。仅在本篇确认选用后组装。"""
import hashlib
from pathlib import Path

if __package__:
    from . import native
else:
    import native

_FILES = {
    "crest-strip.webp": "79086329e5f1e040da18b8904d0ff3993c61022652fa47ca8e5263ba2b9b22fd",
    "dual-emblem.png": "0d124a5145ba788e592df807cbb5403c4db3813d9b54847fde15c7363148867b",
    "round-divider.png": "b878b391a788ad6e87522b0c54c42b60ec03ce26fc4743a00cfa0d26a5f74fb4",
    "pennant-pole.gif": "c54da32f282c27615c099de7ed2647e47514faae8e512209f13458e87e166319",
    "pennant.gif": "109ad95499032d3d9d8a1868b410f31bcb1be74a64f859dcc7c3f11783f9f98c",
    "ruled-paper.webp": "5ae76cae6b0baecff675b03447ba1701cc9e34ee0178d9b5f903ab702f14b135",
}


def verify_assets():
    root = Path(__file__).resolve().parents[1] / "assets" / "standard-layout"
    paths = {}
    for filename, expected in _FILES.items():
        actual = root / filename
        if (actual.is_symlink() or not actual.is_file() or
                hashlib.sha256(actual.read_bytes()).hexdigest() != expected):
            raise ValueError("南大研会标准模版原件缺失或发生变化 " + filename)
        paths[filename] = actual
    return paths


BODY_STYLE = {"fontSize": "14px", "letterSpacing": "1px", "lineHeight": 2, "color": "#3E3E3E"}


def body(lines, *, center=False, report=False, news=False, section=None):
    """可编辑正文段落，放入 panel 或 lead 后使用。保留 report 参数兼容旧调用。"""
    return native.paragraph(lines, {**BODY_STYLE, "textAlign": "center" if center else "justify"}, news=news, section=section)


def heading(lines, variant=None, *, style=None, box=None, align=None):
    """简约紫色题签。align 同时定位题签和文字，box 可指定宽幅框，默认兼容旧稿。"""
    if align is not None and align not in ("left", "center"):
        raise ValueError("小标题 align 请按版面选 left 或 center")
    if not (isinstance(lines, str) or native._rich(lines)) or not native._has_copy(lines):
        raise ValueError("每个小标题提供一段非空文字")
    ink = {"textAlign": "center", "textIndent": "0", "fontWeight": "bold",
           "lineHeight": 1.8, "wordBreak": "break-word"}
    sign = {"width": "auto", "maxWidth": "90%", "flex": "0 1 auto", "boxSizing": "border-box",
            "marginLeft": "auto", "marginRight": "auto"}
    if variant is None:
        variant = "custom" if box else "square"
    if variant == "custom":
        if not box:
            raise ValueError("自拟紫色题签请提供独立框体 box")
        ink.update(fontSize="16px", color="#6A005F", letterSpacing="1px")
    elif variant == "square":
        ink.update(fontSize="15px", color="#6A005F", letterSpacing="1px")
        sign.update(padding="3px 12px", backgroundColor="#FFFFFF", borderStyle="solid",
                    borderColor="#6A005F", borderWidth="1px 1px 4px")
    elif variant == "round":
        ink.update(fontSize="16px", color="#FFFFFF", letterSpacing="2px")
        sign.update(padding="1px 15px", borderRadius="10px", backgroundColor="rgba(106,0,95,0.76)")
    else:
        raise ValueError("自拟紫色题签用 custom，也可从 square 或 round 起步")
    ink.update(style or {})
    sign.update(box or {})
    if align is not None:
        ink["textAlign"] = align
    left = ink["textAlign"] == "left"
    if left:
        # Align the sign to the 90% text column. A pre-inset parent can supply marginLeft=0.
        if sign.get("marginLeft") == "auto":
            sign["marginLeft"] = "5%"
        sign["marginRight"] = "auto"
    elif align == "center":
        sign.update(marginLeft="auto", marginRight="auto")
    return native.wrap([native.text(lines, ink, role="heading")], sign,
                       {"justifyContent": "flex-start" if left else "center",
                        "marginTop": "24px", "marginBottom": "16px"})


def _frame(items, style, gap):
    return native.wrap([native.content_column(items)],
                       {"boxSizing": "border-box", **style},
                       {"justifyContent": "center", "marginTop": f"{gap}px"})


def panel(items, variant="line", *, gap=0, section=None):
    """同一节的若干段正文、相关配图和图注共用一个框，保留各自编辑能力。"""
    if type(gap) is not int or gap < 0:
        raise ValueError("框前间距请用非负整数像素")
    if variant == "line":
        frame = {"backgroundColor": "#FFFFFF", "padding": "16px 0",
                 "border": "1px solid rgba(106,0,95,0.63)"}
    elif variant == "paper":
        frame = {"width": "95%", "padding": "16px 0", "backgroundColor": "#FFFFFF",
                 "border": "1px solid #E5DCEB", "boxShadow": "1px 1px 5px #8064A2"}
    elif variant == "offset":
        frame = {"width": "95%", "padding": "18px 0", "backgroundColor": "#FFFFFF",
                 "border": "1px solid #875882", "boxShadow": "5px 5px 0 -1px #FFFFFF, 5px 5px 0 #94688F"}
    else:
        raise ValueError("标准正文框可选 line、paper 或 offset")
    return native.in_section(_frame(items, frame, gap), section)


def lead(crest_url, items, *, gap=20):
    """首框含一个已上传的双辟邪纹样和本期可编辑组件，不重复添加品牌刊头。"""
    if not isinstance(items, list) or not items:
        raise ValueError("导语框至少需要一个本期图文组件")
    if type(gap) is not int or gap < 0:
        raise ValueError("间距请传入非负整数像素")
    crest = native.picture(crest_url, {"width": "40%"},
                           {"marginTop": "10px", "marginBottom": "20px"})
    frame = {
        "width": "100%", "boxSizing": "border-box", "borderStyle": "solid",
        "borderWidth": "1px 6px 6px 1px", "borderColor": "rgba(106,0,95,0.63)",
        "borderRadius": "5px", "padding": "16px 0", "backgroundColor": "#FFFFFF",
    }
    return native.in_section(_frame([crest, *items], frame, gap), "opening")


def divider(uploaded_url, *, dual=False):
    """带线圆徽用 70%，并列双徽用 30%，均在正文栏居中。"""
    return native.picture(uploaded_url, {"width": "30%" if dual else "70%"},
                          {"marginTop": "10px", "marginBottom": "10px"})


if __name__ == "__main__":
    print(f"已核对南大研会标准模版的 {len(verify_assets())} 份通用原件。")
