import io
import logging
import re
from pathlib import Path
from typing import Any, Dict, Optional
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

logger = logging.getLogger(__name__)

# Orato AI Charcoal + Muted Electric Blue / Indigo Palette
CHARCOAL = colors.HexColor("#18181B")
ACCENT = colors.HexColor("#6475D9")
ACCENT_DARK = colors.HexColor("#414D91")
CHARCOAL_ALT = colors.HexColor("#27272A")
SLATE_700 = colors.HexColor("#3F3F46")
SLATE_500 = colors.HexColor("#71717A")
SLATE_100 = colors.HexColor("#F4F4F5")
BORDER = colors.HexColor("#D4D4D8")
WARN_BG = colors.HexColor("#FEF3C7")
WARN_TXT = colors.HexColor("#92400E")

_FONTS_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
_REGISTERED_FONTS: set[str] = set()
_FONTS_INITIALIZED = False

_FONT_FILES = {
    "NotoSans": "NotoSans-Regular.ttf",
    "NotoSans-Bold": "NotoSans-Bold.ttf",
    "NotoSansTelugu": "NotoSansTelugu-Regular.ttf",
    "NotoSansTelugu-Bold": "NotoSansTelugu-Bold.ttf",
    "NotoSansDevanagari": "NotoSansDevanagari-Regular.ttf",
    "NotoSansTamil": "NotoSansTamil-Regular.ttf",
    "NotoSansKannada": "NotoSansKannada-Regular.ttf",
}

# Script Unicode blocks mapped to registered font names (regular, bold)
_SCRIPT_RUN_RE = re.compile(
    r"([\u0C00-\u0C7F]+)|([\u0900-\u097F]+)|([\u0B80-\u0BFF]+)|([\u0C80-\u0CFF]+)"
)


def _ensure_fonts_registered() -> None:
    global _FONTS_INITIALIZED
    if _FONTS_INITIALIZED:
        return
    for font_name, filename in _FONT_FILES.items():
        font_path = _FONTS_DIR / filename
        if font_path.is_file():
            try:
                pdfmetrics.registerFont(TTFont(font_name, str(font_path)))
                _REGISTERED_FONTS.add(font_name)
            except Exception as exc:
                logger.warning("Failed registering PDF font '%s' from %s: %s", font_name, font_path, exc)
        else:
            logger.warning("Bundled PDF font missing: %s", font_path)
    _FONTS_INITIALIZED = True


def _base_font(bold: bool = False) -> str:
    if bold and "NotoSans-Bold" in _REGISTERED_FONTS:
        return "NotoSans-Bold"
    if "NotoSans" in _REGISTERED_FONTS:
        return "NotoSans"
    return "Helvetica-Bold" if bold else "Helvetica"


def _script_font(group_idx: int, bold: bool = False) -> Optional[str]:
    if group_idx == 1:  # Telugu
        if bold and "NotoSansTelugu-Bold" in _REGISTERED_FONTS:
            return "NotoSansTelugu-Bold"
        return "NotoSansTelugu" if "NotoSansTelugu" in _REGISTERED_FONTS else None
    if group_idx == 2:  # Devanagari (Hindi)
        return "NotoSansDevanagari" if "NotoSansDevanagari" in _REGISTERED_FONTS else None
    if group_idx == 3:  # Tamil
        return "NotoSansTamil" if "NotoSansTamil" in _REGISTERED_FONTS else None
    if group_idx == 4:  # Kannada
        return "NotoSansKannada" if "NotoSansKannada" in _REGISTERED_FONTS else None
    return None


