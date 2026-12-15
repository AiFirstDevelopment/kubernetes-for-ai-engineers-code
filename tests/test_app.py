import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

import app as chatbot

QUESTION = "How many days does a customer have to return a bike for a refund?"
client = TestClient(chatbot.app)


def test_healthz_needs_no_qdrant():
    assert client.get("/healthz").json() == {"status": "ok"}


def test_search_returns_three_chunks_and_no_model_call(filled, scripted_claude):
    fake = scripted_claude("unused")
    body = client.post("/search", json={"question": QUESTION}).json()
    assert len(body["chunks"]) == 3
    assert body["chunks"][0]["file"] == "refunds.md"
    assert body["version"] == chatbot.VERSION
    assert fake.calls == []


def test_ask_returns_answer_source_and_version(filled, scripted_claude):
    fake = scripted_claude("A customer has 4 days from pickup.\nSource: refunds.md")
    body = client.post("/ask", json={"question": QUESTION}).json()
    assert body == {
        "answer": "A customer has 4 days from pickup.",
        "source": "refunds.md",
        "version": chatbot.VERSION,
    }
    sent = fake.calls[0]
    assert sent["model"] == chatbot.MODEL
    assert "[refunds.md] Refund window." in sent["messages"][0]["content"]
    assert QUESTION in sent["messages"][0]["content"]


def test_ask_without_a_source_line_names_the_top_chunk(filled, scripted_claude):
    scripted_claude("A customer has 4 days.")
    body = client.post("/ask", json={"question": QUESTION}).json()
    assert body["answer"] == "A customer has 4 days."
    assert body["source"] == "refunds.md"


def test_startup_without_the_key_exits_non_zero():
    root = Path(__file__).parent.parent
    run = subprocess.run(
        [sys.executable, "-c", "import app"],
        cwd=root,
        env={"PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
    )
    assert run.returncode == 1
    # A library may print its own warnings first (onnxruntime does on Linux); the chatbot's line is the last.
    assert run.stderr.strip().splitlines()[-1] == "ANTHROPIC_API_KEY is not set; the chatbot cannot start."
