"""生成《新闻事件智能解析系统》软件课程设计中期报告（docx）。

输出：
    docs/中期报告_2026-12-06.docx
    docs/assets/architecture.png（分层架构图，插入正文）
"""

import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

ROOT = r"D:\DSHworkspace\AINews"
DOCS = os.path.join(ROOT, "docs")
ASSETS = os.path.join(DOCS, "assets")
DOCX_PATH = os.path.join(DOCS, "中期报告_2026-12-06.docx")
FIG_PATH = os.path.join(ASSETS, "architecture.png")

SONG = "宋体"
HEI = "黑体"
KAI = "楷体"
YAHEI = "微软雅黑"


# ---------------------------------------------------------------- 图
def draw_architecture(path: str) -> None:
    W, H = 1800, 1020
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)

    def font(size, name="C:/Windows/Fonts/msyh.ttc"):
        return ImageFont.truetype(name, size)

    def box(x, y, w, h, text, fill, stroke, fsize=28, bold=False):
        d.rounded_rectangle([x, y, x + w, y + h], radius=14, fill=fill, outline=stroke, width=3)
        f = font(fsize)
        lines = text.split("\n")
        total = len(lines) * (fsize + 10)
        ty = y + (h - total) / 2
        for line in lines:
            tw = d.textlength(line, font=f)
            d.text((x + (w - tw) / 2, ty), line, font=f, fill="#1F2D3D")
            ty += fsize + 10

    def arrow(x1, y1, x2, y2, color="#5B8FF9"):
        d.line([x1, y1, x2, y2], fill=color, width=3)
        import math
        ang = math.atan2(y2 - y1, x2 - x1)
        L, spread = 14, 0.42
        for sign in (1, -1):
            d.line([x2, y2,
                    x2 - L * math.cos(ang - sign * spread),
                    y2 - L * math.sin(ang - sign * spread)], fill=color, width=3)

    d.text((40, 26), "图 4-1  系统分层架构", font=font(30), fill="#3A4A5A")

    # 第一层：浏览器
    box(120, 80, 1560, 130, "浏览器端（Chrome / Edge）\nVue 3 + Element Plus + ECharts 单页应用",
        "#E8F1FB", "#5B8FF9", 30)
    arrow(900, 210, 900, 258)

    # 第二层：Nginx
    box(120, 260, 1560, 110, "Nginx 1.31.8\n静态资源托管  ·  /api 反向代理  ·  gzip",
        "#EEF7E8", "#5CB85C", 28)
    arrow(900, 370, 900, 418)

    # 第三层：FastAPI
    d.rounded_rectangle([120, 420, 1680, 660], radius=16, fill="#FDF3E7", outline="#E8A33D", width=3)
    d.text((146, 434), "FastAPI 应用服务（Uvicorn，Python 3.11）", font=font(28), fill="#8A5A12")
    inner = [
        ("api 路由层\n参数校验 / 状态码", 150),
        ("service 业务层\n文档 / 抽取 / 时间线", 510),
        ("model 数据层\nSQLAlchemy ORM", 870),
        ("pipeline 流水线\nMinerU / 千问", 1230),
    ]
    for text, x in inner:
        box(x, 500, 330, 130, text, "white", "#E8A33D", 24)

    # 第四层：基础设施与外部服务
    bottoms = [
        ("MySQL 8.0.29\ndocuments / events", 120, 380, "#E8F1FB", "#5B8FF9"),
        ("Redis 5.0\nRQ 任务队列 + Worker", 520, 380, "#F3E8FB", "#9270CA"),
        ("MinerU 2.7.6\nPDF → Markdown（CUDA）", 920, 380, "#FDE8E8", "#D9534F"),
        ("通义千问 qwen-plus\n百炼 OpenAI 兼容接口", 1320, 360, "#E8F7F7", "#3AAFA9"),
    ]
    for text, x, w, fill, stroke in bottoms:
        box(x, 760, w, 150, text, fill, stroke, 24)
        arrow(900, 660, x + w / 2, 756, "#E8A33D")

    img.save(path)
    print("figure saved:", path)


# ---------------------------------------------------------------- docx 基础工具
def set_run_font(run, name=SONG, size=12, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)


