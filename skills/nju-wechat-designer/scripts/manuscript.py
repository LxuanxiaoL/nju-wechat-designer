"""Read local Word article order and image archives. No Office, Pillow, external links or macros."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import posixpath
import re
from urllib.parse import unquote
import xml.etree.ElementTree as ET
import zipfile

MAX_IMAGE = 64 * 1024 * 1024
MAX_ALL = 512 * 1024 * 1024
MAX_COUNT = 500
SUFFIXES = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
MC = '{http://schemas.openxmlformats.org/markup-compatibility/2006}'


def picture_suffix(data):
    if data.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return '.gif'
    if data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        return '.webp'
    return None


def file_key(data):
    # A filename convention observed on uploaded images. Never synthesize a remote URL.
    return hashlib.md5(data, usedforsecurity=False).hexdigest() + '-sz_' + str(len(data))


def read_image(path):
    suffix = path.suffix.lower()
    if (path.is_symlink() or not path.is_file() or suffix not in SUFFIXES
            or path.stat().st_size > MAX_IMAGE):
        raise ValueError('仅支持本地不超过 64 MiB 的 JPG、PNG、GIF 或 WebP 图片')
    data = path.read_bytes()
    if not data or picture_suffix(data) != ('.jpg' if suffix == '.jpeg' else suffix):
        raise ValueError('文件格式和扩展名不符，请检查本期图片')
    return data


def manifest(inputs, *, allow_cover=False):
    """Keep body checks separate from a single, explicit cover upload."""
    if __package__:
        from . import share_cover
    else:
        import share_cover
    wide, square, pair = (name.casefold() for name in share_cover.FILES)
    entries = list(map(Path, inputs))
    result, size, seen = [], 0, set()
    for entry in entries:
        if entry.is_symlink():
            raise ValueError('请使用实际上传文件，不跟随链接')
        paths = ([p for p in sorted(entry.iterdir()) if p.suffix.lower() in SUFFIXES and
                  not p.name.startswith('.')] if entry.is_dir() else [entry])
        if not paths:
            raise ValueError('指定目录未找到可核对的图片')
        for path in paths:
            # Duplicate downloads can have a browser-generated " (1)" suffix.
            name = re.sub(r' ?\(\d+\)(?=\.png$)', '', path.name.casefold())
            if name in (wide, square):
                raise ValueError('分享封面只上传拼图，横版和方版单图留作交付')
            if name == pair:
                if not allow_cover or len(entries) != 1 or path != entry:
                    raise ValueError('分享封面拼图须单独选文件上传，不能混入正文素材或通过目录批量选择')
                data = share_cover.read_pair(path)
                return [{'name': path.name, 'key': file_key(data)}]
            if path.absolute() in seen:
                continue
            seen.add(path.absolute())
            if len(seen) > MAX_COUNT:
                raise ValueError('本批图片过多，请分组核对')
            data = read_image(path)
            size += len(data)
            if size > MAX_ALL:
                raise ValueError('图片总量超过 512 MiB，请分组核对')
            result.append({'name': path.name, 'key': file_key(data)})
    return result


def display_name(info):
    """Names are annotations only. Never use them as output paths."""
    name = info.filename
    if info.flag_bits & 0x800 or name.isascii():
        return name
    for enc in ('utf-8', 'gbk'):
        try:
            raw = name.encode('cp437')
            text = raw.decode(enc)
            if text.encode(enc) == raw and re.search(r'[\u3400-\u9fff]', text):
                return text
        except UnicodeError:
            continue
    return name


def xml(archive, name):
    info = archive.getinfo(name)
    if info.file_size > 12 * 1024 * 1024:
        raise ValueError('Word 主文档或关系表过大，请拆分')
    raw = archive.read(info)
    if re.search(br'<!DOCTYPE|<!ENTITY', raw.replace(b'\0', b''), re.I):
        raise ValueError('不处理带 DTD 或实体声明的 Word 文件')
    return ET.fromstring(raw)


def children(elem):
    # Only one representation of a DrawingML + VML fallback, never deleted material.
    if elem.tag == MC+'AlternateContent':
        branch = elem.find(MC+'Choice')
        if branch is None:
            branch = elem.find(MC+'Fallback')
        return [] if branch is None else [branch]
    return [x for x in elem if x.tag not in {W+'del', W+'moveFrom', W+'instrText'}]


def _bold_reader(archive):
    """Resolve Word's w:b for Chinese and Latin text, without opening external resources."""
    default = False
    defaults, styles, toggles = {}, {}, {}

    def enabled(node, fallback=False):
        return fallback if node is None else node.get(W+'val', '1').lower() not in ('0', 'false', 'off')

    def ref(node, path, fallback=None):
        target = node.find(path)
        return fallback if target is None else target.get(W+'val', fallback)

    if 'word/styles.xml' in archive.namelist():
        root = xml(archive, 'word/styles.xml')
        default = enabled(root.find(f'{W}docDefaults/{W}rPrDefault/{W}rPr/{W}b'))
        for style in root.findall(W+'style'):
            key = style.get(W+'styleId')
            if not key:
                continue
            if style.get(W+'default', '').lower() in ('1', 'true', 'on'):
                defaults[style.get(W+'type')] = key
            styles[key] = (ref(style, W+'basedOn'), enabled(style.find(f'{W}rPr/{W}b')))

    def toggle(key):
        # In a style chain w:b is a toggle. A run's own w:b is an absolute override.
        stack, seen = [], set()
        while key in styles and key not in toggles:
            if key in seen:
                raise ValueError('Word 字体样式循环继承，请核对原稿')
            seen.add(key)
            stack.append(key)
            key = styles[key][0]
        value = toggles.get(key, False)
        for style in reversed(stack):
            value ^= styles[style][1]
            toggles[style] = value
        return value

    def resolve(node, inherited):
        if node.tag == W+'p':
            return default ^ toggle(ref(node, f'{W}pPr/{W}pStyle', defaults.get('paragraph')))
        if node.tag == W+'r':
            base = inherited ^ toggle(ref(node, f'{W}rPr/{W}rStyle', defaults.get('character')))
            return enabled(node.find(f'{W}rPr/{W}b'), base)
        return inherited

    return resolve


