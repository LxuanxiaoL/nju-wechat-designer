"""南大研会原版刊头、当期署名和关注尾图。仅在本地校验并组装秀米组件。"""
from __future__ import annotations

import hashlib
import re
import stat
import struct
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit

if __package__:
    from . import native, credits as roster
else:
    import native
    import credits as roster


_ASSET_DIR = Path(__file__).resolve().parent.parent / "assets"
_ASSETS = {
    "opening": ("nju-opening.gif", b"GIF89a", 896, 320,
                "aebc815d71668155ba3ef690d36e615a566225f85e10d90647712eb63e9fad3f"),
    "follow": ("nju-follow.gif", b"GIF87a", 900, 666,
               "ec5144c9c4a5976ed76708d27cb3bf2265af8c7697372bd747307df386614b20"),
}
_REQUIRED = roster.REQUIRED
_PENDING = "待确认"
_GOLD = "#ebd089"
_PURPLE = "#6a005f"
_CENTERED = {"textAlign": "center", "letterSpacing": "1px", "lineHeight": 2,
             "fontFamily": "-apple-system, BlinkMacSystemFont, 'PingFang SC', 'Microsoft YaHei', sans-serif"}
_DUMMY = re.compile(
    r"(?:张三|李四|王五|赵六|某某|某某某|某同学|[\u4e00-\u9fff]?(?:某某|[x×]{2,})|"
    r"姓名\d*|名字|某人|占位(?:符)?|示例(?:姓名)?|待定|待填(?:写)?|待补(?:充)?|"
    r"未知|未提供|未填写|暂无|无|tbd|todo|n/?a|placeholder|name|test|example)", re.I)


def verify_assets():
    """核对技能随附的原始 GIF。任一文件不匹配时停止，不访问上传地址。"""
    result = {}
    for role, (name, signature, width, height, expected) in _ASSETS.items():
        path = _ASSET_DIR / name
        try:
            for p, check in ((_ASSET_DIR, stat.S_ISDIR), (path, stat.S_ISREG)):
                info = p.lstat()
                if not check(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    raise ValueError(f"{name} 只能从技能随附的普通本地文件读取")
            with path.open("rb") as stream:
                header = stream.read(10)
                if len(header) != 10 or header[:6] != signature:
                    raise ValueError(f"{name} GIF 签名不匹配")
                if struct.unpack("<HH", header[6:]) != (width, height):
                    raise ValueError(f"{name} GIF 画布尺寸不匹配")
                digest = hashlib.sha256(header)
                for block in iter(lambda: stream.read(65536), b""):
                    digest.update(block)
        except OSError:
            raise ValueError(f"无法读取随附的 {name}，请检查本地素材") from None
        if digest.hexdigest() != expected:
            raise ValueError(f"{name} SHA-256 与随附原件不符，请检查是否被替换或转码")
        result[role] = {"name": name, "width": width, "height": height, "sha256": expected}
    return result


def _one_line(value, label):
    if (not isinstance(value, str) or not value.strip()
            or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value)
            or re.search(r"[丨|｜<>]|://", value)):
        raise ValueError(f"{label} 须为单行纯文字，不能包含网址、标签或署名分隔符")
    return value.strip()


def _credit_lines(credits, allow_pending, blank_roles=()):
    if not isinstance(credits, dict) or type(allow_pending) is not bool:
        raise ValueError("credits 须为有序字典，allow_pending 须为布尔值")
    missing = [role for role in _REQUIRED if role not in credits]
    if missing:
        raise ValueError("须逐项提供本期岗位：" + "、".join(missing))
    lines = []
    for role, value in credits.items():
        if (_one_line(role, "岗位") != role or not any(c.isalpha() for c in role)
                or _DUMMY.fullmatch(role) or role == _PENDING):
            raise ValueError("请填写本期实际岗位，不要使用占位文字或首尾空格")
        if role in blank_roles and value is None:
            lines.append(role + "丨")
            continue
        if value is None or (isinstance(value, str) and value.strip() in ("", _PENDING)):
            if not allow_pending:
                raise ValueError(f"{role} 缺少已确认署名。只有获准的试排稿可使用待确认")
            lines.append(role + "丨" + _PENDING)
            continue
        names = value if isinstance(value, list) else [value]
        if not names:
            raise ValueError(f"{role} 署名列表不能为空")
        checked = []
        for raw in names:
            name = _one_line(raw, role)
            norm = unicodedata.normalize("NFKC", name)
            tokens = [norm, *re.split(r"[、,;/\s]+", norm)]
            if (not any(c.isalpha() for c in norm) or _PENDING in norm or norm == role
                    or any(_DUMMY.fullmatch(t) for t in tokens)
                    or re.search(r"占位|示例|请填|待补|待填|姓名$", norm)):
                raise ValueError(f"{role} 含占位内容，请使用当期确认的个人或单位署名")
            checked.append(name)
        lines.append(role + "丨" + "、".join(checked))
    return lines


