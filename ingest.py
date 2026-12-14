"""Read the handbook, embed one chunk per heading, store the chunks in Qdrant.

Safe to run twice: the collection is created only if it is absent, and a chunk
has the same id every time, so a second run overwrites the first.
"""
import os
import uuid
from functools import cache
from pathlib import Path

from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models

HERE = Path(__file__).parent
DOCS = HERE / "docs"
MODEL_DIR = HERE / "models"
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
DIMENSIONS = 384
COLLECTION = "handbook"


def chunks(docs: Path = DOCS) -> list[dict]:
    """One chunk per `## ` heading of every Markdown file in the folder."""
    found = []
    for path in sorted(docs.glob("*.md")):
        heading, lines = None, []
        for line in path.read_text().splitlines() + ["## "]:
            if line.startswith("## "):
                if heading and lines:
                    text = " ".join(lines)
                    found.append({"file": path.name, "heading": heading, "text": text})
                heading, lines = line[3:].strip(), []
            elif heading and line.strip():
                lines.append(line.strip())
    return found


def chunk_id(chunk: dict) -> str:
    """The same id for the same file and heading, on every run."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{chunk['file']}#{chunk['heading']}"))


@cache
def embedder() -> TextEmbedding:
    """The embedding model, from models/ and never from the network."""
    return TextEmbedding(EMBED_MODEL, cache_dir=str(MODEL_DIR), local_files_only=True)


def ingest(client: QdrantClient, embed=None) -> int:
    """Embed every chunk and upsert it. Returns the number of chunks."""
    embed = embed or (lambda texts: embedder().embed(texts))
    found = chunks()
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            COLLECTION,
            vectors_config=models.VectorParams(size=DIMENSIONS, distance=models.Distance.COSINE),
        )
    vectors = embed([f"{c['heading']}. {c['text']}" for c in found])
    client.upsert(
        COLLECTION,
        points=[
            models.PointStruct(id=chunk_id(c), vector=list(map(float, v)), payload=c)
            for c, v in zip(found, vectors)
        ],
    )
    return len(found)


if __name__ == "__main__":
    url = os.environ.get("QDRANT_URL", "http://localhost:6333")
    count = ingest(QdrantClient(url=url))
    print(f"{count} chunks from {len(list(DOCS.glob('*.md')))} files in collection {COLLECTION} at {url}")
