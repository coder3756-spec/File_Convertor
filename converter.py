"""Conversion logic: convert(filename, bytes, target) -> bytes."""
import io
import os
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
from docx import Document
from PIL import Image, ImageSequence
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

TABLES = ["csv", "tsv", "xlsx", "json", "xml", "html"]
TEXTS = ["txt", "md", "docx", "pdf"]
IMAGES = ["png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff", "gif"]
INPUTS = TABLES + TEXTS + IMAGES


def targets(filename):
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext in TABLES:
        out = TABLES + ["md", "txt", "docx", "pdf"]
    elif ext in TEXTS:
        out = ["txt", "docx", "pdf"]
    elif ext in IMAGES:
        out = ["png", "jpg", "webp", "bmp", "tiff", "gif", "pdf"]
    else:
        return []
    return [t for t in out if t != ext]


def _font():
    """Use a Unicode font if the system has one, else Helvetica."""
    windir = os.environ.get("WINDIR", "C:/Windows")
    for path in (f"{windir}/Fonts/arial.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "/System/Library/Fonts/Supplemental/Arial.ttf"):
        if os.path.exists(path):
            pdfmetrics.registerFont(TTFont("Uni", path))
            return "Uni"
    return "Helvetica"


def _decode(data):
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _read_table(ext, data):
    if ext == "xlsx":
        return pd.read_excel(io.BytesIO(data))
    text = io.StringIO(_decode(data))
    if ext in ("csv", "tsv"):
        return pd.read_csv(text, sep="\t" if ext == "tsv" else ",",
                           dtype=str, keep_default_na=False)
    if ext == "json":
        return pd.read_json(text)
    if ext == "xml":
        return pd.read_xml(text)
    return pd.read_html(text)[0]


def _pdf(flowables, page=A4):
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=page, leftMargin=30, rightMargin=30).build(flowables)
    return buf.getvalue()


def _table_pdf(df):
    style = getSampleStyleSheet()["BodyText"]
    style.fontName, style.fontSize, style.leading = _font(), 8, 10
    cell = lambda v: Paragraph(escape(str(v))[:1500], style)
    page = landscape(A4)
    story = []
    # Wide files are split into groups of 8 columns so they stay readable.
    for start in range(0, len(df.columns), 8):
        part = df.iloc[:, start:start + 8]
        rows = [[cell(c) for c in part.columns]]
        rows += [[cell(v) for v in r] for r in part.fillna("").itertuples(index=False)]
        width = (page[0] - 72) / len(part.columns)
        story += [Table(rows, colWidths=[width] * len(part.columns), repeatRows=1,
                        style=[("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]),
                  Spacer(1, 12)]
    return _pdf(story, page)


def _from_table(df, target):
    if target in ("csv", "tsv"):
        return df.to_csv(index=False, sep="\t" if target == "tsv" else ",").encode("utf-8-sig")
    if target == "pdf":
        return _table_pdf(df)
    buf = io.BytesIO()
    if target == "xlsx":
        df.to_excel(buf, index=False)
    elif target == "docx":
        doc = Document()
        table = doc.add_table(rows=len(df) + 1, cols=len(df.columns), style="Table Grid")
        rows = [list(df.columns)] + df.fillna("").values.tolist()
        for row, values in zip(table.rows, rows):
            for c, v in zip(row.cells, values):
                c.text = str(v)
        doc.save(buf)
    elif target == "json":
        return df.to_json(orient="records", indent=2, force_ascii=False).encode("utf-8")
    elif target == "xml":
        safe = df.copy()
        safe.columns = ["c_" + "".join(ch if ch.isalnum() else "_" for ch in str(c))
                        for c in df.columns]
        return safe.to_xml(index=False).encode("utf-8")
    elif target == "html":
        return ('<meta charset="utf-8">' + df.to_html(index=False)).encode("utf-8")
    elif target == "md":
        return df.to_markdown(index=False).encode("utf-8")
    else:
        return df.to_string(index=False).encode("utf-8")
    return buf.getvalue()


def _from_text(ext, data, target):
    if ext == "pdf":
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
        if not text.strip():
            raise ValueError("No text found. This PDF is probably scanned images.")
    elif ext == "docx":
        text = "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    else:
        text = _decode(data)
    if target == "txt":
        return text.encode("utf-8")
    # Remove control characters that Word and PDF reject.
    text = "".join(ch for ch in text if ch in "\n\t" or ord(ch) >= 32)
    if target == "docx":
        doc, buf = Document(), io.BytesIO()
        for line in text.splitlines():
            doc.add_paragraph(line)
        doc.save(buf)
        return buf.getvalue()
    style = getSampleStyleSheet()["BodyText"]
    style.fontName = _font()
    return _pdf([Paragraph(escape(line) or "&nbsp;", style) for line in text.splitlines()]
                or [Spacer(1, 1)])


def _from_image(data, target):
    img = Image.open(io.BytesIO(data))
    buf = io.BytesIO()
    fmt = {"jpg": "JPEG", "tiff": "TIFF"}.get(target, target.upper())
    if target in ("jpg", "pdf", "bmp"):
        frames = []
        for frame in ImageSequence.Iterator(img):
            rgba = frame.convert("RGBA")
            white = Image.new("RGB", rgba.size, "white")
            white.paste(rgba, mask=rgba)
            frames.append(white)
        extra = {"save_all": True, "append_images": frames[1:]} if target == "pdf" else {}
        frames[0].save(buf, fmt, **extra)
    else:
        img.save(buf, fmt)
    return buf.getvalue()


def convert(filename, data, target):
    ext = Path(filename).suffix.lower().lstrip(".")
    if target not in targets(filename):
        raise ValueError(f"Cannot convert .{ext} to .{target}")
    if ext in TABLES:
        return _from_table(_read_table(ext, data), target)
    if ext in IMAGES:
        return _from_image(data, target)
    return _from_text(ext, data, target)
