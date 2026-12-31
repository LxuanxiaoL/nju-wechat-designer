"""可编辑的非标纪实组件。按内容选用和组合，不用整套复刻旧稿。"""
from __future__ import annotations

if __package__:
    from . import native, motion
else:
    import native
    import motion


def body(lines, *, ink="#393546", style=None):
    """以原稿常用字级为起点，字数多时先分段。"""
    return native.text(lines, {"fontSize": "14px", "lineHeight": 2, "letterSpacing": "1px",
                               "textAlign": "justify", "color": ink, **(style or {})})


def frame(items, *, paper, rule, weight="1px", padding="16px", radius="0px", box=None):
    """一组内容共用完整边框。weight 也接受宪法日回顾的 5px 1px 1px。"""
    style = {"backgroundColor": paper, "borderColor": rule, "borderStyle": "solid",
             "borderWidth": weight, "padding": padding, "borderRadius": radius, "boxSizing": "border-box"}
    return native.wrap(items, native.styles(style), box)


def caption(lines, *, paper, ink, rule=None):
    """紧随该照片，和照片一起放入同一 frame 或同一横滑页。"""
    return native.text(lines, {"textAlign": "center", "color": ink, "fontSize": "12px",
                              "lineHeight": 1.7, "letterSpacing": "0.6px"},
                       {"padding": "6px 8px", "backgroundColor": paper,
                        **({"borderTop": "2px solid " + rule} if rule else {})})


def profile(number, name, portrait, affiliation, keyword, paragraphs):
    """I01 的一人一词结构。参数都是原文，portrait 为本期秀米图库 URL。"""
    violet = "#6452aa"
    label = native.row([[native.text(number, {"fontSize": "22px", "lineHeight": 1.4, "fontWeight": "bold",
                                               "textAlign": "center", "color": violet})],
                        [native.text(name, {"fontSize": "17px", "lineHeight": 1.5, "fontWeight": "bold",
                                            "textAlign": "center", "color": "#ffffff"})]],
                       [{"width": "23%", "backgroundColor": "#e5dffc", "borderRadius": "22px 0 0 22px",
                         "padding": "4px 0", "alignSelf": "center"},
                        {"width": "77%", "backgroundColor": violet, "borderRadius": "0 22px 22px 0",
                         "padding": "7px 10px", "alignSelf": "center"}],
                       {"padding": "0 12% 14px"})
    school = caption(affiliation, paper="#eeeafd", ink="#52438b")
    key = native.text(keyword, {"fontSize": "16px", "fontWeight": "bold", "color": violet},
                      {"padding": "12px 0 5px", "marginBottom": "10px", "borderBottom": "1px solid #b8afe1"})
    sheet = frame([native.picture(portrait), school, key, body(paragraphs)], paper="#ffffff",
                  rule="#c6b9ec", padding="18px", box={"padding": "0 4%"})
    return native.wrap([label, sheet], {"padding": "16px 0 18px", "backgroundColor": "#faf5ff"})


def answer(identity, avatar, paragraphs, *, index, photo=None, legend=None):
    """I02 的按问题分组答笺。index 从 0 起，只换头像方向，长文仍两端对齐。"""
    if not isinstance(index, int) or index < 0:
        raise ValueError("答笺顺序从 0 开始")
    if legend and not photo:
        raise ValueError("保留图注时须配对应照片")
    paper, ink, tab = (("#eaf8ff", "#266285", "#b6dbea"), ("#f3efff", "#654a95", "#cdbeea"),
                       ("#fff7ed", "#865338", "#f2cb9d"))[index % 3]
    side = "right" if index % 2 else "left"
    marker = native.wrap([native.text("", {"lineHeight": 0, "fontSize": "0px"})],
                         {"padding": "5px 0", "backgroundColor": tab, "borderRadius": "8px 8px 0 0"},
                         {"padding": "0 60% 0 5%" if side == "left" else "0 5% 0 60%"})
    cells = [[body(identity, ink=ink, style={"textAlign": side, "fontWeight": "bold",
                                            "fontSize": "15px", "lineHeight": 1.5})],
             [native.picture(avatar, {"borderRadius": "50%", "width": "88%"})]]
    styles = [{"width": "76%", "alignSelf": "center"}, {"width": "24%", "alignSelf": "center"}]
    if index % 2:
        cells.reverse()
        styles.reverse()
    parts = [native.row(cells, styles, {"padding": "0 0 12px"}), body(paragraphs)]
    if photo:
        parts.append(native.picture(photo, {"borderRadius": "5px"}, {"padding": "12px 0 0"}))
        if legend:
            parts.append(caption(legend, paper=paper, ink=ink))
    sheet = frame(parts, paper=paper, rule=ink, radius="10px", padding="16px 18px")
    return native.wrap([marker, sheet], {"backgroundColor": "#faf5ff",
                       "padding": "8px 5% 10px 0" if not index % 2 else "8px 0 10px 5%"})


