from src.acquisition.collector import collect
from src.common.models import Source


def test_collect_local_feed():
    assert len(collect(Source("s", "data/samples/feed.xml"))) == 2
