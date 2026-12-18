"""Forensic PDF report (ReportLab / Platypus)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (Flowable, Image as RLImage, KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

from .. import config

NAVY = colors.HexColor("#0B1224")
BLUE = colors.HexColor("#2F6BFF")
CYAN = colors.HexColor("#22D3EE")
SLATE = colors.HexColor("#475569")
LIGHT = colors.HexColor("#EEF2F9")
LINE = colors.HexColor("#CBD5E1")
STATUS = {
    "suspicious": (colors.HexColor("#FEE2E2"), colors.HexColor("#B91C1C")),
    "inconclusive": (colors.HexColor("#FEF3C7"), colors.HexColor("#B45309")),
    "no_evidence": (colors.HexColor("#DCFCE7"), colors.HexColor("#15803D")),
}
PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
CONTENT_W = PAGE_W - 2 * MARGIN

_REPLACE = {"\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
            "\u2265": ">=", "\u2264": "<=", "\u00d7": "x", "\u2022": "-", "\u2026": "...", "\u2192": "->"}


def _t(value: Any, default: str = "Not available") -> str:
    """Latin-1-safe, XML-escaped text for Paragraphs."""
    if value is None or value == "":
        return default
    text = str(value)
    for a, b in _REPLACE.items():
        text = text.replace(a, b)
    text = text.encode("latin-1", "replace").decode("latin-1")
    return escape(text)


class NumberedCanvas(rl_canvas.Canvas):
    """Canvas that knows the total page count ("Page x of y") and draws the chrome."""

    def __init__(self, *args, investigation_id: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_states: List[dict] = []
        self._investigation_id = investigation_id

    def showPage(self):
        self._saved_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_states)
        for state in self._saved_states:
            self.__dict__.update(state)
            self._draw_chrome(total)
            super().showPage()
        super().save()

    def _draw_chrome(self, total: int) -> None:
        self.saveState()
        # header band
        self.setFillColor(NAVY)
        self.rect(0, PAGE_H - 16 * mm, PAGE_W, 16 * mm, stroke=0, fill=1)
        self.setFillColor(CYAN)
        self.rect(0, PAGE_H - 16.8 * mm, PAGE_W, 0.8 * mm, stroke=0, fill=1)
        self.setFillColor(colors.white)
        self.setFont("Helvetica-Bold", 13)
        self.drawString(MARGIN, PAGE_H - 10.5 * mm, "IMAGEGUARD AI")
        self.setFont("Helvetica", 8.5)
        self.setFillColor(colors.HexColor("#9FB3D9"))
        self.drawRightString(PAGE_W - MARGIN, PAGE_H - 10.2 * mm, "Digital Image Forensic Report")
        # footer
        self.setStrokeColor(LINE)
        self.setLineWidth(0.5)
        self.line(MARGIN, 14 * mm, PAGE_W - MARGIN, 14 * mm)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(SLATE)
        self.drawString(MARGIN, 9.5 * mm, f"Investigation {self._investigation_id}  |  Academic project - not legal or forensic evidence")
        self.drawRightString(PAGE_W - MARGIN, 9.5 * mm, f"Page {self._pageNumber} of {total}")
        self.restoreState()


class ScoreBar(Flowable):
    """Horizontal 0-100 bar with the assessment bands and a marker."""

    def __init__(self, score: float, width: float, height: float = 16):
        super().__init__()
        self.score, self.width, self.height = float(score), width, height

    def wrap(self, aw, ah):
        return self.width, self.height + 12

    def draw(self):
        c = self.canv
        w, h = self.width, self.height
        bands = [(0, config.SCORE_INCONCLUSIVE, "#DCFCE7"), (config.SCORE_INCONCLUSIVE, config.SCORE_SUSPICIOUS, "#FEF3C7"),
                 (config.SCORE_SUSPICIOUS, 100, "#FEE2E2")]
        for lo, hi, col in bands:
            c.setFillColor(colors.HexColor(col))
            c.rect(w * lo / 100, 10, w * (hi - lo) / 100, h, stroke=0, fill=1)
        c.setStrokeColor(LINE)
        c.rect(0, 10, w, h, stroke=1, fill=0)
        x = w * max(0, min(100, self.score)) / 100
        c.setFillColor(NAVY)
        c.rect(x - 1.2, 8, 2.4, h + 4, stroke=0, fill=1)
        c.setFont("Helvetica", 6.5)
        c.setFillColor(SLATE)
        for v in (0, config.SCORE_INCONCLUSIVE, config.SCORE_SUSPICIOUS, 100):
            c.drawCentredString(w * v / 100, 1, f"{v:g}")


def _styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle("h1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=20,
                             textColor=NAVY, spaceAfter=2, leading=24),
        "sub": ParagraphStyle("sub", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, textColor=SLATE, leading=13),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=12.5,
                             textColor=BLUE, spaceBefore=12, spaceAfter=5, leading=15),
        "body": ParagraphStyle("body", parent=base["Normal"], fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#1E293B"), leading=12.5),
        "small": ParagraphStyle("small", parent=base["Normal"], fontName="Helvetica", fontSize=7.8, textColor=SLATE, leading=10.5),
        "cell": ParagraphStyle("cell", parent=base["Normal"], fontName="Helvetica", fontSize=8.3, leading=10.8, textColor=colors.HexColor("#1E293B")),
        "cellb": ParagraphStyle("cellb", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8.3, leading=10.8, textColor=NAVY),
        "cap": ParagraphStyle("cap", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8, alignment=TA_CENTER, textColor=SLATE),
        "bullet": ParagraphStyle("bullet", parent=base["Normal"], fontName="Helvetica", fontSize=8.8, leading=12,
                                 leftIndent=10, bulletIndent=0, textColor=colors.HexColor("#1E293B"), spaceAfter=2.5),
        "badge": ParagraphStyle("badge", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=13, leading=16),
    }


def _fit_image(path: Path, max_w: float, max_h: float) -> Optional[RLImage]:
    try:
        with PILImage.open(path) as im:
            w, h = im.size
    except Exception:
        return None
    scale = min(max_w / w, max_h / h)
    return RLImage(str(path), width=w * scale, height=h * scale)


def _kv_table(rows: List[List[Any]], st: Dict[str, ParagraphStyle], col_w: List[float]) -> Table:
    data = [[Paragraph(f"<b>{_t(k)}</b>", st["cellb"]), Paragraph(_t(v), st["cell"])] for k, v in rows]
    t = Table(data, colWidths=col_w)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, LIGHT]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    return t


def _grid_table(header: List[str], rows: List[List[Any]], st, col_w: List[float]) -> Table:
    data = [[Paragraph(f"<b>{_t(h)}</b>", ParagraphStyle("th", parent=st["cellb"], textColor=colors.white)) for h in header]]
    for r in rows:
        data.append([Paragraph(_t(c, "-"), st["cell"]) for c in r])
    t = Table(data, colWidths=col_w, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    return t


def _fmt_dt(value: Any) -> str:
    if not value:
        return "Not available"
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    except Exception:
        return str(value)


def generate_report(record: Dict[str, Any], findings: Dict[str, Any], metadata: Dict[str, Any],
                    results_dir: Path, output_path: Path) -> Path:
    """Build the PDF for one completed investigation and return its path."""
    st = _styles()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    inv_id = str(record["id"])
    assessment = findings.get("assessment", "inconclusive")
    bg, fg = STATUS.get(assessment, STATUS["inconclusive"])
    label = findings.get("assessment_label", assessment)
    score = float(findings.get("suspicion_score", 0))
    img_info = findings.get("image", {})

    doc = SimpleDocTemplate(
        str(output_path), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=24 * mm, bottomMargin=20 * mm,
        title=f"IMAGEGUARD AI Forensic Report {inv_id}", author="IMAGEGUARD AI",
        subject="Digital image forensic analysis report",
    )
    story: List[Any] = []

    story.append(Paragraph("Image Forensic Analysis Report", st["h1"]))
    story.append(Paragraph(f"Investigation <b>{_t(inv_id)}</b> &nbsp;|&nbsp; generated {_t(_fmt_dt(datetime.utcnow().isoformat()))}", st["sub"]))
    if record.get("is_demo"):
        story.append(Spacer(1, 4))
        story.append(Paragraph("<b>SYNTHETIC DEMONSTRATION</b> - this image was generated by IMAGEGUARD AI for teaching "
                               "purposes and is not real forensic evidence.", st["small"]))
    story.append(Spacer(1, 8))

    # assessment callout
    callout = Table([[Paragraph(f'<font color="{fg.hexval()}">{_t(label)}</font>', st["badge"]),
                      Paragraph(f"Estimated suspicion score<br/><b>{score:.0f} / 100</b>", st["cell"])]],
                    colWidths=[CONTENT_W * 0.68, CONTENT_W * 0.32])
    callout.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 0.8, fg),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    story.append(callout)
    story.append(Spacer(1, 5))
    story.append(ScoreBar(score, CONTENT_W))
    story.append(Paragraph("The score is an algorithmic estimate from heuristic forensic clues. It is not a probability "
                           "and an authentic-looking result does not prove that an image is genuine.", st["small"]))

    # summary
    story.append(Paragraph("1. Investigation summary", st["h2"]))
    rows = [
        ["Investigation ID", inv_id],
        ["Analysis date / time", _fmt_dt(record.get("created_at"))],
        ["Image file name", record.get("original_filename")],
        ["Image dimensions", f"{metadata.get('width', '?')} x {metadata.get('height', '?')} px"
                              + (f" (analysed at {img_info.get('analysis_width')} x {img_info.get('analysis_height')} px)"
                                 if img_info.get("resized") else "")],
        ["Image format", metadata.get("format")],
        ["Analysis method", config.ANALYSIS_LABELS.get(findings.get("analysis_type"), findings.get("analysis_type"))],
        ["Detection category", findings.get("category")],
        ["Suspicious regions", findings.get("region_count")],
        ["Analysis duration", f"{findings.get('duration_seconds', 0):.2f} s"],
        ["Heat-map threshold", f"{findings.get('heat_threshold', config.DEFAULT_HEAT_THRESHOLD):.2f}"],
    ]
    story.append(_kv_table(rows, st, [CONTENT_W * 0.30, CONTENT_W * 0.70]))

    # evidence images
    evidence_heading = Paragraph("2. Visual evidence", st["h2"])
    cell_w = (CONTENT_W - 6 * mm) / 2
    max_h = 66 * mm
    tiles = []
    for caption, name in (("Original image", "original.jpg"), ("Suspicion heat-map", "heatmap.png"),
                          ("Tampering mask (binary)", "mask.png"), ("Overlay of suspicious regions", "overlay.png")):
        im = _fit_image(results_dir / name, cell_w, max_h)
        tiles.append([im if im else Paragraph("Image not available", st["small"]), Paragraph(_t(caption), st["cap"])])
    grid = Table([[tiles[0][0], tiles[1][0]], [tiles[0][1], tiles[1][1]],
                  [tiles[2][0], tiles[3][0]], [tiles[2][1], tiles[3][1]]],
                 colWidths=[cell_w + 3 * mm, cell_w + 3 * mm])
    grid.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                              ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story.append(KeepTogether([evidence_heading, grid]))
    story.append(Paragraph("The heat-map is built from the fused outputs of the analysis methods listed below; the mask "
                           f"keeps pixels with heat >= {findings.get('heat_threshold', 0.5):.2f}. Purple-red areas in the overlay "
                           "mark pixels where at least two clues agree.", st["small"]))

    cm = findings.get("copy_move")
    cm_img = _fit_image(results_dir / "copy_move_matches.jpg", CONTENT_W * 0.78, 80 * mm) if cm else None
    if cm_img is not None:
        block = [Spacer(1, 6), Paragraph("Copy-move keypoint matches", st["cellb"]), Spacer(1, 3), cm_img,
                 Paragraph(f"ORB keypoints: {cm['keypoints']}; pairs after Lowe ratio test: {cm['pairs_after_ratio']}; "
                           f"pairs after spatial filter: {cm['pairs_after_spatial']}; RANSAC inliers: {cm['inliers']}.", st["small"])]
        story.append(KeepTogether(block))

    # methods
    story.append(Paragraph("3. Analysis methods and their contribution", st["h2"]))
    mrows = []
    for m in findings.get("methods", []):
        status = m.get("status", "ok")
        mrows.append([m.get("name"), (m.get("category") or "").replace("_", " "),
                      status,
                      f"{m.get('peak', 0):.2f}" if status == "ok" else "-",
                      f"{m.get('area_percent', 0):.1f}%" if status == "ok" else "-"])
    story.append(_grid_table(["Method", "Category", "Status", "Peak", "Area > 0.5"], mrows, st,
                             [CONTENT_W * 0.44, CONTENT_W * 0.2, CONTENT_W * 0.12, CONTENT_W * 0.12, CONTENT_W * 0.12]))
    breakdown = findings.get("score_breakdown", {})
    if breakdown:
        txt = "; ".join(f"{k.replace('_', ' ')}: {v:.0f}" for k, v in breakdown.items())
        story.append(Spacer(1, 3))
        story.append(Paragraph(f"Per-category scores - {_t(txt)}.", st["small"]))

    # regions
    story.append(Paragraph("4. Suspicious regions", st["h2"]))
    regions = findings.get("regions", [])
    if regions:
        rrows = []
        for r in regions:
            b = r["bbox"]
            rrows.append([r["id"], f"x={b['x']}, y={b['y']}, {b['width']}x{b['height']} px", f"{r['area_percent']:.2f}%",
                          f"{r['mean_heat']:.2f}", r["category_label"],
                          "; ".join(f"{c['name']} ({c['mean_suspicion']:.2f})" for c in r["contributors"]) or "-"])
        story.append(_grid_table(["#", "Location (analysis px)", "Area", "Mean heat", "Category", "Contributing methods"], rrows, st,
                                 [CONTENT_W * 0.05, CONTENT_W * 0.2, CONTENT_W * 0.08, CONTENT_W * 0.1, CONTENT_W * 0.17, CONTENT_W * 0.40]))
    else:
        story.append(Paragraph("No region reached the heat-map threshold.", st["body"]))

    # findings
    story.append(Paragraph("5. Technical findings", st["h2"]))
    for e in findings.get("explanations", []):
        story.append(Paragraph(_t(e), st["bullet"], bulletText="-"))
    for w in findings.get("warnings", []):
        story.append(Paragraph(f"<b>Warning:</b> {_t(w)}", st["bullet"], bulletText="!"))
    gt = findings.get("ground_truth_evaluation")
    if gt:
        story.append(Paragraph(f"Synthetic ground-truth comparison: precision {gt['precision']:.2f}, recall {gt['recall']:.2f}, "
                               f"IoU {gt['iou']:.2f}. {_t(gt.get('note'))}", st["bullet"], bulletText="-"))

    # metadata
    story.append(Paragraph("6. Image metadata", st["h2"]))
    mdrows = [
        ["File name", metadata.get("file_name")],
        ["Format / colour mode", f"{_t(metadata.get('format'))} / {_t(metadata.get('color_mode'))}"],
        ["Dimensions", f"{metadata.get('width')} x {metadata.get('height')} px ({metadata.get('megapixels')} MP)"],
        ["File size", f"{(metadata.get('file_size_bytes') or 0) / 1024:.1f} KB"],
        ["EXIF available", "Yes" if metadata.get("exif_available") else "No"],
        ["Camera make / model", " ".join(x for x in (metadata.get("camera_make"), metadata.get("camera_model")) if x) or None],
        ["Creation timestamp", metadata.get("creation_timestamp")],
        ["Software", metadata.get("software")],
        ["Estimated JPEG quality", metadata.get("estimated_jpeg_quality")],
    ]
    story.append(_kv_table(mdrows, st, [CONTENT_W * 0.30, CONTENT_W * 0.70]))
    for n in metadata.get("notes", []):
        story.append(Paragraph(_t(n), st["small"]))

    # limitations + disclaimer
    story.append(Paragraph("7. Limitations", st["h2"]))
    for lim in findings.get("limitations", []):
        story.append(Paragraph(_t(lim), st["bullet"], bulletText="-"))
    story.append(Paragraph("8. Disclaimer", st["h2"]))
    story.append(Paragraph(
        "IMAGEGUARD AI is an academic computer-vision mini-project. It applies classical image-forensics techniques "
        "(ORB/RANSAC, ELA, noise, illumination, texture and residual analysis) and reports algorithmic estimates, not "
        "proven probabilities. Results must not be used as legal, journalistic or investigative evidence without "
        "independent expert verification. An authentic-looking result does not establish that an image is genuine, and a "
        "suspicious result does not establish that it is forged.", st["body"]))

    doc.build(story, canvasmaker=lambda *a, **k: NumberedCanvas(*a, investigation_id=inv_id, **k))
    return output_path
