import ingest
from conftest import fixed_vector


def test_one_chunk_per_heading():
    found = ingest.chunks()
    assert len({c["file"] for c in found}) == 6
    assert len(found) == 18
    window = next(c for c in found if c["heading"] == "Refund window")
    assert window["file"] == "refunds.md"
    assert "4 days" in window["text"]


def test_chunk_ids_are_deterministic():
    first = [ingest.chunk_id(c) for c in ingest.chunks()]
    second = [ingest.chunk_id(c) for c in ingest.chunks()]
    assert first == second
    assert len(set(first)) == len(first)


def test_ingest_twice_keeps_one_point_per_chunk(memory_qdrant):
    embed = lambda texts: [fixed_vector(t) for t in texts]  # noqa: E731
    assert ingest.ingest(memory_qdrant, embed=embed) == 18
    assert ingest.ingest(memory_qdrant, embed=embed) == 18
    assert memory_qdrant.count(ingest.COLLECTION).count == 18
