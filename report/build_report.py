"""Build the course report from the saved results and a local answer sheet."""

from __future__ import annotations

import argparse
import csv
import re
from collections import defaultdict
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from statistics import mean

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from docx.table import _Cell
from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = Path(__file__).resolve().parent
TEMPLATE = REPORT_DIR / "图像处理与计算机视觉课程专用答题纸(1).docx"
OUT = REPORT_DIR / "课程设计报告_初稿.docx"
BODY_WIDTH = Cm(14.66)
TITLE = "深圳夜间道路低照度图像增强程序"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def shade(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = "w:" + edge
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "5")
        element.set(qn("w:color"), "B7B7B7")


def set_run_font(run, east_asia: str = "宋体", latin: str = "Times New Roman",
                 size: float = 12, bold: bool = False) -> None:
    run.font.name = latin
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east_asia)
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), latin)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), latin)
    run.font.size = Pt(size)
    run.bold = bold


def format_paragraph(p, first_indent: bool = True, alignment=None,
                     before: float = 0, after: float = 0) -> None:
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if first_indent:
        p._p.get_or_add_pPr().get_or_add_ind().set(qn("w:firstLineChars"), "200")
    if alignment is not None:
        p.alignment = alignment


def add_text(doc, text: str, *, indent=True, bold_lead: str | None = None):
    p = doc.add_paragraph(style="Report Body")
    format_paragraph(p, indent, after=2)
    if bold_lead and text.startswith(bold_lead):
        r = p.add_run(bold_lead)
        set_run_font(r, bold=True)
        r = p.add_run(text[len(bold_lead):])
        set_run_font(r)
    else:
        r = p.add_run(text)
        set_run_font(r)
    return p


def add_heading(doc, text: str, level: int = 1):
    p = doc.add_paragraph()
    p.style = f"Heading {level}"
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(7 if level == 1 else 4)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run(text)
    set_run_font(r, east_asia="黑体", size=14 if level == 1 else 12, bold=True)
    r.font.color.rgb = RGBColor(0, 0, 0)
    return p


def add_caption(doc, text: str, *, table=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = table
    p.paragraph_format.keep_together = True
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    set_run_font(r, size=9)
    return p


def add_figure(doc, path: Path, caption: str, width: float = 5.75):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(0)
    source = str(path)
    if path.suffix.lower() in {".jpg", ".jpeg"}:
        # Encode the display copy without camera metadata that Word cannot parse.
        source = BytesIO()
        with Image.open(path) as image:
            preview = ImageOps.exif_transpose(image).convert("RGB")
            preview.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
            preview.save(source, "JPEG", quality=95)
        source.seek(0)
    p.add_run().add_picture(source, width=min(Inches(width), BODY_WIDTH))
    add_caption(doc, caption)


def add_table(doc, headers: list[str], rows: list[list[str]], widths: list[float] | None = None,
              font_size: float = 9, *, align_prose=False):
    table = doc.add_table(rows=1, cols=len(headers))
    table.autofit = False
    if widths:
        scale = min(1, BODY_WIDTH / Inches(sum(widths)))
        widths = [Inches(w * scale) for w in widths]
        for column, width in zip(table.columns, widths, strict=True):
            column.width = width
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    set_cell_borders(table)
    for idx, title in enumerate(headers):
        cell = table.rows[0].cells[idx]
        cell.text = title
        shade(cell, "D9EAF2")
    for row in rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row):
            cells[idx].text = value
    for row_idx, row in enumerate(table.rows):
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for col_idx, cell in enumerate(row.cells):
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if widths:
                cell.width = widths[col_idx]
            for p in cell.paragraphs:
                p.alignment = (
                    WD_ALIGN_PARAGRAPH.LEFT if align_prose and row_idx and col_idx
                    else WD_ALIGN_PARAGRAPH.CENTER
                )
                p.paragraph_format.first_line_indent = Pt(0)
                p.paragraph_format.line_spacing = 1.05
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                text = p.text
                p.clear()
                for part in re.split(r"(【待填】)", text):
                    run = p.add_run(part)
                    set_run_font(run, size=font_size, bold=(row_idx == 0))
                    if part == "【待填】":
                        mark_placeholder(run)
    return table