def sport_band(kind):
    """原创无字章节分隔。弧形跑道、路线或球场线索只在换章处出现。"""
    ink, accent, gold = "#552766", "#ce5235", "#f7cb63"
    if kind == "route":
        detail = f"""
        <path d="M0 71L160 71Q192 71 205 48T253 26H325" fill="none" stroke="{accent}" stroke-width="4" stroke-dasharray="10 9"/>
        <circle cx="145" cy="71" r="10" fill="{gold}" stroke="{ink}" stroke-width="4"/>
        <path d="M296 27C296 -4 347 -4 347 27Q347 44 322 68Q296 45 296 27Z" fill="{ink}"/>
        <circle cx="322" cy="25" r="10" fill="{gold}"/>"""
    elif kind == "run":
        detail = f"""
        <path d="M0 40H326C391 40 399 77 458 77H720" stroke="{ink}" stroke-width="42" fill="none"/>
        <path d="M0 33H326C391 33 399 70 458 70H720M0 47H326C391 47 399 84 458 84H720" stroke="#f7ead7" stroke-width="3" fill="none"/>
        <path d="M78 16L55 64M91 16L68 64" stroke="{gold}" stroke-width="6"/>
        <circle cx="558" cy="29" r="20" fill="{gold}"/>"""
    elif kind == "court":
        detail = f"""
        <path d="M0 74Q186 -55 347 74" fill="none" stroke="{accent}" stroke-dasharray="9 8" stroke-width="4"/>
        <path d="M346 70L293 53L296 35L307 30L309 18L324 8L358 55Z" fill="#fff7de" stroke="{ink}" stroke-width="3"/>
        <path d="M296 35L346 63M309 18L352 58M326 63L346 35" stroke="{ink}" stroke-width="3"/>
        <path d="M343 69L349 73A12 12 0 0 0 363 53L357 49Z" fill="{gold}" stroke="{ink}" stroke-width="3"/>"""
    else:
        raise ValueError("sport_band 支持 route、run、court，请按活动内容选用")
    if kind != "run":
        detail += f'<path d="M416 85C502 85 528 20 614 20H720M456 98C542 98 554 37 620 37H720M485 111C563 111 575 54 626 54H720" stroke="{ink}" stroke-width="5" fill="none"/>'
    return motion._component(f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 720 104" style="display:block;max-width:100%;overflow:hidden">{detail}</svg>')


def sport_heading(number, title, kind):
    """可编辑号码布与标题，正文、照片和图注另用 frame 组织。"""
    bib = native.text(number, {"fontSize": "21px", "fontWeight": "bold", "lineHeight": 1.45,
                               "color": "#552766", "textAlign": "center"},
                     {"border": "1px dashed #793e4f", "padding": "1px"})
    heading = native.text(title, {"fontSize": "17px", "fontWeight": "bold", "lineHeight": 1.6,
                                  "letterSpacing": "1px", "color": "#fff6de", "textAlign": "left"})
    strip = native.row([[bib], [heading]],
                       [{"width": "18%", "alignSelf": "center", "backgroundColor": "#f7cb63", "padding": "4px"},
                        {"width": "82%", "alignSelf": "center", "backgroundColor": "#552766",
                         "padding": "8px 8px 8px 12px"}],
                       {"backgroundColor": "#552766", "borderBottom": "3px solid #ce5235"})
    return native.wrap([sport_band(kind), strip], {"backgroundColor": "#f5eeda", "padding": "0"})


def sport_caption(lines, kind):
    """一条图注延续一处赛场线索。双栏窄图改用普通 caption，避免挤字。"""
    if kind == "route":
        paper, ink = "#f9e7c8", "#743a20"
        icon = ('<path d="M0 34H11L23 14H48" stroke-dasharray="4 4"/>'
                '<circle cx="11" cy="34" r="4"/><circle cx="33" cy="14" r="5"/>')
    elif kind == "run":
        paper, ink = "#e5d9f2", "#582c70"
        icon = ('<path d="M2 38H15L31 12H46M3 30H11L26 6H46M8 45H20L36 20H46"/>')
    elif kind == "court":
        paper, ink = "#dde7fa", "#3e4277"
        icon = ('<path d="M4 34Q22 0 44 28M4 38H44" stroke-dasharray="5 4"/>'
                '<path d="M24 20V42M19 24H29"/>')
    else:
        raise ValueError("请使用与章节相符的 route、run 或 court")
    mark = motion._component(f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 48 48" '
                             f'style="display:block;max-width:100%"><g stroke="{ink}" stroke-width="2.6" '
                             f'stroke-linecap="round" fill="none">{icon}</g></svg>')
    label = native.text(lines, {"fontSize": "12px", "lineHeight": 1.7, "color": ink,
                                "letterSpacing": "0.6px", "textAlign": "left"})
    return native.row([[mark], [label]], [{"width": "10%", "alignSelf": "center", "padding": "2px"},
                                           {"width": "90%", "alignSelf": "center", "padding": "5px 9px"}],
                      {"backgroundColor": paper, "borderTop": "1px solid " + ink, "padding": "0 4px"})