_MARKS = {W+'commentRangeStart': 'start', W+'commentRangeEnd': 'end', W+'commentReference': 'ref'}


def _comment_text(node):
    """Read visible note text only, without metadata, embedded objects or external resources."""
    if node.tag == W+'t':
        yield node.text or ''
    elif node.tag in (W+'br', W+'cr', W+'tab'):
        yield '\t' if node.tag == W+'tab' else '\n'
    else:
        for child in children(node):
            yield from _comment_text(child)
        if node.tag == W+'p':
            yield '\n'


def word_order(archive, collect, *, comments=None):
    relfile = 'word/_rels/document.xml.rels'
    rels = {}
    if relfile in archive.namelist():
        for rel in xml(archive, relfile):
            if not rel.get('Type', '').endswith('/image'):
                continue
            target = unquote(rel.get('Target', ''))
            if (rel.get('TargetMode', 'Internal').lower() != 'internal'
                    or ':' in target or '\\' in target or target.startswith('//')):
                continue
            path = posixpath.normpath(posixpath.join('word', target)).lstrip('/')
            if path.startswith('word/media/'):
                rels[rel.get('Id')] = path
    body = xml(archive, 'word/document.xml').find(W+'body')
    if body is None:
        raise ValueError('没有可识别的 Word 主正文，请核对文件版本')
    if len(archive.namelist()) != len(set(archive.namelist())):
        raise ValueError('Word 压缩包含重名部件，无法唯一匹配图片')
    available, cache = set(archive.namelist()), {}

    resolve_bold = _bold_reader(archive)

    def inline(node, bold=False):
        bold = resolve_bold(node, bold)
        if comments is not None and node.tag in _MARKS and node.get(W+'id') is not None:
            yield {'id': node.get(W+'id'), 'edge': _MARKS[node.tag]}
        elif node.tag in (W+'t', W+'tab', W+'br', W+'cr'):
            value = (node.text or '') if node.tag == W+'t' else ('\t' if node.tag == W+'tab' else '\n')
            if value:
                yield {'text': value, 'bold': True} if bold else {'text': value}
        elif node.tag.split('}')[-1] in ('blip', 'imagedata'):
            key = node.get(R+'embed') or node.get(R+'id')
            part = rels.get(key)
            if not part or part not in available:
                yield {'review': '外链或缺失图片，未联网'}
            else:
                if part not in cache:
                    cache[part] = collect(archive.getinfo(part))
                yield cache[part]
        else:
            for child in children(node):
                yield from inline(child, bold)

    def blocks(node):
        for item in children(node):
            if item.tag == W+'p':
                runs, marks, offset = [], [], 0
                for run in inline(item):
                    if 'edge' in run:
                        comments.setdefault(run['id'], '')
                        marks.append(dict(run, offset=offset))
                        continue
                    offset += len(run['text']) if 'text' in run else 1
                    if (runs and 'text' in run and 'text' in runs[-1]
                            and run.get('bold') == runs[-1].get('bold')):
                        runs[-1]['text'] += run['text']
                    else:
                        runs.append(dict(run))
                if runs or marks:
                    block = {'paragraph': runs}
                    if marks:
                        block['commentMarks'] = marks
                    yield block
            elif item.tag == W+'tbl':
                yield {'table': [[list(blocks(cell)) for cell in row.findall(W+'tc')]
                                 for row in item.findall(W+'tr')]}
            elif item.tag == W+'altChunk':
                yield {'review': '嵌入文档须对照原稿，未读取外部内容'}
            elif item.tag not in (W+'sectPr', W+'tcPr'):
                yield from blocks(item)

    order = list(blocks(body))
    if comments and 'word/comments.xml' in available:
        for note in xml(archive, 'word/comments.xml').findall(W+'comment'):
            key = note.get(W+'id')
            if key in comments:
                comments[key] = ''.join(_comment_text(note)).strip()
    return order


