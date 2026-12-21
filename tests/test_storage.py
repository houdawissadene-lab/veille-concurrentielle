from src.common.models import RawDocument
from src.storage.database import Storage


def test_save_and_load(tmp_path):
    storage = Storage(tmp_path / "t.db")
    doc = RawDocument("s", "u", "t", "c")
    storage.save_raw([doc, doc])
    assert storage.load_raw() == [doc]
    storage.close()
    assert Storage(tmp_path / "t.db").load_raw() == [doc]  # relu depuis le fichier
