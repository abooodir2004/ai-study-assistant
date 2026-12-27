"""Text -> vector, with a small neural network that runs on this computer.

Model: all-MiniLM-L6-v2, 384 numbers per text, trained mostly on English. It is free and
needs no API key. The files (about 80 MB) are downloaded once, on first use.
"""

import hashlib
import logging
import tarfile
import threading
from pathlib import Path
from typing import Protocol

import httpx
import numpy as np

from app.core.errors import SearchUnavailableError

logger = logging.getLogger(__name__)

# The same files, address and checksum that ChromaDB uses for this model.
MODEL_URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
MODEL_SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"


class Embedder(Protocol):
    """What the rest of the app needs. Another model only has to provide these."""

    name: str
    dimensions: int
    max_tokens: int

    def is_downloaded(self) -> bool: ...
    def load(self) -> None: ...
    def token_spans(self, text: str) -> list[tuple[int, int]]: ...
    def embed(self, texts: list[str]) -> np.ndarray: ...


class MiniLmEmbedder:
    name = "all-MiniLM-L6-v2"
    dimensions = 384
    max_tokens = 256  # includes the two special tokens [CLS] and [SEP]

    def __init__(self, model_dir: Path):
        self.folder = model_dir / self.name / "onnx"
        self._lock = threading.Lock()  # the worker and a chat may both need it first
        self._session = None
        self._tokenizer = None

    def is_downloaded(self) -> bool:
        return (self.folder / "model.onnx").exists() and (self.folder / "tokenizer.json").exists()

    def load(self) -> None:
        with self._lock:
            if self._session is not None:
                return
            # Imported here because both take a while, and the server should start fast.
            import onnxruntime
            from tokenizers import Tokenizer

            if not self.is_downloaded():
                self._download()
            self._tokenizer = Tokenizer.from_file(str(self.folder / "tokenizer.json"))
            self._tokenizer.no_truncation()
            self._tokenizer.no_padding()
            self._session = onnxruntime.InferenceSession(
                str(self.folder / "model.onnx"), providers=["CPUExecutionProvider"]
            )

    def token_spans(self, text: str) -> list[tuple[int, int]]:
        """Start and end character of every token. len() of it is the token count."""
        self.load()
        return self._tokenizer.encode(text, add_special_tokens=False).offsets

    def embed(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
        """One row of 384 numbers per text, each row scaled to length 1."""
        self.load()
        rows = [
            self._embed_batch(texts[i : i + batch_size]) for i in range(0, len(texts), batch_size)
        ]
        return np.concatenate(rows) if rows else np.empty((0, self.dimensions), np.float32)

    def _embed_batch(self, texts: list[str]) -> np.ndarray:
        encoded = [self._tokenizer.encode(text) for text in texts]
        # Too long: keep the start and the final [SEP], which is what the model was trained on.
        ids = [
            e.ids if len(e.ids) <= self.max_tokens else [*e.ids[: self.max_tokens - 1], e.ids[-1]]
            for e in encoded
        ]
        longest = max(map(len, ids))
        input_ids = np.array([row + [0] * (longest - len(row)) for row in ids], dtype=np.int64)
        mask = np.array([[1] * len(r) + [0] * (longest - len(r)) for r in ids], dtype=np.int64)
        per_token = self._session.run(
            None,
            {
                "input_ids": input_ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(input_ids),
            },
        )[0]
        # The network returns one vector per token. Their average represents the whole text.
        weights = mask[..., np.newaxis]
        average = (per_token * weights).sum(axis=1) / weights.sum(axis=1)
        return (average / np.linalg.norm(average, axis=1, keepdims=True)).astype(np.float32)

    def _download(self) -> None:
        archive = self.folder.parent / "onnx.tar.gz"
        archive.parent.mkdir(parents=True, exist_ok=True)
        logger.info("Downloading the embedding model (about 80 MB) to %s", self.folder)
        checksum = hashlib.sha256()
        try:
            with httpx.stream("GET", MODEL_URL, timeout=60, follow_redirects=True) as response:
                response.raise_for_status()
                with archive.open("wb") as file:
                    for block in response.iter_bytes():
                        file.write(block)
                        checksum.update(block)
            if checksum.hexdigest() != MODEL_SHA256:
                raise SearchUnavailableError("The embedding model download was damaged. Try again.")
            with tarfile.open(archive) as tar:
                tar.extractall(self.folder.parent, filter="data")
        except (httpx.HTTPError, OSError, tarfile.TarError) as error:
            logger.warning("Embedding model download failed: %s", error)
            raise SearchUnavailableError(
                "The embedding model (about 80 MB) could not be downloaded. Check the internet "
                "connection and free disk space, then use “Process again”."
            ) from error
        finally:
            archive.unlink(missing_ok=True)
