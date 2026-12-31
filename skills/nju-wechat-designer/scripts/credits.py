"""Read candidate credits from the current manuscript and merge only role-specific answers."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import zipfile
from xml.etree.ElementTree import ParseError

if __package__:
    from . import manuscript
else:
    import manuscript


REQUIRED = ('美编', '责编', '审核')
SOURCE_ROLES = ('供稿来源', '供稿单位', '稿件来源', '供稿/来源', '供稿', '来源')
ROLES = (*REQUIRED, *SOURCE_ROLES, '策划', '文编', '文案', '撰稿', '文字', '采写', '统稿',
         '摄影', '摄像', '拍摄', '图片', '配图', '插画', '绘图', '制图', '设计', '排版',
         '制作', '编辑', '校对', '校审', '审校', '审稿', '指导', '视频', '剪辑', '采访')
EMPTY = re.compile(r'^(?:待确认|待填[写]?|待补[充]?|待定|未填[写]?|[＿_\s…—-]+|[/／]|TBD)$', re.I)
_LABEL = '|'.join(r'[ \u3000]*'.join(role) for role in ROLES)
_PAIR = re.compile(r'(?<![^\s；;，,|｜丨])(' + _LABEL + r')[ \u3000]*[丨｜|:：/／\t]')
_BARE = re.compile(r'^(' + _LABEL + r')(?:\s+(.+))?$')


def _unset(value):
    return value is None or isinstance(value, str) and (not value.strip() or bool(EMPTY.fullmatch(value.strip())))


def _ordered(values):
    # Newly supplied optional roles precede the three standard sign-off lines.
    return {**{k:v for k,v in values.items() if k not in REQUIRED},
            **{k:values[k] for k in REQUIRED if k in values}}


def merge(source, answers, *, blank_roles=(), replace_roles=()):
    """Never replace a known value with an empty answer or a catch-all instruction."""
    if not isinstance(source, dict) or not isinstance(answers, dict):
        raise ValueError('原稿署名与补充答复都须按岗位提供')
    for keys in (blank_roles, replace_roles):
        if not isinstance(keys, (tuple, list)) or not all(isinstance(k, str) and k.strip() for k in keys):
            raise ValueError('留空或更正须逐项列出岗位，不能使用“其余”等泛称')
    if any(role in ('其余', '其他', '其它', '全部') for role in (*source, *answers, *blank_roles)):
        raise ValueError('请只列本次所问且未填的具体岗位')
    result = dict(source)
    for role in replace_roles:
        if role not in source or _unset(source[role]) or _unset(answers.get(role)):
            raise ValueError('明确更正需要原署名和本次指定的新署名')
    for role, value in answers.items():
        if role in result and not _unset(result[role]):
            if _unset(value):
                continue
            if value != result[role] and role not in replace_roles:
                raise ValueError(f'{role} 已有署名，仅当用户点名更正时才列入 replace_roles')
        result[role] = value
    for role in blank_roles:
        if role not in source and role not in REQUIRED and role not in answers:
            raise ValueError('留空范围只能是本期尚缺的具体岗位')
        if not _unset(result.get(role)):
            raise ValueError(f'{role} 已有署名，不能按“其余留空”清除')
        result[role] = None
    return _ordered(result) if source or blank_roles else result


def _rows(blocks):
    for item in blocks:
        if 'paragraph' in item:
            yield ''.join(run.get('text', '') for run in item['paragraph'])
        for row in item.get('table', []):
            cells = [' '.join(_rows(cell)).strip() for cell in row]
            # Support both [role, name, role, name] and cells already containing labels.
            if len(cells) % 2 == 0 and all(re.sub(r'\s|[丨｜|:：]', '', c) in ROLES for c in cells[::2]):
                for role, name in zip(cells[::2], cells[1::2]):
                    yield role.rstrip('丨｜|:：') + '丨' + name
            else:
                yield '\t'.join(cells)


def read_text(path):
    path = Path(path)
    if path.suffix.lower() == '.docx' and path.stat().st_size <= manuscript.MAX_ALL:
        with zipfile.ZipFile(path) as z:
            if len(z.infolist()) > 5000:
                raise ValueError('Word 部件过多，改为目视核对署名')
            # Read the document order without extracting media or writing files.
            return '\n'.join(_rows(manuscript.word_order(z, lambda _: {})))
    if path.suffix.lower() in ('.txt', '.md') and path.stat().st_size <= 8 * 1024 * 1024:
        return path.read_text('utf-8-sig')
    raise ValueError('只读本期 DOCX、UTF-8 TXT 或 Markdown。其他格式请先核对原稿')


def scan(text):
    """Extract candidate labels for comparison with the original before asking a question."""
    candidates, conflicts = {}, {}
    for line in text.splitlines():
        line = line.lstrip(' \t　*|｜丨').rstrip(' 　*')
        if not line or len(line) > 500:
            continue
        hits = list(_PAIR.finditer(line))
        pairs = []
        if hits and hits[0].start() == 0:
            for i, match in enumerate(hits):
                end = hits[i+1].start() if i+1 < len(hits) else len(line)
                pairs.append((match[1], line[match.end():end]))
        elif (m := _BARE.fullmatch(line)):
            pairs.append((m[1], m[2] or ''))
        for role, value in pairs:
            role = re.sub(r'\s+', '', role)
            value = value.strip(' \t　*|｜丨；;，,')
            if len(value) > 100 or re.search(r'[。！？<>]|://', value):
                continue
            if _unset(value) or value in ROLES:
                candidates.setdefault(role, None)
                continue
            if candidates.get(role) and candidates[role] != value:
                conflicts.setdefault(role, [candidates[role]])
                if value not in conflicts[role]:
                    conflicts[role].append(value)
            else:
                candidates[role] = value
    # Ambiguous names must be resolved from the manuscript, not silently picked.
    return {k:v for k,v in candidates.items() if k not in conflicts}, conflicts


def review(text, known=None):
    source, conflicts = scan(text)
    result = dict(source)
    for role, value in (known or {}).items():
        if not _unset(value):
            result[role] = value
            conflicts.pop(role, None)
    missing = [k for k in dict.fromkeys((*REQUIRED, *result))
               if k not in conflicts and _unset(result.get(k))]
    question = '本期还缺' + '、'.join(missing) + '的署名，请问怎么填写？' if missing else ''
    return {'source_credits': source, 'conflicts': conflicts, 'missing': missing,
            'question': question if not conflicts else ''}


def main():
    parser = argparse.ArgumentParser(description='开场询问前，只读核对本期署名。只输出候选结果，不写入稿件')
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    try:
        result = review(read_text(args.source))
    except (OSError, ValueError, zipfile.BadZipFile, KeyError, ParseError, RuntimeError) as exc:
        parser.error(f'没有完整读到原稿（{type(exc).__name__}）。先核对原件，不要按空名单提问')
    result['note'] = '仅供核对。先看原文、表格、图片及当期消息，补齐未识别的岗位。只问仍缺的项，齐全就跳过署名题。'
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
