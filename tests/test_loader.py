import json

import pytest

from src.processing.extractors import UnsupportedFormat, extract_text
from src.processing.loader import load_items


def test_text_and_csv():
    assert extract_text("note.txt", "Prix : 20 €".encode())[1] == "Prix : 20 €"
    assert "a | b" in extract_text("t.csv", b"a;b\n1;2\n")[1]


def test_html_title_and_scripts():
    title, body = extract_text("p.html", b"<title>Titre</title><script>x=1</script><p>Texte</p>")
    assert title == "Titre" and "Texte" in body and "x=1" not in body


def test_json_is_flattened():
    assert "a.b: 1" in extract_text("d.json", b'{"a": {"b": 1}}')[1]


def test_binary_is_refused():
    with pytest.raises(UnsupportedFormat):
        extract_text("image.png", b"\x89PNG\x00\x00")


def test_folder_of_mixed_files(tmp_path):
    (tmp_path / "a.txt").write_text("Bonjour concurrent", encoding="utf-8")
    (tmp_path / "b.csv").write_text("x,y\n1,2\n", encoding="utf-8")
    (tmp_path / "c.bin").write_bytes(b"\x00\x01")
    items = load_items(tmp_path)
    assert sorted(i.source.type for i in items) == ["csv", "txt"]


def test_pipeline_json_is_kept(tmp_path):
    entry = {"watch_id": "w", "source": {"name": "s", "type": "feed", "collected_at": "2026-12-11T09:00:00Z"},
             "raw_payload": {"title": "T", "body": "B"}}
    (tmp_path / "in.json").write_text(json.dumps([entry]), encoding="utf-8")
    assert load_items(tmp_path / "in.json")[0].watch_id == "w"