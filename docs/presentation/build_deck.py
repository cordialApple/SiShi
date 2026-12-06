# ruff: noqa: RUF001
import io
import os
import subprocess
from collections.abc import Sequence
from itertools import groupby
from pathlib import Path
from typing import Any

from lxml import etree
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.slide import Slide
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "SiShi_Final.pptx"
FIGURES = ROOT / "experiments"

INK = RGBColor(0x1B, 0x1F, 0x24)
CINNABAR = RGBColor(0xB5, 0x33, 0x2A)
SLATE = RGBColor(0x3A, 0x45, 0x4E)
MUTED = RGBColor(0x6B, 0x75, 0x7D)
MIST = RGBColor(0xF1, 0xF3, 0xF4)
LINE = RGBColor(0xD5, 0xDA, 0xDD)
PAPER = RGBColor(0xFF, 0xFF, 0xFF)
BLUSH = RGBColor(0xF8, 0xE7, 0xE5)
GRAPHITE = RGBColor(0x9A, 0xA3, 0xA8)
LATIN = "Calibri"
EAST = "Microsoft YaHei"
RADICALS = frozenset("忄氵扌亻钅阝讠纟")
RADICAL_TIGHTEN = 0.3

Run = tuple[str, dict[str, Any]]
Para = str | Sequence[Run]


def findFont() -> Path:
    candidates = [
        os.environ.get("SISHI_FONT_PATH", ""),
        "C:/Windows/Fonts/NotoSansSC-VF.ttf",
        "/usr/share/fonts/sishi/NotoSansSC-VF.ttf",
    ]
    return next(Path(p) for p in candidates if p and Path(p).exists())


def styleRun(run, size: float, color: RGBColor, bold: bool = False, italic: bool = False) -> None:
    font = run.font
    font.size = Pt(size)
    font.bold = bold
    font.italic = italic
    font.color.rgb = color
    font.name = LATIN
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        existing = rPr.find(qn(tag))
        if existing is not None:
            rPr.remove(existing)
        element = etree.SubElement(rPr, qn(tag))
        element.set("typeface", EAST)


def splitRadicals(text: str) -> list[tuple[str, bool]]:
    groups = groupby(text, RADICALS.__contains__)
    return [("".join(chars), isRadical) for isRadical, chars in groups]


NO_BREAK = (
    "75,840-parameter",
    "look-alike",
    "pre-embedded",
    "two-tower",
    "q-í-n-g",
    "training-target",
)


def keepWordsTogether(text: str) -> str:
    for word in NO_BREAK:
        text = text.replace(word, word.replace("-", "‑"))
    return text


def addText(
    slide: Slide,
    x: float,
    y: float,
    w: float,
    h: float,
    paragraphs: Sequence[Para],
    size: float = 16,
    color: RGBColor = INK,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
    spaceAfter: float = 0,
    bullets: bool = False,
    margin: float = 0,
    name: str = "",
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        box.name = name
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(frame, side, Inches(margin))
    for index, para in enumerate(paragraphs):
        p = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spaceAfter)
        runs: Sequence[Run] = [(para, {})] if isinstance(para, str) else para
        for text, style in runs:
            runSize = float(style.get("size", size))
            for segment, isRadical in splitRadicals(keepWordsTogether(text)):
                run = p.add_run()
                run.text = segment
                styleRun(
                    run,
                    runSize,
                    style.get("color", color),
                    bool(style.get("bold", bold)),
                    bool(style.get("italic", False)),
                )
                if isRadical:
                    # Every CJK font draws bound radicals in the left half of the em box.
                    spacing = round(-RADICAL_TIGHTEN * runSize * 100)
                    run._r.get_or_add_rPr().set("spc", str(spacing))
        if bullets:
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", str(Inches(0.25)))
            pPr.set("indent", str(-Inches(0.25)))
            buFont = etree.SubElement(pPr, qn("a:buFont"))
            buFont.set("typeface", "Arial")
            bu = etree.SubElement(pPr, qn("a:buChar"))
            bu.set("char", "•")
    return box


def addBox(
    slide: Slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: RGBColor | None = MIST,
    line: RGBColor | None = None,
    rounded: bool = True,
    dashed: bool = False,
    radius: float = 0.08,
    name: str = "",
):
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        shape.name = name
    if rounded:
        shape.adjustments[0] = radius
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(1.25)
        if dashed:
            shape.line.dash_style = MSO_LINE.DASH
    shape.shadow.inherit = False
    shape.text_frame.text = ""
    return shape


def addSeal(
    slide: Slide,
    x: float,
    y: float,
    size: float,
    glyph: str,
    fill: RGBColor = CINNABAR,
    color: RGBColor = PAPER,
    fontSize: float | None = None,
):
    seal = addBox(slide, x, y, size, size, fill=fill, radius=0.14, name=f"seal {glyph}")
    frame = seal.text_frame
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(frame, side, 0)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = glyph
    styleRun(run, fontSize or size * 40, color, bold=False)
    return seal


def addArrow(
    slide: Slide,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: RGBColor = SLATE,
    width: float = 1.75,
):
    connector = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    connector.line.color.rgb = color
    connector.line.width = Pt(width)
    ln = connector.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return connector


