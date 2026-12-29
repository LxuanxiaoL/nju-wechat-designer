"""九张秀米图库照片，轻触任一缩略图原位放大，再触完整图片返回。纯本地组装。"""
from __future__ import annotations

from html import escape
from math import ceil
import re
from urllib.parse import unquote, urlsplit

if __package__:
    from . import motion, native
else:
    import motion
    import native


_W, _BAR, _OFF = 1080, 84, 2160
_FONT = "'PingFang SC','Microsoft YaHei',sans-serif"


def _sources(photos):
    if not isinstance(photos, (tuple, list)) or len(photos) != 9:
        raise ValueError("按阅读顺序提供九个已上传的秀米图片地址")
    sources = []
    for i, raw in enumerate(photos, 1):
        try:
            url = native.valid_url(raw, image=True)
            parsed = urlsplit(url)
            path = unquote(parsed.path)
            if (not path.strip("/") or parsed.fragment or "@" in parsed.netloc or ".." in path.split("/")
                    or path.lower().endswith((".svg", ".svgz")) or re.search(r"[<>\x00-\x1f]", unquote(url))
                    or re.search(r"(?i)(?:^|&)(?:format|fmt|wx_fmt|mime)=(?:image/)?svg\b", unquote(parsed.query))):
                raise ValueError("请使用图库中照片的完整地址，不接受 SVG 或预览片段")
        except ValueError as exc:
            raise ValueError(f"第 {i} 张照片地址无效") from exc
        sources.append(escape(url, quote=True))
    return sources


def _height(ratios, height, gap):
    if type(gap) is not int or gap < 0 or 2 * gap + 3 * 128 > _W:
        raise ValueError("gap 须为 0 至 348 的整数，保证每格有足够的点击空间")
    minimum = 3 * 128 + 2 * gap
    if ratios is None:
        height = 810 if height is None else height
        if type(height) is not int or not minimum <= height <= 8000 - _BAR:
            raise ValueError(f"height 须为 {minimum} 至 {8000 - _BAR} 的整数，单位为画布坐标")
        return height
    if height is not None:
        raise ValueError("ratios 和 height 只选一项")
    if not isinstance(ratios, (tuple, list)) or len(ratios) not in (2, 9):
        raise ValueError("ratios 须为一个宽高对或按图序提供的九个宽高对")
    heights = [minimum]
    for pair in ([ratios] if len(ratios) == 2 else ratios):
        if not isinstance(pair, (tuple, list)) or len(pair) != 2 or not all(
                motion._num(v, 65535) > 0 for v in pair):
            raise ValueError("每组比例须为两个正数，顺序为原图宽、高")
        heights.append(ceil(motion._num(_W * pair[1] / pair[0], 8000 - _BAR)))
    return max(heights)


def _spans(extent, gap):
    # Round the four boundaries, keeping both gaps exact and the last edge flush.
    edge = [round((extent - 2 * gap) * i / 3) for i in range(4)]
    return [(edge[i] + gap * i, edge[i + 1] - edge[i]) for i in range(3)]


def _photo(src, w, h, fit):
    return (f'<image x="0" y="0" width="{w}" height="{h}" xlink:href="{src}" '
            f'preserveAspectRatio="xMidYMid {fit}" overflow="hidden" style="overflow:hidden;pointer-events:none;"/>')


def _caption(height, ink, index=0):
    label = f"{index:02d} / 09　·　轻触大图收起" if index else "轻触照片放大　·　再点收起"
    return (f'<text x="540" y="{height + 56}" fill="{ink}" '
            f'style="text-anchor:middle;font-family:{_FONT};font-size:40px;">{label}</text>')


def _fade(begin):
    return (f'<animate attributeName="opacity" values="0.45;1" begin="{begin}" dur="0.2s" '
            'calcMode="spline" keyTimes="0;1" keySplines="0.22 0.61 0.36 1" fill="freeze"/>')


def nine_grid(key, photos, *, ratios=None, height=None, gap=12, paper="#ffffff", ink="#3e3e3e"):
    """返回一个原生组件。ratios 传共用的 (宽, 高) 或九个宽高对，height 指 1080 宽的照片区高度。"""
    key = motion._id(key)
    if len(key) > 30:
        raise ValueError("九宫格编号最多 30 位，请保留三位给各图的打开和返回编号")
    paper, ink = motion._color(paper), motion._color(ink)
    if paper.lower() == ink.lower():
        raise ValueError("提示字色与背景色不能相同")
    src = _sources(photos)
    h = _height(ratios, height, gap)
    columns, rows = _spans(_W, gap), _spans(h, gap)
    opens = [motion._id(f"{key}_o{i}") for i in range(1, 10)]
    closes = [motion._id(f"{key}_c{i}") for i in range(1, 10)]
    show = ";".join(uid + ".click" for uid in opens)
    back = ";".join(uid + ".click" for uid in closes)
    grid = ["<g>", motion._shift(show, -_OFF), motion._shift(back, 0), _fade(back)]
    pages = []
    for i, url in enumerate(src):
        x, w = columns[i % 3]
        y, cell_h = rows[i // 3]
        grid.extend([f'<g transform="translate({x} {y})">', _photo(url, w, cell_h, "slice"),
                     motion._hit(opens[i], w, cell_h), "</g>"])
        opened, closed = opens[i] + ".click", closes[i] + ".click"
        pages.extend([f'<g transform="translate({_OFF} 0)">', motion._shift(opened, 0),
                      motion._shift(closed, _OFF), _fade(opened), _photo(url, _W, h, "meet"),
                      _caption(h, ink, i + 1), motion._hit(closes[i], _W, h + _BAR), "</g>"])
    grid.extend([_caption(h, ink), "</g>"])
    return motion._component(motion._sheet(h + _BAR, "".join(grid + pages), paper))
