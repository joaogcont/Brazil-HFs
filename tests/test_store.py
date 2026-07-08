from datetime import timedelta

from models import Document
from store import Store, utcnow


def make_doc(**overrides):
    defaults = dict(
        fund="Dynamo", title="Carta 123", ref="https://x.com/carta-123.pdf", kind="letter"
    )
    return Document(**{**defaults, **overrides})


def test_ref_dedup(tmp_path):
    store = Store(tmp_path / "db.sqlite")
    doc = make_doc()
    assert store.is_new(doc.ref)
    store.add(doc)
    assert not store.is_new(doc.ref)


def test_content_hash_dedup_across_urls(tmp_path):
    store = Store(tmp_path / "db.sqlite")
    store.add(make_doc(), content_hash="abc")
    assert not store.is_new("https://x.com/other-url.pdf", "abc")
    assert store.is_new("https://x.com/other-url.pdf", "different")


def test_stale_funds(tmp_path):
    store = Store(tmp_path / "db.sqlite")
    store.touch_check("FreshFund")
    store.add(make_doc(fund="FreshFund", ref="r1"))
    store.touch_check("StaleFund")
    old = (utcnow() - timedelta(days=60)).isoformat()
    store.conn.execute(
        "UPDATE fund_status SET first_checked_at = ?, last_item_at = NULL WHERE fund = ?",
        (old, "StaleFund"),
    )
    store.conn.commit()

    assert store.stale_funds(days=45) == ["StaleFund"]

    store.mark_alerted("StaleFund")
    assert store.stale_funds(days=45) == []  # no re-alert spam within the window
