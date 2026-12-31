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


def body(lines, *, center=False, report=False):
    """供本号标准模版使用的可编辑段落。保留当前系统字体。"""
    return native.text(lines, {
        "textAlign": "center" if center else "justify",
        "fontSize": "14px", "letterSpacing": "1px", "lineHeight": 2,
        "textIndent": "0" if center else ("2em" if report else "2.1429em"),
        "color": "#3E3E3E",
    })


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
        "borderRadius": "5px", "padding": "16px 23px", "backgroundColor": "#FFFFFF",
    }
    return native.wrap([crest, *items], frame, {"marginTop": f"{gap}px"})


def divider(uploaded_url, *, dual=False):
    """带线圆徽用 70%，并列双徽用 30%，均在正文栏居中。"""
    return native.picture(uploaded_url, {"width": "30%" if dual else "70%"},
                          {"marginTop": "10px", "marginBottom": "10px"})


if __name__ == "__main__":
    print(f"已核对南大研会标准模版的 {len(verify_assets())} 份通用原件。")
