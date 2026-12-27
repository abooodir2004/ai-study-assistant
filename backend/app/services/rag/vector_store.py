"""The vector database: ChromaDB, saved in a folder on this computer.

SQLite stays the source of truth for text and page numbers. ChromaDB holds only vectors,
ids and the document id for filtering. If its folder is lost, indexing again rebuilds it.
"""

from collections.abc import Sequence
from pathlib import Path

import chromadb
import numpy as np
from chromadb.config import Settings as ChromaSettings

BATCH = 1000  # ChromaDB refuses very large writes


class VectorStore:
    def __init__(self, folder: Path, embedding_model: str):
        client = chromadb.PersistentClient(
            path=str(folder), settings=ChromaSettings(anonymized_telemetry=False)
        )
        # One collection per model: vectors of different models cannot be compared.
        self._collection = client.get_or_create_collection(
            f"chunks-{embedding_model}",
            embedding_function=None,  # we create the vectors ourselves
            configuration={"hnsw": {"space": "cosine"}},
        )

    def add(self, ids: list[str], vectors: np.ndarray, metadata: list[dict]) -> None:
        for i in range(0, len(ids), BATCH):
            self._collection.add(
                ids=ids[i : i + BATCH],
                embeddings=vectors[i : i + BATCH],
                metadatas=metadata[i : i + BATCH],
            )

    def search(
        self, vector: np.ndarray, top_k: int, document_ids: Sequence[str]
    ) -> list[tuple[str, float]]:
        """The nearest chunks as (chunk id, similarity), best first."""
        if not document_ids:
            return []
        found = self._collection.query(
            query_embeddings=[vector],
            n_results=top_k,
            where={"document_id": {"$in": list(document_ids)}},
            include=["distances"],
        )
        # Cosine distance is 1 - similarity.
        return [
            (chunk_id, 1 - distance)
            for chunk_id, distance in zip(found["ids"][0], found["distances"][0], strict=True)
        ]

    def vectors(self, ids: list[str]) -> dict[str, np.ndarray]:
        found = self._collection.get(ids=ids, include=["embeddings"])
        return dict(zip(found["ids"], found["embeddings"], strict=True))

    def delete_document(self, document_id: str) -> None:
        self._collection.delete(where={"document_id": document_id})

    def count(self) -> int:
        return self._collection.count()
