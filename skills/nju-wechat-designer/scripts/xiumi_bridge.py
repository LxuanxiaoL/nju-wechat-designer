"""Prepare a local Xiumi check. Only --clipboard direct can replace the Windows clipboard."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import secrets
import sys

if __package__:
    from . import body_layout, native, xiumi_check, manuscript, share_cover, xiumi_clipboard_win
else:
    import body_layout, native, xiumi_check, manuscript, share_cover, xiumi_clipboard_win

TEMPLATE = Path(__file__).resolve().parents[1] / 'assets' / 'xiumi-bridge.template'
LIMIT = xiumi_clipboard_win.MAX_PAYLOAD
WINDOWS = sys.platform == "win32"
CLIENTS = ("auto", "antigravity", "doubaowork")
DOUBAO_STEP = (
    "仅当本篇确未插入时，记下正文组件数和插入点。用豆包工作桌面控制绑定当前秀米窗口，"
    "用桌面鼠标单击画布正文输入区，确认窗口和焦点后只发一次系统级 Ctrl+V。"
    "等待渲染，回读正文组件数、文字、图片、链接、横滑和署名，无论结果如何都释放桌面控制。"
    "组件增加、部分插入或结果不明都禁止重贴。数量未增先核实内容、焦点和剪贴板。"
)


def paste_client(client, tool):
    """Route only by the observed client or an explicit choice. Never inspect desktop windows."""
    if client not in CLIENTS:
        raise ValueError("请按实际客户端选择核对流程")
    gravity = "antigravity" in tool.casefold()
    doubao = WINDOWS and bool(re.search(
        r"豆包\s*工作|(?<![a-z0-9])doubao[\s_-]*work(?![a-z0-9])", tool, re.I))
    if (gravity and (doubao or client == "doubaowork")) or (doubao and client == "antigravity"):
        raise ValueError("粘贴客户端与开工记录冲突，请核实本篇实际使用的客户端")
    if client == "doubaowork" and not WINDOWS:
        raise ValueError("豆包工作桌面粘贴仅用于 Windows。其他系统请用 --client auto")
    if doubao or client == "doubaowork":
        return "doubaowork"
    if gravity or client == "antigravity":
        return "antigravity"
    return "auto"


def read_json(path):
    if not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError('只读本期不超过 8 MiB 的组件或排版 JSON')
    return json.loads(path.read_text(encoding='utf-8-sig'))


def validate(data, title, layout, *, news=False, specified_groups=()):
    """Packed papers have no title field. Verify the supplied working title and all normal checks."""
    if (not isinstance(data, dict) or data.get('version') != 5 or data.get('type') != 'paper'
            or data.get('category') != 'comp' or not isinstance(data.get('slices'), list)
            or not data['slices']):
        raise ValueError('请提供 native.pack 生成的 v5 整稿')
    native.inventory(data)
    return body_layout.check_native(data, layout=layout, title=title, article=True, news=news,
                                    specified_groups=specified_groups)


def prepare(title, record, *, plan=None, paper=None, layout=None, images=(), news=False, client="auto",
            specified_groups=()):
    """Build only after an observed editor check. None means an inspection-only receiver."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError('填写与检查记录相同的本篇工作标题')
    check = xiumi_check.require(record, title)
    if client not in CLIENTS:
        raise ValueError("请按实际客户端选择核对流程")
    if specified_groups and paper is None:
        raise ValueError('仅 --paper 可按组号指定排法，使用 --plan 时按行填写 layoutSource')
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
        report = validate(paper, title, layout, news=news, specified_groups=specified_groups)
        if plan is None:  # native.build already reported an input plan's findings.
            report.advise()
    # Embed data once, as a literal JSON string, never as HTML or template code.
    payload = '' if paper is None else json.dumps(paper, ensure_ascii=False, allow_nan=False,
                                                   separators=(',', ':'))
    if len(payload.encode('utf-8')) > LIMIT:
        raise ValueError('组件超过 8 MiB，请检查重复内容或内嵌图片，改用上传后的真实图库地址')
    config = dict(title=title, mime=native.MIME, payload=payload, files=manuscript.manifest(images))
    if payload:
        if report.issues:
            config["layoutAdvice"] = report.summary()
        route = paste_client(client, check["tool"])
        if route != "auto":
            config["client"] = route
        if route == "doubaowork":
            config["desktopStep"] = DOUBAO_STEP
    return config


def render(config):
    literal = json.dumps(config, ensure_ascii=True, allow_nan=False, separators=(',', ':'))
    nonce = secrets.token_urlsafe(24)
    template = TEMPLATE.read_text('utf-8').replace('@@NONCE@@', nonce)
    if template.count('@@DATA@@') != 1:
        raise ValueError('缺少秀米回读页模板标记')
    return template.replace('@@DATA@@', literal.replace('<', r'\u003c')).encode('utf-8')


def page(title, record, **options):
    """The normal page API never touches the system clipboard."""
    return render(prepare(title, record, **options))


