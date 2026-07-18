"""Render a Markdown report (simple heading/bullet subset) to PDF using reportlab."""
import sys
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

STYLES = getSampleStyleSheet()


def render(md_path: Path, pdf_path: Path) -> None:
    doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
    story = []
    for line in md_path.read_text().splitlines():
        stripped = line.strip()
        if not stripped:
            story.append(Spacer(1, 6))
        elif stripped.startswith("# "):
            story.append(Paragraph(stripped[2:], STYLES["Title"]))
        elif stripped.startswith("## "):
            story.append(Paragraph(stripped[3:], STYLES["Heading2"]))
        elif stripped.startswith("- "):
            story.append(Paragraph(f"&bull; {stripped[2:]}", STYLES["Normal"]))
        else:
            story.append(Paragraph(stripped, STYLES["Normal"]))
    doc.build(story)


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]))
