from __future__ import annotations

from pathlib import Path
import math

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "编译原理大作业实验报告.docx"
ASSET_DIR = ROOT / "tmp" / "report_assets"
ASSET_DIR.mkdir(parents=True, exist_ok=True)

FONT_REGULAR = "/System/Library/Fonts/Supplemental/Songti.ttc"
FONT_BOLD = "/System/Library/Fonts/STHeiti Medium.ttc"
FONT_LIGHT = "/System/Library/Fonts/STHeiti Light.ttc"

BLUE = RGBColor(46, 116, 181)
DARK_BLUE = RGBColor(31, 77, 120)
MUTED = RGBColor(90, 99, 110)
INK = RGBColor(28, 32, 36)
TABLE_HEADER = "F2F4F7"
CALLOUT_FILL = "F4F6F9"
BORDER = "D7DCE2"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def draw_wrapped_text(draw: ImageDraw.ImageDraw, xy, text: str, fnt, fill, max_width, line_gap=8):
    x, y = xy
    lines: list[str] = []
    current = ""
    for ch in text:
        test = current + ch
        if draw.textlength(test, font=fnt) <= max_width or not current:
            current = test
        else:
            lines.append(current)
            current = ch
    if current:
        lines.append(current)
    for line in lines:
        draw.text((x, y), line, font=fnt, fill=fill)
        y += fnt.size + line_gap
    return y


def arrow(draw, start, end, color="#577EA6", width=4):
    draw.line([start, end], fill=color, width=width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    length = 16
    left = (
        end[0] - length * math.cos(angle - math.pi / 6),
        end[1] - length * math.sin(angle - math.pi / 6),
    )
    right = (
        end[0] - length * math.cos(angle + math.pi / 6),
        end[1] - length * math.sin(angle + math.pi / 6),
    )
    draw.polygon([end, left, right], fill=color)


def box(draw, rect, title, body="", fill="#FFFFFF", outline="#9FB5CC"):
    x1, y1, x2, y2 = rect
    draw.rounded_rectangle(rect, radius=18, fill=fill, outline=outline, width=3)
    tf = font(FONT_BOLD, 24)
    bf = font(FONT_REGULAR, 19)
    draw.text((x1 + 20, y1 + 16), title, font=tf, fill="#12324A")
    if body:
        draw_wrapped_text(draw, (x1 + 20, y1 + 52), body, bf, "#344B5C", x2 - x1 - 40, 5)


def make_architecture(path: Path):
    img = Image.new("RGB", (1800, 1050), "white")
    d = ImageDraw.Draw(img)
    title_f = font(FONT_BOLD, 42)
    d.text((70, 48), "系统总体架构", font=title_f, fill="#0B2545")
    d.text((70, 102), "前端交互、后端 API、编译分析算法与 LLM 增强模块构成统一流水线。", font=font(FONT_REGULAR, 24), fill="#5A636E")

    box(d, (90, 210, 390, 360), "前端页面", "综合工作台、词法分析、文法分析、Parser、LLM、AST 与语义分析页面", "#EFF6FC")
    box(d, (530, 210, 850, 360), "后端 API", "ui/server.py 统一接收请求，组织各模块分析并返回 JSON 结果", "#F8FBFF")
    box(d, (1010, 160, 1330, 300), "编译分析模块", "lexer / grammar / parser 完成词法、文法、语法、AST 与语义处理", "#FFFFFF")
    box(d, (1010, 390, 1330, 530), "LLM 增强模块", "结构化批改、约束生成、自动修复与教学诊断", "#FFFFFF")
    box(d, (1460, 270, 1710, 420), "结果展示", "Token、语法树、分析栈、AST、评分与诊断", "#EFF6FC")
    box(d, (530, 620, 850, 770), "数据持久化", "SQLite 保存最近分析记录，支持历史结果查询", "#F4F6F9")

    arrow(d, (390, 285), (530, 285))
    arrow(d, (850, 265), (1010, 230))
    arrow(d, (850, 315), (1010, 460))
    arrow(d, (1330, 230), (1460, 325))
    arrow(d, (1330, 460), (1460, 365))
    arrow(d, (690, 360), (690, 620))
    arrow(d, (850, 695), (1460, 420))
    img.save(path)


def make_core_flow(path: Path):
    img = Image.new("RGB", (1800, 760), "white")
    d = ImageDraw.Draw(img)
    d.text((70, 45), "核心业务流程", font=font(FONT_BOLD, 42), fill="#0B2545")
    d.text((70, 98), "系统以 Mini-C 源代码为入口，在确定性分析结果基础上接入 AI 诊断与批改。", font=font(FONT_REGULAR, 24), fill="#5A636E")
    nodes = [
        ((80, 250, 300, 385), "源代码", "Mini-C 输入"),
        ((390, 250, 610, 385), "DFA 词法", "Token 与行列号"),
        ((700, 250, 920, 385), "LL(1) 分析", "分析表与冲突"),
        ((1010, 250, 1230, 385), "Parser", "分析栈与恢复"),
        ((1320, 170, 1540, 305), "AST/语义", "结构与符号检查"),
        ((1320, 410, 1540, 545), "LLM 分支", "批改与诊断"),
    ]
    for rect, title, body in nodes:
        fill = "#EFF6FC" if title in {"源代码", "LLM 分支"} else "#FFFFFF"
        box(d, rect, title, body, fill)
    for i in range(4):
        arrow(d, (nodes[i][0][2], 318), (nodes[i + 1][0][0], 318))
    arrow(d, (1230, 300), (1320, 245))
    arrow(d, (1230, 360), (1320, 475))
    box(d, (700, 590, 1170, 690), "教学价值", "将编译阶段的中间结果转化为可观察、可解释、可对照的学习反馈。", "#F4F6F9")
    arrow(d, (1430, 545), (1170, 640))
    img.save(path)


def make_constraint_flow(path: Path):
    img = Image.new("RGB", (1800, 950), "white")
    d = ImageDraw.Draw(img)
    d.text((70, 45), "文法引导的 LLM 约束生成", font=font(FONT_BOLD, 42), fill="#0B2545")
    d.text((70, 98), "每次只生成一个候选 Token，并由 LL(1) 分析栈、词素规则和语义范围共同约束。", font=font(FONT_REGULAR, 24), fill="#5A636E")
    positions = [
        ((80, 220, 390, 350), "加载 FEEDBACK 文法", "SCORE、LEVEL、COMMENT、ERRORS"),
        ((520, 220, 830, 350), "构造 LL(1) 表", "FIRST/FOLLOW/SELECT 与预测表"),
        ((960, 220, 1270, 350), "计算允许 Token", "根据当前分析栈给出候选集合"),
        ((1400, 220, 1710, 350), "LLM 输出候选", "terminal + lexeme"),
        ((960, 550, 1270, 700), "合法性校验", "允许集合、词素、分数范围、行号范围"),
        ((520, 550, 830, 700), "接受或拒绝", "合法则推进分析栈，非法则拒绝并重试"),
        ((80, 550, 390, 700), "Parser 终验", "最终 FEEDBACK 必须可解析"),
    ]
    for rect, title, body in positions:
        fill = "#EFF6FC" if title in {"加载 FEEDBACK 文法", "Parser 终验"} else "#FFFFFF"
        box(d, rect, title, body, fill)
    arrow(d, (390, 285), (520, 285))
    arrow(d, (830, 285), (960, 285))
    arrow(d, (1270, 285), (1400, 285))
    arrow(d, (1555, 350), (1115, 550))
    arrow(d, (960, 625), (830, 625))
    arrow(d, (520, 625), (390, 625))
    arrow(d, (675, 550), (1110, 350))
    img.save(path)


def make_ast_flow(path: Path):
    img = Image.new("RGB", (1800, 760), "white")
    d = ImageDraw.Draw(img)
    d.text((70, 45), "AST 相似度评分流程", font=font(FONT_BOLD, 42), fill="#0B2545")
    d.text((70, 98), "学生代码与参考代码分别解析为 AST，再通过树编辑距离计算结构相似度。", font=font(FONT_REGULAR, 24), fill="#5A636E")
    nodes = [
        ((80, 230, 330, 365), "学生代码", "Mini-C 程序"),
        ((80, 450, 330, 585), "参考代码", "标准答案"),
        ((470, 230, 720, 365), "Mini-C Parser", "构造学生 AST"),
        ((470, 450, 720, 585), "Mini-C Parser", "构造参考 AST"),
        ((860, 330, 1110, 475), "AST 标准化", "变量名/常量可选归一"),
        ((1250, 330, 1500, 475), "树编辑距离", "插入、删除、替换"),
        ((1600, 330, 1750, 475), "评分", "相似度与差异高亮"),
    ]
    for rect, title, body in nodes:
        fill = "#EFF6FC" if title in {"学生代码", "参考代码", "评分"} else "#FFFFFF"
        box(d, rect, title, body, fill)
    arrow(d, (330, 298), (470, 298))
    arrow(d, (330, 518), (470, 518))
    arrow(d, (720, 298), (860, 382))
    arrow(d, (720, 518), (860, 430))
    arrow(d, (1110, 402), (1250, 402))
    arrow(d, (1500, 402), (1600, 402))
    img.save(path)


def make_bar_chart(path: Path):
    img = Image.new("RGB", (1600, 900), "white")
    d = ImageDraw.Draw(img)
    d.text((70, 45), "LLM 约束生成对照实验", font=font(FONT_BOLD, 42), fill="#0B2545")
    d.text((70, 98), "Mock 数据集 30 条样例：约束生成显著提升 FEEDBACK Parser 合规率。", font=font(FONT_REGULAR, 24), fill="#5A636E")
    origin = (230, 700)
    chart_w = 1050
    chart_h = 470
    d.line([(origin[0], origin[1]), (origin[0] + chart_w, origin[1])], fill="#73808C", width=3)
    d.line([(origin[0], origin[1]), (origin[0], origin[1] - chart_h)], fill="#73808C", width=3)
    for pct in [0, 25, 50, 75, 100]:
        y = origin[1] - chart_h * pct / 100
        d.line([(origin[0] - 8, y), (origin[0] + chart_w, y)], fill="#E1E5EA", width=1)
        d.text((120, y - 12), f"{pct}%", font=font(FONT_REGULAR, 22), fill="#5A636E")
    data = [("无约束输出", 26.67, "#E48A6A"), ("文法约束生成", 100.0, "#4F8FCB")]
    bar_w = 210
    xs = [430, 850]
    for (label, value, color), x in zip(data, xs):
        h = chart_h * value / 100
        d.rounded_rectangle((x, origin[1] - h, x + bar_w, origin[1]), radius=14, fill=color)
        d.text((x + 30, origin[1] - h - 42), f"{value:.2f}%", font=font(FONT_BOLD, 28), fill="#0B2545")
        d.text((x + 5, origin[1] + 28), label, font=font(FONT_BOLD, 26), fill="#344B5C")
    d.text((230, 780), "指标：输出文本能否被 FEEDBACK Parser 成功解析。", font=font(FONT_REGULAR, 24), fill="#5A636E")
    img.save(path)


def make_placeholder(path: Path, title: str, detail: str):
    img = Image.new("RGB", (1600, 850), "#FBFCFE")
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 60, 1540, 790), radius=28, outline="#9FB5CC", width=5, fill="#FFFFFF")
    d.text((120, 130), title, font=font(FONT_BOLD, 42), fill="#0B2545")
    draw_wrapped_text(d, (120, 220), detail, font(FONT_REGULAR, 28), "#344B5C", 1350, 12)
    d.line((120, 650, 1480, 650), fill="#D7DCE2", width=3)
    d.text((120, 690), "此处请在最终提交前替换为对应系统页面截图。", font=font(FONT_REGULAR, 26), fill="#7A5A00")
    img.save(path)


