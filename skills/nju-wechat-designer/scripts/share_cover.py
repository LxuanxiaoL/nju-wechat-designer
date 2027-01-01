"""Decide, stamp and join two independently designed sharing covers. No network access."""
from __future__ import annotations

import argparse
import base64
import hashlib
from html import escape
import io
import json
from pathlib import Path
import re
import unicodedata

if __package__:
    from . import credits, typography
else:
    import credits, typography

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SEAL = ASSETS / "nju-seal.jpg"
SIGNATURE = "58dfb860886fdf0af192b8467a684edb36d56f3356cffd0ea760acf0f0ed08fd"
NAMES = ("南大研会", "南大研究生会", "南京大学研会", "南京大学研究生会")
LAYOUTS = ("documentary", "standard", "creative")
WIDE, SQUARE, PAIR = (900, 383), (383, 383), (1283, 383)
FILES = ("分享横封-900x383.png", "分享方封-383x383.png", "分享封面-1283x383.png")
LIMIT = 12 * 1024 * 1024


def seal_bytes():
    if SEAL.is_symlink() or not SEAL.is_file() or SEAL.stat().st_size != 8500:
        raise ValueError("缺少随包的研会印章原件，请核对安装包")
    data = SEAL.read_bytes()
    if hashlib.sha256(data).hexdigest() != SIGNATURE:
        raise ValueError("研会印章原件校验失败，不能用生成图或手打文字代替")
    return data


def _compact(value):
    return re.sub(r"[\s\u200b-\u200d\ufeff]+", "", unicodedata.normalize("NFKC", value))


def needs_seal(layout, roster):
    """Read only contributor/source credits, never body copy, title or the fixed nameplate."""
    if layout not in LAYOUTS:
        raise ValueError("请指定本期稿型")
    if layout == "creative":
        return True
    if not isinstance(roster, dict):
        raise ValueError("请按岗位提供本期最终署名")
    for role, value in roster.items():
        if _compact(role) not in credits.SOURCE_ROLES or value is None:
            continue
        for source in value if isinstance(value, list) else [value]:
            if not isinstance(source, str):
                raise ValueError("供稿或来源应为名称或名称列表")
            unit = _compact(source)
            # The school name and 研会 / 研究生会 must be adjacent. A college in between breaks it.
            if any(name in unit for name in NAMES):
                return True
    return False


def from_plan(plan):
    """Reuse the final credits from the native layout, including explicit corrections."""
    if not isinstance(plan, dict) or not isinstance(plan.get("brand"), dict):
        raise ValueError("请提供含 brand 的本期排版计划，或用 --layout 和 --source 指明稿型与供稿来源")
    brand = plan["brand"]
    layout = plan.get("layout", "documentary")
    roster = credits.merge(brand.get("source_credits") or {}, brand.get("credits", {}),
                           blank_roles=brand.get("blank_roles", ()), replace_roles=brand.get("replace_roles", ()))
    return needs_seal(layout, roster)


def reminder(stamped):
    rule = ("两版印章水平居中，按构图选同一个 38–50 px 尺寸。各自在画面顶边与标题文字之间自主选高度，不固定顶距。" if stamped
            else "本期供稿或来源未命中校级研会名称，两版均不加印章。")
    return ("收尾将左横右方 1283×383 拼图、900×383 横封、383×383 方封直接交给用户。"
            "秀米稿只将拼图导入秀米，选作本篇封面，保存后重开核对。分享图不插入正文。"
            + typography.TITLE_RULE + "对照题字素材，逐字核实各版成图。" + rule)


def _heights(values, option):
    """An integer for both layouts, or wide and square in delivery order."""
    if type(values) is int:
        values = (values,)
    if (not isinstance(values, (list, tuple)) or len(values) not in (1, 2)
            or any(type(v) is not int for v in values)):
        raise ValueError(f"请用 {option} 指定一个共用高度，或依次指定横版、方版的两个高度，单位为整数像素")
    return values[0], values[-1]