def _esc(val: Any, bold: bool = False) -> str:
    """
    XML-escapes text and wraps Indic/Telugu script runs in embedded Noto Sans TTF <font> tags
    so English and multilingual text render cleanly inside the same ReportLab Paragraph.
    """
    if val is None:
        return ""
    text = str(val)
    text = (
        text.replace("\u2192", "->")
        .replace("\u2265", ">=")
        .replace("\u2264", "<=")
        .replace("\u2014", " - ")
        .replace("\u2013", "-")
    )

    out_parts = []
    pos = 0
    for match in _SCRIPT_RUN_RE.finditer(text):
        start, end = match.span()
        if start > pos:
            out_parts.append(escape(text[pos:start]))
        group_idx = match.lastindex or 0
        chunk = escape(match.group(0))
        font_name = _script_font(group_idx, bold=bold)
        if font_name:
            out_parts.append(f'<font name="{font_name}">{chunk}</font>')
        else:
            out_parts.append(chunk)
        pos = end
    if pos < len(text):
        out_parts.append(escape(text[pos:]))
    return "".join(out_parts)


def _format_mode(mode: str) -> str:
    return {
        "free_speech": "Free Speech Analysis",
        "interview": "Interview Practice",
        "presentation": "Presentation Practice",
        "daily": "Daily Speaking Practice",
    }.get(mode or "free_speech", (mode or "Free Speech").replace("_", " ").title())


class BrandedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int):
        self.saveState()
        bold_font = _base_font(bold=True)
        reg_font = _base_font(bold=False)

        # Top accent strip
        self.setFillColor(CHARCOAL)
        self.rect(0, 778, 612, 14, stroke=0, fill=1)
        self.setFillColor(ACCENT)
        self.rect(0, 774, 180, 4, stroke=0, fill=1)

        # Header text positioned dynamically using exact rendered width (prevents overlap)
        brand = "ORATO AI"
        self.setFont(bold_font, 8.5)
        self.setFillColor(CHARCOAL)
        self.drawString(50, 756, brand)
        brand_w = self.stringWidth(brand, bold_font, 8.5)
        self.setFont(reg_font, 8.5)
        self.setFillColor(SLATE_500)
        self.drawString(50 + brand_w + 6, 756, "- Speech Intelligence & Communication Coaching Report")
        self.setStrokeColor(BORDER)
        self.setLineWidth(0.5)
        self.line(50, 746, 562, 746)

        # Footer
        self.line(50, 50, 562, 50)
        self.setFont(reg_font, 8)
        self.setFillColor(SLATE_500)
        self.drawString(50, 36, "Orato AI | Measured metrics are deterministic; AI feedback source is explicitly labelled.")
        self.drawRightString(562, 36, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def build_evaluation_pdf(
    eval_data: Dict[str, Any],
    historical_context: Optional[Dict[str, Any]] = None,
) -> io.BytesIO:
    """
    Compiles a professionally styled multi-section PDF report with embedded Noto Sans
    Unicode fonts (English, Telugu, Devanagari, Tamil, Kannada), XML-safe escaping,
    explicit paragraph leading, and clean pagination.
    """
    _ensure_fonts_registered()
    f_reg = _base_font(bold=False)
    f_bold = _base_font(bold=True)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=50,
        rightMargin=50,
        topMargin=74,
        bottomMargin=68,
    )

    styles = getSampleStyleSheet()
    s_title = ParagraphStyle(
        "Title",
        parent=styles["Normal"],
        fontName=f_bold,
        fontSize=20,
        leading=26,
        textColor=CHARCOAL,
        spaceAfter=5,
    )
    s_sub = ParagraphStyle(
        "Sub",
        parent=styles["Normal"],
        fontName=f_reg,
        fontSize=9,
        leading=13.5,
        textColor=SLATE_500,
        spaceAfter=14,
    )
    s_h2 = ParagraphStyle(
        "H2",
        parent=styles["Normal"],
        fontName=f_bold,
        fontSize=11.5,
        leading=16,
        textColor=CHARCOAL,
        spaceBefore=14,
        spaceAfter=6,
        keepWithNext=True,
    )
    s_body = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName=f_reg,
        fontSize=9,
        leading=14.5,
        textColor=SLATE_700,
        spaceAfter=6,
        splitLongWords=1,
    )
    s_small = ParagraphStyle(
        "Small",
        parent=styles["Normal"],
        fontName=f_reg,
        fontSize=7.8,
        leading=12,
        textColor=SLATE_500,
        spaceBefore=4,
        spaceAfter=6,
        splitLongWords=1,
    )
    s_bullet = ParagraphStyle(
        "Bullet",
        parent=s_body,
        leftIndent=14,
        firstLineIndent=-9,
        spaceAfter=5,
    )
    s_notice = ParagraphStyle(
        "Notice",
        parent=styles["Normal"],
        fontName=f_bold,
        fontSize=8.2,
        leading=12.5,
        textColor=WARN_TXT,
        spaceAfter=0,
    )
    s_notice_ok = ParagraphStyle(
        "NoticeOk",
        parent=styles["Normal"],
        fontName=f_bold,
        fontSize=8.2,
        leading=12.5,
        textColor=CHARCOAL,
        spaceAfter=0,
    )

    s_th = ParagraphStyle(
        "TH",
        parent=styles["Normal"],
        fontName=f_bold,
        fontSize=8.5,
        leading=12,
        textColor=colors.white,
        spaceAfter=0,
    )
    s_cell = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontName=f_reg,
        fontSize=8.2,
        leading=13,
        textColor=SLATE_700,
        spaceAfter=0,
        splitLongWords=1,
    )
    s_cell_bold = ParagraphStyle(
        "CellBold",
        parent=s_cell,
        fontName=f_bold,
        textColor=CHARCOAL,
    )
    s_cell_score = ParagraphStyle(
        "CellScore",
        parent=s_cell,
        fontName=f_bold,
        textColor=ACCENT_DARK,
    )
    s_kpi_label = ParagraphStyle(
        "KpiLabel",
        parent=styles["Normal"],
        fontName=f_bold,
        fontSize=6.8,
        leading=9.5,
        textColor=SLATE_500,
        spaceAfter=2,
    )
    s_kpi_score = ParagraphStyle(
        "KpiScore",
        parent=styles["Normal"],
        fontName=f_bold,
        fontSize=17,
        leading=21,
        textColor=ACCENT_DARK,
        spaceAfter=0,
    )
    s_kpi_val = ParagraphStyle(
        "KpiVal",
        parent=styles["Normal"],
        fontName=f_bold,
        fontSize=10.5,
        leading=14,
        textColor=CHARCOAL,
        spaceAfter=0,
    )

    scores = eval_data.get("scores", {}) or {}
    metrics = eval_data.get("metrics", {}) or {}
    acoustic = eval_data.get("acoustic", {}) or {}
    feedback = eval_data.get("feedback", {}) or {}
    content_fb = eval_data.get("contentFeedback", {}) or {}
    ai_source = eval_data.get("aiSource", "fallback")
    mode_label = _format_mode(eval_data.get("practiceMode", "free_speech"))

    story = []

    # Cover / Header summary
    story.append(Paragraph("Speech Evaluation Report", s_title))
    meta_line = (
        f"{_esc(mode_label)} &nbsp;|&nbsp; {_esc(eval_data.get('date', ''))} "
        f"&nbsp;|&nbsp; Session ID: {_esc(str(eval_data.get('id', ''))[:8])}"
    )
    story.append(Paragraph(meta_line, s_sub))

    if eval_data.get("promptText") or eval_data.get("topic"):
        topic_text = eval_data.get("topic") or ""
        prompt_text = eval_data.get("promptText") or ""
        label_str = f"<b>Topic / Prompt:</b> {_esc(topic_text)}"
        if prompt_text and prompt_text != topic_text:
            label_str += f" - {_esc(prompt_text)}"
        prompt_tbl = Table([[Paragraph(label_str, s_cell)]], colWidths=[512])
        prompt_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), SLATE_100),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LINEBEFORE", (0, 0), (0, -1), 3, ACCENT),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(prompt_tbl)
        story.append(Spacer(1, 12))

    # Hero KPI Strip
    overall = int(scores.get("overall", 0))
    kpi_data = [
        [
            [Paragraph("OVERALL SCORE", s_kpi_label), Paragraph(f"{overall}/100", s_kpi_score)],
            [Paragraph("CATEGORY", s_kpi_label), Paragraph(_esc(eval_data.get("performance_category", "Average"), bold=True), s_kpi_val)],
            [Paragraph("SPEAKING PACE", s_kpi_label), Paragraph(f"{int(eval_data.get('wpm', 0))} WPM", s_kpi_val)],
            [Paragraph("DURATION / WORDS", s_kpi_label), Paragraph(f"{float(eval_data.get('duration', 0)):.1f}s | {int(eval_data.get('wordCount', 0))}w", s_kpi_val)],
        ]
    ]
    kpi_tbl = Table(kpi_data, colWidths=[128, 128, 128, 128])
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SLATE_100),
        ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 8))

    # Metric-Wise Breakdown Table
    story.append(Paragraph("Metric-Wise Score Breakdown", s_h2))
    weights = metrics.get("weights", {}) or {}
    metric_rows = [
        [
            Paragraph("Dimension", s_th),
            Paragraph("Score", s_th),
            Paragraph("Weight", s_th),
            Paragraph("Key Measured Detail", s_th),
        ],
        [
            "Fluency",
            f"{int(scores.get('fluency', 0))}/100",
            f"{int(round(weights.get('fluency', 0.22) * 100))}%",
            (metrics.get("fluency") or {}).get("explanation", f"{eval_data.get('wpm', 0)} WPM, {eval_data.get('fillerCount', 0)} fillers"),
        ],
        [
            "Clarity",
            f"{int(scores.get('clarity', 0))}/100",
            f"{int(round(weights.get('clarity', 0.22) * 100))}%",
            (metrics.get("clarity") or {}).get("explanation", "Sentence structure and readability analysis."),
        ],
        [
            "Vocabulary",
            f"{int(scores.get('vocabulary', 0))}/100",
            f"{int(round(weights.get('vocabulary', 0.16) * 100))}%",
            (metrics.get("vocabulary") or {}).get("explanation", "Word diversity and repetition check."),
        ],
        [
            "Delivery (Audio)",
            f"{int(scores.get('delivery', 0))}/100" if (metrics.get("delivery") or {}).get("measured", acoustic.get("measured", False)) else "N/A",
            f"{int(round(weights.get('delivery', 0.22) * 100))}%" if weights.get("delivery") else "-",
            (metrics.get("delivery") or {}).get("explanation", "Acoustic delivery metrics from audio signal analysis."),
        ],
        [
            "Grammar",
            f"{int(scores.get('grammar', 0))}/100",
            f"{int(round(weights.get('grammar', 0.18) * 100))}%",
            (metrics.get("grammar") or {}).get("explanation", "Rule-based grammar and structure checks."),
        ],
    ]
    if scores.get("pronunciation") is not None:
        metric_rows.append([
            "Pronunciation Proxy*",
            f"{int(scores['pronunciation'])}/100",
            "Info",
            (metrics.get("pronunciation") or {}).get("explanation", "ASR intelligibility proxy."),
        ])
    if scores.get("content") is not None:
        metric_rows.append([
            "Content Structure*",
            f"{int(scores['content'])}/100",
            "Separate",
            "Evaluated separately from spoken communication quality.",
        ])

    wrapped_rows = [metric_rows[0]]
    for row in metric_rows[1:]:
        wrapped_rows.append([
            Paragraph(_esc(row[0], bold=True), s_cell_bold),
            Paragraph(_esc(row[1], bold=True), s_cell_score),
            Paragraph(_esc(row[2]), s_cell),
            Paragraph(_esc(row[3]), s_cell),
        ])

    m_tbl = Table(wrapped_rows, colWidths=[106, 56, 54, 296], repeatRows=1, splitByRow=1)
    m_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), CHARCOAL),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_100]),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(m_tbl)
    story.append(
        Paragraph(
            "*Pronunciation Proxy is an ASR-based intelligibility indicator (not phoneme-level forced alignment). "
            "Content Structure is scored independently from communication delivery.",
            s_small,
        )
    )

    # Acoustic Signals Table
    if acoustic.get("measured"):
        story.append(Paragraph("Acoustic Delivery Measurements (Audio Signal Analysis)", s_h2))
        ac_rows = [
            [
                Paragraph("Pitch Variation", s_cell_bold),
                Paragraph(f"{_esc(acoustic.get('pitchVariationLabel', 'N/A'))} ({_esc(acoustic.get('pitchMeanHz', '-'))} Hz median)", s_cell),
                Paragraph("Volume Consistency", s_cell_bold),
                Paragraph(f"{_esc(acoustic.get('volumeConsistencyScore', '-'))}/100 ({_esc(acoustic.get('energyLabel', ''))})", s_cell),
            ],
            [
                Paragraph("Speaking Ratio", s_cell_bold),
                Paragraph(f"{int(round(float(acoustic.get('speechRatio', 0)) * 100))}% voiced ({_esc(acoustic.get('speakingDurationSeconds', 0))}s)", s_cell),
                Paragraph("Pauses", s_cell_bold),
                Paragraph(f"{_esc(acoustic.get('pauseCount', 0))} total | {_esc(acoustic.get('longPauseCount', 0))} long (&gt;=1.2s)", s_cell),
            ],
            [
                Paragraph("Rhythm Score", s_cell_bold),
                Paragraph(f"{_esc(acoustic.get('rhythmScore', '-'))}/100", s_cell),
                Paragraph("Audio Quality", s_cell_bold),
                Paragraph(f"{_esc(acoustic.get('audioQualityLabel', 'Good'))} | {_esc(acoustic.get('dynamicRangeDb', 0))} dB range", s_cell),
            ],
        ]
        ac_tbl = Table(ac_rows, colWidths=[106, 150, 108, 148])
        ac_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), SLATE_100),
            ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(ac_tbl)
        story.append(Spacer(1, 6))

    # Historical Comparison
    if historical_context and historical_context.get("totalEvaluations", 0) >= 2:
        story.append(Paragraph("Historical Comparison", s_h2))
        avg_all = historical_context.get("avgOverall", 0)
        diff = round(overall - avg_all, 1)
        sign = "+" if diff >= 0 else ""
        comp_text = (
            f"Across <b>{historical_context['totalEvaluations']}</b> recorded sessions, your average overall score is "
            f"<b>{avg_all}/100</b> (best: <b>{historical_context.get('bestScore', overall)}/100</b>). "
            f"This session is <b>{sign}{diff} pts</b> versus your historical average."
        )
        story.append(Paragraph(comp_text, s_body))

    # Page 2: Transcript & AI Coaching
    story.append(PageBreak())
    story.append(Paragraph("AI Coaching & Action Plan", s_title))

    src_label = (
        "Source: Google Gemini AI (qualitative coaching; numeric scores are deterministic)"
        if ai_source == "gemini"
        else "Source: Local Rule-Based Coaching Fallback (Gemini unavailable for this session)"
    )
    src_tbl = Table(
        [[Paragraph(_esc(src_label, bold=True), s_notice_ok if ai_source == "gemini" else s_notice)]],
        colWidths=[512],
    )
    src_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SLATE_100 if ai_source == "gemini" else WARN_BG),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER if ai_source == "gemini" else WARN_TXT),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(src_tbl)
    story.append(Spacer(1, 8))

    story.append(Paragraph("Overall Assessment", s_h2))
    story.append(Paragraph(_esc(feedback.get("overallAssessment") or feedback.get("summary") or "No summary recorded."), s_body))

    def add_bullet_section(title: str, items: list, empty_text: str):
        story.append(Paragraph(_esc(title, bold=True), s_h2))
        if items:
            for item in items:
                story.append(Paragraph(f"&bull; {_esc(item)}", s_bullet))
        elif empty_text:
            story.append(Paragraph(_esc(empty_text), s_small))

    add_bullet_section("Key Strengths", feedback.get("strengths") or [], "No strengths recorded.")
    add_bullet_section("Improvement Areas", feedback.get("improvements") or [], "No major weaknesses flagged.")
    add_bullet_section("Coaching Suggestions", feedback.get("suggestions") or [], "No specific suggestions available.")

    if content_fb and content_fb.get("feedback"):
        add_bullet_section(
            f"Practice Content Structure ({content_fb.get('contentScore', 'N/A')}/100 - separate from communication score)",
            content_fb.get("feedback", []),
            "",
        )

    # Sentence-level corrections
    corrections = feedback.get("sentenceCorrections") or []
    if corrections:
        story.append(Paragraph("Sentence-Level Corrections", s_h2))
        corr_rows = [[
            Paragraph("Original", s_th),
            Paragraph("Improved", s_th),
            Paragraph("Reason", s_th),
        ]]
        for c in corrections[:6]:
            corr_rows.append([
                Paragraph(_esc(c.get("original", "")), s_cell),
                Paragraph(_esc(c.get("corrected", "")), s_cell),
                Paragraph(_esc(c.get("reason", "")), s_cell),
            ])
        ct = Table(corr_rows, colWidths=[164, 184, 164], repeatRows=1, splitByRow=1)
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), CHARCOAL_ALT),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_100]),
            ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(ct)
        story.append(Spacer(1, 6))

    # Vocabulary upgrades
    vocab_alts = feedback.get("vocabularyAlternatives") or []
    if vocab_alts:
        story.append(Paragraph("Vocabulary Upgrade Suggestions", s_h2))
        for va in vocab_alts[:6]:
            alts_str = ", ".join(str(a) for a in (va.get("alternatives") or []))
            tip = va.get("context_tip", "")
            line = f"<b>{_esc(va.get('word', ''), bold=True)}</b> -&gt; {_esc(alts_str)}"
            if tip:
                line += f" <font color='#71717A'>({_esc(tip)})</font>"
            story.append(Paragraph(f"&bull; {line}", s_bullet))

    add_bullet_section(
        "Suggested Practice Exercises",
        feedback.get("practiceRecommendations") or [],
        "Practice a short daily prompt focusing on your lowest-scoring dimension.",
    )

    # Verbatim Transcript
    story.append(Paragraph("Verbatim Transcript", s_h2))
    s_transcript = ParagraphStyle(
        "TranscriptBox",
        parent=s_body,
        fontName=f_reg,
        fontSize=9,
        leading=15,
        textColor=SLATE_700,
        backColor=SLATE_100,
        borderColor=BORDER,
        borderWidth=0.5,
        borderPadding=10,
        spaceBefore=2,
        spaceAfter=6,
        splitLongWords=1,
    )
    transcript_raw = str(eval_data.get("transcript", "") or "").strip()
    if transcript_raw:
        paragraphs = [p.strip() for p in transcript_raw.splitlines() if p.strip()]
        if len(paragraphs) == 1:
            story.append(Paragraph(f'"{_esc(paragraphs[0])}"', s_transcript))
        else:
            for idx, para in enumerate(paragraphs):
                prefix = '"' if idx == 0 else ""
                suffix = '"' if idx == len(paragraphs) - 1 else ""
                story.append(Paragraph(f"{prefix}{_esc(para)}{suffix}", s_transcript))
    else:
        story.append(Paragraph("(No transcript recorded.)", s_small))

    doc.build(story, canvasmaker=BrandedCanvas)
    buffer.seek(0)
    return buffer