def set_run_font(run, name="Calibri", east_asia="宋体", size=None, color=None, bold=None, italic=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:ascii"), name)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), name)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), east_asia)
    if size is not None:
        run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = color
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def set_paragraph_spacing(paragraph, before=0, after=6, line=1.10):
    paragraph.paragraph_format.space_before = Pt(before)
    paragraph.paragraph_format.space_after = Pt(after)
    paragraph.paragraph_format.line_spacing = line


def set_cell_shading(cell, fill: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for m, v in {"top": top, "start": start, "bottom": bottom, "end": end}.items():
        node = tc_mar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def set_table_width(table, widths):
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(sum(widths)))
    tbl_w.set(qn("w:type"), "dxa")
    grid = tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for w in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(w))
        grid.append(col)
    for row in table.rows:
        for idx, cell in enumerate(row.cells):
            cell.width = Inches(widths[idx] / 1440)
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(widths[idx]))
            tc_w.set(qn("w:type"), "dxa")
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(cell)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("第 ")
    set_run_font(run, size=9, color=MUTED)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    run2 = paragraph.add_run(" 页")
    set_run_font(run2, size=9, color=MUTED)


def paragraph_border_bottom(paragraph, color="D7DCE2", size="8"):
    p = paragraph._p
    p_pr = p.get_or_add_pPr()
    borders = p_pr.find(qn("w:pBdr"))
    if borders is None:
        borders = OxmlElement("w:pBdr")
        p_pr.append(borders)
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), size)
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)


