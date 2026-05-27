from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas


def build_report_pdf(content: str, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

    page_width, page_height = A4
    left = 48
    top = page_height - 52
    line_height = 18
    max_chars_per_line = 45

    c = canvas.Canvas(str(output_path), pagesize=A4)
    c.setFont("STSong-Light", 11)

    y = top
    for paragraph in content.splitlines():
        line = paragraph.strip()
        if not line:
            y -= line_height
            if y < 60:
                c.showPage()
                c.setFont("STSong-Light", 11)
                y = top
            continue

        for start in range(0, len(line), max_chars_per_line):
            chunk = line[start : start + max_chars_per_line]
            c.drawString(left, y, chunk)
            y -= line_height
            if y < 60:
                c.showPage()
                c.setFont("STSong-Light", 11)
                y = top

    c.save()
    return output_path
