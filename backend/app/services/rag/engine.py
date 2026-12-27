"""The two parts that indexing and chat share: the embedding model and the vector database."""

from app.core.config import Settings
from app.services.rag.embeddings import Embedder, MiniLmEmbedder
from app.services.rag.vector_store import VectorStore


class RagEngine:
    def __init__(self, settings: Settings, embedder: Embedder | None = None):
        self.embedder = embedder or MiniLmEmbedder(settings.resolved_model_dir)
        self.store = VectorStore(settings.vector_dir, self.embedder.name)
