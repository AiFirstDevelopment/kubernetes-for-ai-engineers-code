"""The chatbot: three routes over the handbook in Qdrant."""
import os
import sys
from contextlib import asynccontextmanager
from functools import cache

from anthropic import Anthropic
from fastapi import FastAPI
from pydantic import BaseModel
from qdrant_client import QdrantClient

from ingest import COLLECTION, embedder

VERSION = os.environ.get("VERSION", "dev")
QDRANT_URL = os.environ.get("QDRANT_URL", "http://localhost:6333")
MODEL = os.environ.get("MODEL", "claude-haiku-5-5")

if not os.environ.get("ANTHROPIC_API_KEY"):
    print("ANTHROPIC_API_KEY is not set; the chatbot cannot start.", file=sys.stderr)
    sys.exit(1)

SYSTEM = (
    "You answer questions from the staff handbook of a bike-rental shop. "
    "Use only the passages in the message. Answer in one sentence. "
    "Then, on a new line, write 'Source: ' and the file name of the passage the answer came from. "
    "If the passages do not hold the answer, say so and write 'Source: none'."
)



@asynccontextmanager
async def lifespan(app: FastAPI):
    embedder()  # load the embedding model once, before the first request
    yield


app = FastAPI(lifespan=lifespan)


class Question(BaseModel):
    question: str


@cache
def qdrant() -> QdrantClient:
    """The Qdrant client, made at the first request and not at startup."""
    return QdrantClient(url=QDRANT_URL)


@cache
def claude() -> Anthropic:
    return Anthropic()


def embed_question(question: str) -> list[float]:
    return list(map(float, next(iter(embedder().query_embed(question)))))


def top_chunks(question: str) -> list[dict]:
    """The 3 chunks nearest to the question, with their scores."""
    hits = qdrant().query_points(COLLECTION, query=embed_question(question), limit=3).points
    return [{**hit.payload, "score": round(hit.score, 3)} for hit in hits]


@app.get("/healthz")
def healthz():
    """Says the process is up. It checks nothing else."""
    return {"status": "ok"}


@app.post("/search")
def search(body: Question):
    return {"chunks": top_chunks(body.question), "version": VERSION}


@app.post("/ask")
def ask(body: Question):
    found = top_chunks(body.question)
    passages = "\n\n".join(f"[{c['file']}] {c['heading']}. {c['text']}" for c in found)
    reply = claude().messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM,
        messages=[{"role": "user", "content": f"{passages}\n\nQuestion: {body.question}"}],
    )
    print(f"ask model={MODEL} input_tokens={reply.usage.input_tokens} output_tokens={reply.usage.output_tokens}", flush=True)
    text = "".join(block.text for block in reply.content if block.type == "text").strip()
    answer, _, source = text.rpartition("Source:")
    if not answer:
        answer, source = text, found[0]["file"]
    return {"answer": answer.strip(), "source": source.strip(), "version": VERSION}