def add_page_break(doc):
    doc.add_page_break()


def mark_placeholder(run) -> None:
    run.font.highlight_color = WD_COLOR_INDEX.YELLOW


def fill_cover(doc):
    if not doc.tables:
        raise ValueError("答题纸未包含预期封面表格")
    table = doc.tables[0]
    values = {"题目：": TITLE, "学号": "【待填】", "姓名": "【待填】",
              "专业年级": "【待填】", "主讲教师": "【待填】"}
    filled = set()
    for row in table.rows:
        # row.cells repeats merged grid cells; only physical neighbors are slots.
        cells = [_Cell(tc, table) for tc in row._tr.tc_lst]
        for cell, target in zip(cells, cells[1:]):
            label = "".join(cell.text.split())
            if label not in values:
                continue
            if target.text.strip():
                raise ValueError(f"答题纸的 {label} 栏并非空白")
            p = target.paragraphs[0]
            run = p.add_run(values[label])
            mark_style = p._p.pPr.find(qn("w:rPr")) if p._p.pPr is not None else None
            if mark_style is not None:
                run._r.insert(0, deepcopy(mark_style))
            if label != "题目：":
                mark_placeholder(run)
            filled.add(label)
    if filled != values.keys():
        raise ValueError(f"答题纸缺少字段：{values.keys() - filled}")


def style_document(doc):
    style = doc.styles.add_style("Report Body", WD_STYLE_TYPE.PARAGRAPH)
    style.font.name = "Times New Roman"
    style._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    style.font.size = Pt(12)
    for name in ("Heading 1", "Heading 2"):
        if name not in doc.styles:
            doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
        style.font.color.rgb = RGBColor(0, 0, 0)


def add_flow(doc):
    table = doc.add_table(rows=1, cols=7)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    stages = ("输入", "→", "预处理", "→", "增强", "→", "评估／展示")
    for i, (stage, cell, column) in enumerate(zip(stages, table.rows[0].cells, table.columns)):
        cell.width = column.width = Cm(2.75 if i % 2 == 0 else 0.65)
        if i % 2 == 0:
            shade(cell, "E7EFF3")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        set_run_font(p.add_run(stage), east_asia="黑体", size=11)
    add_caption(doc, "图 1 夜间道路低照度图像增强程序流程")


def read_text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8-sig")