def setBackground(slide: Slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def addNotes(slide: Slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def newSlide(prs, dark: bool = False) -> Slide:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    setBackground(slide, INK if dark else PAPER)
    return slide


FOOTER = "CSC 4343 · Brandon Randle"


def slideNumber(slide: Slide) -> int:
    return slide.part.package.presentation_part.presentation.slides.index(slide) + 1


def addTitle(slide: Slide, text: str, glyph: str, dark: bool = False) -> None:
    addSeal(slide, 0.6, 0.5, 0.62, glyph, fontSize=24)
    addText(
        slide,
        1.45,
        0.42,
        11.3,
        0.8,
        [text],
        size=30,
        bold=True,
        color=PAPER if dark else INK,
        anchor=MSO_ANCHOR.MIDDLE,
        name="title",
    )
    addText(
        slide,
        9.3,
        7.03,
        3.43,
        0.3,
        [[(FOOTER, {}), (f"   {slideNumber(slide)}", {"bold": True})]],
        size=10,
        color=GRAPHITE if dark else MUTED,
        align=PP_ALIGN.RIGHT,
        anchor=MSO_ANCHOR.BOTTOM,
        name="footer",
    )


def addFootnote(slide: Slide, text: str, dark: bool = False) -> None:
    addText(
        slide,
        0.6,
        6.78,
        8.5,
        0.55,
        [text],
        size=10,
        color=GRAPHITE if dark else MUTED,
        anchor=MSO_ANCHOR.BOTTOM,
        name="footnote",
    )


def renderGlyphPng(glyph: str, pixels: int = 32, scale: int = 8) -> io.BytesIO:
    font = ImageFont.truetype(str(findFont()), 80)
    canvas = Image.new("L", (112, 112))
    ImageDraw.Draw(canvas).text((56, 56), glyph, font=font, fill=255, anchor="mm")
    bounds = canvas.getbbox()
    ink = canvas.crop(bounds) if bounds else canvas
    ratio = 28 / max(ink.size)
    ink = ink.resize((max(1, round(ink.width * ratio)), max(1, round(ink.height * ratio))))
    tile = Image.new("L", (pixels, pixels))
    tile.paste(ink, ((pixels - ink.width) // 2, (pixels - ink.height) // 2))
    inverted = Image.eval(tile, lambda v: 255 - v)
    big = inverted.resize((pixels * scale, pixels * scale), Image.Resampling.NEAREST)
    buffer = io.BytesIO()
    big.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def addClueTile(slide: Slide, x: float, y: float, glyph: str, size: float = 0.9) -> None:
    tile = addBox(slide, x, y, size, size, fill=PAPER, line=LINE, radius=0.12)
    tile.name = f"clue {glyph}"
    frame = tile.text_frame
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(frame, side, 0)
    p = frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = glyph
    styleRun(run, size * 36, INK)


def addColumnChart(
    slide: Slide,
    x: float,
    y: float,
    w: float,
    h: float,
    categories: Sequence[str],
    series: Sequence[tuple[str, Sequence[float]]],
    colors: Sequence[RGBColor],
    title: str,
) -> None:
    data = CategoryChartData(number_format='0.0"%"')
    data.categories = categories
    for label, values in series:
        data.add_series(label, values)
    frame = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), data
    )
    frame.name = "results chart"
    chart = frame.chart
    chart.font.size = Pt(12)
    chart.font.name = LATIN
    chart.font.color.rgb = SLATE
    chart.has_title = True
    chart.chart_title.text_frame.text = title
    titleRun = chart.chart_title.text_frame.paragraphs[0].runs[0]
    styleRun(titleRun, 14, INK, bold=True)
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    chart.legend.font.size = Pt(12)
    plot = chart.plots[0]
    plot.gap_width = 60
    plot.overlap = -10
    plot.has_data_labels = True
    labels = plot.data_labels
    labels.number_format = '0.0"%"'
    labels.number_format_is_linked = False
    labels.position = XL_LABEL_POSITION.OUTSIDE_END
    labels.font.size = Pt(12)
    labels.font.color.rgb = INK
    for chartSeries, color in zip(plot.series, colors, strict=True):
        chartSeries.format.fill.solid()
        chartSeries.format.fill.fore_color.rgb = color
    valueAxis = chart.value_axis
    valueAxis.maximum_scale = 100
    valueAxis.minimum_scale = 0
    valueAxis.major_unit = 25
    valueAxis.has_major_gridlines = True
    valueAxis.major_gridlines.format.line.color.rgb = LINE
    valueAxis.format.line.fill.background()
    valueAxis.tick_labels.font.size = Pt(11)
    valueAxis.tick_labels.font.color.rgb = MUTED
    valueAxis.tick_labels.number_format = '0"%"'
    valueAxis.tick_labels.number_format_is_linked = False
    categoryAxis = chart.category_axis
    categoryAxis.tick_labels.font.size = Pt(12)
    categoryAxis.tick_labels.font.color.rgb = SLATE
    categoryAxis.format.line.color.rgb = LINE


def addCallout(
    slide: Slide,
    x: float,
    y: float,
    w: float,
    h: float,
    figure: str,
    text: str,
    figureSize: float = 24,
) -> None:
    addBox(slide, x, y, w, h, fill=MIST, name=f"callout {figure}")
    addText(
        slide, x + 0.2, y + 0.12, w - 0.4, 0.5, [figure], size=figureSize, bold=True, color=CINNABAR
    )
    addText(
        slide,
        x + 0.2,
        y + 0.12 + figureSize / 52,
        w - 0.4,
        h - 0.2 - figureSize / 52,
        [text],
        size=13,
        color=SLATE,
    )


def buildTitle(prs) -> None:
    slide = newSlide(prs, dark=True)
    addSeal(slide, 0.9, 2.0, 2.3, "似", fontSize=110)
    addText(
        slide,
        3.75,
        1.55,
        8.8,
        0.45,
        ["CSC 4343 Final Project"],
        size=18,
        bold=True,
        color=GRAPHITE,
    )
    addText(
        slide,
        3.75,
        2.0,
        8.8,
        1.2,
        [[("SiShi ", {}), ("似识", {"color": CINNABAR})]],
        size=66,
        bold=True,
        color=PAPER,
    )
    addText(
        slide,
        3.75,
        3.25,
        8.8,
        0.9,
        ["Find the Han character you can see but can't type"],
        size=28,
        color=PAPER,
    )
    addText(
        slide,
        3.75,
        5.35,
        8.8,
        0.9,
        [
            [("Brandon Randle", {"bold": True, "color": PAPER})],
            "December 2026",
        ],
        size=16,
        color=GRAPHITE,
        spaceAfter=2,
    )
    addNotes(
        slide,
        "Hi, I'm Brandon. This is SiShi, 似识, which roughly means 'recognise by likeness'. "
        "It is a web app for finding a Chinese character you can see but can't type. You "
        "describe it with characters you can type that look like its parts, say where each "
        "part sits, and a small CNN I trained on glyph images ranks 4,000 candidates.",
    )


def addPositionIcon(
    slide: Slide, x: float, y: float, size: float, position: str, dark: bool = False
) -> None:
    addBox(
        slide,
        x,
        y,
        size,
        size,
        fill=SLATE if dark else PAPER,
        line=GRAPHITE if dark else SLATE,
        rounded=False,
        name=f"position {position}",
    )
    half = size / 2
    offsets = {
        "left": (0, 0, half, size),
        "right": (half, 0, half, size),
        "top": (0, 0, size, half),
        "bottom": (0, half, size, half),
    }
    dx, dy, w, h = offsets[position]
    addBox(slide, x + dx, y + dy, w, h, fill=CINNABAR, rounded=False, name=f"{position} half")


def addFailMark(slide: Slide, x: float, y: float, size: float = 0.55) -> None:
    circle = slide.shapes.add_shape(
        MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(size), Inches(size)
    )
    circle.name = "fail mark"
    circle.fill.solid()
    circle.fill.fore_color.rgb = CINNABAR
    circle.line.fill.background()
    circle.shadow.inherit = False
    inset = size * 0.2
    cross = slide.shapes.add_shape(
        MSO_SHAPE.MATH_MULTIPLY,
        Inches(x + inset),
        Inches(y + inset),
        Inches(size - 2 * inset),
        Inches(size - 2 * inset),
    )
    cross.name = "fail cross"
    cross.fill.solid()
    cross.fill.fore_color.rgb = PAPER
    cross.line.fill.background()
    cross.shadow.inherit = False


def addStep(
    slide: Slide, x: float, y: float, w: float, h: float, text: str, state: str = "ok"
) -> None:
    styles = {
        "ok": (MIST, None, False, INK),
        "fail": (BLUSH, CINNABAR, False, CINNABAR),
        "skipped": (None, GRAPHITE, True, MUTED),
    }
    fill, line, dashed, color = styles[state]
    addBox(slide, x, y, w, h, fill=fill, line=line, dashed=dashed, name=f"step {text}")
    addText(
        slide,
        x + 0.08,
        y,
        w - 0.16,
        h,
        [text],
        size=13,
        color=color,
        bold=state == "fail",
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
    )


def addSign(slide: Slide, x: float, y: float, w: float, h: float) -> None:
    card = addBox(slide, x, y, w, h, fill=PAPER, line=INK, radius=0.04, name="menu sign")
    card.line.width = Pt(2.5)
    card.rotation = -2.5
    addText(
        slide,
        x,
        y + 0.2,
        w,
        0.35,
        ["today's special"],
        size=12,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )
    addText(
        slide,
        x,
        y + 0.55,
        w,
        h - 0.75,
        ["情"],
        size=120,
        color=INK,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
    )


WHY_LANES = [
    (
        "拼",
        "Pinyin IME",
        "needs the sound",
        [("Open the pinyin keyboard", "ok"), ("Type its reading: q-í-n-g", "fail")],
        "Stuck at step 2: the reading is exactly what you don't know",
    ),
    (
        "写",
        "Handwriting",
        "needs the strokes",
        [
            ("Switch to the handwriting pad", "ok"),
            ("Draw all 11 strokes with a finger", "fail"),
            ("Pick 情 from the guesses", "skipped"),
        ],
        "Stuck at step 2: a sloppy 忄 or wrong stroke order, and 情 never shows up",
    ),
    (
        "部",
        "Radical index",
        "needs the radical",
        [
            ("Name the radical: 忄 is 心", "fail"),
            ("Count radical strokes: 3", "skipped"),
            ("Count the rest: 8", "skipped"),
            ("Scan the 心 + 8 list", "skipped"),
        ],
        "Stuck at step 1: you must know 忄 is a form of 心, then count every stroke",
    ),
]


def buildWhy(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "Why: you remember 情, but you can't look it up", "看")
    addSign(slide, 0.75, 1.75, 2.9, 3.3)
    addText(
        slide,
        0.6,
        5.35,
        3.2,
        1.3,
        [
            [
                ("A learner saw this on a café menu yesterday. ", {"bold": True, "color": INK}),
                (
                    "No photo now: they remember its shape, not its sound, radical or stroke "
                    "order.",
                    {},
                ),
            ]
        ],
        size=14,
        color=SLATE,
    )
    stepLeft, stepWidth, stepGap = 6.3, 1.25, 0.22
    markLeft = 12.15
    for index, (glyph, name, need, steps, failure) in enumerate(WHY_LANES):
        top = 1.6 + index * 1.38
        addSeal(slide, 4.15, top + 0.1, 0.6, glyph, fill=MIST, color=SLATE, fontSize=22)
        addText(
            slide,
            4.9,
            top + 0.02,
            1.35,
            0.8,
            [[(name, {"bold": True, "color": INK})], need],
            size=13,
            color=MUTED,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        for position, (text, state) in enumerate(steps):
            left = stepLeft + position * (stepWidth + stepGap)
            if position:
                addArrow(slide, left - stepGap + 0.03, top + 0.4, left - 0.03, top + 0.4)
            addStep(slide, left, top, stepWidth, 0.8, text, state)
        lastRight = stepLeft + len(steps) * (stepWidth + stepGap) - stepGap
        addArrow(slide, lastRight + 0.03, top + 0.4, markLeft - 0.05, top + 0.4, color=CINNABAR)
        addFailMark(slide, markLeft, top + 0.125)
        addText(
            slide, stepLeft, top + 0.86, 12.73 - stepLeft, 0.35, [failure], size=13, color=CINNABAR
        )
    addBox(slide, 4.15, 5.68, 8.58, 1.02, fill=MIST, name="cost")
    addText(
        slide,
        4.35,
        5.68,
        8.2,
        1.02,
        [
            [
                ("Cost: ", {"bold": True, "color": INK}),
                (
                    "every route stalls on knowledge the learner lacks. Pinyin: 0 results "
                    "without the sound. Handwriting: 11 strokes, redraw on any slip. Radical: "
                    "4 steps and 2 exact counts.",
                    {},
                ),
            ],
            [
                ("Camera OCR: ", {"bold": True, "color": INK}),
                ("needs the character in front of you, and the menu is gone.", {}),
            ],
        ],
        size=13,
        color=SLATE,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    addFootnote(
        slide,
        "Illustrative scenario, not a user study: step counts describe a typical phone "
        "lookup of 情 (11 strokes, radical 心 + 8).",
    )
    addNotes(
        slide,
        "Motivation, as a concrete story. A learner saw 情, 'feeling', on a café menu "
        "yesterday. They took no photo, so camera OCR in Google Translate or Pleco cannot "
        "help: it needs the character in front of you. They remember its shape. Path one, "
        "pinyin: it needs the reading qíng, which is exactly what they don't know. "
        "Path two, handwriting: they have to draw all 11 strokes on a phone; a sloppy heart "
        "radical or wrong stroke order and 情 never appears. Path three, the radical index: "
        "they must know the left part 忄 is a form of 心, count 3 strokes for the radical and "
        "8 for the rest, then scan a list. Each route fails at the step that assumes "
        "knowledge. These step counts are illustrative, not a timed study.",
    )


HOW_PAINS = [
    (
        "Pinyin IME needs the reading qíng",
        "Type 恒 and 青: characters you already know how to type",
    ),
    (
        "Handwriting needs 11 strokes in the right order",
        "No drawing: one click on LEFT or RIGHT; the CNN reads pixels",
    ),
    (
        "Radical index needs 忄 named and strokes counted",
        "No radical names, no counting: 恒 just looks like the left side",
    ),
]


def buildHow(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "How: describe 情 with characters you can type", "似")
    top, height = 1.6, 2.3
    addBox(slide, 0.6, top, 1.5, height, fill=MIST, name="flow see")
    addText(
        slide,
        0.6,
        top + 0.15,
        1.5,
        0.3,
        ["1 · see it"],
        size=14,
        bold=True,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )
    addText(
        slide,
        0.6,
        top + 0.5,
        1.5,
        1.2,
        ["情"],
        size=60,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    addText(
        slide,
        0.6,
        top + 1.8,
        1.5,
        0.35,
        ["can't type it"],
        size=13,
        color=SLATE,
        align=PP_ALIGN.CENTER,
    )

    addBox(slide, 2.48, top, 3.6, height, fill=MIST, name="flow clues")
    addText(
        slide,
        2.48,
        top + 0.15,
        3.6,
        0.3,
        ["2 · type 2 look-alikes + where"],
        size=14,
        bold=True,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )
    for glyph, position, left in (("恒", "left", 2.88), ("青", "right", 4.73)):
        addClueTile(slide, left, top + 0.55, glyph, size=0.95)
        addPositionIcon(slide, left + 0.05, top + 1.65, 0.3, position)
        addText(
            slide,
            left + 0.43,
            top + 1.62,
            0.8,
            0.36,
            [position.upper()],
            size=12,
            bold=True,
            color=CINNABAR,
            anchor=MSO_ANCHOR.MIDDLE,
        )
    addText(
        slide,
        3.83,
        top + 0.55,
        0.9,
        0.95,
        ["+"],
        size=28,
        color=SLATE,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
    )

    addBox(slide, 6.46, top, 2.1, height, fill=BLUSH, name="flow cnn")
    addText(
        slide,
        6.46,
        top + 0.15,
        2.1,
        0.3,
        ["3 · CNN ranks"],
        size=14,
        bold=True,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )
    addText(
        slide,
        6.46,
        top + 0.55,
        2.1,
        0.7,
        ["4,000"],
        size=36,
        bold=True,
        color=CINNABAR,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    addText(
        slide,
        6.61,
        top + 1.3,
        1.8,
        0.9,
        ["glyphs, embedded by the CNN, ranked by cosine"],
        size=13,
        color=SLATE,
        align=PP_ALIGN.CENTER,
    )

    addBox(slide, 8.94, top, 1.8, height, fill=MIST, name="flow result")
    addText(
        slide,
        8.94,
        top + 0.15,
        1.8,
        0.3,
        ["4 · answer"],
        size=14,
        bold=True,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )
    addSeal(slide, 9.39, top + 0.55, 0.9, "情", fontSize=36)
    addText(
        slide,
        8.94,
        top + 1.5,
        1.8,
        0.75,
        [[("#1", {"bold": True, "color": CINNABAR})], "in a few ms"],
        size=13,
        color=SLATE,
        align=PP_ALIGN.CENTER,
    )

    addBox(slide, 11.12, top, 1.6, height, fill=MIST, name="flow copy")
    addText(
        slide,
        11.12,
        top + 0.15,
        1.6,
        0.3,
        ["5 · copy"],
        size=14,
        bold=True,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )
    addSeal(slide, 11.5, top + 0.55, 0.85, "复", fill=INK, fontSize=32)
    addText(
        slide,
        11.17,
        top + 1.5,
        1.5,
        0.75,
        ["click the card, paste anywhere"],
        size=13,
        color=SLATE,
        align=PP_ALIGN.CENTER,
    )
    for start, end in ((2.1, 2.48), (6.08, 6.46), (8.56, 8.94), (10.74, 11.12)):
        addArrow(slide, start + 0.04, top + height / 2, end - 0.04, top + height / 2)

    addText(
        slide, 0.6, 4.2, 12.13, 0.4, ["Each pain from the last slide, removed"], size=16, bold=True
    )
    for index, (pain, fix) in enumerate(HOW_PAINS):
        rowTop = 4.7 + index * 0.66
        addBox(slide, 0.6, rowTop, 5.0, 0.56, fill=MIST, name=f"pain {index + 1}")
        addFailMark(slide, 0.72, rowTop + 0.1, 0.36)
        addText(
            slide, 1.2, rowTop, 4.3, 0.56, [pain], size=13, color=SLATE, anchor=MSO_ANCHOR.MIDDLE
        )
        addArrow(slide, 5.7, rowTop + 0.28, 6.2, rowTop + 0.28, color=CINNABAR)
        addBox(slide, 6.3, rowTop, 6.43, 0.56, fill=BLUSH, name=f"fix {index + 1}")
        addSeal(slide, 6.42, rowTop + 0.1, 0.36, "似", fontSize=14)
        addText(slide, 6.9, rowTop, 5.75, 0.56, [fix], size=13, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    addNotes(
        slide,
        "Here is the same learner with SiShi. They can't type 情, but they can type 恒, whose "
        "left side looks the same, and pick LEFT; and 青, which looks like the right side, and "
        "pick RIGHT. The app renders those clues as images, the CNN ranks all 4,000 candidate "
        "glyphs by cosine similarity, and 情 comes back first in a few milliseconds, about 2 ms "
        "on my laptop. Click the card and it is copied. Map it back: no reading needed, no "
        "drawing, no radical names or stroke counts. Note 恒 is not a part of 情: it is only a "
        "look-alike, and 快 on the left works too, also rank 1, so 恒 is not a cherry-picked "
        "clue. The obvious question: if you guess that 青 gives the sound qing, pinyin works. "
        "SiShi matters when the parts don't give the sound, for example 眼 = 目 left + 根 "
        "right, rank 1, one of the built-in examples.",
    )


def buildCommunity(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "Who would use it: learners and readers of Han characters", "人")
    stats = [
        (
            "~25M",
            "people learning Chinese now",
            "Estimate by China's vice minister of education, 2020 (reported by CGTN)",
        ),
        (
            "~3.79M",
            "Japanese-language learners outside Japan, who also read kanji",
            "Japan Foundation, Survey on Japanese-Language Education Abroad 2021",
        ),
        (
            "~3.4M",
            "US residents who speak Chinese at home: heritage readers",
            "US Census ACS 2019, via Stanford EthnoMed",
        ),
    ]
    for index, (figure, label, source) in enumerate(stats):
        left = 0.6 + index * 4.12
        addBox(slide, left, 1.65, 3.85, 2.75, fill=MIST, name=f"stat {figure}")
        addText(slide, left + 0.3, 1.8, 3.3, 0.95, [figure], size=50, bold=True, color=CINNABAR)
        addText(slide, left + 0.3, 2.8, 3.3, 0.8, [label], size=16, color=INK)
        addText(
            slide,
            left + 0.3,
            3.62,
            3.3,
            0.7,
            [source],
            size=11,
            color=MUTED,
            anchor=MSO_ANCHOR.BOTTOM,
        )
    addText(
        slide,
        0.6,
        4.55,
        12.13,
        0.45,
        ["Target community and how likely they are to commit (assumptions)"],
        size=20,
        bold=True,
    )
    addBox(slide, 0.6, 5.08, 7.3, 1.0, fill=MIST, name="target segment")
    addText(
        slide,
        0.8,
        5.08,
        6.95,
        1.0,
        [
            [
                ("Target segment: ", {"bold": True, "color": INK}),
                (
                    "intermediate learners and heritage readers who recognise more than they "
                    "can pronounce, a minority of the ~25M + 3.79M + 3.4M.",
                    {},
                ),
            ]
        ],
        size=15,
        color=SLATE,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    addArrow(slide, 7.98, 5.58, 8.32, 5.58, color=CINNABAR)
    addBox(slide, 8.4, 5.08, 4.33, 1.0, fill=BLUSH, name="commitment")
    addText(
        slide,
        8.6,
        5.08,
        4.0,
        1.0,
        [
            [("Commitment: ", {"bold": True, "color": INK})],
            [
                ("LOW", {"bold": True, "color": CINNABAR}),
                (" frequency, a few lookups a month", {}),
            ],
            [
                ("HIGH", {"bold": True, "color": CINNABAR}),
                (" intent at the moment of need", {}),
            ],
        ],
        size=14,
        color=SLATE,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    addText(
        slide,
        0.6,
        6.18,
        12.13,
        0.4,
        [
            "So the commitment cost must be near zero: a zero-install web page, no account, an "
            "answer in seconds. Not measured: no user survey yet."
        ],
        size=14,
        color=SLATE,
    )
    addFootnote(
        slide,
        "Counts are third-party estimates, not SiShi measurements; the groups "
        "overlap and only a fraction would ever need this tool.",
    )
    addNotes(
        slide,
        "Community estimate. 25 million current Chinese learners is an official Chinese "
        "estimate (Tian Xuejun, 2020). 3.79 million overseas Japanese learners is from the "
        "Japan Foundation 2021 survey. About 3.4 million US residents speak Chinese at home "
        "(ACS 2019). My target is the subset who recognise more than they can pronounce. I rate "
        "commitment as low frequency, a few lookups a month, but high intent at the moment of "
        "need, which is why SiShi is a zero-install web page. These are assumptions; no survey "
        "yet.",
    )


def buildMaturity(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "Existing tools are mature; describing by look-alike is new", "新")
    rows = [
        ("Method", "You must already know", "Maturity"),
        ("Pinyin / zhuyin input", "the pronunciation", "Mature, built into every OS"),
        ("Handwriting input", "how to draw the strokes", "Mature, built into phone keyboards"),
        (
            "Camera OCR",
            "nothing, but the character must be in front of you",
            "Mature in dictionary and translate apps",
        ),
        (
            "Radical / component lookup",
            "the canonical radical or exact components",
            "Mature in dictionaries",
        ),
        (
            "SiShi (this project)",
            "characters that look like its parts, and where",
            "Research prototype",
        ),
    ]
    table = slide.shapes.add_table(
        len(rows), 3, Inches(0.6), Inches(1.55), Inches(12.13), Inches(3.3)
    ).table
    widths = [3.4, 5.13, 3.6]
    for col, width in enumerate(widths):
        table.columns[col].width = Inches(width)
    for r, row in enumerate(rows):
        table.rows[r].height = Inches(0.55)
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.fill.solid()
            last = r == len(rows) - 1
            cell.fill.fore_color.rgb = (
                INK if r == 0 else (BLUSH if last else (MIST if r % 2 else PAPER))
            )
            cell.margin_left = Inches(0.15)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            frame = cell.text_frame
            frame.text = ""
            run = frame.paragraphs[0].add_run()
            run.text = value
            color = PAPER if r == 0 else (CINNABAR if last and c != 1 else INK)
            styleRun(run, 15, color, bold=r == 0 or (last and c == 0))
    addText(
        slide,
        0.6,
        5.0,
        12.13,
        0.6,
        [
            [
                ("Enabling pieces are mature and cheap: ", {"bold": True, "color": INK}),
                (
                    "font rendering (Pillow + Noto Sans SC), open decomposition data "
                    "(Make Me a Hanzi), "
                    "a 75,840-parameter CNN, CPU inference in milliseconds.",
                    {},
                ),
            ],
        ],
        size=15,
        color=SLATE,
    )
    callout = addBox(slide, 0.6, 5.72, 12.13, 1.15, fill=BLUSH, line=CINNABAR, name="novelty")
    callout.line.width = Pt(2)
    addText(
        slide,
        0.85,
        5.72,
        11.7,
        1.15,
        [
            [
                ("Novelty: ", {"bold": True, "color": CINNABAR}),
                (
                    "to my knowledge, no mainstream lookup tool accepts loose look-alike clues "
                    "with positions.",
                    {},
                ),
            ],
            [
                ("Impact: ", {"bold": True, "color": CINNABAR}),
                (
                    "anyone who can type some characters can find one they can only see or "
                    "remember, with no sound, strokes or radical names needed.",
                    {},
                ),
            ],
        ],
        size=16,
        color=INK,
        anchor=MSO_ANCHOR.MIDDLE,
        spaceAfter=4,
    )
    addNotes(
        slide,
        "Technology maturity: every existing route is mature but requires knowledge the user "
        "may lack. SiShi's components are mature and cheap; the combination is a research "
        "prototype. The novelty is the input: loose look-alikes plus positions. The impact is "
        "that anyone who can type some characters can find one they can only see or "
        "remember.",
    )


def buildFeatures(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "What the MVP does, and which part implements it", "用")
    features = [
        (
            "Describe with clues",
            "1–4 clues: a typed character + top, bottom, left or right",
            "Browser UI · app.js",
        ),
        (
            "Ranked candidates",
            "Top-k (1–50, default 10) of 4,000 characters with cosine scores",
            "POST /api/search · CNN",
        ),
        (
            "Know what you found",
            "Pinyin, definition and decomposition for every result",
            "Make Me a Hanzi metadata",
        ),
        (
            "Try an example",
            "One-click example queries on targets the model never trained on",
            "GET /api/examples",
        ),
        (
            "Helpful errors",
            "422 with a plain message, e.g. a glyph the model font cannot render",
            "FastAPI + pydantic",
        ),
        (
            "Runs anywhere",
            "One Docker image, CPU only; container port 8000 (demo mapped to localhost:8001)",
            "Dockerfile · docker compose",
        ),
    ]
    for index, (head, body, part) in enumerate(features):
        col, row = index % 3, index // 3
        left, top = 0.6 + col * 4.14, 1.65 + row * 2.6
        addBox(slide, left, top, 3.85, 2.3, fill=MIST, name=f"feature {head}")
        addSeal(slide, left + 0.25, top + 0.25, 0.42, str(index + 1), fontSize=16)
        addText(
            slide,
            left + 0.85,
            top + 0.22,
            2.8,
            0.5,
            [head],
            size=18,
            bold=True,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        addText(slide, left + 0.25, top + 0.85, 3.35, 0.95, [body], size=14, color=SLATE)
        addText(
            slide, left + 0.25, top + 1.8, 3.35, 0.35, [part], size=12, bold=True, color=CINNABAR
        )
    addNotes(
        slide,
        "Six functions, each mapped to the component that implements it. Strict MVP: it serves "
        "the CNN that was already trained; no retraining in the app.",
    )


def buildArchitecture(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "Architecture: browser → FastAPI → CNN over 4,000 glyphs", "构")
    addBox(
        slide, 3.55, 1.6, 9.18, 4.95, fill=None, line=GRAPHITE, dashed=True, name="docker boundary"
    )
    addText(
        slide,
        3.75,
        1.7,
        8.8,
        0.35,
        ["Docker container · Python 3.12 slim · Noto Sans SC font · uvicorn on :8000"],
        size=12,
        bold=True,
        color=MUTED,
    )
    blocks = [
        (
            0.6,
            "Browser",
            ["index.html · app.js", "Clue form, result list,", "example buttons"],
            PAPER,
            LINE,
        ),
        (
            3.85,
            "FastAPI",
            [
                "app/main.py",
                "Validate clues",
                "/api/search · /api/health",
                "/api/examples · static /",
            ],
            PAPER,
            LINE,
        ),
        (
            6.8,
            "Query encoder",
            ["Render clues 32×32", "CNN → + direction", "Mean over clues"],
            BLUSH,
            None,
        ),
        (
            9.75,
            "Candidate index",
            ["4,000 vectors, embedded", "once at startup", "Cosine → top-k"],
            BLUSH,
            None,
        ),
    ]
    for left, head, lines, fill, line in blocks:
        addBox(slide, left, 2.3, 2.65, 2.0, fill=fill, line=line, name=f"block {head}")
        addText(slide, left + 0.2, 2.42, 2.25, 0.45, [head], size=17, bold=True)
        addText(slide, left + 0.2, 2.88, 2.35, 1.4, lines, size=14, color=SLATE)
    addArrow(slide, 3.27, 2.95, 3.83, 2.95)
    addArrow(slide, 6.52, 2.95, 6.78, 2.95)
    addArrow(slide, 9.47, 2.95, 9.73, 2.95)
    addArrow(slide, 3.83, 3.75, 3.27, 3.75, color=CINNABAR)
    addText(
        slide,
        0.6,
        4.45,
        2.85,
        0.9,
        [
            [("→ ", {"bold": True}), ("POST JSON clues", {})],
            [("← ", {"bold": True, "color": CINNABAR}), ("ranked chars + metadata", {})],
        ],
        size=12,
        color=SLATE,
    )
    assets = [
        ("retriever.pt", "seed-19 CNN weights"),
        ("candidates.json", "4,000 chars + pinyin, definition"),
        ("meta.json", "model name, font + checkpoint hashes, metrics"),
    ]
    for index, (name, desc) in enumerate(assets):
        left = 3.85 + index * 2.95
        addBox(slide, left, 4.75, 2.65, 1.2, fill=MIST, name=f"asset {name}")
        addText(slide, left + 0.2, 4.85, 2.3, 0.4, [name], size=14, bold=True)
        addText(slide, left + 0.2, 5.22, 2.35, 0.7, [desc], size=13, color=SLATE)
    addText(
        slide,
        3.85,
        6.05,
        8.7,
        0.4,
        ["app/model/ · exported from the trained checkpoint by scripts/export_app_assets.py"],
        size=12,
        color=MUTED,
    )
    addNotes(
        slide,
        "The browser posts clues as JSON. FastAPI validates them and calls the inference module, "
        "which renders each clue, encodes it with the CNN and its direction, mean-pools, and "
        "scores all 4,000 pre-embedded candidates by cosine. Everything ships in one Docker "
        "image.",
    )


def buildModel(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "The model: a 75,840-parameter two-tower CNN", "网")
    addText(slide, 0.6, 1.55, 3.0, 0.35, ["Query tower"], size=14, bold=True, color=CINNABAR)
    addText(slide, 0.6, 3.25, 3.0, 0.35, ["Candidate tower"], size=14, bold=True, color=CINNABAR)
    rowY = [1.95, 3.65]
    imageSize = 1.05
    slide.shapes.add_picture(
        renderGlyphPng("木"), Inches(0.6), Inches(rowY[0]), Inches(imageSize), Inches(imageSize)
    )
    slide.shapes.add_picture(
        renderGlyphPng("村"), Inches(0.6), Inches(rowY[1]), Inches(imageSize), Inches(imageSize)
    )
    queryBoxes = [
        ("Shared CNN encoder", "conv 5×5 (8) → conv 3×3 (16) → linear 64"),
        ("+ direction", "8-d learned embedding: top / bottom / left / right"),
        ("Query head", "72 → 64 → 32"),
        ("Pool", "mean over clues, L2 normalise"),
    ]
    widths = [2.75, 2.55, 1.9, 2.1]
    left = 2.0
    for (head, body), width in zip(queryBoxes, widths, strict=True):
        addArrow(slide, left - 0.33, rowY[0] + 0.52, left - 0.05, rowY[0] + 0.52)
        addBox(slide, left, rowY[0], width, imageSize, fill=MIST, name=f"query {head}")
        addText(slide, left + 0.15, rowY[0] + 0.06, width - 0.3, 0.35, [head], size=14, bold=True)
        addText(slide, left + 0.15, rowY[0] + 0.38, width - 0.3, 0.65, [body], size=14, color=SLATE)
        left += width + 0.38
    candidateBoxes = [
        ("Same encoder", "shared weights, whole glyph"),
        ("Candidate head", "linear 64 → 32, L2 normalise"),
    ]
    left = 2.0
    for head, body in candidateBoxes:
        addArrow(slide, left - 0.33, rowY[1] + 0.52, left - 0.05, rowY[1] + 0.52)
        addBox(slide, left, rowY[1], 2.75, imageSize, fill=MIST, name=f"candidate {head}")
        addText(slide, left + 0.15, rowY[1] + 0.06, 2.45, 0.35, [head], size=14, bold=True)
        addText(slide, left + 0.15, rowY[1] + 0.38, 2.45, 0.65, [body], size=14, color=SLATE)
        left += 2.75 + 0.38
    addArrow(slide, left - 0.33, rowY[1] + 0.52, left - 0.05, rowY[1] + 0.52)
    addBox(slide, left, rowY[1], 12.73 - left, imageSize, fill=BLUSH, name="score")
    addText(
        slide,
        left + 0.2,
        rowY[1] + 0.1,
        4.6,
        0.9,
        [
            [("Score = cosine(query, candidate)", {"bold": True, "color": CINNABAR})],
            "rank all 4,000 candidates",
        ],
        size=13,
        color=SLATE,
    )
    addText(
        slide, 0.6, 5.0, 12.1, 0.4, ["Trained once offline, frozen for serving"], size=16, bold=True
    )
    addText(
        slide,
        0.6,
        5.42,
        6.0,
        1.4,
        [
            "13,015 training queries over 2,427 training targets",
            "Contrastive loss, temperature 0.1, 256 random negatives",
            "Adam, lr 0.01, batch 1,024, 27 epochs, CPU",
        ],
        size=14,
        color=SLATE,
        bullets=True,
        spaceAfter=3,
    )
    addText(
        slide,
        6.8,
        5.42,
        5.9,
        1.4,
        [
            "Two training fonts alternate: Noto Sans SC, SimHei",
            "Checkpoint = best validation MRR over 3 seeds",
            "Served: seed 19, validation MRR 0.8115",
        ],
        size=14,
        color=SLATE,
        bullets=True,
        spaceAfter=3,
    )
    addNotes(
        slide,
        "Glyph images are rendered at 32 by 32 pixels, which is exactly what the tiles on the "
        "left show. The same small CNN encodes clue glyphs and candidate glyphs. Each clue gets "
        "a learned direction embedding; the clues are averaged. No character IDs enter scoring.",
    )


def buildPilot(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "Pilot (96 candidates): direction and clue combination both matter", "试")
    rows = [
        ("15/18", "targets score higher with the correct direction than reversed, in every seed"),
        ("0.586 → 0.705", "MRR when a second clue is added to the first"),
        ("0.705 → 0.615", "MRR after one misleading clue: mean pooling cannot ignore it"),
        ("46.3% → 77.8%", "Hit@1 with hard negatives on held-out edges (Hit@5 flat at 98.1%)"),
        ("92.6%", "Hit@5 of a target-ID model on held-out edges: memorisation risk"),
    ]
    for index, (figure, text) in enumerate(rows):
        top = 1.65 + index * 1.0
        addText(
            slide,
            0.6,
            top,
            2.55,
            0.8,
            [figure],
            size=22,
            bold=True,
            color=CINNABAR,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        addText(slide, 3.25, top, 3.6, 0.8, [text], size=14, color=SLATE, anchor=MSO_ANCHOR.MIDDLE)
    picture = FIGURES / "results" / "glyphs.png"
    crops = [
        ("Training: 美 stands in for the top of 差, 羞, 着", (0, 85, 882, 352)),
        ("Held-out test targets: 本 stands in for the 木 of 杜, 杠, 材", (880, 985, 1760, 1255)),
    ]
    width, top = 5.6, 1.6
    for caption, box in crops:
        addText(slide, 7.13, top, width, 0.35, [caption], size=14, bold=True, color=INK)
        buffer = io.BytesIO()
        with Image.open(picture) as image:
            image.crop(box).save(buffer, format="PNG")
        buffer.seek(0)
        height = width * (box[3] - box[1]) / (box[2] - box[0])
        slide.shapes.add_picture(buffer, Inches(7.13), Inches(top + 0.38), Inches(width))
        top += 0.38 + height + 0.2
    addText(
        slide,
        7.13,
        top - 0.1,
        width,
        0.4,
        ["Each tile: proxy · target · anchor; training Sans above, held-out Serif below"],
        size=12,
        color=MUTED,
    )
    addFootnote(
        slide,
        "24 targets, 96 candidates, seeds 7/19/43; visual model unless noted. "
        "Author-proposed labels, not human judgments. Source: experiments/FINDINGS.md",
    )
    addNotes(
        slide,
        "The pilot showed the ideas work at tiny scale but also that a target-ID model could "
        "match the visual model by memorising targets, and only three unseen targets were "
        "tested. That is why I built the scaled benchmark. The two rows on the right are crops "
        "of the pilot audit figure: a training row where 美 stands in for the top of 差, and a "
        "held-out test row where 本 stands in for the 木 side of 杜.",
    )


def buildScaled(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "At 4,000 candidates the CNN retrieves targets it never saw", "测")
    addColumnChart(
        slide,
        0.6,
        1.55,
        7.6,
        5.15,
        [
            "New target\ncanonical",
            "New target\nproxy",
            "New family\ncanonical",
            "New family\nproxy",
        ],
        [
            ("Visual CNN", [75.2, 67.9, 42.8, 50.7]),
            ("Pixel-overlap rule (no learning)", [9.3, 5.5, 8.0, 4.6]),
        ],
        [CINNABAR, GRAPHITE],
        "Hit@1 over 4,000 candidates (unseen targets)",
    )
    callouts = [
        ("0.025%", "chance Hit@1: one in 4,000"),
        ("0.1%", "Hit@1 when clue images are shuffled: the score depends on clue pixels"),
        (
            "0.835 vs 0.565",
            "MRR, new target vs new family (canonical): unseen component families are harder",
        ),
        ("0.782 → 0.698", "MRR on new-target proxies with the held-out Serif font"),
    ]
    for index, (figure, text) in enumerate(callouts):
        addCallout(slide, 8.55, 1.6 + index * 1.29, 4.18, 1.15, figure, text, figureSize=20)
    addFootnote(
        slide,
        "CNN: means of seeds 7/19/43; pixel rule: one deterministic run. Labels are automatic "
        "Make Me a Hanzi decompositions; a proxy swaps a component for a character sharing it. "
        "A target-ID control scores 0.0% on new targets by construction. Sources: "
        "SCALED_FINDINGS.md, SCALED_BERT_FINDINGS.md",
    )
    addNotes(
        slide,
        "Canonical queries use the real components; proxy queries swap one for a sibling "
        "character that shares the component. On never-trained targets the CNN gets 75.2 and "
        "67.9 percent Hit@1 out of 4,000. The grey bars are a hand-built rule with no "
        "learning: paste each clue's pixels into its half of the canvas and rank by pixel "
        "cosine. It gets 5 to 9 percent, so the training matters. Shuffling the clue images "
        "drops the CNN to 0.1 percent. A target-ID control is 0 on new targets by "
        "construction, so I moved it to the footnote.",
    )


def buildBert(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "Pixels beat frozen BERT embeddings on unseen targets", "形")
    addColumnChart(
        slide,
        0.6,
        1.55,
        7.6,
        5.15,
        [
            "New target\ncanonical",
            "New target\nproxy",
            "New family\ncanonical",
            "New family\nproxy",
        ],
        [("CNN on pixels", [79.0, 70.1, 51.0, 49.9]), ("Frozen BERT tokens", [0.2, 0.1, 0.0, 0.1])],
        [CINNABAR, GRAPHITE],
        "Hit@1 over the 2,914-candidate BERT-covered pool",
    )
    callouts = [
        (
            "4.87 → ~0.20",
            "BERT training loss falls, but validation MRR peaks at 0.014–0.027: "
            "it fits training targets only",
        ),
        (
            "4,000 → 2,914",
            "candidates BERT can represent; 254 components lack a token, e.g. "
            "氵 扌 亻 钅 阝 讠 忄 纟",
        ),
        (
            "5.2% vs 70.1%",
            "Hit@1, new-target proxy, 2,914 pool: hand-built pixel overlap rule vs trained CNN",
        ),
    ]
    for index, (figure, text) in enumerate(callouts):
        addCallout(slide, 8.55, 1.6 + index * 1.72, 4.18, 1.55, figure, text, figureSize=20)
    addFootnote(
        slide,
        "All figures on the 2,914-candidate covered pool, chance 0.034%. CNN vs BERT: matched "
        "architecture, covered training data, 120-epoch budget, seeds 7/19/43. Pixel rule: no "
        "training, one run. Source: SCALED_BERT_FINDINGS.md",
    )
    addNotes(
        slide,
        "Same heads, same loss, same budget; only the glyph feature provider changes. Frozen "
        "BERT input embeddings retrieve almost nothing on unseen targets, and cannot even "
        "express bound radicals like the water radical. A fixed pixel overlap rule is also far "
        "below the trained CNN, so the learning matters.",
    )


def buildValidation(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "Validation: leakage controls for the model, live checks for the app", "验")
    columns = [
        (
            "Is the benchmark score real?",
            [
                "No evaluated target is a training target, sibling or query input (0 of each)",
                "No evaluated target image within L2 1.0 of any training-target image "
                "(Sans render; median distance 7.3 test / 8.2 family)",
                "Shuffled clue images: Hit@1 67.9% → 0.1%",
                "Random-weight encoder: 0.0% validation Hit@1",
                "95% target-bootstrap intervals, 10,000 resamples",
            ],
        ),
        (
            "Does the served app work?",
            [
                "Served checkpoint seed 19: new-target proxy Hit@1 68.3%, Hit@10 95.3%",
                "All 6 example queries return the target at rank 1 through POST /api/search",
                "Search latency ~2 ms median (1–8 ms, 100 local calls, latency_ms field)",
                "API contract tests: tests/app/test_api.py (health, search, errors, examples)",
                "One Dockerfile + docker compose for a reproducible run",
            ],
        ),
    ]
    for index, (head, items) in enumerate(columns):
        left = 0.6 + index * 6.17
        addBox(slide, left, 1.65, 5.96, 4.3, fill=MIST, name=f"validation {head}")
        addSeal(slide, left + 0.3, 1.9, 0.5, "模" if index == 0 else "用", fontSize=18)
        addText(
            slide, left + 1.0, 1.88, 4.7, 0.55, [head], size=19, bold=True, anchor=MSO_ANCHOR.MIDDLE
        )
        addText(
            slide,
            left + 0.3,
            2.7,
            5.4,
            3.8,
            items,
            size=15,
            color=SLATE,
            bullets=True,
            spaceAfter=9,
        )
    addFootnote(
        slide,
        "Left: SCALED_FINDINGS.md leakage checks. Right: seed-19 run file "
        "(results_scaled/runs/visual-19.json) and local API runs of the MVP.",
    )
    addNotes(
        slide,
        "Functionality was validated two ways: the model with leakage controls on a held-out "
        "benchmark, and the app by running the example queries through the real API and by "
        "contract tests.",
    )


DEMO_DIR = ROOT / "docs" / "demo"
VIDEO = DEMO_DIR / "sishi_demo.mp4"
FRAMES = DEMO_DIR / "frames"
ASSETS = Path(__file__).resolve().parent / "assets"
LIVE_URL = "http://localhost:8001"

EXAMPLES = [
    ("村", "木 L + 寸 R", "1", "0.927"),
    ("妈", "女 L + 码 R", "1", "0.926"),
    ("情", "恒 L + 青 R", "1", "0.966"),
    ("眼", "目 L + 根 R", "1", "0.933"),
    ("泉", "白 T + 泵 B", "1", "0.904"),
    ("震", "雨 T + 辰 B", "1", "0.918"),
    ("场", "土 L + 勿 R", "58", "miss"),
]


def findFrame(*keys: str) -> Path | None:
    frames = sorted(FRAMES.glob("*.png")) if FRAMES.exists() else []
    for key in keys:
        match = next((f for f in frames if key in f.stem), None)
        if match:
            return match
    return None


def posterFrame() -> Path:
    frame = findFrame("query-built", "title")
    if frame:
        return frame
    poster = ASSETS / "poster.png"
    if not poster.exists():
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-ss",
                "5",
                "-i",
                str(VIDEO),
                "-frames:v",
                "1",
                str(poster),
            ],
            check=True,
        )
    return poster


def videoAspect() -> float:
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0",
            str(VIDEO),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    width, height = (int(v) for v in probe.stdout.strip().split(",")[:2])
    return width / height


DEMO_BEATS = [
    ("情", "恒 left + 青 right: rank\u00a01. 恒 stands in for 忄"),
    ("泉", "白 top + 泵 bottom: rank\u00a01. 泵 only shares the 水"),
    ("震", "雨 top + 辰 bottom: real parts, rank\u00a01"),
    ("复", "click a card: the character is copied"),
    ("场", "honest failure: 土 + 勿 ranks 58"),
]


def buildDemoVideo(prs) -> None:
    slide = newSlide(prs, dark=True)
    addTitle(slide, "Demo: the real model in the browser", "演", dark=True)
    left, top, maxW, maxH = 0.6, 1.55, 8.3, 5.2
    if VIDEO.exists():
        aspect = videoAspect()
        width = min(maxW, maxH * aspect)
        height = width / aspect
        movie = slide.shapes.add_movie(
            str(VIDEO),
            Inches(left),
            Inches(top),
            Inches(width),
            Inches(height),
            poster_frame_image=str(posterFrame()),
            mime_type="video/mp4",
        )
        movie.name = "demo video"
    else:
        addBox(slide, left, top, maxW, maxW * 9 / 16, fill=SLATE, name="demo video missing")
        addText(
            slide,
            left,
            top,
            maxW,
            maxW * 9 / 16,
            [f"Video not found: {VIDEO.name}"],
            size=18,
            color=PAPER,
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
        )
    addText(slide, 9.2, 1.55, 3.5, 0.4, ["In the video"], size=16, bold=True, color=PAPER)
    for index, (glyph, text) in enumerate(DEMO_BEATS):
        rowTop = 2.05 + index * 0.9
        addSeal(slide, 9.2, rowTop, 0.55, glyph, fill=CINNABAR if index < 4 else SLATE, fontSize=20)
        addText(
            slide,
            9.9,
            rowTop - 0.12,
            2.83,
            0.8,
            [text],
            size=14,
            color=PAPER,
            anchor=MSO_ANCHOR.MIDDLE,
        )
    addFootnote(
        slide,
        f"Click the video to play. If it will not play, use the next slide or go live: {LIVE_URL}",
        dark=True,
    )
    addNotes(
        slide,
        "Click the video; it runs about 90 seconds against the live seed-19 model. First the "
        "problem: you can see a character but can't type it. Then the core idea: 情, where 恒 "
        "stands in for the heart radical 忄 that most keyboards won't give you alone; 情 is "
        "rank 1. Then 泉, a top/bottom layout where 泵 only shares the 水 at its bottom, and "
        "震 from its real parts 雨 and 辰. None of these targets were in training. Clicking a "
        "card copies the character. Last, the honest failure: 场 from 土 plus 勿 ranks 58, "
        "because the dictionary says 勿 but the drawn right side of 场 has one stroke fewer; "
        "my labels come from a decomposition dictionary, not human judgement. In the result "
        "cards, the dotted box before the parts, as in ⿰忄青, is the left-right layout "
        "symbol, not a missing glyph. If the video fails, go to the next slide or open "
        + LIVE_URL
        + ".",
    )


def addFramedPicture(
    slide: Slide,
    path: Path,
    x: float,
    y: float,
    w: float,
    box: tuple[int, int, int, int] | None = None,
) -> float:
    buffer = io.BytesIO()
    with Image.open(path) as image:
        cropped = image.crop(box) if box else image
        cropped.save(buffer, format="PNG")
        h = w * cropped.height / cropped.width
    buffer.seek(0)
    addBox(
        slide,
        x - 0.04,
        y - 0.04,
        w + 0.08,
        h + 0.08,
        fill=LINE,
        radius=0.02,
        name=f"frame {path.stem}",
    )
    picture = slide.shapes.add_picture(buffer, Inches(x), Inches(y), Inches(w), Inches(h))
    picture.name = f"screenshot {path.stem}"
    return h


def buildDemoFallback(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "Live demo fallback: the running app", "用")
    query = findFrame("query-built") or ASSETS / "app_clues.png"
    results = findFrame("qing-results") or ASSETS / "app_results.png"
    width = 5.9
    queryHeight = addFramedPicture(slide, query, 0.6, 1.6, width, (70, 0, 1210, 545))
    resultsHeight = addFramedPicture(slide, results, 12.73 - width, 1.6, width, (60, 0, 1220, 662))
    addText(
        slide,
        0.6,
        1.68 + queryHeight,
        width,
        0.6,
        [
            "Query: 恒 LEFT + 青 RIGHT",
            "⿰ in the result cards = left-right layout symbol, not a missing glyph",
        ],
        size=13,
        color=MUTED,
    )
    addText(
        slide,
        12.73 - width,
        1.68 + resultsHeight,
        width,
        0.35,
        ["Result: 情 at #1, 4,000 characters ranked in milliseconds"],
        size=13,
        color=MUTED,
    )
    panelTop = 1.6 + resultsHeight + 0.45
    panelBottom = 6.6
    chipW, chipGap = 1.1, 0.11
    rowLeft = 12.73 - len(EXAMPLES) * chipW - (len(EXAMPLES) - 1) * chipGap
    addBox(slide, 0.6, panelTop, rowLeft - 0.85, panelBottom - panelTop, fill=INK, name="live url")
    addText(slide, 0.8, panelTop + 0.12, 3.0, 0.3, ["Live"], size=12, bold=True, color=GRAPHITE)
    addText(slide, 0.8, panelTop + 0.42, 3.0, 0.45, [LIVE_URL], size=17, bold=True, color=PAPER)
    addText(
        slide,
        0.8,
        panelTop + 0.95,
        3.0,
        0.5,
        ["docker run --rm -p 8001:8000 sishi:demo"],
        size=11,
        color=GRAPHITE,
    )
    for index, (target, clues, rank, score) in enumerate(EXAMPLES):
        left = rowLeft + index * (chipW + chipGap)
        miss = rank != "1"
        accent = CINNABAR if miss else INK
        addBox(
            slide,
            left,
            panelTop,
            chipW,
            panelBottom - panelTop,
            fill=BLUSH if miss else MIST,
            name=f"example {target}",
        )
        lines = [
            ([target], 24, accent, False, 0.04, 0.5),
            ([clues], 12, SLATE, False, 0.54, 0.3),
            ([f"#{rank} · {score}"], 13, accent, True, 0.84, 0.3),
        ]
        for text, size, color, bold, offset, height in lines:
            addText(
                slide,
                left,
                panelTop + offset,
                chipW,
                height,
                text,
                size=size,
                color=color,
                bold=bold,
                align=PP_ALIGN.CENTER,
            )
    addFootnote(
        slide,
        "Screens from the real app (seed-19 checkpoint). Ranks and scores via POST /api/search; "
        "all six examples are held-out targets. 场 is the known failure (label vs pixels).",
    )
    addNotes(
        slide,
        "Fallback if the video does not play: these are screens of the running app. Better, "
        "open " + LIVE_URL + " (port 8001 tonight because 8000 is taken on this laptop; the "
        "compose default is 8000). Click the 情 example, show the pinyin and definition, click "
        "the card to copy. The strip shows all six example queries at rank 1, and the failure "
        "场 at rank 58: the dictionary says 土 + 勿, but the drawn right side has one stroke "
        "fewer than 勿, so the model ranks 场 at 58; only its top hit 垧 shares the 土 side, "
        "and most of the top 10 match the hooked right-hand stroke shape instead.",
    )


def buildLearning(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "What I learned", "学")
    columns = [
        (
            "About users and the market",
            [
                "Strong tools exist when you know the sound, the strokes or have a camera; the gap "
                "is remembering a shape",
                "Look-alike + position matches how learners describe characters, but is not yet "
                "tested with real users",
                "Need is episodic, so the tool must be instant and free: a browser app, no login",
                "Labels are the bottleneck: automatic labels are cheap, human judgments are not",
            ],
        ),
        (
            "About what a deep network can do",
            [
                "Pixels carry shape; frozen token embeddings do not (BERT ~0% on unseen targets)",
                "A tiny CNN (75,840 parameters) is enough for structural look-alikes",
                "Controls change conclusions: an ID model scored 92.6% Hit@5 on pilot edges yet 0% "
                "on new targets",
                "Budget matters: the covered CNN went 15.0% → 70.1% Hit@1 when its cap matched "
                "BERT's",
                "Hard negatives can stall training: 50% hard negatives stayed at chance",
            ],
        ),
    ]
    for index, (head, items) in enumerate(columns):
        left = 0.6 + index * 6.17
        addBox(slide, left, 1.65, 5.96, 4.4, fill=MIST, name=f"learning {head}")
        addSeal(slide, left + 0.3, 1.9, 0.5, "市" if index == 0 else "脑", fontSize=18)
        addText(
            slide, left + 1.0, 1.88, 4.7, 0.55, [head], size=19, bold=True, anchor=MSO_ANCHOR.MIDDLE
        )
        addText(
            slide,
            left + 0.3,
            2.7,
            5.4,
            3.95,
            items,
            size=14,
            color=SLATE,
            bullets=True,
            spaceAfter=8,
        )
    addNotes(
        slide,
        "Market lesson: the gap is shape memory, and use is occasional. DNN lessons: pixel "
        "input is what makes unseen targets retrievable; controls and matched budgets changed "
        "what I could honestly claim.",
    )


def buildLimits(prs) -> None:
    slide = newSlide(prs)
    addTitle(slide, "Limitations and next steps", "进")
    addText(slide, 0.6, 1.4, 5.6, 0.4, ["Limitation"], size=14, bold=True, color=MUTED)
    addText(slide, 7.0, 1.4, 5.7, 0.4, ["Next step"], size=14, bold=True, color=CINNABAR)
    pairs = [
        (
            "Labels are automatic structural hypotheses (an exact shared component), not "
            "human-judged",
            "Collect human-judged look-alike queries, including loose look-alikes like 恒 for 忄",
        ),
        (
            "Pool of 4,000 two-part left-right or top-bottom characters, of 7,451 eligible",
            "Grow in stages toward the intended 30,000; add enclosures and deeper decompositions",
        ),
        (
            "Font shift hurts: Serif drops new-target proxy MRR 0.782 → 0.698",
            "Train on more fonts; test mixed-font query and candidate",
        ),
        (
            "A misleading clue pulls the target down (pilot MRR 0.705 → 0.615)",
            "Noisy-clue training and confidence-weighted pooling",
        ),
        (
            "Under-trained: the best epoch was the final epoch",
            "Train longer, then retest hard negatives and direction",
        ),
    ]
    for index, (limit, step) in enumerate(pairs):
        top = 1.9 + index * 0.88
        addBox(slide, 0.6, top, 5.9, 0.8, fill=MIST, name=f"limit {index + 1}")
        addText(slide, 0.8, top, 5.55, 0.8, [limit], size=14, color=INK, anchor=MSO_ANCHOR.MIDDLE)
        addArrow(slide, 6.58, top + 0.4, 6.92, top + 0.4, color=CINNABAR)
        addBox(slide, 7.0, top, 5.73, 0.8, fill=BLUSH, name=f"step {index + 1}")
        addText(slide, 7.2, top, 5.4, 0.8, [step], size=14, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    addText(
        slide,
        0.6,
        6.4,
        12.13,
        0.5,
        ["Thank you · Questions?"],
        size=18,
        bold=True,
        color=CINNABAR,
        align=PP_ALIGN.RIGHT,
    )
    addNotes(
        slide,
        "The biggest open question is whether real users' look-alikes behave like the "
        "structural proxies in the benchmark. That needs a human-judged query set.",
    )


def buildDeck() -> Path:
    prs = Presentation()
    prs.slide_width = Emu(Inches(13.333))
    prs.slide_height = Emu(Inches(7.5))
    prs.core_properties.title = "SiShi 似识: find the Han character you can see but can't type"
    prs.core_properties.author = "Brandon Randle"
    for build in (
        buildTitle,
        buildWhy,
        buildHow,
        buildCommunity,
        buildMaturity,
        buildFeatures,
        buildArchitecture,
        buildModel,
        buildDemoVideo,
        buildDemoFallback,
        buildPilot,
        buildScaled,
        buildBert,
        buildValidation,
        buildLearning,
        buildLimits,
    ):
        build(prs)
    prs.save(OUT)
    return OUT


if __name__ == "__main__":
    print(buildDeck())
