"""Optional, offline poster selector. Keep article text in native.text components."""

if __package__:
    from . import motion, native
else:
    import motion
    import native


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


def _targets(ids, boxes, triggers, mark):
    """Use the caller's transparent selection marker with the same hit areas."""
    overlay = ""
    if mark is not None:
        w, h = boxes[0][2:]
        if any((rw, rh) != (w, h) for _, _, rw, rh in boxes):
            raise ValueError("同一移动标记所对应的热区尺寸需一致")
        overlay = _track(triggers, [(x - boxes[0][0], y - boxes[0][1]) for x, y, _, _ in boxes],
                         motion._art(mark, w, h, boxes[0][0], boxes[0][1]))
    return overlay + "".join(motion._hit(uid, w, h, x, y)
                             for uid, (x, y, w, h) in zip(ids, boxes, strict=True))


def selector(key, images, *, height, index, entries, controls, groups, pages, back,
             panel, group_mark=None, page_mark=None, paper=None):
    """Bind navigation to an original index and detail canvas, with no preset artwork.

    Pass one image row per group. All hit areas are (x, y, width, height) in
    the same 1080-wide coordinate system. The panel doubles as a next-page target.
    """
    key = motion._id(key)
    if (not isinstance(images, (list, tuple)) or not 2 <= len(images) <= 6
            or not all(isinstance(row, (list, tuple)) and 2 <= len(row) <= 4 for row in images)
            or len({len(row) for row in images}) != 1):
        raise ValueError("请提供 2 至 6 组图片，每组同样多的 2 至 4 页")
    n, m = len(images), len(images[0])
    for boxes, count in ((entries, n), (groups, n), (pages, m)):
        if not isinstance(boxes, (tuple, list)) or len(boxes) != count:
            raise ValueError("目录、分组和翻页热区的数量要与稿件对应")
    motion._regions(entries, height)
    motion._regions([back, panel, *groups, *pages], height)

    def ids(letter, count):
        return [motion._id(f"{key}_{letter}{i}") for i in range(count)]

    pick, switch, choose, turn = ids("d", n), ids("c", n), ids("p", m), ids("t", m)
    home = ids("b", 1)[0]
    objects = [[pick[i], switch[i]] for i in range(n)]
    objects[0].append(home)
    sheets = [[choose[j], turn[(j - 1) % m]] for j in range(m)]
    sheets[0].extend(pick + switch + [home])

    cover = motion._art(index, 1080, height) + _targets(pick, entries, None, None)
    x, y, w, h = panel
    posters = "".join(motion._art(url, w, h, x + 1080 * i, y + height * j)
                      for i, row in enumerate(images) for j, url in enumerate(row))
    posters = _track(objects, [(-1080 * i, 0) for i in range(n)], posters)
    turns = "".join(motion._hit(turn[j], w, h, x, y + height * j) for j in range(m))
    bx, by, bw, bh = back
    details = (motion._art(controls, 1080, height) + motion._hit(home, bw, bh, bx, by)
               + _targets(switch, groups, objects, group_mark)
               + _targets(choose, pages, sheets, page_mark)
               + _track(sheets, [(0, -height * j) for j in range(m)], posters + turns))
    stage = _track([pick, [home]], [(-1080, 0), (0, 0)], cover + _at(1080, 0, details))
    block = motion._component(motion._sheet(height, stage, paper))
    motion.audit(native.pack([block]))
    return block
