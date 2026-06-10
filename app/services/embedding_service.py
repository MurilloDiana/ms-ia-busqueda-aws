"""Servicio de generación de embeddings con sentence-transformers (PyTorch)."""
import logging
import numpy as np
from typing import List
from functools import lru_cache
from sentence_transformers import SentenceTransformer

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Genera embeddings de texto usando modelos multilingües de sentence-transformers."""

    def __init__(self):
        self._model = None

    @property
    def model(self) -> SentenceTransformer:
        if self._model is None:
            logger.info(f"Cargando modelo: {settings.EMBEDDING_MODEL_NAME}")
            self._model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
            logger.info("Modelo cargado exitosamente.")
        return self._model

    def encode_text(self, text: str) -> List[float]:
        """Genera embedding para un texto."""
        vector = self.model.encode(text, normalize_embeddings=True)
        return vector.tolist()

    def encode_texts(self, texts: List[str]) -> List[List[float]]:
        """Genera embeddings para múltiples textos en batch."""
        vectors = self.model.encode(texts, normalize_embeddings=True, batch_size=32)
        return vectors.tolist()

    @staticmethod
    def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
        """Calcula similitud coseno entre dos vectores."""
        a = np.array(vec_a)
        b = np.array(vec_b)
        dot = np.dot(a, b)
        norm = np.linalg.norm(a) * np.linalg.norm(b)
        if norm == 0:
            return 0.0
        return float(dot / norm)

    def rank_by_similarity(
        self, query_vector: List[float], candidates: List[dict], top_k: int = 10
    ) -> List[dict]:
        """Rankea candidatos por similitud coseno contra el query."""
        scored = []
        for c in candidates:
            score = self.cosine_similarity(query_vector, c["vector"])
            if score >= settings.SIMILARITY_THRESHOLD:
                scored.append({**c, "similarity_score": round(score, 4)})

        scored.sort(key=lambda x: x["similarity_score"], reverse=True)
        return scored[:top_k]


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()
