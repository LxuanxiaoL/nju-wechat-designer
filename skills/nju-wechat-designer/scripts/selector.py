"""Optional, offline poster selector. Keep article text in native.text components."""
from html import escape

if __package__:
    from . import motion, native
else:
    import motion
    import native


def _line(value, limit):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or not value.replace("　", " ").isprintable()):
        raise ValueError(f"请使用 1 至 {limit} 字的单行名称或标题")
    return value


def _at(x, y, body):
    return f'<g transform="translate({x} {y})">{body}</g>'


def _track(triggers, positions, body):
    """One translation per destination, with all its click sources grouped."""
    moves = []
    for ids, (x, y) in zip(triggers, positions, strict=True):
        begin = ";".join(k + ".click" for k in ids)
        moves.append(f'<animateTransform attributeName="transform" type="translate" '
                     f'begin="{begin}" values="{x} {y};{x} {y}" dur="0.01s" fill="freeze"/>')
    return "<g>" + "".join(moves) + body + "</g>"


def _image(src, x, y, w, h):
    return (f'<image x="{x}" y="{y}" width="{w}" height="{h}" '
            f'xlink:href="{src}" preserveAspectRatio="xMidYMid meet"/>')


def _tabs(labels, ids, triggers, columns, y, ink, accent):
    width = 1008 // columns
    positions, buttons = [], []
    for i, label in enumerate(labels):
        row, col = divmod(i, columns)
        count = min(columns, len(labels) - row * columns)
        x = (1080 - width * count) // 2 + col * width
        positions.append((x, 144 * row))
        button = motion._words(width // 2, 88, label, ink, 46)
        buttons.append(_at(x, 144 * row, button + motion._hit(ids[i], width, 144)))
    marker = (f'<rect x="8" y="17" width="{width-16}" height="110" rx="22" fill="{accent}" opacity="0.10"/>'
              f'<rect x="{width//2-37}" y="118" width="74" height="6" rx="3" fill="{accent}"/>')
    left = positions[0][0]
    offsets = [(x-left, dy) for x, dy in positions]
    return _at(0, y, _track(triggers, offsets, _at(left, 0, marker)) + "".join(buttons))


def selector(key, title, names, images, *, ratio=(1080, 1350), page_labels=None,
             paper="#fffaf2", ink="#414950", accent="#9c513d"):
    """Return one editable SVG component for 2–6 groups of 2–4 whole posters.

    images[object][page] contains an uploaded gallery URL. ratio is the shared
    width and height. Recheck the packed article with motion.audit before use.
    """
    key = motion._id(key)
    title = _line(title, 13)
    paper, ink, accent = map(motion._color, (paper, ink, accent))
    if not isinstance(names, (list, tuple)) or not 2 <= len(names) <= 6:
        raise ValueError("请传入 2 至 6 个对象名称")
    names = [_line(name, 6) for name in names]
    n = len(names)
    if (not isinstance(images, (list, tuple)) or len(images) != n
            or not all(isinstance(row, (list, tuple)) and 2 <= len(row) <= 4 for row in images)
            or len({len(row) for row in images}) != 1):
        raise ValueError("每个对象需有同样数量的 2 至 4 张整图")
    m = len(images[0])
    if page_labels is None:
        page_labels = [f"第{i+1}页" for i in range(m)]
    if not isinstance(page_labels, (list, tuple)) or len(page_labels) != m:
        raise ValueError("底部标签数量应与每组海报页数相同")
    labels = [_line(s, 4) for s in page_labels]
    if not (isinstance(ratio, (list, tuple)) and len(ratio) == 2
            and all(motion._num(v, 16000) >= 1 for v in ratio)):
        raise ValueError("请传入共用海报的实际宽、高")
    src = [[escape(native.valid_url(url, image=True), quote=True) for url in row] for row in images]

    def ids(letter, count):
        return [motion._id(f"{key}_{letter}{i}") for i in range(count)]

    pick, switch, choose, turn = ids("d", n), ids("c", n), ids("p", m), ids("t", m)
    back = ids("b", 1)[0]
    objects = [[pick[i], switch[i]] for i in range(n)]
    objects[0].append(back)
    pages = [[choose[j], turn[(j-1) % m]] for j in range(m)]
    pages[0].extend(pick + switch + [back])

    cols = n if 1008 // n >= 46 * max(map(len, names)) + 28 else (n + 1) // 2
    top = 156 + 144 * ((n + cols - 1) // cols)
    # The index and poster share one viewport. Leave each index row at least
    # 180 units high and keep the full poster visible with proportional fit.
    panel = max(240, 180*n - top, min(2200, round(1000 * ratio[1] / ratio[0])))
    height = top + panel + 240
    row_height = (height - 240) // n
    index = [motion._words(540, 101, title, ink, 68),
             motion._words(540, 186, "轻点图片或名称，查看海报", accent, 45, 500)]
    for i, name in enumerate(names):
        mid = row_height // 2
        face = (motion._words(78, mid+16, f"{i+1:02d}", accent, 43, 500)
                + _image(src[i][0], 142, 16, 385, row_height-32)
                + motion._words(733, mid+20, name, ink, 56)
                + motion._words(979, mid+17, "›", accent, 64)
                + motion._hit(pick[i], 1032, row_height, 24))
        index.append(_at(0, 220 + i*row_height, face))

    posters = "".join(_image(src[i][j], 40+1080*i, top+height*j, 1000, panel)
                      for i in range(n) for j in range(m))
    posters = _track(objects, [(-1080*i, 0) for i in range(n)], posters)
    turns = "".join(_at(0, top+height*j, motion._hit(turn[j], 1000, panel, 40)) for j in range(m))
    details = (motion._words(126, 91, "‹ 目录", accent, 48) + motion._hit(back, 230, 144, 10)
               + motion._words(646, 94, title, ink, 55)
               + _tabs(names, switch, objects, cols, 144, ink, accent)
               + _track(pages, [(0, -height*j) for j in range(m)], posters + turns)
               + _tabs(labels, choose, pages, m, top+10+panel, ink, accent)
               + motion._words(540, height-28, "轻点海报翻页，切换对象回到第一页", ink, 42, 500))
    stage = _track([pick, [back]], [(-1080, 0), (0, 0)], "".join(index) + _at(1080, 0, details))
    block = motion._component(motion._sheet(height, stage, paper))
    motion.audit(native.pack([block]))
    return block
