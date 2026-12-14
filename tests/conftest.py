"""Nothing here calls a model, downloads one or needs a Qdrant server."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from qdrant_client import QdrantClient

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ["ANTHROPIC_API_KEY"] = "test-key"

import app as chatbot  # noqa: E402
import ingest  # noqa: E402

WORDS = ["refund", "helmet", "deposit", "holiday", "damage", "hours", "days", "closed"]


def fixed_vector(text: str) -> list[float]:
    """A scripted embedding: one dimension per known word, the rest zero."""
    vector = [0.0] * ingest.DIMENSIONS
    for i, word in enumerate(WORDS):
        vector[i] = float(text.lower().count(word))
    vector[len(WORDS)] = 0.01
    return vector


class ScriptedClaude:
    """Stands in for the Anthropic client: returns the reply it was given."""

    def __init__(self, reply: str):
        self.reply = reply
        self.calls = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=self.reply)],
            usage=SimpleNamespace(input_tokens=0, output_tokens=0),
        )


@pytest.fixture
def memory_qdrant(monkeypatch):
    client = QdrantClient(":memory:")
    monkeypatch.setattr(chatbot, "qdrant", lambda: client)
    monkeypatch.setattr(chatbot, "embed_question", fixed_vector)
    return client


@pytest.fixture
def filled(memory_qdrant):
    ingest.ingest(memory_qdrant, embed=lambda texts: [fixed_vector(t) for t in texts])
    return memory_qdrant


@pytest.fixture
def scripted_claude(monkeypatch):
    def script(reply: str) -> ScriptedClaude:
        fake = ScriptedClaude(reply)
        monkeypatch.setattr(chatbot, "claude", lambda: fake)
        return fake

    return script