def add_caption(doc: Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_spacing(p, before=2, after=8, line=1.05)
    r = p.add_run(text)
    set_run_font(r, size=9.5, color=MUTED)
    return p


def add_body_paragraph(doc: Document, text: str, *, bold_prefix: str | None = None):
    p = doc.add_paragraph()
    set_paragraph_spacing(p, before=0, after=6, line=1.10)
    if bold_prefix and text.startswith(bold_prefix):
        r = p.add_run(bold_prefix)
        set_run_font(r, size=11, color=INK, bold=True)
        rest = p.add_run(text[len(bold_prefix):])
        set_run_font(rest, size=11, color=INK)
    else:
        r = p.add_run(text)
        set_run_font(r, size=11, color=INK)
    return p


def add_callout(doc: Document, title: str, body: str):
    table = doc.add_table(rows=1, cols=1)
    set_table_width(table, [9360])
    cell = table.cell(0, 0)
    set_cell_shading(cell, CALLOUT_FILL)
    p = cell.paragraphs[0]
    set_paragraph_spacing(p, after=3, line=1.10)
    r = p.add_run(title)
    set_run_font(r, size=11, color=DARK_BLUE, bold=True, east_asia="黑体")
    p2 = cell.add_paragraph()
    set_paragraph_spacing(p2, after=0, line=1.10)
    r2 = p2.add_run(body)
    set_run_font(r2, size=10.5, color=INK)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_table(doc: Document, headers, rows, widths=None, font_size=9.5):
    widths = widths or [int(9360 / len(headers))] * len(headers)
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    set_table_width(table, widths)
    for i, header in enumerate(headers):
        cell = table.rows[0].cells[i]
        set_cell_shading(cell, TABLE_HEADER)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_spacing(p, after=0, line=1.05)
        r = p.add_run(str(header))
        set_run_font(r, size=font_size, color=INK, bold=True, east_asia="黑体")
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if len(str(value)) < 14 and i != len(row) - 1 else WD_ALIGN_PARAGRAPH.LEFT
            set_paragraph_spacing(p, after=0, line=1.08)
            r = p.add_run(str(value))
            set_run_font(r, size=font_size, color=INK)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return table


def add_code_block(doc: Document, code: str):
    table = doc.add_table(rows=1, cols=1)
    set_table_width(table, [9360])
    cell = table.cell(0, 0)
    set_cell_shading(cell, "F7F9FB")
    p = cell.paragraphs[0]
    set_paragraph_spacing(p, after=0, line=1.05)
    r = p.add_run(code)
    set_run_font(r, name="Courier New", east_asia="宋体", size=9.5, color=RGBColor(35, 39, 45))
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_figure(doc: Document, path: Path, caption: str, width=6.3):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_paragraph_spacing(p, before=4, after=2)
    p.add_run().add_picture(str(path), width=Inches(width))
    add_caption(doc, caption)


def apply_styles(doc: Document):
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(11)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.10

    for style_name, size, color, before, after, east in [
        ("Heading 1", 16, BLUE, 16, 8, "黑体"),
        ("Heading 2", 13, BLUE, 12, 6, "黑体"),
        ("Heading 3", 12, DARK_BLUE, 8, 4, "黑体"),
    ]:
        st = styles[style_name]
        st.font.name = "Calibri"
        st._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
        st._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
        st._element.rPr.rFonts.set(qn("w:eastAsia"), east)
        st.font.size = Pt(size)
        st.font.color.rgb = color
        st.font.bold = True
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.line_spacing = 1.10


def add_running_header_footer(doc: Document):
    section = doc.sections[0]
    header = section.header
    hp = header.paragraphs[0]
    hp.text = ""
    left = hp.add_run("GrammarTutor 编译原理综合实验报告")
    set_run_font(left, size=9, color=MUTED)
    paragraph_border_bottom(hp, "D7DCE2", "4")
    footer = section.footer
    fp = footer.paragraphs[0]
    fp.text = ""
    add_page_number(fp)


def add_cover(doc: Document):
    p = doc.add_paragraph()
    set_paragraph_spacing(p, before=18, after=4)
    r = p.add_run("编译原理课程综合实验报告")
    set_run_font(r, size=24, color=RGBColor(0, 0, 0), bold=True, east_asia="黑体")

    p = doc.add_paragraph()
    set_paragraph_spacing(p, before=0, after=14)
    r = p.add_run("GrammarTutor：LLM 增强的编译原理助学平台")
    set_run_font(r, size=14, color=MUTED, east_asia="黑体")

    rows = [
        ("实验主题", "面向编译原理课程的 AI 助学系统：LLM 增强的词法、语法分析综合平台"),
        ("核心模块", "lexer / grammar / parser / llm / ui"),
        ("实现语言", "Python 3.11 标准库为主，前端使用 HTML / CSS / JavaScript"),
        ("报告结构", "项目概述、系统总体设计、复用功能模块、新增功能模块、系统页面设计、测试案例分析、项目总结"),
    ]
    add_table(doc, ["项目", "内容"], rows, widths=[1900, 7460], font_size=10)
    add_callout(
        doc,
        "摘要",
        "本项目在前期编译原理作业成果基础上，统一整合 DFA 词法分析、文法分类、语法树与推导分析、LLM 结构化批改等功能，并进一步实现 LL(1) 分析、panic-mode 错误恢复、文法引导的 LLM 约束生成、教学型语法错误诊断、AST 相似度评分和基础语义分析。系统通过 Web 页面提供可视化交互，使编译原理中的中间结果能够被观察、比较和解释。",
    )
    doc.add_page_break()


def add_manual_toc(doc: Document):
    doc.add_heading("目录", level=1)
    entries = [
        "1、项目概述",
        "  1.1 背景与目标",
        "  1.2 任务分析",
        "  1.3 功能简介",
        "2、系统总体设计",
        "  2.1 系统总体架构",
        "  2.2 核心业务流程",
        "  2.3 前后端交互设计",
        "3、复用功能模块",
        "  3.1 词法分析",
        "  3.2 文法分析",
        "  3.3 语法分析",
        "  3.4 AI批改",
        "4、新增功能模块",
        "  4.1 文法引导的 LLM 约束生成",
        "  4.2 “教学型”语法错误诊断",
        "  4.3 基于AST的相似度评分",
        "  4.4 语义分析",
        "5、系统页面设计",
        "6、测试案例分析",
        "  6.1 系统完整功能测试",
        "  6.2 LLM 约束生成对照实验",
        "7、项目总结",
        "  7.1 完成情况",
        "  7.2 创新点",
        "  7.3 不足与改进",
        "  7.4 心得体会",
    ]
    for e in entries:
        p = doc.add_paragraph()
        set_paragraph_spacing(p, after=2)
        r = p.add_run(e)
        set_run_font(r, size=10.5, color=INK)
    doc.add_page_break()


def section_project_overview(doc: Document):
    doc.add_heading("1、项目概述", level=1)
    doc.add_heading("1.1 背景与目标", level=2)
    add_body_paragraph(
        doc,
        "编译原理课程中的词法分析、文法分析、语法分析、抽象语法树和语义检查具有较强的理论连续性。传统实验通常分别验证每个阶段的算法正确性，但学生在学习过程中往往难以直观看到各阶段之间如何衔接，以及一个源程序如何逐步转化为 Token 序列、分析栈动作、语法树、AST 和语义结果。本实验以课程综合大作业为背景，目标是在前几次作业基础上构建一个具有统一入口和可视化能力的编译原理助学平台。",
    )
    add_body_paragraph(
        doc,
        "本项目命名为 GrammarTutor，定位为“LLM 增强的编译原理助学平台”。系统不仅复用已有的 DFA 词法分析、文法分类、语法树生成、最左/最右推导和 LLM 批改能力，还进一步将 LL(1) 分析、panic-mode 错误恢复、结构化反馈 Parser、文法约束生成和 AST 相似度评分整合到同一套工作流中。平台面向教学场景，强调确定性算法与大语言模型能力的协同：由编译分析模块给出结构化、可验证的中间结果，再由 LLM 将这些结果转化为更易理解的自然语言反馈。",
    )
    add_table(
        doc,
        ["目标类别", "具体目标", "系统实现"],
        [
            ("复用整合", "在历史作业基础上统一接口和页面", "整合 lexer、grammar、parser、llm、ui 五类核心目录"),
            ("编译链路", "实现从源代码到语义检查的完整流程", "DFA → LL(1) → Parser → AST → Semantic"),
            ("AI 增强", "提高 LLM 结构化输出可靠性", "FEEDBACK 文法、允许 Token 集合、非法候选拒绝与 Parser 终验"),
            ("教学反馈", "让错误信息适合初学者理解", "Parser 结构化错误 + LLM 自然语言讲解"),
            ("实验验证", "提供可复现测试和对照实验", "29 个单元测试、15 条综合测试、30 条约束生成对照样例"),
        ],
        widths=[1700, 3400, 4260],
    )

    doc.add_heading("1.2 任务分析", level=2)
    add_body_paragraph(
        doc,
        "实验要求可以概括为两条主线：第一，复用并整合前期作业成果，形成统一接口与统一界面；第二，在此基础上体现新增能力，尤其是 LLM 与编译原理算法结合的能力。复用部分不能只是简单复制旧代码，而需要围绕最终系统重新组织模块边界，使词法、文法、语法和 LLM 批改可以在同一平台内协同工作。新增部分则要求系统具有明确的算法依据和可验证结果，不能仅停留在调用大模型生成文字。",
    )
    add_body_paragraph(
        doc,
        "根据这一要求，项目将历史作业功能沉淀为可复用模块，并以根目录下的 lexer、grammar、parser、llm、ui 作为最终工程结构。其中 lexer 负责 DFA 词法分析，grammar 负责文法解析与推导分析，parser 负责 LL(1)、预测分析、AST 与语义接口，llm 负责模型调用、约束生成和自动修复，ui 负责 Web 服务与页面交互。这种划分使系统既能展示编译原理的阶段性结果，也能把这些结果作为 LLM 反馈的约束条件。",
    )
    add_table(
        doc,
        ["实验要求", "本项目实现方式", "主要代码位置"],
        [
            ("词法层复用", "基于 DFA 识别关键字、标识符、常数、运算符、界符和错误 Token", "lexer/dfa.py"),
            ("文法层复用", "支持旧四元组与新格式，完成 0-3 型文法分类", "grammar/loader.py、grammar/classifier.py"),
            ("语法层复用", "生成语法树、最左/最右推导和句柄归约过程", "grammar/earley.py、grammar/derivation.py、grammar/handle.py"),
            ("LLM 接入复用", "通过 OpenAI-compatible 接口与离线 Mock 模式生成结构化反馈", "llm/client.py、parser/feedback_parser.py"),
            ("新增能力", "实现约束生成、教学诊断、AST 评分和语义分析", "llm/constrained_generator.py、llm/diagnosis.py、parser/tree_distance.py、parser/semantic.py"),
        ],
        widths=[1900, 4700, 2760],
        font_size=9.2,
    )

    doc.add_heading("1.3 功能简介", level=2)
    add_body_paragraph(
        doc,
        "GrammarTutor 的功能组织遵循“先确定性分析、后智能增强”的原则。用户可以在综合工作台中输入 Mini-C 源代码，系统首先完成词法、LL(1) 和 Parser 分析；如果语法结构正确，则继续构造 AST 并执行基础语义检查；如果语法存在错误，则保留 Parser 的错误位置、期望 Token 和恢复动作，并用于生成教学型诊断。同时，系统还提供独立页面展示 DFA 状态轨迹、文法分类、语法树、LL(1) 表、约束生成步骤、AST 对比和语义错误。",
    )
    add_table(
        doc,
        ["功能模块", "功能说明"],
        [
            ("综合工作台", "一键串联词法、LL(1)、Parser、AST、语义分析和 AI 分支，展示完整流水线状态。"),
            ("词法分析", "输出 Token 表、非法字符、行列号和 DFA 状态转移步骤。"),
            ("文法分析", "完成文法格式解析、0-3 型分类、语法树生成、二义性判断和推导展示。"),
            ("语法分析", "计算 FIRST/FOLLOW/SELECT，构造 LL(1) 表，执行预测分析与 panic-mode 恢复。"),
            ("AI 批改", "生成 FEEDBACK 结构化批改结果，并通过 Parser 与自动修复机制提高可靠性。"),
            ("约束生成", "基于 FEEDBACK 文法逐 Token 约束 LLM 输出，拒绝非法候选并重试。"),
            ("教学诊断", "把 Parser 结构化错误转换为适合初学者理解的自然语言讲解。"),
            ("AST 评分与语义分析", "比较学生 AST 与参考 AST 的相似度，并检测变量重定义和未声明引用。"),
        ],
        widths=[2100, 7260],
    )


def section_design(doc: Document, assets):
    doc.add_heading("2、系统总体设计", level=1)
    doc.add_heading("2.1 系统总体架构", level=2)
    add_body_paragraph(
        doc,
        "系统采用轻量级 Web 架构。前端页面负责接收用户输入并展示可视化结果，后端 API 负责统一调度各算法模块，算法模块负责完成编译分析任务，LLM 模块负责结构化反馈、约束生成、自动修复和教学诊断。各模块通过明确的数据结构衔接，例如 Token、Grammar、LL1Analysis、ParseResult、ASTNode 和 Feedback AST，从而避免功能之间以临时字符串拼接的方式耦合。",
    )
    add_figure(doc, assets["architecture"], "图 1 系统总体架构图")
    add_body_paragraph(
        doc,
        "在该架构中，ui/server.py 是系统的服务入口。它既保留了旧作业接口，也新增了完整分析、LL(1)、Parser、AST 比较、语义分析、约束生成和诊断对比等接口。算法实现保持在各自模块内，后端 API 只负责组织调用、保存结果和返回 JSON。这种分层方式使系统具有较好的可维护性：新增一个分析功能时，只需要在相应模块中实现算法，再在 API 层注册入口，前端即可独立渲染结果。",
    )

    doc.add_heading("2.2 核心业务流程", level=2)
    add_body_paragraph(
        doc,
        "系统的核心业务流程以 Mini-C 源代码为输入。词法分析首先将字符流转化为 Token 序列，过滤掉空白和注释并保留错误 Token；随后 LL(1) 模块基于预设 Mini-C 文法计算 FIRST、FOLLOW 和 SELECT 集合，构造预测分析表；如果文法无冲突，预测分析器按照分析栈执行产生式展开和终结符匹配。语法正确时，系统进一步构造 AST 并执行语义分析；语法错误时，系统保留错误恢复过程并触发教学诊断。",
    )
    add_figure(doc, assets["core_flow"], "图 2 核心业务流程图")
    add_body_paragraph(
        doc,
        "这一流程的关键在于各阶段结果都不是一次性文本，而是可继续处理的结构化对象。例如词法阶段输出 Token 对象，每个 Token 含有 type、lexeme、terminal、line、column 等字段；Parser 阶段输出 ParseResult，其中包含 accepted、completed、steps、errors 和 CST；AST 阶段输出 ASTNode 树结构；语义阶段输出错误类型、变量名和位置。结构化数据为后续可视化和 LLM 解释提供了可靠依据。",
    )

    doc.add_heading("2.3 前后端交互设计", level=2)
    add_body_paragraph(
        doc,
        "前端页面通过 fetch 调用后端 API，所有接口均以 JSON 作为输入输出格式。前端不直接实现复杂编译算法，而是根据后端返回的结构化结果渲染不同视图。例如 Token 数据被渲染为标签流和表格，LL(1) 表被渲染为矩阵，Parser steps 被渲染为分析轨迹，AST 被渲染为树形结构，LLM 约束生成步骤被渲染为允许 Token、候选 Token、拒绝原因和最终文本。",
    )
    add_table(
        doc,
        ["API", "功能", "返回结果特点"],
        [
            ("/api/dfa_lexer", "DFA 词法分析", "Token、错误 Token、状态转移步骤"),
            ("/api/grammar/analyze", "文法与语法树分析", "语法树、二义性、最左/最右推导"),
            ("/api/ll1/analyze", "LL(1) 分析", "FIRST、FOLLOW、SELECT、预测表与冲突"),
            ("/api/parser/analyze", "预测分析", "分析栈步骤、CST、panic-mode 错误信息"),
            ("/api/full-analysis", "完整流水线", "词法、LL(1)、Parser、AST、语义和 AI 分支结果"),
            ("/api/llm/constrained", "约束生成", "逐 Token 生成步骤、拒绝次数、最终 FEEDBACK"),
            ("/api/ast/compare", "AST 对比", "相似度、编辑距离、差异节点"),
        ],
        widths=[2300, 2500, 4560],
        font_size=9.2,
    )


def section_reuse(doc: Document):
    doc.add_heading("3、复用功能模块", level=1)
    doc.add_heading("3.1 词法分析", level=2)
    add_body_paragraph(
        doc,
        "词法分析模块复用了前期作业中的 DFA 思路，并在最终系统中统一封装为 lexer/dfa.py。该模块将源程序转换为 Token 序列，同时记录每个词素的起止位置、行列号、终结符映射和合法性。与简单的正则切分相比，DFA 实现能够保留状态转移轨迹，便于前端展示从字符流到 Token 的识别过程。",
    )
    add_table(
        doc,
        ["Token 类别", "示例", "说明"],
        [
            ("关键字", "int、float、if、while、return", "识别课程实验中常用的 Mini-C 控制与类型关键字"),
            ("标识符", "x、sum、value_1", "由字母或下划线开头，后续可包含数字"),
            ("数字常量", "123、3.14", "支持整数和浮点数，并检测多个小数点等错误"),
            ("运算符", "+、-、*、/、==、<=", "支持单字符和双字符运算符"),
            ("界符", "(、)、{、}、;、,", "用于 Parser 的终结符匹配"),
            ("错误 Token", "@、3..14、未闭合字符串", "保留错误位置和错误说明，供前端展示"),
        ],
        widths=[1800, 2600, 4960],
    )
    add_body_paragraph(
        doc,
        "例如输入 float x = 3..14; 时，词法分析器不会简单地把它拆成多个普通 Token，而是识别为非法数字并给出“包含多个小数点”的错误信息。这种错误 Token 设计使系统能够在词法阶段直接定位问题，也避免后续 Parser 在不可靠 Token 序列上继续分析。",
    )

    doc.add_heading("3.2 文法分析", level=2)
    add_body_paragraph(
        doc,
        "文法分析模块主要承担文法格式加载、合法性校验和 Chomsky 层次分类任务。系统同时支持旧作业使用的四元组格式和最终工程中更清晰的新格式。旧格式便于证明历史作业兼容性，新格式则适合描述含有括号、分号等符号终结符的 Mini-C 文法和 FEEDBACK 文法。",
    )
    add_code_block(
        doc,
        "%start Expr\n%nonterm Expr Term\n%term id + ;\n\nExpr -> Term | Expr + Term\nTerm -> id",
    )
    add_body_paragraph(
        doc,
        "文法分类算法会依次判断产生式是否满足 0 型、1 型、2 型和 3 型文法的条件。对于 3 型文法，系统会额外检查产生式是否保持左线性或右线性方向一致；对于 2 型文法，系统要求产生式左部为单个非终结符。分类结果不仅给出最终类型，还会列出违反条件的产生式，便于学生理解文法层次之间的差异。",
    )

    doc.add_heading("3.3 语法分析", level=2)
    add_body_paragraph(
        doc,
        "复用的语法分析能力主要包括语法树生成、二义性检测、推导过程展示和句柄归约分析。系统使用 Earley Parser 处理一般上下文无关文法，因此能够对非 LL(1) 文法或二义性文法生成多棵语法树。这一点与后续 LL(1) 预测分析形成互补：Earley Parser 更通用，适合教学展示；LL(1) Parser 更确定，适合分析栈和错误恢复。",
    )
    add_table(
        doc,
        ["功能", "作用", "教学意义"],
        [
            ("语法树生成", "根据输入句子构造一棵或多棵语法树", "直观看到文法如何推导句子"),
            ("二义性检测", "同一句子若存在多棵语法树则判定为二义", "解释表达式文法优先级和结合性问题"),
            ("最左/最右推导", "从语法树反推推导序列", "理解推导顺序与语法树之间的对应关系"),
            ("句柄归约", "展示自底向上的归约过程", "理解规范归约和句柄概念"),
        ],
        widths=[2000, 3900, 3460],
    )

    doc.add_heading("3.4 AI批改", level=2)
    add_body_paragraph(
        doc,
        "AI 批改模块复用了作业七中的结构化反馈语言设计。系统要求大模型输出固定的 FEEDBACK 格式，其中包含 SCORE、LEVEL、COMMENT 和 ERRORS 四类信息。为了避免 LLM 输出自然语言前后缀、Markdown 包裹或字段缺失导致无法处理，项目实现了专门的 FEEDBACK Lexer 与 Parser，并在 Parser 后执行语义范围检查。",
    )
    add_code_block(
        doc,
        'FEEDBACK {\n  SCORE: 85;\n  LEVEL: medium;\n  COMMENT {\n    TEXT: "实现结构清晰";\n    SUGGESTION: "补充边界条件测试";\n  }\n  ERRORS [ ]\n}',
    )
    add_body_paragraph(
        doc,
        "当 LLM 输出不完全合法时，系统首先进行确定性修复，例如去除 Markdown 代码块、截取 FEEDBACK 主体、补充分号或从松散 JSON 中恢复标准格式。若仍无法通过 Parser，则将 Parser 错误反馈给 LLM 进行重新生成。该机制体现了编译原理 Parser 在大模型输出治理中的实际价值。",
    )


def section_new_modules(doc: Document, assets):
    doc.add_heading("4、新增功能模块", level=1)
    doc.add_heading("4.1 文法引导的 LLM 约束生成", level=2)
    add_body_paragraph(
        doc,
        "文法引导的 LLM 约束生成是本项目最能体现“LLM × 编译”特点的新增功能。传统方式通常是在 LLM 完整输出后再检查格式，这种做法发现错误较晚，而且一旦输出中混入额外解释文本或字段缺失，后续处理就会失败。本项目采用逐 Token 候选生成方式：系统先根据 FEEDBACK 文法构造 LL(1) 表，并维护一个 LL(1) 分析栈；每次生成前计算当前允许 Token 集合，LLM 只能给出一个候选 terminal 与 lexeme，系统再决定接受或拒绝。",
    )
    add_figure(doc, assets["constraint_flow"], "图 3 文法约束生成流程图")
    add_body_paragraph(
        doc,
        "候选 Token 的检查并非只看 terminal 名称，还包括词素合法性和局部语义约束。例如在 SCORE 字段后，number 的词素必须是 0 到 100 之间的整数；在 ERROR.line 字段后，number 必须大于等于 1；LEVEL 的取值只能是 easy、medium 或 hard。若候选不属于允许集合，或词素与 terminal 不匹配，或违反语义范围，系统会拒绝该候选并重新请求生成。",
    )
    add_table(
        doc,
        ["约束层次", "检查内容", "示例"],
        [
            ("语法约束", "候选 terminal 必须属于当前 LL(1) 允许集合", "COMMENT 后必须出现 {，不能直接出现 ERRORS"),
            ("词素约束", "候选 lexeme 必须符合 terminal 的词法定义", "number 不能是 not-a-number"),
            ("语义范围", "特定上下文下的数值和枚举必须合法", "SCORE 不能是 999，LEVEL 不能是 normal"),
            ("Parser 终验", "最终文本必须能被 FEEDBACK Parser 接受", "生成结束后再次 parse_feedback"),
        ],
        widths=[1900, 4300, 3160],
    )

    doc.add_heading("4.2 “教学型”语法错误诊断", level=2)
    add_body_paragraph(
        doc,
        "语法错误诊断的目标不是简单告诉用户“输入错误”，而是解释错误发生在哪里、Parser 当时需要什么、为什么系统采取某种恢复动作。为此，预测分析器在 panic-mode 恢复过程中保存结构化错误对象，包括错误行列、实际 Token、期望 Token、Parser 上下文、分析栈快照、同步符号、跳过 Token 和恢复动作。LLM 只负责把这些确定性信息改写为自然语言，而不负责猜测错误位置。",
    )
    add_table(
        doc,
        ["错误字段", "含义"],
        [
            ("line / column", "错误发生的源代码行列位置"),
            ("actual_token / actual_lexeme", "Parser 实际读到的 Token 与词素"),
            ("expected_tokens", "当前语法结构下可以接受的 Token 集合"),
            ("parser_context", "出错时栈顶的非终结符或终结符"),
            ("stack_snapshot", "分析栈快照，用于解释 Parser 状态"),
            ("sync_symbol / skipped_tokens", "panic-mode 恢复时使用的同步符号和跳过输入"),
            ("recovery_action", "插入缺失符号、弹出栈顶或跳过输入等恢复动作"),
        ],
        widths=[2600, 6760],
    )
    add_body_paragraph(
        doc,
        "例如输入 int x 后直接换行 return x;，词法阶段没有错误，但 Parser 在声明语句中期望分号时读到了 return。系统会记录“第 2 行第 1 列，实际为 return，期望 ;，恢复动作为 insert missing ;”。LLM 在此基础上可以生成面向初学者的解释：上一行变量声明没有以分号结束，应在 int x 后补充分号。由于诊断依据来自 Parser，输出比直接让 LLM 判断更稳定。",
    )

    doc.add_heading("4.3 基于AST的相似度评分", level=2)
    add_body_paragraph(
        doc,
        "AST 相似度评分用于比较学生代码与参考答案的结构差异。系统先使用 Mini-C 递归下降 Parser 将两段代码转换为 AST，再根据节点类型、节点值和子节点序列计算树编辑距离。与简单文本比较相比，AST 比较更关注程序结构本身，因此变量名差异、常量差异和表达式结构差异可以被区分处理。",
    )
    add_figure(doc, assets["ast_flow"], "图 4 AST 相似度评分流程图")
    add_body_paragraph(
        doc,
        "树编辑距离中的操作主要包括插入、删除、节点类型替换和节点值替换。系统将编辑距离除以较大 AST 的节点数，并转换为 0 到 1 之间的相似度分数。两棵 AST 完全一致时相似度为 1.0；若表达式中的 + 被改为 *，系统会识别为节点值替换，相似度降低并高亮对应差异节点。项目还提供可选标准化能力，例如将变量名归一化，以便在只关心算法结构时减少命名差异的影响。",
    )

    doc.add_heading("4.4 语义分析", level=2)
    add_body_paragraph(
        doc,
        "语义分析模块位于 parser/semantic.py，属于本项目的预研接口。它在 AST 构造成功之后运行，当前主要检测变量重定义和未声明引用。系统维护作用域栈，进入 Block 节点时压入新作用域，离开时弹出；Declaration 节点负责向当前作用域登记变量；Assignment 和 Identifier 节点会从当前作用域向外层作用域查找变量定义。",
    )
    add_table(
        doc,
        ["语义错误", "示例", "检测逻辑"],
        [
            ("变量重定义", "int x; int x;", "若当前作用域已存在同名变量，则报告 redefinition"),
            ("未声明引用", "int x; y = 1;", "若从内到外所有作用域均找不到变量，则报告 undeclared-reference"),
        ],
        widths=[2100, 2600, 4660],
    )
    add_body_paragraph(
        doc,
        "虽然当前语义分析规则较基础，但它说明系统已经从语法正确性进一步扩展到程序意义层面。后续可以在该接口上继续增加类型检查、返回值检查、控制流检查、数组越界风险提示和变量遮蔽检测等规则。",
    )


def section_pages(doc: Document, assets):
    doc.add_heading("5、系统页面设计", level=1)
    add_body_paragraph(
        doc,
        "系统页面设计围绕“可操作”和“可解释”展开。不同页面并不是简单重复输出 JSON，而是根据编译原理中不同阶段的结果选择合适的展示形式。例如 Token 适合用表格和标签流展示，语法树适合树形结构展示，LL(1) 分析表适合矩阵展示，Parser 过程适合按步骤展示，AST 相似度适合左右对照并高亮差异节点。",
    )
    add_table(
        doc,
        ["页面", "主要展示内容", "设计目的"],
        [
            ("综合工作台", "完整流水线状态、Token、Parser、AST、语义、LLM 与评分结果", "提供一键演示入口，体现系统整体能力"),
            ("词法分析页面", "Token 流、Token 表格、DFA 状态转移轨迹", "帮助观察字符如何被识别为 Token"),
            ("文法分析页面", "文法分类、语法树、二义性、推导和句柄归约", "服务文法与推导概念学习"),
            ("LL(1) 与 Parser 页面", "FIRST/FOLLOW/SELECT、预测表、分析栈和错误恢复", "展示预测分析器的确定性过程"),
            ("AI 与约束生成页面", "原始输出、修复过程、允许 Token、候选拒绝记录", "解释 LLM 输出如何被文法约束"),
            ("AST 与语义页面", "学生 AST、参考 AST、相似度、语义错误", "支持程序结构评分和基础语义检查"),
        ],
        widths=[1900, 4300, 3160],
        font_size=9.2,
    )
    add_figure(doc, assets["shot_workspace"], "图 5 综合工作台页面截图占位")
    add_figure(doc, assets["shot_parser"], "图 6 LL(1) 与 Parser 页面截图占位")
    add_figure(doc, assets["shot_constraint"], "图 7 约束生成页面截图占位")
    add_figure(doc, assets["shot_ast"], "图 8 AST 评分页面截图占位")
    add_body_paragraph(
        doc,
        "以上截图占位用于最终提交前替换为真实页面截图。建议截图时分别选择正确代码、缺少分号代码、LLM 约束生成拒绝非法候选案例以及 AST 运算符差异案例，这样能够同时覆盖系统正常路径、错误路径和 AI 增强路径。",
    )


def section_tests(doc: Document, assets):
    doc.add_heading("6、测试案例分析", level=1)
    doc.add_heading("6.1 系统完整功能测试", level=2)
    add_body_paragraph(
        doc,
        "为了验证系统功能完整性，项目提供了两类测试：一类是面向核心模块的单元测试，覆盖词法、文法、LL(1)、Parser、FEEDBACK Parser、自动修复、约束生成、AST 相似度和语义分析；另一类是 test_cases/manifest.json 中的综合测试清单，覆盖正确输入、词法错误、语法错误、二义性文法、LL(1) 冲突、反馈格式错误、语义错误和 AST 差异等场景。",
    )
    add_table(
        doc,
        ["测试类型", "数量", "执行结果"],
        [
            ("核心单元测试", "29", "全部通过"),
            ("综合测试清单", "15", "全部通过"),
        ],
        widths=[2500, 1500, 5360],
    )
    add_table(
        doc,
        ["类别", "代表输入", "预期结果"],
        [
            ("正确输入", "int x; x = 1 + 2 * 3; return x;", "Parser 接受，无语法错误"),
            ("词法错误", "int@ x; / float x = 3..14;", "识别非法字符或非法数字"),
            ("语法错误", "int x\\nreturn x;", "Parser 报告缺少分号，触发错误恢复"),
            ("二义性文法", "E -> E + E | E * E | id", "同一句子生成多棵语法树"),
            ("LL(1) 冲突", "表达式二义文法", "检测预测分析表冲突"),
            ("FEEDBACK 错误", "LEVEL: impossible", "结构化反馈 Parser 拒绝"),
            ("语义错误", "int x; int x; / y = 1;", "检测重定义或未声明引用"),
            ("AST 差异", "+ 与 * 的表达式差异", "相似度低于完全一致情况并高亮差异"),
        ],
        widths=[1800, 4200, 3360],
        font_size=9.1,
    )
    add_body_paragraph(
        doc,
        "从测试覆盖范围看，系统不仅验证了正常输入的接受路径，也验证了词法、语法、语义和结构化反馈中的错误路径。尤其是缺少分号、缺少操作数、括号不匹配等语法错误，能够触发 panic-mode 恢复并生成结构化错误对象，说明系统具备连续收集错误和面向教学解释的基础。",
    )

    doc.add_heading("6.2 LLM 约束生成对照实验", level=2)
    add_body_paragraph(
        doc,
        "为了验证文法约束生成的效果，项目使用 experiments/run_constraints.py 对无约束输出和约束输出进行对照。Mock 数据集共 30 条样例，样例中包含缺少分号、字段值非法、Markdown 包裹、多余解释文本、ERROR 字段缺失、字段名错误和数值越界等常见 LLM 结构化输出问题。评价指标为最终文本能否被 FEEDBACK Parser 成功解析。",
    )
    add_figure(doc, assets["bar_chart"], "图 9 LLM 约束生成合规率对照")
    add_table(
        doc,
        ["指标", "无约束输出", "文法约束生成"],
        [
            ("测试样例数", "30", "30"),
            ("Parser 合规率", "26.67%", "100%"),
            ("合规率提升", "-", "73.33%"),
            ("总拒绝候选数", "-", "1"),
            ("平均耗时", "约 0s", "约 0.0005s"),
        ],
        widths=[2600, 3300, 3460],
    )
    add_body_paragraph(
        doc,
        "实验结果表明，在结构化输出任务中，仅靠提示词要求模型“严格输出格式”并不可靠。无约束输出的错误经常出现在标点、字段值、字段名和多余文本上，这些错误对人类阅读影响不大，但对 Parser 来说会直接导致解析失败。文法约束生成通过在生成过程中持续计算允许 Token 集合，把许多错误提前拦截在生成阶段，因此最终合规率显著提升。",
    )
    add_callout(
        doc,
        "典型案例",
        "在“批改一个缺少分号的程序”样例中，无约束输出漏掉 COMMENT.TEXT 后的分号，导致 FEEDBACK Parser 失败；约束生成则在 TEXT 后只允许分号进入下一步，因此能够生成完整合法的 FEEDBACK，并在 ERRORS 中给出 line、type 和 msg 字段。",
    )


def section_summary(doc: Document):
    doc.add_heading("7、项目总结", level=1)
    doc.add_heading("7.1 完成情况", level=2)
    add_body_paragraph(
        doc,
        "本项目完成了实验要求中的主要任务。复用方面，系统整合了 DFA 词法分析、文法分类、语法树生成、最左/最右推导、句柄归约和 LLM 结构化批改基础能力；新增方面，实现了 LL(1) 分析表、预测分析、panic-mode 错误恢复、文法引导的 LLM 约束生成、教学型语法错误诊断、AST 相似度评分和基础语义分析接口。系统提供 Web 页面和测试脚本，能够完成从代码输入到结果展示的完整演示。",
    )
    add_table(
        doc,
        ["要求", "完成情况"],
        [
            ("模块复用与整合", "已完成，历史作业能力被整理到统一目录和统一 API 中"),
            ("三项新增能力", "已完成约束生成、教学诊断、AST 评分，并额外实现语义分析接口"),
            ("系统易用性与可视化", "已提供综合工作台和多个专项页面"),
            ("测试与实验", "单元测试 29/29，通过综合测试 15/15，完成约束生成对照实验"),
        ],
        widths=[3000, 6360],
    )

    doc.add_heading("7.2 创新点", level=2)
    add_body_paragraph(
        doc,
        "项目的第一个创新点是将 LL(1) 分析表用于 LLM 输出控制。系统不是在模型完整输出后才被动修复，而是在逐 Token 生成过程中主动约束候选集合，从而把编译原理中的预测分析算法应用到大模型结构化输出治理中。",
    )
    add_body_paragraph(
        doc,
        "第二个创新点是将 Parser 错误信息转化为教学型反馈。错误位置、期望 Token 和恢复动作均由确定性 Parser 给出，LLM 负责解释而不是猜测，这种分工提高了诊断的可靠性和可解释性。",
    )
    add_body_paragraph(
        doc,
        "第三个创新点是引入 AST 相似度评分。与字符串匹配相比，AST 比较更关注程序结构本身，能够更合理地区分命名差异、常量差异和运算结构差异，适合作为程序作业辅助评分依据。",
    )

    doc.add_heading("7.3 不足与改进", level=2)
    add_body_paragraph(
        doc,
        "当前系统仍存在一些限制。首先，Mini-C 文法覆盖范围有限，尚未支持函数定义、数组、复杂类型和更完整的控制流结构。其次，文法约束生成采用 API 级候选约束，并未直接控制模型底层 logits，因此与真正的解码级约束相比仍有差距。再次，语义分析目前只实现了变量重定义和未声明引用，后续可扩展类型检查、返回值检查、变量遮蔽、数组访问和控制流分析。最后，真实 LLM 实验会受到模型、网络和参数影响，后续可以增加更多真实 API 样本和人工评分维度，使结论更充分。",
    )

    doc.add_heading("7.4 心得体会", level=2)
    add_body_paragraph(
        doc,
        "通过本次实验，可以更清楚地看到编译原理各阶段之间的连续关系。词法分析提供 Token，文法分析提供结构规则，LL(1) 分析表决定 Parser 的动作，AST 提供更抽象的程序结构，语义分析在结构正确的基础上检查程序含义。这些内容如果只停留在公式和课堂推导中较为抽象，但当它们被组织成一条完整流水线后，每个阶段的作用都更加明确。",
    )
    add_body_paragraph(
        doc,
        "同时，本实验也说明传统编译技术与大语言模型并不是相互替代的关系。LLM 擅长生成自然语言解释和总结，但在结构化输出和精确定位方面并不稳定；Parser、文法和 AST 则能够提供确定性边界。将两者结合，可以让 LLM 的输出更可靠，也能让编译原理算法在教学系统中发挥更直接的价值。",
    )


def build():
    assets = {
        "architecture": ASSET_DIR / "architecture.png",
        "core_flow": ASSET_DIR / "core_flow.png",
        "constraint_flow": ASSET_DIR / "constraint_flow.png",
        "ast_flow": ASSET_DIR / "ast_flow.png",
        "bar_chart": ASSET_DIR / "bar_chart.png",
        "shot_workspace": ASSET_DIR / "shot_workspace.png",
        "shot_parser": ASSET_DIR / "shot_parser.png",
        "shot_constraint": ASSET_DIR / "shot_constraint.png",
        "shot_ast": ASSET_DIR / "shot_ast.png",
    }
    make_architecture(assets["architecture"])
    make_core_flow(assets["core_flow"])
    make_constraint_flow(assets["constraint_flow"])
    make_ast_flow(assets["ast_flow"])
    make_bar_chart(assets["bar_chart"])
    make_placeholder(
        assets["shot_workspace"],
        "综合工作台页面截图占位",
        "建议截图：输入一段正确或含语法错误的 Mini-C 代码，展示完整流水线状态、Token 数、Parser 错误、语义结果、LLM 批改和 AST 评分。",
    )
    make_placeholder(
        assets["shot_parser"],
        "LL(1) 与 Parser 页面截图占位",
        "建议截图：展示 FIRST/FOLLOW/SELECT、预测分析表、分析栈步骤以及 panic-mode 错误恢复信息。",
    )
    make_placeholder(
        assets["shot_constraint"],
        "约束生成页面截图占位",
        "建议截图：展示允许 Token 集合、LLM 候选 Token、非法候选拒绝原因和最终合法 FEEDBACK 输出。",
    )
    make_placeholder(
        assets["shot_ast"],
        "AST 评分页面截图占位",
        "建议截图：展示学生 AST、参考 AST、相似度分数、树编辑距离和高亮差异节点。",
    )

    doc = Document()
    apply_styles(doc)
    add_running_header_footer(doc)
    add_cover(doc)
    add_manual_toc(doc)
    section_project_overview(doc)
    section_design(doc, assets)
    section_reuse(doc)
    section_new_modules(doc, assets)
    section_pages(doc, assets)
    section_tests(doc, assets)
    section_summary(doc)
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