def _image_key(url, *, body=False):
    parsed = urlsplit(url if body else native.valid_url(url, image=True))
    path = unquote(parsed.path)
    if not body and (parsed.fragment or "@" in parsed.netloc or not path.strip("/") or ".." in path.split("/")):
        raise ValueError("请使用当前秀米图库中不带预览片段的完整图片地址")
    return parsed.hostname, path


def _masthead_or_tail(url):
    return native.picture(url, box={"marginTop": "10px", "marginBottom": "10px"})


def nameplate():
    """局部修复时替换整行。两侧边线直接属于布局列，不靠空格文本的背景撑宽。"""
    center = {"alignSelf": "center", "verticalAlign": "middle", "boxSizing": "border-box"}
    rule = {**center, "flex": "100 100 0%", "height": "2px", "overflow": "hidden",
            "borderStyle": "solid", "borderWidth": "2px 0 0", "borderColor": _GOLD,
            "lineHeight": 0, "fontSize": "0px"}
    label = {**center, "flex": "0 0 auto", "marginLeft": "10px", "marginRight": "10px"}
    name = native.text("南大研会", {**_CENTERED, "fontSize": "16px", "fontWeight": "bold", "color": _PURPLE})
    # Xiumi requires a child in each cell. The height and ink live on the cell itself.
    def blank():
        return native.text("", {"fontSize": "0px", "lineHeight": 0, "letterSpacing": "0px"})
    title = native.row([[blank()], [name], [blank()]], [rule, label, rule],
                       {"alignItems": "center", "justifyContent": "center",
                        "marginTop": "10px", "marginBottom": "10px"})
    # As in the source articles, measure the label first, then divide the remaining space.
    for key in ("col1", "col2", "col3"):
        title[key]["style"]["width"] = "auto"
    return title


def nameplate_html():
    """仅供 HTML 稿。复用原生落款的受控固定样式，不包含任何项目输入。"""
    row = nameplate()
    def section(style, content):
        css = ";".join(re.sub(r"[A-Z]", lambda m: "-" + m[0].lower(), key) + ":" + str(value)
                       for key, value in style.items())
        return f'<section style="{css}">{content}</section>'
    label = row["col2"]["items"][0]["txt1"]
    middle = section(row["col2"]["style"], section(label["style"], "南大研会"))
    return section(row["_comp"]["style"], section(row["col1"]["style"], "<br>") +
                   middle + section(row["col3"]["style"], "<br>"))


def _footline(follow, lines, *, news=False):
    title = nameplate()
    roles = native.text(lines, {**_CENTERED, "fontSize": "12px", "color": "#3e3e3e"},
                        role="credits", news=news)
    return native.wrap([title, roles, _masthead_or_tail(follow)],
                       {"backgroundColor": "#ffffff", "padding": "4px 0 0"})


class BrandError(ValueError):
    """整稿固定首尾不符合本号要求。"""


def has_credits(text):
    """Identify the official closing signature without mistaking an ordinary mention for it."""
    lines = [s.strip() for s in text]
    roles = {m[1] for s in lines if (m := re.match(r'^(美编|责编|审核|供稿|文编|文案|摄影)\s*[丨｜|:：]', s))}
    return ("南大研会" in lines and bool(roles)) or set(_REQUIRED) <= roles


