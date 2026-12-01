import hashlib

from ingestion.pipeline import content_hash


def test_hash_stable():
    assert content_hash("abc") == content_hash("abc")
    assert content_hash("abc") != content_hash("abd")
    assert content_hash("hello") == hashlib.sha256(b"hello").hexdigest()
