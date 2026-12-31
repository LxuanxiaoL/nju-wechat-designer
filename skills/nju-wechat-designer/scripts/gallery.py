"""Place zoom targets on the current article's own canvas, without caption styling."""
from __future__ import annotations

from math import ceil
import re
from urllib.parse import unquote, urlsplit

if __package__:
    from . import motion, native
else:
    import motion
    import native


_W, _OFF = 1080, 2160


def _sources(photos):
    if not isinstance(photos, (tuple, list)) or not photos:
        raise ValueError("按阅读顺序提供已上传的秀米图片地址")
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
        sources.append(url)
    return sources


def _height(ratios, height, gap):
    if type(gap) is not int or gap < 0 or 2 * gap + 3 * 128 > _W:
        raise ValueError("gap 须为 0 至 348 的整数，保证每格有足够的点击空间")
    minimum = 3 * 128 + 2 * gap
    if ratios is None:
        height = 810 if height is None else height
        if type(height) is not int or not minimum <= height <= 8000:
            raise ValueError(f"height 须为 {minimum} 至 8000 的整数，单位为画布坐标")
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
        heights.append(ceil(motion._num(_W * pair[1] / pair[0], 8000)))
    return max(heights)


def _spans(extent, gap):
    # Round the four boundaries, keeping both gaps exact and the last edge flush.
    edge = [round((extent - 2 * gap) * i / 3) for i in range(4)]
    return [(edge[i] + gap * i, edge[i + 1] - edge[i]) for i in range(3)]


def zoom(key, photos, *, height, regions, index=None, paper=None):
    """Connect each region of an original drawing or photo montage to its full image."""
    key = motion._id(key)
    sources = _sources(photos)
    if not isinstance(regions, (list, tuple)) or len(regions) != len(sources):
        raise ValueError("每张照片须对应一个热区")
    motion._regions(regions, height)
    opens = [motion._id(f"{key}_o{i}") for i in range(1, len(sources) + 1)]
    closes = [motion._id(f"{key}_c{i}") for i in range(1, len(sources) + 1)]
    show = ";".join(uid + ".click" for uid in opens)
    back = ";".join(uid + ".click" for uid in closes)
    grid = ["<g>", motion._shift(show, -_OFF), motion._shift(back, 0)]
    if index is not None:
        grid.append(motion._art(index, _W, height))
    pages = []
    for i, (url, (x, y, w, h)) in enumerate(zip(sources, regions, strict=True)):
        if index is None:
            grid.append(motion._art(url, w, h, x, y, crop=True))
        grid.append(motion._hit(opens[i], w, h, x, y))
        pages.extend([f'<g transform="translate({_OFF} 0)">', motion._shift(opens[i] + ".click", 0),
                      motion._shift(closes[i] + ".click", _OFF), motion._art(url, _W, height),
                      motion._hit(closes[i], _W, height), "</g>"])
    grid.append("</g>")
    return motion._component(motion._sheet(height, "".join(grid + pages), paper))


def nine_grid(key, photos, *, ratios=None, height=None, gap=0, paper=None):
    """Optional equal 3×3 hit geometry for nine photos. Adds no labels or decoration."""
    if not isinstance(photos, (list, tuple)) or len(photos) != 9:
        raise ValueError("九宫格须提供九张照片，其他排法使用 zoom")
    h = _height(ratios, height, gap)
    regions = [(x, y, w, cell_h) for y, cell_h in _spans(h, gap) for x, w in _spans(_W, gap)]
    return zoom(key, photos, height=h, regions=regions, paper=paper)