def intake(sources, output):
    """Write numbered local copies. Repeat references remain in reading order."""
    if not sources or len(sources) > 30:
        raise ValueError('每次提供 1 至 30 份本地 DOCX 或 ZIP')
    result = {'sources': [], 'images': []}
    output = Path(output)
    total, stored = 0, {}
    output.mkdir(exist_ok=False)
    for path in map(Path, sources):
        ext = path.suffix.lower()
        if ext not in ('.docx', '.zip') or not path.is_file() or path.stat().st_size > MAX_ALL:
            raise ValueError('请选择不超过 512 MiB 的本地 DOCX 或 ZIP')
        with zipfile.ZipFile(path) as archive:
            if len(archive.infolist()) > 5000:
                raise ValueError('压缩包条目过多')
            source = {'file': path.name}
            result['sources'].append(source)

            def collect(info):
                nonlocal total
                name = display_name(info).replace('\\', '/').rsplit('/', 1)[-1]
                if info.flag_bits & 1 or info.file_size > MAX_IMAGE:
                    raise ValueError('素材已加密或单图过大')
                total += info.file_size
                if total > MAX_ALL or len(result['images']) >= MAX_COUNT:
                    raise ValueError('本批图片超过 500 张或 512 MiB，请拆分')
                raw = archive.read(info)
                suffix = picture_suffix(raw)
                if not suffix:
                    return {'review': '需人工检查图片格式', 'name': name}
                key = hashlib.sha256(raw).hexdigest()
                if key not in stored:
                    local = f'{len(stored)+1:03d}{suffix}'
                    with (output / local).open('xb') as f:
                        f.write(raw)
                    stored[key] = local
                result['images'].append(dict(source=path.name, name=name, file=stored[key],
                                             key=file_key(raw)))
                return {'image': stored[key]}

            if ext == '.docx':
                comments = {}
                source['order'] = word_order(archive, collect, comments=comments)
                if comments:
                    source['comments'] = comments
            else:
                source['photos'] = []
                for item in archive.infolist():
                    parts = item.filename.replace('\\', '/').split('/')
                    if (item.is_dir() or '__MACOSX' in parts or parts[-1].startswith('.')
                            or Path(parts[-1]).suffix.lower() not in SUFFIXES):
                        continue
                    source['photos'].append(collect(item))
    with (output / 'order.json').open('x', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return result


def main():
    parser = argparse.ArgumentParser(description='按正文与表格顺序整理 Word 图文及 ZIP 照片到新目录')
    parser.add_argument('sources', type=Path, nargs='+')
    parser.add_argument('-o', '--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        result = intake(args.sources, args.output)
    except FileExistsError:
        parser.error('目标目录已存在，请选用新的本机目录')
    except (zipfile.BadZipFile, ET.ParseError, KeyError, RuntimeError, OSError, ValueError) as exc:
        parser.error(f'未完成整理（{type(exc).__name__}），请检查压缩包、格式和大小。只使用完整生成的 order.json')
    print(f'已记录 {len(result["sources"])} 份资料，共 {len(set(i["file"] for i in result["images"]))} 张不同图片。'
          '查看 order.json 的段落、表格、行内 bold 标记与 review 提示。按 commentMarks 对照 comments 中的本期排版批注，不复制批注到正文。未读取外部图片，仍需核对原稿。')


if __name__ == '__main__':
    main()
