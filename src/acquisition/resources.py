import logging
import csv
import io
import requests
from pypdf import PdfReader
from openpyxl import load_workbook
from pathlib import Path

from src.common.models import RawDocument

logger = logging.getLogger(__name__)

def extract_pdf_text(url: str, max_pages: int = 10) -> str:
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        pdf_file = io.BytesIO(response.content)
        reader = PdfReader(pdf_file)
        text = ""
        for i, page in enumerate(reader.pages):
            if i >= max_pages:
                break
            text += page.extract_text() or ""
        return text[:5000]
    except Exception as e:
        logger.exception(f"Erreur extraction PDF: {url}")
        return ""

def extract_csv_text(url: str, max_rows: int = 100) -> str:
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        reader = csv.reader(io.StringIO(response.text))
        rows = []
        for i, row in enumerate(reader):
            if i >= max_rows:
                break
            rows.append(", ".join(row))
        return "\n".join(rows)[:5000]
    except Exception as e:
        logger.exception(f"Erreur extraction CSV: {url}")
        return ""

def extract_excel_text(url: str, max_rows: int = 100) -> str:
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        workbook = load_workbook(filename=io.BytesIO(response.content), read_only=True)
        text = ""
        for sheet in workbook.worksheets:
            for i, row in enumerate(sheet.iter_rows(values_only=True)):
                if i >= max_rows:
                    break
                text += ", ".join(str(cell) for cell in row if cell is not None) + "\n"
        workbook.close()
        return text[:5000]
    except Exception as e:
        logger.exception(f"Erreur extraction Excel: {url}")
        return ""

def extract_image_metadata(url: str) -> str:
    return f"[Image] {url}"

def resource_to_raw_document(url: str, file_type: str, source_name: str = "web") -> RawDocument | None:
    if file_type == 'pdf':
        content = extract_pdf_text(url)
    elif file_type == 'csv':
        content = extract_csv_text(url)
    elif file_type == 'excel':
        content = extract_excel_text(url)
    elif file_type == 'image':
        content = extract_image_metadata(url)
    else:
        return None

    if not content:
        return None

    return RawDocument(
        source=source_name,
        url=url,
        title=Path(url).name,
        content=content,
        published=""
    )