def direct_copy(payload, *, client="auto"):
    try:
        raw = xiumi_clipboard_win.encode(payload)
        xiumi_clipboard_win.write_verified(raw)
    except (ImportError, OSError, ValueError, AttributeError) as exc:
        reason = str(exc) if isinstance(exc, OSError) else type(exc).__name__
        print(f'未确认直写成功（{reason}）。改用同一核对页的复制按钮，先在本机粘贴核对，暂勿粘进秀米。')
        return False
    receipt = f'Windows 已写入并回读一致（{len(raw)} 字节）。'
    if client == "doubaowork":
        print(receipt + '本期专用格式已核实，无需再复制或在本机页试粘。尚未验证正文插入或保存。' + DOUBAO_STEP)
    else:
        print(receipt + '先直接在本机第一个框粘贴，不点复制。'
              '本页一致后，单击秀米画布正文输入区，再粘贴一次。尚未验证秀米插入和保存。')
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description='本机秀米组件复制、粘贴回读与本期图库比对')
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument('--reader', action='store_true', help='只读秀米图库组件，不提供复制按钮')
    src.add_argument('--plan', type=Path, help='含 title、brand 及 blocks 的排版 JSON')
    src.add_argument('--paper', type=Path, help='自己构建并套好固定首尾的 native.pack 整稿 JSON')
    parser.add_argument('--specified-group', action='append', type=int, default=[], metavar='N',
                        help='仅 --paper，按本次报告序号指定用户或原稿要求保留排法的图组，可重复')
    parser.add_argument('--news', action='store_true', help='仅 --paper 纪实新闻稿加此项')
    parser.add_argument('--layout', choices=sorted(body_layout.LAYOUTS), help='与 --paper 配合')
    parser.add_argument('--title', required=True, help='本篇工作标题')
    parser.add_argument('--preflight', required=True, type=Path, help='本篇检查.json')
    parser.add_argument('--images', type=Path, nargs='+', default=[], help='实际上传的正文图片文件或专用目录，分享封面拼图在封面栏另行导入')
    parser.add_argument('--client', choices=CLIENTS, default='auto',
                        help='整稿可选 Antigravity 或 Windows 豆包工作。默认按检查记录 tool 识别，脚本不发按键')
    parser.add_argument('--clipboard', choices=('web', 'direct'), default='web',
                        help='默认 web。direct 将替换 Windows 剪贴板，仅用于已确认的 Chromium 内核和本篇整稿')
    out = parser.add_mutually_exclusive_group(required=True)
    out.add_argument('--dry-run', action='store_true', help='只检查整稿和专用格式编码，不操作剪贴板或创建页面')
    out.add_argument('--serve', action='store_true', help='临时单页，限本机读取一次')
    out.add_argument('-o', '--output', type=Path, help='保存为新的本地 .html 文件')
    args = parser.parse_args(argv)
    direct = args.clipboard == 'direct'
    if args.reader and (direct or args.dry_run):
        parser.error('图库回读模式只读，专用格式写入与试算只适用于 --plan 或 --paper')
    try:
        xiumi_check.require(args.preflight, args.title)
        plan = read_json(args.plan) if args.plan else None
        paper = read_json(args.paper) if args.paper else None
        if not args.reader and plan is None and paper is None:
            raise ValueError('缺少排版或组件数据')
        config = prepare(args.title, args.preflight, plan=plan, paper=paper,
                         layout=args.layout, images=args.images, news=args.news, client=args.client,
                         specified_groups=args.specified_group)
        antigravity = config.get("client") == "antigravity"
        if antigravity and direct:
            raise ValueError("Antigravity 用网页复制，去掉 --clipboard direct，由代理先在秀米正文尝试粘贴")
        if plan is not None:
            print(share_cover.reminder(share_cover.from_plan(plan)))
        elif paper is not None:
            print(native.cover_reminder(paper, args.layout))
        if args.dry_run:
            raw = xiumi_clipboard_win.encode(config['payload'])
            print(f'整稿检查与编码自检通过（{len(raw)} 字节）。未操作剪贴板，未写入秀米。')
            return
        if direct:
            config['direct'] = True
        if config.get("client") == "doubaowork":
            print("Windows 豆包工作。仅在本篇还需插入整稿时继续，已成功或结果不明不得重贴。"
                  "按 references/doubaowork.md 核对剪贴板与正文。此脚本不操作桌面，不向秀米发按键。")
        content = render(config)
        if args.serve:
            if __package__:
                from .html_workflow import serve_once
            else:
                from html_workflow import serve_once
            serve_once(content, delivered_message='本机页已送达，服务已停止。核对实际插入与秀米保存状态。')
        else:
            if args.output.suffix.lower() != '.html':
                raise ValueError('输出文件名必须以 .html 结尾')
            with args.output.open('xb') as f:
                f.write(content)
            print('已生成本地工具页。含本期数据，请勿公开。秀米仍须单独保存并重开核对。')
        # Prepare the local verifier first. A bad path or a timed out server must not write anything.
        if direct:
            direct_copy(config['payload'], client=config.get('client', 'auto'))
        elif config.get("client") == "doubaowork":
            print("网页复制后核实本期专用格式。核实通过后用桌面控制粘贴，禁止用浏览器合成按键。"
                  "桌面控制不可用时，确认正文未插入且剪贴板仍有效，才请用户手动粘贴一次。")
        elif antigravity:
            print('Antigravity 整稿模式。点击页面复制按钮，确认复制事件后切回本篇秀米。'
                  '代理先单击画布正文输入区并主动粘贴一次，直接核对画布。仅失败且确认未插入时请用户粘贴，无需本机试粘。')
    except FileExistsError:
        parser.error('为保留校样，请改用新文件名')
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    except (KeyError, TypeError, RecursionError, AttributeError, IndexError):
        parser.error('组件结构不完整或嵌套过深，重新检查本期原生组件')


if __name__ == '__main__':
    main()