def body(doc, text, indent=True, size=12, space_after=0, align=WD_ALIGN_PARAGRAPH.JUSTIFY, bold=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    if indent:
        pf.first_line_indent = Pt(size * 2)
    p.alignment = align
    run = p.add_run(text)
    set_run_font(run, SONG, size, bold)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(14 if level == 1 else 10)
    pf.space_after = Pt(8 if level == 1 else 6)
    pf.line_spacing = 1.3
    pf.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, HEI, 16 if level == 1 else 14, True)
    return p


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run(text)
    set_run_font(run, HEI, 10.5, False, (0x44, 0x44, 0x44))
    return p


def shade(cell, hex_fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def add_table(doc, headers, rows, widths_cm, size=10.5, header_fill="DCE6F1"):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(h)
        set_run_font(run, HEI, size, True)
        shade(hdr[i], header_fill)

    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.15
            if i == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(str(val))
            set_run_font(run, SONG, size, False)

    for row in table.rows:
        for i, w in enumerate(widths_cm):
            row.cells[i].width = Cm(w)
    # 表头跨页重复
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)
    return table


def add_page_number_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    set_run_font(run, SONG, 9)


# ---------------------------------------------------------------- 正文
def build() -> None:
    os.makedirs(ASSETS, exist_ok=True)
    draw_architecture(FIG_PATH)

    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.8)
    section.right_margin = Cm(2.6)
    add_page_number_footer(section)

    # 默认样式
    style = doc.styles["Normal"]
    style.font.name = SONG
    style.font.size = Pt(12)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

    # ---------------- 封面
    for _ in range(3):
        doc.add_paragraph()
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.paragraph_format.space_after = Pt(6)
    set_run_font(t.add_run("新闻事件智能解析系统"), HEI, 26, True)

    s = doc.add_paragraph()
    s.alignment = WD_ALIGN_PARAGRAPH.CENTER
    s.paragraph_format.space_after = Pt(4)
    set_run_font(s.add_run("软件课程设计 · 中期报告"), HEI, 18, False)

    s2 = doc.add_paragraph()
    s2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    s2.paragraph_format.space_after = Pt(40)
    set_run_font(s2.add_run("（B/S 架构 · MinerU 文档解析 · Prompt 驱动大模型）"), KAI, 12, False)

    info = doc.add_table(rows=0, cols=2)
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    info.autofit = False
    rows = [
        ("项目名称", "新闻事件智能解析系统（AINews）"),
        ("课程名称", "软件课程设计"),
        ("班级", "电信 2401 班"),
        ("小组成员", "学生一　学生二　学生三　学生四"),
        ("指导教师", "×××"),
        ("提交日期", "2026 年 12 月 11 日"),
    ]
    for k, v in rows:
        cells = info.add_row().cells
        cells[0].width = Cm(4.2)
        cells[1].width = Cm(9.6)
        p0 = cells[0].paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p0.add_run(k), HEI, 12, True)
        p1 = cells[1].paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(p1.add_run(v), SONG, 12)

    doc.add_page_break()

    # ---------------- 一、项目背景
    heading(doc, "一、项目背景")
    body(doc, "新闻是典型的非结构化长文本。一篇深度报道往往包含多个事件、多个主体、跨越数周的时间线；"
              "当需要回顾某一主题的来龙去脉时，人工通读数十篇 PDF 报道、手工摘录时间节点，既耗时又容易遗漏。"
              "如何把“一堆 PDF”自动变成“一条可读的事件时间线 + 一份结构化分析报告”，是本项目要解决的问题。")
    body(doc, "这一目标在今天具备了技术可行性。一方面，以 MinerU 为代表的开源文档解析工具，能够把 PDF 中的版面、"
              "标题层级、表格与公式还原为结构化 Markdown；另一方面，以大语言模型为核心的信息抽取范式，"
              "可以只通过提示词（Prompt）约定输出范式，就能从长文本中抽取事件，不需要标注数据、不需要训练模型。"
              "把这两者与 Web 系统结合，就能构成一条“上传—解析—抽取—可视化—导出”的完整链路。")
    body(doc, "课程设计的要求正是这条链路：设计一套 B/S 架构系统，用户上传新闻 PDF 后，基于 MinerU 与 Prompt 驱动的"
              "大语言模型按设定范式分析文本，生成时间线摘要与事件分析报告，并实现可视化展示。本项目在此基础上加了两条"
              "自己的原则：一是可溯源，每条事件都必须能指回原文片段；二是可维护，后端分层、结构变更走迁移脚本、密钥不落仓库。")

    # ---------------- 二、需求分析
    heading(doc, "二、需求分析")
    heading(doc, "2.1 功能需求", 2)
    body(doc, "依据任务书，系统需要覆盖“上传—查询—任务—时间线—报告—存储”六个环节。表 2-1 把任务书条目整理为"
              "可验收的功能点，并标注了当前实现状态。")
    add_table(
        doc,
        ["编号", "功能需求", "验收口径", "状态"],
        [
            ["F1", "五区布局", "上传区、查询区、任务列表区、时间线区、报告预览区均可见可操作", "部分"],
            ["F2", "多文件上传", "一次可选择不少于 3 个 PDF 并各自独立处理", "未实现"],
            ["F3", "查询事件", "在已解析文档范围内输入问题，返回相关事件", "未实现"],
            ["F4", "任务列表", "展示查询内容、事件数、事件名称、查询时间、任务状态", "未实现"],
            ["F5", "时间线摘要", "按时间顺序展示节点，并给出成段的摘要", "部分"],
            ["F6", "报告编辑与预览", "编辑后保存，预览区实时同步", "未实现"],
            ["F7", "报告下载", "生成的报告可导出为 DOC/DOCX", "未实现"],
            ["F8", "数据库存储", "解析结果、事件、报告、用户数据可正常读写", "已完成"],
            ["S1", "管理员功能", "查看全部用户及其任务、时间线、报告", "未实现"],
            ["S2", "时间线交互", "点击节点展示事件详情与原文依据", "已完成"],
            ["S3", "结构化报告", "报告具备清晰的标题层级与编号", "部分"],
            ["S4", "趋势预测", "报告包含对事件后续发展的分析", "未实现"],
        ],
        [1.6, 3.4, 8.2, 2.0],
    )
    caption(doc, "表 2-1  功能需求与实现状态")

    body(doc, "其中 F5 的“摘要”与 F7 的“DOC 下载”是当前差距最明显的两项：系统已经能按时间排序并导出 Markdown，"
              "但还没有生成成段的摘要文字，也没有做 docx 导出。F2、F3、F4、F6 属于尚未动工的部分，"
              "它们共同指向一个缺失的中间层——以“一次查询”为单位、带状态机的分析任务。")

    heading(doc, "2.2 非功能需求", 2)
    body(doc, "性能方面，24 页 PDF 的解析在 GPU 上实测约 75 秒，加上大模型抽取，端到端应控制在 3 分钟以内；"
              "由于解析是耗时操作，接口必须立即返回 202 并把任务交给后台，前端通过轮询获得状态。")
    body(doc, "可靠性方面，解析失败必须落到 failed 状态并记录错误信息，允许用户重试；worker 进程意外退出时，"
              "不能留下永久停在 parsing 的“僵尸文档”。可维护性方面，后端按 api / service / model / pipeline / worker 分层，"
              "表结构变更必须写迁移脚本，密钥只存本机 .env。")
    body(doc, "资源方面受本机条件约束：可用内存约 3 GB、显存 8 GB，因此 MinerU 只启用 GPU 模式，解析并发固定为 1，"
              "避免两个任务同时加载模型导致显存溢出。")

    # ---------------- 三、实施方案论证
    heading(doc, "三、实施方案论证")
    heading(doc, "3.1 总体技术路线", 2)
    body(doc, "系统采用前后端分离的 B/S 三层结构：浏览器端为 Vue 3 单页应用；应用服务层为 FastAPI，负责鉴权、上传、"
              "任务编排与查询；数据层为 MySQL 8 与 Redis。文档解析与大模型抽取属于耗时操作，放在独立的 Worker 进程中，"
              "通过 Redis 队列解耦，避免阻塞 HTTP 请求。")

    heading(doc, "3.2 关键选型论证", 2)
    body(doc, "表 3-1 列出主要技术选择与取舍理由。选型的第一原则是“不与课程约束对抗”：MinerU 与千问 SDK 都只提供 Python 接口，"
              "因此后端直接选 Python，避免为了用 Java 而额外搭一层跨语言服务。")
    add_table(
        doc,
        ["环节", "选择", "主要备选", "取舍理由"],
        [
            ["后端框架", "FastAPI", "Spring Boot", "MinerU 与千问 SDK 均为 Python，单语言可省掉跨进程通信与两套运行环境"],
            ["文档解析", "MinerU 2.7.6", "PyMuPDF + 规则切分", "MinerU 保留版面、标题层级、表格与公式；规则解析会丢掉结构，时间线与溯源都无从谈起"],
            ["大模型", "qwen-plus（百炼）", "本地部署 7B 模型", "接口即用、JSON 模式稳定、学生认证有 300 元额度，无需显卡做推理"],
            ["异步队列", "Redis + RQ", "线程池 / Celery", "RQ 轻量、与 FastAPI 同栈；独立 worker 进程崩溃不影响 API，重启不丢任务"],
            ["数据库", "MySQL 8.0", "SQLite", "课程要求数据库服务器；并发写入与 JSON 字段更贴合真实部署"],
            ["前端", "Vue 3 + Element Plus", "React + Ant Design", "组件生态与中文文档完整，时间线与表格可快速搭出"],
            ["图表", "ECharts", "D3 / Chart.js", "散点时间轴与提示框开箱即用，交互成本低"],
        ],
        [2.2, 3.4, 3.6, 6.0],
    )
    caption(doc, "表 3-1  关键技术选型对比")

    heading(doc, "3.3 关键设计决策（基于实测）", 2)
    body(doc, "方案论证不能停留在纸面。项目在动手前先做了两组小实验，结论直接改变了实现方式。")
    body(doc, "第一，证据片段不能用严格字符串匹配。让模型返回“支撑该事件的原文片段”后，逐字比对原文，3 条事件 0 条命中——"
              "模型会自动补句号、调整空白。改为去掉空白与标点、统一小写后再做包含判断，命中率变为 3/3。"
              "因此抽取服务在入库前先做归一化匹配，匹配失败时降低置信度而不是丢弃事件，这样既不丢信息，也守住了溯源底线。")
    body(doc, "第二，重要度必须给判据。首轮实验里 3 条事件的 importance 全部填 1，导致时间线与报告排序没有区分度。"
              "在提示词中补充“1=常规通报、3=区域性影响、5=全国性重大政策”这类具体刻度后，模型才开始区分事件权重。")
    body(doc, "第三，抽取必须走 JSON 模式。实测 qwen-plus 支持 response_format=json_object，配合“缺失字段填 null、"
              "不得编造”的系统提示，返回内容可直接 json.loads；再叠加一次解析失败自动重试，避免个别块拖垮整篇文档。")
    body(doc, "第四，MinerU 用子进程调用而不是进程内 import。解析崩溃不会带崩 API 进程，两套依赖（Web 与解析）也能各自独立升级。")

    heading(doc, "3.4 可行性分析", 2)
    body(doc, "技术上，链路各环节均已单独验证：MinerU 24 页 PDF 解析 75.5 秒产出 15,844 字节 Markdown 与 35 张图；"
              "千问单次抽取约 16 秒、消耗约 1000 token；数据库读写与时间线聚合正常。经济上，单篇成本约 0.02–0.05 元，"
              "学生认证额度足以支撑开发与演示。进度上，主链路已在一个编码阶段内完成，剩余功能属于在既有骨架上扩展，风险可控。")

    # ---------------- 四、系统架构
    heading(doc, "四、系统架构")
    heading(doc, "4.1 分层结构", 2)
    body(doc, "系统分为浏览器端、反向代理层、应用服务层、基础设施层四部分，如图 4-1 所示。",
         indent=True)
    doc.add_picture(FIG_PATH, width=Cm(15.4))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "图 4-1  系统分层架构")

    body(doc, "浏览器端只负责界面与交互，不承担业务逻辑；Nginx 负责托管前端构建产物，并把 /api 前缀的请求反向代理到 "
              "Uvicorn；应用服务层内部再分四层：api 层只做参数校验与状态码，service 层实现业务规则，model 层只描述表结构，"
              "pipeline 层封装 MinerU 与千问调用；基础设施层提供关系库、队列与外部模型服务。")

    heading(doc, "4.2 数据流", 2)
    body(doc, "一次完整的处理包含六步：① 用户上传 PDF，文件落盘、数据库写入 documents 记录，状态为 uploaded；"
              "② 用户触发解析，接口立即返回 202，并把任务投递到 Redis 队列；"
              "③ Worker 取出任务，调用 MinerU 生成 Markdown，状态依次变为 parsing、parsed；"
              "④ 用户触发抽取，Worker 把 Markdown 按版面切块，逐块调用千问，按范式得到事件；"
              "⑤ 事件经归一化证据校验后写入 events 表，状态变为 extracted；"
              "⑥ 前端从 /api/timeline 取按时间升序的事件，渲染时间线并支持导出报告。")
    body(doc, "之所以把②④拆成两个独立动作而不是“上传即全自动”，是为了让每一步都可单独重试：解析失败只重跑解析，"
              "抽取失败只重跑抽取，已经花掉的 GPU 时间或模型费用不会被重复消耗。")

    heading(doc, "4.3 数据模型", 2)
    body(doc, "当前使用两张核心表，字段设计围绕“可溯源”展开：events 表保存事件本身，同时保存来源文档、时间精度、"
              "证据片段与置信度，使前端能在不看原文的情况下判断这条事件是否可信。")
    add_table(
        doc,
        ["表名", "主要字段", "说明"],
        [
            ["documents", "id、filename、stored_path、status、markdown_path、page_count、error_message、created_at",
             "一份上传文件一条记录；status 用字符串常量而非 ENUM，新增状态不必改表"],
            ["events", "id、document_id、title、summary、event_time、time_precision、location、actors、category、importance、evidence、confidence",
             "从文档抽出的事件；document_id 外键级联删除；event_time 建索引供时间线排序"],
            ["schema_migrations", "version、applied_at", "迁移版本记录，避免重复执行"],
        ],
        [3.0, 8.2, 4.3],
    )
    caption(doc, "表 4-1  数据模型说明")

    heading(doc, "4.4 接口设计", 2)
    body(doc, "接口遵循 REST 风格，统一返回 JSON；耗时动作返回 202 与当前状态，由前端轮询。")
    add_table(
        doc,
        ["方法", "路径", "说明"],
        [
            ["GET", "/api/health", "健康检查，返回数据库连通状态"],
            ["POST", "/api/documents", "上传 PDF（multipart），返回文档 id"],
            ["GET", "/api/documents", "文档列表，含状态与产物可用性"],
            ["GET", "/api/documents/{id}", "文档详情"],
            ["POST", "/api/documents/{id}/parse", "触发 MinerU 解析，202 入队"],
            ["POST", "/api/documents/{id}/extract", "触发事件抽取，202 入队"],
            ["GET", "/api/documents/{id}/events", "该文档抽出的事件列表"],
            ["GET", "/api/timeline", "全量时间线（可按日期、类别过滤）"],
            ["GET", "/api/timeline/report", "导出 Markdown 报告"],
        ],
        [1.6, 6.4, 7.5],
    )
    caption(doc, "表 4-2  主要接口")

    heading(doc, "4.5 运行与部署", 2)
    body(doc, "开发期用四个终端分别运行：数据库与缓存、后端 API、异步 Worker、前端开发服务器。生产部署时，"
              "前端构建产物由 Nginx 托管，API 与 Worker 以独立进程常驻，数据库与 Redis 作为本地服务。"
              "运行环境（Python、Node、MySQL、Redis、Nginx、MinerU 与模型）统一放在仓库的 env 目录，"
              "以绿色版方式安装，不写系统 PATH、不注册系统服务，整个项目目录可整体复制到另一台机器。")

    # ---------------- 五、任务分工
    heading(doc, "五、任务分工")
    body(doc, "小组共 4 人，按“后端主链路 / 模型与算法 / 前端可视化 / 工程与文档”四条线划分，"
              "每条线有明确的产出物，接口形状在编码前统一约定，避免互相等待。")
    add_table(
        doc,
        ["成员", "角色", "负责模块", "具体工作"],
        [
            ["学生一", "后端主链路", "app/api、app/model、app/worker",
             "后端骨架与健康检查；documents/events 表设计；上传接口；MinerU 子进程封装；RQ 队列与状态轮询；worker 启动对账"],
            ["学生二", "模型与算法", "app/pipeline/extract.py、app/service/extraction_service.py、timeline_service.py",
             "事件抽取提示词与 JSON 范式；证据归一化校验；时间精度与相对时间归一化；时间线聚合与报告文本生成"],
            ["学生三", "前端与可视化", "web/",
             "Vite + Vue3 工程搭建；上传区、文档列表、状态轮询；事件详情抽屉；ECharts 时间轴；导出按钮与前端构建"],
            ["学生四", "工程与文档", "env/、migrations/、tools/、docs/",
             "运行环境搭建与迁移；数据库迁移机制；安装与启停脚本；接口联调；测试与文档撰写；演示脚本"],
        ],
        [1.8, 2.4, 5.0, 6.3],
    )
    caption(doc, "表 5-1  任务分工")
    body(doc, "分工遵循“一条线一个人负责到底”的原则：同一个模块的接口、实现与自测由同一人完成，减少交接成本；"
              "跨线问题在每日联调时集中处理。指导教师在方案论证与阶段验收环节给出意见。")

    # ---------------- 六、进度安排
    heading(doc, "六、进度安排")
    body(doc, "按课程进度表推进，前松后紧，把不可控的环节（环境、模型、解析）放在最前面，把可增量交付的界面与文档放在后面。")
    add_table(
        doc,
        ["阶段", "时间", "主要工作", "状态"],
        [
            ["第 7 周", "9 月下旬", "集中讲座、分组名单提交", "已完成"],
            ["第 8–10 周", "10 月", "查阅资料、方案论证、技术预研", "已完成"],
            ["第 11 周", "11.16–11.22", "环境搭建（Python/Node/MySQL/Redis/Nginx/MinerU）、大模型接口验证", "已完成"],
            ["第 12 周", "11.23–11.29", "主链路编码：骨架、建表、上传、解析、异步、抽取、前端、时间线", "已完成"],
            ["第 13 周", "11.30–12.6", "联调与缺陷修复，代码推送远端仓库", "已完成"],
            ["第 14 周", "12.7–12.13", "中期报告撰写与提交", "进行中"],
            ["第 15 周", "12.14–12.20", "补齐查询事件区与分析任务列表（F3、F4）", "计划"],
            ["第 16 周", "12.21–12.27", "多文件上传（F2）、时间线摘要生成（F5）", "计划"],
            ["第 17 周", "12.28–1.3", "报告编辑预览（F6）与 DOCX 导出（F7）", "计划"],
            ["第 18 周", "1.4–1.10", "自动化测试、性能优化、功能冻结", "计划"],
            ["第 19 周", "1.11–1.15", "现场验收与演示", "计划"],
            ["第 20 周", "1.18–1.22", "课程设计报告、用户说明书、源码提交", "计划"],
        ],
        [2.2, 2.8, 8.2, 2.3],
    )
    caption(doc, "表 6-1  进度安排")

    # ---------------- 七、已完成工作
    heading(doc, "七、已完成工作与阶段成果")
    body(doc, "截至本报告提交，主链路已经打通并通过端到端验证，表 7-1 为主要成果。")
    add_table(
        doc,
        ["类别", "成果", "验证方式"],
        [
            ["运行环境", "Python 3.11.8 / Node 22.23.5 / MySQL 8.0.29 / Redis 5.0.14.1 / Nginx 1.31.8 / MinerU 2.7.6 + CUDA",
             "自检脚本逐项输出版本与端口状态"],
            ["文档解析", "MinerU 封装为子进程调用，24 页中文 PDF 解析 75.5 秒，产出 15,844 字节 Markdown 与 35 张图片",
             "命令行与接口两处分别验证"],
            ["事件抽取", "qwen-plus + JSON 模式，按 12 字段范式抽取；证据归一化校验；单次约 16 秒、约 1000 token",
             "真实新闻文本抽取 3 条事件，证据全部命中"],
            ["数据存储", "documents / events / schema_migrations 三表，外键级联、时间字段索引、迁移脚本",
             "建表、写入、查询与迁移均实测"],
            ["异步机制", "Redis + RQ 队列，单 worker 串行；状态机 uploaded→parsing→parsed→extracting→extracted；失败落 failed",
             "真实文件 36 秒转 parsed；伪造文件落 failed 并记录错误"],
            ["前端界面", "Vue3 + Element Plus：上传、列表、状态轮询、事件抽屉、ECharts 时间轴、Markdown 导出",
             "构建通过，开发代理联调正常"],
            ["工程规范", "代码分层、迁移机制、密钥不入库、可复现安装脚本、环境与数据目录已加入 .gitignore",
             "仓库检查与代码评审"],
        ],
        [2.4, 8.8, 4.3],
    )
    caption(doc, "表 7-1  阶段成果")

    # ---------------- 八、问题与风险
    heading(doc, "八、存在的问题与风险")
    body(doc, "当前主要问题是“主链路完备、外围功能缺失”：任务书 8 条基本要求中，1 条完成、2 条部分完成、5 条未做。"
              "这不是技术障碍，而是时间投入问题，剩余工作均可在既有骨架上扩展。")
    add_table(
        doc,
        ["问题 / 风险", "影响", "应对措施"],
        [
            ["查询事件区与任务列表未实现", "无法按问题检索事件，任务书 F3、F4 缺失", "新增 analysis_tasks 表，以“一次查询”为单位建任务状态机，两周内完成"],
            ["仅支持单文件上传", "不满足“≥3 个文件同时上传”", "上传接口改为多文件，前端用 el-upload 多选，逐个建记录并各自入队"],
            ["报告只能导出 Markdown", "不满足 DOC 下载要求", "引入 python-docx，按模板把结构化报告渲染为 docx，再提供下载"],
            ["无自动化测试", "回归成本高，改动容易踩坏旧功能", "补 pytest 冒烟：健康检查、上传、解析状态流转、时间线查询"],
            ["依赖清单未在干净环境验证", "换机部署可能失败", "用全新虚拟环境按 requirements.txt 重装一次并跑冒烟"],
            ["重复上传无去重", "同文件产生多条记录", "按文件哈希去重，重复时直接复用已有解析结果"],
            ["可用内存仅约 3 GB", "并发解析会显存溢出", "解析并发固定为 1，队列串行；必要时限制单文件页数"],
        ],
        [3.8, 4.4, 7.3],
    )
    caption(doc, "表 8-1  问题与风险登记")

    # ---------------- 九、下一步
    heading(doc, "九、下一步计划")
    body(doc, "第 15–17 周集中补齐任务书的基本要求，顺序按“依赖关系”而非“实现难度”排列："
              "先做查询任务（它同时带来 F3 与 F4，并决定报告的数据来源），再做多文件上传（纯接口改造，风险最低），"
              "然后做报告编辑与 DOCX 导出（依赖报告数据，放最后）。第 18 周做测试与性能优化并冻结功能，"
              "第 19 周准备现场演示，第 20 周完成报告与说明书。")
    body(doc, "演示方案已初步确定：预置两份已解析文档作为兜底，现场再上传一份小体积 PDF，依次展示上传、解析进度、"
              "事件抽取、时间线交互与报告导出，全程控制在 5 分钟以内。")

    # ---------------- 十、参考资料
    heading(doc, "十、参考资料")
    refs = [
        "[1] OpenDataLab. MinerU: 高质量文档解析工具[EB/OL]. https://github.com/opendatalab/MinerU.",
        "[2] 阿里云. 百炼大模型服务平台 · OpenAI 兼容接口文档[EB/OL]. https://help.aliyun.com/zh/model-studio/.",
        "[3] FastAPI Documentation[EB/OL]. https://fastapi.tiangolo.com/.",
        "[4] SQLAlchemy 2.0 Documentation[EB/OL]. https://docs.sqlalchemy.org/.",
        "[5] Vue.js 官方文档[EB/OL]. https://cn.vuejs.org/.",
        "[6] Apache ECharts 官方文档[EB/OL]. https://echarts.apache.org/zh/.",
        "[7] RQ (Redis Queue) Documentation[EB/OL]. https://python-rq.org/.",
        "[8] 王邦. 2026 年秋季电信 2401 班软件课程设计[Z]. 华中科技大学, 2026.",
    ]
    for r in refs:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.left_indent = Pt(0)
        set_run_font(p.add_run(r), SONG, 10.5)

    doc.save(DOCX_PATH)
    print("docx saved:", DOCX_PATH)


def verify() -> None:
    doc = Document(DOCX_PATH)
    text = "\n".join(p.text for p in doc.paragraphs)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                text += cell.text
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    print(f"段落数={len(doc.paragraphs)}  表格数={len(doc.tables)}  图片数={len(doc.inline_shapes)}")
    print(f"汉字数={cjk}  总字符={len(text)}")
    heads = [p.text for p in doc.paragraphs if p.text.startswith(("一、", "二、", "三、", "四、", "五、", "六、", "七、", "八、", "九、", "十、"))]
    print("章节:", heads)
    assert cjk > 1500, "字数不足 1500"
    print("字数校验通过（>=1500 汉字）")


if __name__ == "__main__":
    build()
    verify()
