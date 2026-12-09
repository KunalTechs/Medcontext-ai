"""Generate synthetic de-identified sample lab PDFs and chest X-rays for demos/viva."""

from __future__ import annotations

from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent


def _create_sample_lab_pdf(path: Path, title: str, report_date: str, rows: list[tuple[str, str, str, str]]) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((40, 45), title, fontsize=13)
    page.insert_text((40, 68), f"Report Date: {report_date}", fontsize=10)
    page.insert_text((40, 95), "Test Name", fontsize=10)
    page.insert_text((260, 95), "Observed Value", fontsize=10)
    page.insert_text((365, 95), "Unit", fontsize=10)
    page.insert_text((455, 95), "Biological Ref.", fontsize=10)

    y = 125
    for name, val, unit, ref in rows:
        page.insert_text((40, y), name, fontsize=10)
        page.insert_text((275, y), val, fontsize=10)
        page.insert_text((365, y), unit, fontsize=10)
        page.insert_text((455, y), ref, fontsize=10)
        y += 24

    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    doc.close()


def _create_sample_xray(path: Path, effusion: bool = True) -> None:
    img = Image.new("L", (320, 320), color=28)
    draw = ImageDraw.Draw(img)
    draw.ellipse([30, 45, 138, 255], fill=95)
    draw.ellipse([182, 45, 290, 255], fill=95)
    draw.rectangle([138, 60, 182, 255], fill=195)
    if effusion:
        draw.chord([185, 165, 288, 260], start=0, end=180, fill=165)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(path), format="PNG")


def main() -> None:
    visit1_rows = [
        ("Hemoglobin (Hb)", "10.2", "g/dL", "13.0 - 17.0"),
        ("Total Leukocyte Count (TLC)", "15600", "cells/cumm", "4000 - 11000"),
        ("Platelet Count", "2.15", "lakhs/cumm", "1.5 - 4.5"),
        ("Fasting Blood Sugar", "146", "mg/dL", "70 - 99"),
        ("Serum Creatinine", "1.8", "mg/dL", "0.7 - 1.3"),
        ("Serum Potassium (K+)", "5.8", "mmol/L", "3.5 - 5.1"),
    ]
    visit2_rows = [
        ("Hemoglobin (Hb)", "12.9", "g/dL", "13.0 - 17.0"),
        ("Total Leukocyte Count (TLC)", "8400", "cells/cumm", "4000 - 11000"),
        ("Platelet Count", "2.40", "lakhs/cumm", "1.5 - 4.5"),
        ("Fasting Blood Sugar", "94", "mg/dL", "70 - 99"),
        ("Serum Creatinine", "1.1", "mg/dL", "0.7 - 1.3"),
        ("Serum Potassium (K+)", "4.3", "mmol/L", "3.5 - 5.1"),
    ]

    _create_sample_lab_pdf(
        ROOT_DIR / "sample-data" / "lab_pdfs" / "sample_visit1_acute.pdf",
        "MEDCONTEXT DEMO LAB - VISIT 1",
        "01-Oct-2025",
        visit1_rows,
    )
    _create_sample_lab_pdf(
        ROOT_DIR / "sample-data" / "lab_pdfs" / "sample_visit2_followup.pdf",
        "MEDCONTEXT DEMO LAB - VISIT 2",
        "14-Oct-2025",
        visit2_rows,
    )
    _create_sample_xray(ROOT_DIR / "sample-data" / "xrays" / "sample_cxr_effusion.png", effusion=True)
    _create_sample_xray(ROOT_DIR / "sample-data" / "xrays" / "sample_cxr_clear.png", effusion=False)

    # Mirror into frontend/public/sample-cases/ for 1-click UI downloads
    _create_sample_lab_pdf(
        ROOT_DIR / "frontend" / "public" / "sample-cases" / "sample_visit1_acute.pdf",
        "MEDCONTEXT DEMO LAB - VISIT 1",
        "01-Oct-2025",
        visit1_rows,
    )
    _create_sample_xray(
        ROOT_DIR / "frontend" / "public" / "sample-cases" / "sample_cxr_effusion.png",
        effusion=True,
    )
    print("Generated synthetic sample lab PDFs and Chest X-Rays.")


if __name__ == "__main__":
    main()
