from src.common.models import RawDocument
from src.processing.cleaner import clean_text, find_keywords, process


def raw(url="u1", title="T", content="C", source="s", published="2026-12-08"):
    return RawDocument(source, url, title, content, published)


def test_clean_text_removes_html_and_spaces():
    assert clean_text("<p>Hello&nbsp;<b>world</b></p>  ok") == "Hello world ok"


def test_clean_text_removes_script_and_style_content():
    assert clean_text("a<script>var x=1;</script>b<style>p{}</style>c") == "a b c"


def test_clean_text_accepts_none_and_empty():
    assert clean_text(None) == "" and clean_text("") == ""


def test_find_keywords_case_insensitive_whole_word():
    assert find_keywords("New CLOUD pricing", ["cloud", "AI"]) == ["cloud"]
    assert find_keywords("said hello", ["ai"]) == []


def test_find_keywords_symbols():
    assert find_keywords("we use C++ daily", ["C++"]) == ["C++"]


def test_process_skips_empty_documents():
    assert process([raw(title="", content=None), raw(title="  ", content="<p></p>")], ["ai"]) == []


def test_process_deduplicates_by_url():
    out = process([raw(url="u1", title="A"), raw(url="u1", title="B")], [])
    assert len(out) == 1 and out[0].title == "B"


def test_process_deduplicates_by_title_when_no_url():
    out = process([raw(url="", title="Same"), raw(url=None, title="same")], [])
    assert len(out) == 1


def test_process_finds_keywords():
    out = process([raw(title="Cloud AI", content="<b>pricing</b> update")], ["AI", "cloud", "pricing", "features"])
    assert out[0].keywords == ["AI", "cloud", "pricing"]