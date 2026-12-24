"""Convertit n'importe quel fichier en texte : (titre, contenu).

Formats : texte, HTML, XML, JSON, CSV, Excel, PDF, Word.
Un format inconnu est lu comme du texte s'il en contient, sinon refusé.
"""
import csv
import io
import json
from pathlib import Path

MAX_LINES = 500  # limite pour les tableaux très longs


class UnsupportedFormat(Exception):
    """Le fichier ne peut pas être converti en texte."""


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")

def flatten(value) -> str:
    """Transforme un dictionnaire (ligne de base, objet d'API) en lignes « clé: valeur »."""
    lines: list[str] = []

    def walk(item, prefix=""):
        if isinstance(item, dict):
            for key, sub in item.items():
                walk(sub, f"{prefix}{key}.")
        elif isinstance(item, list):
            for sub in item:
                walk(sub, prefix)
        else:
            lines.append(f"{prefix.rstrip('.')}: {item}")

    walk(value)
    return "\n".join(lines[:MAX_LINES])


def _from_text(data: bytes, name: str):
    return "", _decode(data)


def _from_html(data: bytes, name: str):
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(_decode(data), "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return title, soup.get_text(" ")


def _from_json(data: bytes, name: str):
    lines: list[str] = []

    def walk(value, prefix=""):
        if isinstance(value, dict):
            for key, item in value.items():
                walk(item, f"{prefix}{key}.")
        elif isinstance(value, list):
            for item in value:
                walk(item, prefix)
        else:
            lines.append(f"{prefix.rstrip('.')}: {value}")

    walk(json.loads(_decode(data)))
    return "", "\n".join(lines[:MAX_LINES])


def _from_csv(data: bytes, name: str):
    text = _decode(data)
    try:
        dialect = csv.Sniffer().sniff(text[:2000], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = csv.reader(io.StringIO(text), dialect)
    return "", "\n".join(" | ".join(row) for _, row in zip(range(MAX_LINES), rows))


def _from_excel(data: bytes, name: str):
    from openpyxl import load_workbook

    book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    parts = []
    for sheet in book.worksheets:
        parts.append(f"[{sheet.title}]")
        for _, row in zip(range(MAX_LINES), sheet.iter_rows(values_only=True)):
            cells = ["" if c is None else str(c) for c in row]
            if any(cells):
                parts.append(" | ".join(cells))
    return "", "\n".join(parts)


def _from_pdf(data: bytes, name: str):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    if not text.strip():
        raise UnsupportedFormat("PDF sans texte (scanné ?) : un OCR est nécessaire")
    title = (reader.metadata.title or "") if reader.metadata else ""
    return title, text


def _from_word(data: bytes, name: str):
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return doc.core_properties.title or "", "\n".join(parts)


READERS = {
    ".txt": _from_text, ".md": _from_text, ".log": _from_text,
    ".html": _from_html, ".htm": _from_html, ".xml": _from_html, ".rss": _from_html,
    ".json": _from_json,
    ".csv": _from_csv, ".tsv": _from_csv,
    ".xlsx": _from_excel, ".xlsm": _from_excel,
    ".pdf": _from_pdf,
    ".docx": _from_word,
}


def extract_text(name: str, data: bytes) -> tuple[str, str]:
    """Retourne (titre, contenu). Lève UnsupportedFormat si impossible."""
    suffix = Path(name).suffix.lower()
    reader = READERS.get(suffix)
    if reader is None:
        if b"\x00" in data[:1024]:
            raise UnsupportedFormat(f"format non géré : {suffix or 'sans extension'}")
        reader = _from_text
    try:
        title, body = reader(data, name)
    except UnsupportedFormat:
        raise
    except Exception as exc:
        raise UnsupportedFormat(f"lecture impossible de {name} : {exc}") from exc
    if not body.strip():
        raise UnsupportedFormat(f"{name} ne contient pas de texte")
    return (title.strip() or Path(name).stem), body