def collect_data():
    summary = read_csv(ROOT / "results/d2/lol_metrics_summary.csv")
    per_image = read_csv(ROOT / "results/d2/lol_metrics_per_image.csv")
    niqe = read_csv(ROOT / "results/d3/niqe_summary.csv")
    niqe_per_image = read_csv(ROOT / "results/d3/niqe_per_image.csv")
    timings = read_csv(ROOT / "results/d2/timings_per_image.csv")
    road_sources = read_csv(ROOT / "data/night_road/sources.csv")
    shenzhen_sources = read_csv(ROOT / "data/shenzhen/sources.csv")
    metrics_md = read_text("results/d3/metrics_table.md")
    methods = {
        "zero_dcepp": "Zero-DCE++",
        "sci": "SCI",
        "clahe": "CLAHE",
        "gamma": "Gamma",
    }
    niqe_map = {(r["dataset"], r["method"]): r for r in niqe}
    for (dataset, method), row in niqe_map.items():
        values = [float(r["niqe"]) for r in niqe_per_image
                  if r["dataset"] == dataset and r["method"] == method]
        if len(values) != int(row["n"]) or abs(mean(values) - float(row["niqe_mean"])) > 1e-7:
            raise ValueError(f"逐图 NIQE 与汇总不一致：{dataset} {method}")
    grouped_timings = defaultdict(list)
    for row in timings:
        grouped_timings[row["dataset"], row["method"], row["device"]].append(
            float(row["elapsed_ms"])
        )
    for row in summary:
        paired = [r for r in per_image if r["method"] == row["method"]]
        if len(paired) != int(row["n"]) or any(
            abs(mean(float(r[field]) for r in paired) - float(row[f"{field}_mean"])) > 1e-6
            for field in ("psnr_db", "ssim")
        ):
            raise ValueError(f"逐图配对评分与汇总不一致：{row['method']}")
        for data in ("lol", "night"):
            for device in ("cuda", "cpu"):
                values = grouped_timings[data, row["method"], device]
                field = f"{data}_{device}"
                if len(values) != int(row[f"{field}_n"]) or (
                    values and abs(mean(values) - float(row[f"{field}_ms_mean"])) > 1e-6
                ):
                    raise ValueError(f"逐图测速与汇总不一致：{row['method']} {field}")
    niqe_means = {key: f'{float(row["niqe_mean"]):.4f}' for key, row in niqe_map.items()}
    metric_rows = []
    for row in summary:
        method = row["method"]
        label = methods[method]
        gpu = row["lol_cuda_ms_mean"]
        cpu = row["lol_cpu_ms_mean"]
        metric_rows.append([
            label,
            f'{float(row["psnr_db_mean"]):.4f}',
            f'{float(row["ssim_mean"]):.5f}',
            niqe_means["lol", method],
            niqe_means["night", method],
            f"{float(gpu):.3f}" if gpu else "未测",
            f"{float(cpu):.3f}" if cpu else "未测",
        ])
    md_rows = {}
    md_best = set()
    for line in metrics_md.splitlines():
        if line.startswith("|"):
            label, *values = (part.strip() for part in line.strip("|").split("|"))
            if label in methods.values():
                md_rows[label] = [v.strip("*").replace("—", "未测") for v in values]
                md_best.update((label, i) for i, v in enumerate(values, 1) if v.startswith("**"))
    if {label: values for label, *values in metric_rows} != md_rows:
        raise ValueError("D3 Markdown 总表与 CSV 汇总不一致")
    best = set()
    for col in range(1, 7):
        values = {r[0]: float(r[col]) for r in metric_rows if r[col] != "未测"}
        optimum = (max if col < 3 else min)(values.values())
        best.update((label, col) for label, value in values.items() if value == optimum)
    if best != md_best:
        raise ValueError("D3 Markdown 的最优值标记与 CSV 汇总不一致")
    return summary, niqe_map, niqe_means, road_sources, shenzhen_sources, metric_rows, best


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, default=TEMPLATE, help="path to the course answer sheet")
    args = parser.parse_args()

    (summary, niqe, niqe_means, road_sources, shenzhen_sources,
     metric_rows, best_cells) = collect_data()
    rows = {r[0]: r[1:] for r in metric_rows}
    times = {r["method"]: r for r in summary}
    lol_count = int(summary[0]["n"])
    night_count = int(niqe["night", "input"]["n"])
    resolution = summary[0]["lol_resolutions"].replace("x", "×")
    roads = {r["local_path"]: r for r in road_sources}
    displayed_roads = [roads[f"images/road_{n:03}.jpg"] for n in (1, 2, 3)]
    video = roads["videos/road_001.webm"]
    pingshan = shenzhen_sources[0]
    shenzhen_image = ROOT / "data/shenzhen" / pingshan["local_path"]
    d2_road = read_text("docs/d2_night_samples.md")
    frames, video_size, fps = re.search(
        r"可解码 (\d+) 帧，(\d+ × \d+)，(\d+) fps", d2_road
    ).groups()
    d4 = read_text("docs/d4_demo.md")
    single_ms = re.search(r"Zero-DCE\+\+，([\d.]+) ms", d4)[1]
    compare_ms = re.search(r"四种方法合计 ([\d.]+) ms", d4)[1]
    demo_frames, demo_sec, demo_fps = re.search(r"(\d+) 帧，([\d.]+) 秒，([\d.]+) 帧/秒", d4).groups()
    batch_count, batch_ms = re.search(r"Zero-DCE\+\+，(\d+) 张，([\d.]+) ms", d4).groups()
    if demo_frames != frames:
        raise ValueError("视频源文件帧数与 Demo 测试记录不一致")

    if not args.template.is_file():
        parser.error(f"找不到答题纸：{args.template}。请用 --template 指定课程答题纸路径。")
    if not shenzhen_image.exists():
        raise FileNotFoundError(f"找不到深圳实拍样本：{shenzhen_image}")

    doc = Document(str(args.template))
    fill_cover(doc)
    style_document(doc)
    body = doc.add_section(WD_SECTION.NEW_PAGE)
    body.page_width = Cm(21)
    body.page_height = Cm(29.7)
    body.top_margin = Cm(2.54)
    body.bottom_margin = Cm(2.54)
    body.left_margin = Cm(3.17)
    body.right_margin = Cm(3.17)
    body.header_distance = Cm(1.25)
    body.footer_distance = Cm(1.25)
    grid = body._sectPr.find(qn("w:docGrid"))
    if grid is not None:
        body._sectPr.remove(grid)
    body.footer.is_linked_to_previous = False
    number_type = OxmlElement("w:pgNumType")
    number_type.set(qn("w:start"), "1")
    body._sectPr.insert_element_before(number_type, "w:cols")
    footer_p = body.footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer_p._p.append(field)

    # Body page 1
    add_heading(doc, "摘要", 1)
    add_text(doc, "针对夜间道路图像亮度不足和暗部细节不清的问题，本设计实现并比较 "
             "Zero-DCE++、SCI、CLAHE 与 Gamma 四种增强方法，并开发支持图片、视频和批量处理的本地程序。"
             f"在 LOLv1 的 {lol_count} 对测试图上，Zero-DCE++ 的平均 PSNR 最高（{rows['Zero-DCE++'][0]} dB），"
             f"Gamma 的平均 SSIM 最高（{rows['Gamma'][1]}）。在 {night_count} 张公开夜间道路图上，"
             f"Zero-DCE++ 将平均 NIQE 从 {niqe_means['night', 'input']} 降至 {niqe_means['night', 'zero_dcepp']}。"
             f"公开视频的端到端处理速度为 {demo_fps} 帧/秒。深圳坪山实拍原图用于展示本地场景。"
             "不同指标给出的排序存在差异，方法选择还需结合道路细节和运行耗时。")
    p = doc.add_paragraph()
    format_paragraph(p, False, after=5)
    r = p.add_run("关键词：")
    set_run_font(r, bold=True)
    r = p.add_run("低照度增强；夜间道路；Zero-DCE++；SCI；图像质量评价")
    set_run_font(r)
    add_heading(doc, "1 引言", 1)
    add_text(doc, "夜间道路成像容易受到曝光不足、照明分布不均、噪声放大和高亮灯源眩光等因素影响。暗部中的车道边界、路面纹理和行人轮廓可能难以辨认，而简单整体提亮又可能压缩高亮区域层次。监控巡查与驾驶辅助都需要改善图像可见度，同时尽量保留结构和颜色。")
    add_text(doc, "基于 Retinex 的方法将反射与照明分开建模，RetinexNet 和 Retinexformer 分别采用深度分解与注意力机制处理低照度退化[1-2]。"
             "本设计关注本地推理与可比较的运行开销，选取逐像素曲线估计和照度学习作为学习式方法，并以局部直方图均衡与全局伽马映射作为传统基线。")
    add_heading(doc, "2 方法原理", 1)
    add_heading(doc, "2.1 Zero-DCE++ 曲线估计", 2)
    add_text(doc, "Zero-DCE 将增强表述为逐像素曲线估计[3]。本项目采用 Zero-DCE++ 和官方 Epoch99 权重[4]。"
             "输入填充至 12 的整数倍，再缩至 1/12。网络用深度可分离卷积预测参数 α，将其双线性上采样后，"
             "对归一化像素 x∈[0,1] 反复应用 x′=x+α(x²−x) 共 8 次，最后裁掉填充区域。每个位置和通道在迭代中共享 α。")

    # Body page 2
    add_page_break(doc)
    add_heading(doc, "2.2 SCI 自校准照度学习", 2)
    add_text(doc, "SCI 通过训练阶段的自校准机制帮助照度估计收敛，推理只保留照度模块[5]。本项目使用官方 medium 权重。"
             "设输入为 X，照度网络给出的残差为 F(X)，则照度 L 为 X+F(X) 裁剪至 [0.0001,1] 后的结果。"
             "按像素计算 X/L 并裁剪至 [0,1]，得到增强图。较小的照度分母对应较大的局部增益。")
    add_heading(doc, "2.3 CLAHE 局部均衡", 2)
    add_text(doc, "先将 RGB 转为 Lab，再将 L 通道按 8×8 网格分块。局部直方图按 clipLimit=2.0 裁剪并重新分配计数，建立各块的灰度映射。"
             "以插值衔接相邻块的映射，最后合并原有 a、b 通道并转回 RGB。限制直方图峰值有助于控制局部对比度增益。")
    add_heading(doc, "2.4 Gamma 幂律变换", 2)
    add_text(doc, "对归一化 RGB 像素应用幂律映射 y=x^γ。本项目固定 γ=0.45，将对应输出量化为 8 位查找表，"
             "运行时对各通道逐像素查表。γ<1 时中低亮度被提升，映射在整幅图中保持一致，适合作为低开销基线。")

    add_heading(doc, "3 系统设计", 1)
    add_text(doc, "图 1 给出程序流程。静态图和视频帧解码后转换为 RGB，增强模块按所选方法处理。离线评估读取增强图及可用的参考图，"
             "交互端展示增强前后的内容，并按输入类型生成图片、视频或批量下载。")
    add_flow(doc)
    add_text(doc, "infer 封装单图增强并加载模型权重。batch_infer 批量运行样本、落盘结果和记录逐图计时。"
             "evaluate 对 LOLv1 配对图计算 PSNR 和 SSIM，并汇总已有计时。evaluate_noref 对保存的图像计算 NIQE。"
             "demo 调用共用增强接口，使离线评估与交互展示采用相同方法。")
    add_text(doc, "图片增强页提供上传、方法选择和前后滑块，多方法对比页同时显示原图与四种输出。"
             "视频增强页同步播放左右画面并提供增强 MP4，批量处理页接收多张图片并打包 PNG 文件。")

    # Body page 3
    add_page_break(doc)
    add_heading(doc, "4 实验设置", 1)
    add_heading(doc, "4.1 道路样本", 2)
    add_text(doc, f"道路素材包括深圳实拍和公开道路样本。图 2 由{pingshan['creator']}，拍摄于{pingshan['location']}，"
             f"保留原图水印。公开组含 {night_count} 张照片和柏林 A100 视频，"
             f"视频可解码 {frames} 帧，分辨率 {video_size}，标称 {fps} fps。深圳实拍目前只有原图。")
    add_figure(doc, shenzhen_image,
               f"图 2 {pingshan['title']}（{pingshan['creator']}，{pingshan['license']}）", 2.55)

    add_heading(doc, "4.2 配对样本与图像质量指标", 2)
    add_text(doc, f"LOLv1 测试集[6]包含 {lol_count} 对 {resolution} 的低照度图和正常曝光参考图。"
             "scikit-image 0.26.0 对 RGB [0,1] 图像计算配对指标，data_range=1.0，SSIM 使用 channel_axis=-1。"
             "PSNR 取 −10 log₁₀(MSE)，越高表示像素误差越小。SSIM 对比局部亮度、对比度和结构，越高表示越相似。")
    add_text(doc, "NIQE[7]比较单图的局部亮度特征与自然图像统计模型，分数越低表示越接近该模型。"
             "PyIQA 0.1.17 在四线程 CPU 上读取原分辨率 RGB 图像，使用默认的 YIQ 亮度与自然图像模型参数。")
    add_heading(doc, "4.3 硬件与计时口径", 2)
    add_text(doc, "硬件为 NVIDIA RTX 5080 与 AMD Ryzen 7 9800X3D。两种深度方法用 CUDA 生成结果，同时记录 CPU 耗时。"
             "CLAHE 与 Gamma 走 CPU。按方法、设备和分辨率预热 3 次，CUDA 在计时前后同步。"
             "静态单图耗时覆盖增强、数据传输和输出转换，文件读写另计。")
    add_text(doc, "环境为 Windows 11、Python 3.12.13、PyTorch 2.9.1+cu128、TorchVision 0.24.1+cu128、"
             "NumPy 2.5.4、Pillow 13.0.0、OpenCV 5.1.0.95。")

    # Body page 4
    add_page_break(doc)
    add_heading(doc, "5 结果与分析", 1)
    add_text(doc, "表 1 汇总四种方法的配对评分、无参考评分与 LOLv1 单图耗时。")
    add_caption(doc, "表 1 四种增强方法的平均评分与 LOLv1 单图耗时", table=True)
    results_table = add_table(
        doc, ["方法", "PSNR dB", "SSIM", "NIQE LOL", "NIQE 道路", "GPU ms", "CPU ms"],
        metric_rows, [1.0, 0.82, 0.75, 0.9, 0.95, 0.72, 0.72], 8,
    )
    for row in results_table.rows[1:]:
        method = row.cells[0].text
        for col_idx in range(1, len(row.cells)):
            if (method, col_idx) in best_cells:
                for run in row.cells[col_idx].paragraphs[0].runs:
                    run.bold = True
    add_text(doc, f"注：配对指标基于 {lol_count} 对图。NIQE（道路）基于 {night_count} 张公开道路图。"
             "加粗标记对应列的最优值。", indent=False)

    add_heading(doc, "5.1 配对指标与视觉对比", 2)
    add_text(doc, f"表 1 和图 3 显示，Zero-DCE++ 的平均 PSNR 最高（{rows['Zero-DCE++'][0]} dB），"
             f"Gamma 的平均 SSIM 最高（{rows['Gamma'][1]}）。这两种指标给出的排序不一致。"
             "CLAHE 在配对集上的两项均值均最低。图 4 展示各方法在亮度、纹理和颜色上的差异。")
    add_figure(doc, ROOT / "figures/d3_psnr_ssim_bar.png",
               "图 3 LOLv1 配对 PSNR 和 SSIM 均值（误差棒为样本标准差）", 5.30)
    add_figure(doc, ROOT / "figures/d2_lol_grid.png",
               "图 4 LOLv1 配对样本的输入、增强结果与正常曝光参考图[6]")

    # Body page 5
    add_page_break(doc)
    add_heading(doc, "5.2 无参考评价与道路案例", 1)
    add_text(doc, f"表 1 和图 6 显示，{night_count} 张公开道路原图的平均 NIQE 为 {niqe_means['night', 'input']}，"
             f"四种方法处理后均下降。Zero-DCE++ 为 {niqe_means['night', 'zero_dcepp']}，在本组方法中最低。"
             f"在 LOLv1 上，四种增强结果的均值均高于低照度原图（{niqe_means['lol', 'input']}），"
             f"正常曝光参考图为 {niqe_means['lol', 'high']}。两组趋势不同，NIQE 的统计口径无法直接衡量行人和车道标线的可见度。")
    road_credit = "、".join(f"{Path(r['local_path']).stem} {r['creator']}" for r in displayed_roads)
    road_license = displayed_roads[0]["license"]
    if any(r["license"] != road_license for r in displayed_roads):
        raise ValueError("公开道路对比图的素材许可已变化")
    add_text(doc, "图 5 的 road_001 中，SCI 提亮了车灯照到的路面，部分细碎纹理随之变淡。"
             "这种变化提示，展示低照度增强效果时应同时观察暗区亮度、高亮区域和道路纹理。")
    add_figure(doc, ROOT / "figures/d2_night_grid.png",
               f"图 5 公开夜间道路增强对比（{road_credit}，均为 {road_license}[8-10]）\n"
               "采用 Commons 缩略图，经方向校正、RGB 转换及增强处理")
    add_figure(doc, ROOT / "figures/d3_niqe_bar.png",
               "图 6 LOLv1 与公开夜间道路 NIQE 均值（误差棒为样本标准差）", 5.45)

    # Body page 6
    add_page_break(doc)
    add_heading(doc, "5.3 视频观察与性能", 1)
    add_text(doc, f"表 1 的 LOLv1 单图结果中，SCI 的平均 CUDA 耗时更短（{rows['SCI'][4]} ms）。"
             "两种学习式方法在公开道路图上的平均耗时均增加，"
             f"Zero-DCE++ 和 SCI 分别为 {float(times['zero_dcepp']['night_cuda_ms_mean']):.3f} ms 和 "
             f"{float(times['sci']['night_cuda_ms_mean']):.3f} ms。Gamma 在两组静态样本上的平均 CPU 耗时最低。")
    add_text(doc, f"图 7 以 40 ms/张作为参考线，对应 {fps} fps 的单帧预算。已测静态图路径的均值均在该线以下，"
             "说明本机的静态增强开销满足此参考预算。端到端性能另受解码、编码及输入尺寸影响。")
    add_figure(doc, ROOT / "figures/d3_speed_bar.png",
               "图 7 两组静态图的平均单图增强耗时（虚线为 40 ms/张）", 5.35)
    add_text(doc, "图 8 选取视频第 50、125、200 帧，按从零开始的索引对应 2、5、8 秒。"
             "同一时刻可比较亮度和局部对比度变化。时序闪烁和稳定性仍需独立测量。")
    add_figure(doc, ROOT / "figures/d3_video_frames.png",
               f"图 8 柏林 A100 夜景视频抽帧对比（{video['creator']}，{video['license']}[11]，经抽帧和增强）", 5.55)

    # Body page 7
    add_page_break(doc)
    add_heading(doc, "6 系统实现与演示", 1)
    add_heading(doc, "6.1 图片增强、视频与批量处理", 2)
    add_text(doc, "Demo 在本机浏览器运行，四个页面复用同一组增强方法。"
             f"图 9 的滑块用于对照同一张图增强前后的区域。Zero-DCE++ 对 road_001 的单次增强调用耗时 {single_ms} ms。")
    road_one = displayed_roads[0]
    demo_credit = f"示例 road_001，{road_one['creator']}，{road_one['license']}[8]，已转换和增强"
    add_figure(doc, ROOT / "figures/d4_demo_image.png",
               f"图 9 Demo 图片增强页（{demo_credit}）")
    add_text(doc, f"视频页使用 Zero-DCE++ 处理 {frames} 帧，端到端用时 {demo_sec} 秒，实测 {demo_fps} 帧/秒。"
             "计时覆盖解码、逐帧增强、两份 MP4 编码与帧数检查。在本次样本和设备上，平均处理吞吐超过视频标称帧率。")
    add_text(doc, f"批量页处理 {batch_count} 张示例图用时 {batch_ms} ms，包含读图和 ZIP 写入。"
             f"测试记录确认压缩包完整并包含 {batch_count} 份 PNG。四页均完成本机浏览器测试，空图片提交和损坏文件会产生中文提示。")

    # Body page 8
    add_page_break(doc)
    add_heading(doc, "6.2 多方法对比", 2)
    add_text(doc, f"图 10 将原图与四种增强输出放在同一网格中，便于对照相同区域的亮度与纹理。"
             f"对 road_001 的四次增强调用合计 {compare_ms} ms，为截图对应的单次记录。")
    add_figure(doc, ROOT / "figures/d4_demo_compare.png",
               f"图 10 Demo 多方法对比页（{demo_credit}）")
    add_heading(doc, "7 总结与不足", 1)
    add_text(doc, "本设计实现了四种低照度增强方法和四页本地演示。Zero-DCE++ 在 LOLv1 的平均 PSNR 和公开道路的平均 NIQE 上占优，"
             "Gamma 在 LOLv1 的平均 SSIM 上占优。单图耗时、视频吞吐和道路细节观察可共同作为选择方法的依据。")
    add_text(doc, "SCI 使用官方预训练权重，其训练数据与 LOLv1 测试集的关系未核实。公开道路样本没有配对参考图，"
             "深圳实拍缺少已保存的增强结果与评分。增强视频没有音轨，时序稳定性与下游识别效果仍待评估。"
             "后续可扩充深圳实拍样本，在统一条件下补充增强结果和跨帧评价。")

    # References, division, and AI use are excluded from the body page count.
    add_page_break(doc)
    add_heading(doc, "参考文献", 1)
    d1 = read_text("docs/d1_data_and_weights.md")
    dataset_url = re.search(r"\[Hugging Face 镜像\]\((https://[^)]+)\)", d1)[1]
    references = [
        "[1] WEI C, WANG W, YANG W, et al. Deep Retinex decomposition for low-light enhancement[EB/OL]. 2018[2026-12-13]. https://arxiv.org/abs/1808.04560.",
        "[2] CAI Y, BIAN H, LIN J, et al. Retinexformer: One-stage Retinex-based transformer for low-light image enhancement[C]//Proceedings of the IEEE/CVF International Conference on Computer Vision. 2023: 12504-12513.",
        "[3] GUO C, LI C, GUO J, et al. Zero-reference deep curve estimation for low-light image enhancement[C]//Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition. 2020: 1780-1789.",
        "[4] LI C, GUO C, LOY C C. Learning to enhance low-light image via zero-reference deep curve estimation[J]. IEEE Transactions on Pattern Analysis and Machine Intelligence, 2022, 44(8): 4225-4238. DOI:10.1109/TPAMI.2021.3063604.",
        "[5] MA L, MA T, LIU R, et al. Toward fast, flexible, and robust low-light image enhancement[C]//Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition. 2022: 5637-5646.",
        f"[6] WEI C, WANG W, YANG W, et al. LOLv1: Test split[DS/OL]. Hugging Face 镜像[2026-12-13]. {dataset_url}.",
        "[7] MITTAL A, SOUNDARARAJAN R, BOVIK A C. Making a completely blind image quality analyzer[J]. IEEE Signal Processing Letters, 2013, 20(3): 209-212. DOI:10.1109/LSP.2012.2227726.",
    ]
    for index, row in enumerate([*displayed_roads, video], 8):
        medium = "Z/OL" if row["kind"] == "image" else "V/OL"
        references.append(f"[{index}] {row['creator']}. {row['title']}[{medium}]. "
                          f"Wikimedia Commons[2026-12-13]. {row['source_page']}. "
                          f"许可：{row['license']}（{row['license_url']}）。")

    for ref in references:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.75)
        p.paragraph_format.first_line_indent = Cm(-0.75)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_together = True
        set_run_font(p.add_run(ref), size=10.5)
    add_text(doc, "公开道路组全部样本的标题、作者和许可见项目 data/night_road/sources.csv。", indent=False)

    add_page_break(doc)
    add_heading(doc, "成员分工", 1)
    add_text(doc, "表 2 列出各成员拟承担的具体工作与对应成果。", indent=False)
    rows = [
        ["甲：姓名【待填】\n学号【待填】",
         "数据素材整理；模型复现与推理；指标计算与图表；Demo；源码与运行说明。",
         "数据与权重记录、D1-D4 结果表和图、四页 Demo、源码及 README。"],
        ["乙：姓名【待填】\n学号【待填】",
         "报告整合与定稿。",
         "课程设计报告定稿。"],
        ["丙：姓名【待填】\n学号【待填】",
         "PPT 制作与汇报。",
         "课程设计展示 PPT 与汇报。"],
    ]
    add_caption(doc, "表 2 成员分工与对应成果", table=True)
    add_table(doc, ["成员", "具体工作", "对应成果"], rows, [1.36, 2.30, 2.10], 10,
              align_prose=True)
    add_text(doc, "分工待组员确认。", indent=False)
    add_heading(doc, "AI 辅助使用说明", 1)
    add_text(doc, "AI 用于辅助代码编写、整理项目文档与实验记录，以及生成报告初稿。"
             "选题、程序运行验证、结果核对和素材确认由组员完成。报告的复核与定稿由组员负责。")

    doc.core_properties.title = TITLE
    doc.core_properties.subject = "《图像处理与计算机视觉》课程设计报告初稿"
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print(f"Created {OUT}")
    print(f"Verified {len(metric_rows)} metric rows against source tables and per-image records.")


if __name__ == "__main__":
    main()