def verify_brand(data, *, opening=None, follow=None, expected_lines=None):
    """校验本地整稿的固定首尾。不能替代保存后对可见画面的检查。"""
    def require(ok, message):
        if not ok:
            raise BrandError(message + "。请用 scripts.brand.apply_brand() 从正文重新组装首尾")

    try:
        parts = data["slices"]
        require(len(parts) >= 3, "缺少刊头、正文或完整落款")
        head = parts[0]["img1"]["src"]
        title, roles, tail = parts[-1]["col1"]["items"]
        last = tail["img1"]["src"]
        require(_image_key(head) != _image_key(last), "刊头与关注尾图重复")
        require((opening is None or opening == head) and (follow is None or follow == last),
                "首尾图片与本期图库地址不符")
        require(title["_comp"]["tplId"] == "paper-cp:layout/row1-r1c3" and
                title["_comp"]["style"].get("display") == "flex", "落款须为左右黄线夹紫字的三栏布局")
        for key, side in (("col1", "左"), ("col3", "右")):
            style = title.get(key, {}).get("style", {})
            require(style.get("borderColor", "").lower() == _GOLD and
                    style.get("borderStyle") == "solid" and style.get("borderWidth") == "2px 0 0" and
                    style.get("height") == "2px" and style.get("flex") == "100 100 0%" and
                    style.get("alignSelf") == "center", side + "侧 2 px 黄线缺失或样式不符")
        mid = title["col2"]
        label = mid["items"][0]["txt1"]
        style = label["style"]
        require(label["text"] == "<p>南大研会</p>" and style.get("color", "").lower() == _PURPLE and
                style.get("fontSize") == "16px" and style.get("fontWeight") == "bold" and
                style.get("textAlign") == "center" and mid["style"].get("width") == "auto" and
                mid["style"].get("marginLeft") == mid["style"].get("marginRight") == "10px",
                "落款中央紫字或左右间距不符")
        credits = native.inventory(native.pack([roles]))["text"]
        require(all(sum(line.startswith(role + "丨") for line in credits) == 1 for role in _REQUIRED),
                "美编、责编、审核须各有一行")
        if expected_lines is not None:
            require(credits == list(expected_lines), "落款与本期原稿及补充答复合并后的名单不符")
    except BrandError:
        raise
    except (KeyError, IndexError, AttributeError, TypeError, ValueError) as exc:
        raise BrandError("首尾结构不完整。请用 scripts.brand.apply_brand() 排入刊头、双黄线落款、分工和关注尾图") from exc


def credit_lines(credits, *, source_credits=None, blank_roles=(), replace_roles=(), allow_pending=False):
    """Combine original sign-offs and replies, retaining every filled source role by default."""
    source = {} if source_credits is None else source_credits
    combined = roster.merge(source, credits, blank_roles=blank_roles, replace_roles=replace_roles)
    return _credit_lines(combined, allow_pending, blank_roles)


def apply_brand(parts, opening, follow, credits, *, allow_pending=False, source_credits=None,
                blank_roles=(), replace_roles=(), news=False):
    """接收未加首尾的正文组件列表，按字典顺序排署名。返回新列表，原正文不变。"""
    lines = credit_lines(credits, source_credits=source_credits, allow_pending=allow_pending,
                         blank_roles=blank_roles, replace_roles=replace_roles)
    assets = {_image_key(opening), _image_key(follow)}
    if len(assets) != 2:
        raise ValueError("刊头和关注尾图必须是两份不同的已上传文件")
    body = native.inventory(native.pack(parts))
    if any(_image_key(src, body=True) in assets for src in body["images"]):
        raise ValueError("正文已含刊头或关注尾图，请从未套用首尾的原正文重新生成")
    if has_credits(body["text"]):
        raise ValueError("正文已有南大研会落款及分工，请核实并移除旧署名后再套用")
    verify_assets()
    result = [_masthead_or_tail(opening), *parts, _footline(follow, lines, news=news)]
    verify_brand(native.pack(result), opening=opening, follow=follow, expected_lines=lines)
    return result


if __name__ == "__main__":
    for item in verify_assets().values():
        print(f"{item['name']}　{item['width']} × {item['height']}　GIF 签名、尺寸及 SHA-256 核对通过")