def positions(stamped, size, top=None, title_top=None):
    """Centre horizontally. Choose vertical offsets from the actual space above the lettering."""
    if not stamped:
        if any(v is not None for v in (size, top, title_top)):
            raise ValueError("本稿不加印章，请去掉 --size、--top 和 --title-top")
        return []
    if type(size) is not int or not 38 <= size <= 50:
        raise ValueError("请对照两版构图共同选一个 38–50 px 的印章尺寸，传入 --size")
    tops = _heights(top, "--top")
    titles = _heights(title_top, "--title-top") if title_top is not None else (None, None)
    result = []
    for name, (width, height), y, text in zip(("横版", "方版"), (WIDE, SQUARE), tops, titles):
        if y <= 0 or y + size > height:
            raise ValueError(f"{name}印章须完整放在画面内，顶边下方留出空隙")
        if text is not None:
            if not 0 < text < height:
                raise ValueError(f"{name}文字上沿须在画面内")
            if y + size >= text:
                raise ValueError(f"{name}印章下沿须在文字上方并留有空隙，请调整 --top 或构图")
        result.append(((width - size) // 2, y, size))
    return result


def _image(path, expected):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= LIMIT:
        raise ValueError("请提供本期本机的静态 PNG 或 JPEG，每张不超过 12 MiB")
    data = path.read_bytes()
    if data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR":
        dimensions = (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))
        if dimensions != expected:
            raise ValueError(f"请按 {expected[0]}×{expected[1]} 单独构图后导出，不能拉伸或代裁")
        if b"acTL" in data[:data.find(b"IDAT")]:
            raise ValueError("分享封面请导出静态图片")
        return "png", data
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg", data
    raise ValueError("仅接受已经排好标题的 PNG 或 JPEG 封面")


def read_pair(path):
    """Read a standalone exported cover without requiring Pillow or opening a browser."""
    kind, data = _image(path, PAIR)
    if kind != "png" or b"IDAT" not in data or not data.endswith(b"\0\0\0\0IEND\xae\x42\x60\x82"):
        raise ValueError("请使用完整的 1283×383 分享封面拼图 PNG")
    return data


def _compose(images, stamps, Image):
    covers = []
    for (_, data), expected in zip(images, (WIDE, SQUARE)):
        with Image.open(io.BytesIO(data), formats=("PNG", "JPEG")) as original:
            if original.size != expected or getattr(original, "n_frames", 1) != 1:
                raise ValueError(f"请按 {expected[0]}×{expected[1]} 单独构图并导出静态封面")
            if original.getexif().get(274, 1) != 1:
                raise ValueError("请先将封面导出为方向正常的图片")
            frame = original.convert("RGBA")
            frame.info.clear()
            covers.append(frame)
    if stamps:
        with Image.open(io.BytesIO(seal_bytes())) as seal:
            size = stamps[0][2]
            # The supplied 168×167 image fits a square at every allowed size after pixel rounding.
            mark = seal.convert("RGB").resize((size, round(size * seal.height / seal.width)),
                                              getattr(Image, "Resampling", Image).LANCZOS)
            for cover, (x, y, _) in zip(covers, stamps):
                cover.paste(mark, (x, y))
    joined = Image.new("RGBA", PAIR)
    joined.paste(covers[0], (0, 0))
    joined.paste(covers[1], (WIDE[0], 0))
    outputs = {}
    for name, image in zip(FILES, [*covers, joined]):
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        outputs[name] = buf.getvalue()
    return outputs


def _browser_page(images, stamps):
    # Embed only local raster bytes and validated geometry. No article, roster or local paths.
    def uri(kind, data):
        return "data:image/" + kind + ";base64," + base64.b64encode(data).decode("ascii")

    config = {"art": [uri(*image) for image in images], "seal": uri("jpeg", seal_bytes()) if stamps else None,
              "sizes": [WIDE, SQUARE, PAIR], "positions": stamps, "files": FILES}
    template = (ASSETS / "share-cover.template").read_text("utf8")
    if template.count("@@CONFIG@@") != 1 or template.count("@@TITLE_RULE@@") != 1:
        raise ValueError("离线合成页不完整，请核对安装包")
    template = template.replace("@@TITLE_RULE@@", escape(typography.TITLE_RULE))
    return template.replace("@@CONFIG@@", json.dumps(config, ensure_ascii=True)).encode("utf8")


def export(wide, square, folder, *, stamped, size=None, top=None, title_top=None, browser=False):
    """Export to a new directory. Without Pillow, provide offline rendering in the current client."""
    stamps = positions(stamped, size, top, title_top)
    images = [_image(wide, WIDE), _image(square, SQUARE)]
    if not browser:
        try:
            from PIL import Image
        except ImportError:
            browser = True
    if browser:
        outputs = {"本地合成封面.html": _browser_page(images, stamps)}
    else:
        outputs = _compose(images, stamps, Image)
    dest = Path(folder)
    dest.mkdir(parents=True, exist_ok=False)
    for name, data in outputs.items():
        with (dest / name).open("xb") as out:
            out.write(data)
    return [dest / name for name in outputs]


def main(argv=None):
    p = argparse.ArgumentParser(description="判断分享封面用印。提供两张设计成图后，导出横封、方封和左横右方的拼图")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--plan", type=Path, help="含 brand 的本期排版 JSON")
    group.add_argument("--layout", choices=LAYOUTS)
    p.add_argument("--source", action="append", help="与 --layout 配合，逐项提供完整的供稿或来源单位，可重复")
    p.add_argument("--size", type=int, action="append", help="应加印章时由排版者为两版共同选一个整数，38–50 px")
    p.add_argument("--top", type=int, nargs="+", metavar="Y",
                   help="用印时自主选定印章距画面顶边的像素数，传一个共用值或依次传横版和方版两个值")
    p.add_argument("--title-top", type=int, nargs="+", metavar="Y",
                   help="可选，按同一顺序传文字上沿距顶像素，校验印章与标题之间有留白")
    p.add_argument("--wide", type=Path, help="900×383 横版，预留用印位置")
    p.add_argument("--square", type=Path, help="383×383 方版，预留用印位置")
    p.add_argument("-o", "--output", type=Path, help="本期全新的输出文件夹")
    p.add_argument("--browser", action="store_true", help="用离线画布合成，由 agent 在内置浏览器下载三张 PNG")
    args = p.parse_args(argv)
    if args.size is not None:
        if len(args.size) != 1:
            p.error("横版和方版共用一个印章尺寸，--size 只能传一次")
        args.size = args.size[0]
    try:
        if args.plan:
            if args.source is not None or args.plan.stat().st_size > LIMIT:
                raise ValueError("排版计划限 12 MiB，使用 --plan 时直接读取最终署名，不另传 --source")
            stamped = from_plan(json.loads(args.plan.read_text("utf-8-sig")))
        else:
            stamped = needs_seal(args.layout, {"供稿": args.source})
        print(reminder(stamped))
        if not any((args.wide, args.square, args.output, args.browser)):
            if any(v is not None for v in (args.size, args.top, args.title_top)):
                positions(stamped, args.size, args.top, args.title_top)
            return 0
        if not all((args.wide, args.square, args.output)):
            raise ValueError("合成时请同时给出 --wide、--square 和 --output")
        files = export(args.wide, args.square, args.output,
                       stamped=stamped, size=args.size, top=args.top, title_top=args.title_top,
                       browser=args.browser)
        if len(files) == 1:
            print("尚未导出成图。请在内置浏览器打开本地合成页，下载三张 PNG 并核对。")
        else:
            print("已在本地导出三张 PNG。请核对题字、用印和留白。秀米稿还需将拼图导入秀米并选作本篇封面，保存后重开核对。")
        for file in files:
            print(file)
    except FileExistsError:
        p.error("输出路径已存在，请选新目录，原封面未覆盖")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        p.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
