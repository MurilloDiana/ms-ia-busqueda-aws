"""Servicio central de búsqueda inteligente."""
import logging
import time
import uuid
from typing import List, Optional
from decimal import Decimal

from app.core.config import settings
from app.core.database import session, _dynamodb_kwargs
from app.models.asset import SearchLog
from app.schemas.search import SearchResult, SearchResponse
from app.services.embedding_service import get_embedding_service

logger = logging.getLogger(__name__)


class SearchService:
    """Orquesta la búsqueda por similitud semántica sobre activos fijos."""

    async def search_by_text(
        self,
        query: str,
        categoria: Optional[str] = None,
        ubicacion: Optional[str] = None,
        limit: int = 10,
    ) -> SearchResponse:
        """CU-07: Búsqueda de activo por texto."""
        start = time.perf_counter()

        emb_service = get_embedding_service()
        query_vector = emb_service.encode_text(query)

        candidates = await self._load_embeddings(
            embedding_type="text",
            categoria=categoria,
            ubicacion=ubicacion,
        )

        ranked = emb_service.rank_by_similarity(query_vector, candidates, top_k=limit)
        results = await self._enrich_results(ranked)

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

        await self._log_search(
            search_type="text",
            query_text=query,
            results_count=len(results),
            top_score=results[0].similarity_score if results else None,
            response_time_ms=elapsed_ms,
        )

        return SearchResponse(
            search_type="text",
            query_interpreted=query,
            total_results=len(results),
            results=results,
            response_time_ms=elapsed_ms,
        )

    async def search_by_transcription(
        self,
        transcribed_text: str,
        limit: int = 10,
    ) -> SearchResponse:
        """CU-08: Búsqueda por audio (texto ya transcrito)."""
        start = time.perf_counter()

        emb_service = get_embedding_service()
        query_vector = emb_service.encode_text(transcribed_text)

        candidates = await self._load_embeddings(embedding_type="text")
        ranked = emb_service.rank_by_similarity(query_vector, candidates, top_k=limit)
        results = await self._enrich_results(ranked)

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

        await self._log_search(
            search_type="audio",
            query_text=transcribed_text,
            results_count=len(results),
            top_score=results[0].similarity_score if results else None,
            response_time_ms=elapsed_ms,
        )

        return SearchResponse(
            search_type="audio",
            query_interpreted=transcribed_text,
            total_results=len(results),
            results=results,
            response_time_ms=elapsed_ms,
        )

    async def search_by_image_text(
        self,
        image_description: str,
        limit: int = 10,
    ) -> SearchResponse:
        """CU-09: Búsqueda por imagen (descripción generada)."""
        start = time.perf_counter()

        emb_service = get_embedding_service()
        query_vector = emb_service.encode_text(image_description)

        # DESPUÉS:
        candidates = await self._load_embeddings(embedding_type="image")

        # Fallback: si todavía no hay imágenes indexadas, usar embeddings de texto
        if not candidates:
            logger.warning("No hay embeddings tipo 'image' indexados. Fallback a 'text'.")
            candidates = await self._load_embeddings(embedding_type="text")
        ranked = emb_service.rank_by_similarity(query_vector, candidates, top_k=limit)
        results = await self._enrich_results(ranked)

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

        await self._log_search(
            search_type="image",
            query_text=image_description,
            results_count=len(results),
            top_score=results[0].similarity_score if results else None,
            response_time_ms=elapsed_ms,
        )

        return SearchResponse(
            search_type="image",
            query_interpreted=image_description,
            total_results=len(results),
            results=results,
            response_time_ms=elapsed_ms,
        )

    # ── Helpers ────────────────────────────────

    async def _load_embeddings(
        self,
        embedding_type: str = "text",
        categoria: Optional[str] = None,
        ubicacion: Optional[str] = None,
    ) -> List[dict]:
        """Carga embeddings desde DynamoDB."""
        async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
            table = await dynamo.Table(settings.DYNAMODB_TABLE_EMBEDDINGS)

            # Scan completo (para volúmenes grandes, migrar a OpenSearch)
            response = await table.scan(
                FilterExpression="embedding_type = :et",
                ExpressionAttributeValues={":et": embedding_type},
            )
            items = response.get("Items", [])

            candidates = []
            for item in items:
                vector = [float(v) for v in item["vector"]]
                candidates.append({
                    "asset_id": item["asset_id"],
                    "vector": vector,
                })

            # Filtrar por categoría/ubicación si aplica
            if categoria or ubicacion:
                candidates = await self._filter_by_asset_attrs(
                    candidates, categoria, ubicacion
                )

            return candidates

    async def _filter_by_asset_attrs(
        self,
        candidates: List[dict],
        categoria: Optional[str],
        ubicacion: Optional[str],
    ) -> List[dict]:
        """Filtra candidatos consultando atributos del activo."""
        asset_ids = {c["asset_id"] for c in candidates}

        async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
            table = await dynamo.Table(settings.DYNAMODB_TABLE_ASSETS)
            valid_ids = set()

            for aid in asset_ids:
                resp = await table.get_item(Key={"asset_id": aid})
                item = resp.get("Item")
                if not item:
                    continue
                if categoria and item.get("categoria") != categoria:
                    continue
                if ubicacion and item.get("ubicacion") != ubicacion:
                    continue
                valid_ids.add(aid)

        return [c for c in candidates if c["asset_id"] in valid_ids]

    async def _enrich_results(self, ranked: List[dict]) -> List[SearchResult]:
        """Enriquece resultados con datos completos del activo."""
        results = []
        async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
            table = await dynamo.Table(settings.DYNAMODB_TABLE_ASSETS)

            for item in ranked:
                resp = await table.get_item(Key={"asset_id": item["asset_id"]})
                asset = resp.get("Item")
                if not asset:
                    continue
                results.append(SearchResult(
                    asset_id=asset["asset_id"],
                    codigo=asset.get("codigo", ""),
                    nombre=asset.get("nombre", ""),
                    descripcion=asset.get("descripcion", ""),
                    categoria=asset.get("categoria", ""),
                    ubicacion=asset.get("ubicacion", ""),
                    estado=asset.get("estado", "activo"),
                    similarity_score=item["similarity_score"],
                    imagen_url=asset.get("imagen_url"),
                ))

        return results

    async def _log_search(self, **kwargs):
        """Registra búsqueda en tabla de auditoría."""
        try:
            log = SearchLog(search_id=str(uuid.uuid4()), **kwargs)
            async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
                table = await dynamo.Table(settings.DYNAMODB_TABLE_SEARCH_LOG)
                item = log.model_dump()
                # Convertir floats a Decimal para DynamoDB
                item = _convert_floats(item)
                await table.put_item(Item=item)
        except Exception as e:
            logger.warning(f"Error al registrar búsqueda: {e}")


def _convert_floats(obj):
    """Convierte float a Decimal recursivamente (requerido por DynamoDB)."""
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: _convert_floats(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_convert_floats(i) for i in obj]
    return obj


_search_service: Optional[SearchService] = None


def get_search_service() -> SearchService:
    global _search_service
    if _search_service is None:
        _search_service = SearchService()
    return _search_service
