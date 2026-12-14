"""Download the embedding model into models/, once.

ingest.py and app.py load it from there and never from the network.
"""
import os
import warnings

os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"  # one line of output, no progress bars
warnings.filterwarnings("ignore")

from fastembed import TextEmbedding  # noqa: E402

from ingest import EMBED_MODEL, MODEL_DIR  # noqa: E402

TextEmbedding(EMBED_MODEL, cache_dir=str(MODEL_DIR))
print(f"{EMBED_MODEL} is in {MODEL_DIR.name}/")
