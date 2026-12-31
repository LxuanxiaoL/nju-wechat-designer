"""Prepare a local Xiumi clipboard check. No live editor, browser APIs or system clipboard access."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import secrets

if __package__:
    from . import body_layout, native, xiumi_check, manuscript, share_cover
else:
    import body_layout, native, xiumi_check, manuscript, share_cover

TEMPLATE = Path(__file__).resolve().parents[1] / 'assets' / 'xiumi-bridge.template'
LIMIT = 8 * 1024 * 1024


def read_json(path):
    if not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError('只读本期不超过 8 MiB 的组件或排版 JSON')
    return json.loads(path.read_text(encoding='utf-8-sig'))


def validate(data, title, layout, *, news=False):
    """Packed papers have no title field. Verify the supplied working title and all normal checks."""
    if (not isinstance(data, dict) or data.get('version') != 5 or data.get('type') != 'paper'
            or data.get('category') != 'comp' or not isinstance(data.get('slices'), list)
            or not data['slices']):
        raise ValueError('请提供 native.pack 生成的 v5 整稿')
    native.inventory(data)
    body_layout.check_native(data, layout=layout, title=title, article=True, news=news).require()


def page(title, record, *, plan=None, paper=None, layout=None, images=(), news=False):
    """Build only after an observed editor check. None means an inspection-only receiver."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError('填写与检查记录相同的本篇工作标题')
    xiumi_check.require(record, title)
    if news and paper is None:
        raise ValueError('仅 --paper 可加 --news，使用 --plan 时在排版文件中设置 news')
    if layout is not None and paper is None:
        raise ValueError('仅 --paper 需要 --layout，--plan 从排版文件读取稿型')
    if plan is not None:
        if paper is not None or not isinstance(plan, dict) or 'brand' not in plan:
            raise ValueError('本号整稿须有 brand，由内置函数组装固定首尾')
        if (plan.get('title') or '').strip() != title.strip():
            raise ValueError('排版文件与本篇工作标题不符')
        layout = plan.get('layout', 'documentary')
        news = plan.get('news', False)
        paper = native.build(plan)
    if paper is not None:
        if layout not in body_layout.LAYOUTS:
            raise ValueError('已组装的原生整稿需指定 --layout')
        validate(paper, title, layout, news=news)
    # Embed data once, as a literal JSON string, never as HTML or template code.
    payload = '' if paper is None else json.dumps(paper, ensure_ascii=False, allow_nan=False,
                                                   separators=(',', ':'))
    if len(payload.encode('utf-8')) > LIMIT:
        raise ValueError('组件超过 8 MiB，请检查重复内容或内嵌图片，改用上传后的真实图库地址')
    config = dict(title=title, mime=native.MIME, payload=payload, files=manuscript.manifest(images))
    literal = json.dumps(config, ensure_ascii=True, allow_nan=False, separators=(',', ':'))
    nonce = secrets.token_urlsafe(24)
    template = TEMPLATE.read_text('utf-8').replace('@@NONCE@@', nonce)
    if template.count('@@DATA@@') != 1:
        raise ValueError('缺少秀米回读页模板标记')
    return template.replace('@@DATA@@', literal.replace('<', r'\u003c')).encode('utf-8')


def main(argv=None):
    parser = argparse.ArgumentParser(description='本机秀米组件复制、粘贴回读与本期图库比对')
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument('--reader', action='store_true', help='只读秀米图库组件，不提供复制按钮')
    src.add_argument('--plan', type=Path, help='含 title、brand 及 blocks 的排版 JSON')
    src.add_argument('--paper', type=Path, help='自己构建并套好固定首尾的 native.pack 整稿 JSON')
    parser.add_argument('--news', action='store_true', help='仅 --paper 纪实新闻稿加此项')
    parser.add_argument('--layout', choices=sorted(body_layout.LAYOUTS), help='与 --paper 配合')
    parser.add_argument('--title', required=True, help='本篇工作标题')
    parser.add_argument('--preflight', required=True, type=Path, help='本篇检查.json')
    parser.add_argument('--images', type=Path, nargs='+', default=[], help='实际上传的图片文件或专用目录')
    out = parser.add_mutually_exclusive_group(required=True)
    out.add_argument('--serve', action='store_true', help='临时单页，限本机读取一次')
    out.add_argument('-o', '--output', type=Path, help='保存为新的本地 .html 文件')
    args = parser.parse_args(argv)
    try:
        xiumi_check.require(args.preflight, args.title)
        plan = read_json(args.plan) if args.plan else None
        paper = read_json(args.paper) if args.paper else None
        if not args.reader and plan is None and paper is None:
            raise ValueError('缺少排版或组件数据')
        content = page(args.title, args.preflight, plan=plan, paper=paper,
                       layout=args.layout, images=args.images, news=args.news)
        if plan is not None:
            print(share_cover.reminder(share_cover.from_plan(plan)))
        elif paper is not None:
            print(native.cover_reminder(paper, args.layout))
        if args.serve:
            if __package__:
                from .html_workflow import serve_once
            else:
                from html_workflow import serve_once
            serve_once(content, delivered_message='本机页已送达，服务已停止。请在原标签回读，另查秀米保存状态。')
        else:
            if args.output.suffix.lower() != '.html':
                raise ValueError('输出文件名必须以 .html 结尾')
            with args.output.open('xb') as f:
                f.write(content)
            print('已生成本地工具页。含本期数据，请勿公开。秀米仍须单独保存和回读。')
    except FileExistsError:
        parser.error('为保留校样，请改用新文件名')
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    except (KeyError, TypeError, RecursionError, AttributeError, IndexError):
        parser.error('组件结构不完整或嵌套过深，重新检查本期原生组件')


if __name__ == '__main__':
    main()
