"""
Indexación de imágenes de activos (FASE 1).

Endpoints para que la API Activos registre la imagen de un activo en este
microservicio. La imagen se procesa con Rekognition, se genera un embedding
y se almacena en `embeddings_activos` con embedding_type="image", lo que
habilita la búsqueda por imagen (imagen-contra-imagen).

Tres formas de uso:
  - POST /api/v1/index/asset/{asset_id}          → sube la imagen como archivo
  - POST /api/v1/index/asset/{asset_id}/from-url → envía la URL de la imagen
  - DELETE /api/v1/index/asset/{asset_id}        → elimina el índice del activo
"""
import logging
from datetime import datetime
from decimal import Decimal
from typing import Optional, List

import aiohttp
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Path
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.database import session, _dynamodb_kwargs
from app.services.image_service import get_image_service
from app.services.embedding_service import get_embedding_service

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Schemas de respuesta ──────────────────────

class IndexResponse(BaseModel):
    asset_id: str
    indexed: bool
    embedding_type: str = "image"
    detected_labels: List[str] = Field(default_factory=list, description="Etiquetas detectadas por Rekognition")
    detected_text: List[str] = Field(default_factory=list, description="Texto detectado en la imagen")
    search_text: str = Field("", description="Texto descriptivo usado para el embedding")
    vector_dim: int = 0
    message: str = ""


class IndexFromUrlRequest(BaseModel):
    image_url: str = Field(..., description="URL pública o S3 de la imagen del activo")
    # Metadata opcional para enriquecer resultados localmente
    nombre: Optional[str] = None
    codigo: Optional[str] = None
    categoria: Optional[str] = None
    ubicacion: Optional[str] = None
    descripcion: Optional[str] = None


# ── Helper compartido ─────────────────────────

async def _index_image(
    asset_id: str,
    image_bytes: bytes,
    nombre: Optional[str] = None,
    codigo: Optional[str] = None,
    categoria: Optional[str] = None,
    ubicacion: Optional[str] = None,
    descripcion: Optional[str] = None,
) -> IndexResponse:
    """
    Procesa la imagen, genera el embedding y lo guarda como embedding_type=image.
    Si se reciben metadatos, también guarda/actualiza un registro liviano en
    activos_fijos para poder enriquecer los resultados de búsqueda localmente.
    """
    # 1. Analizar imagen con Rekognition (detect_labels + detect_text)
    image_svc = get_image_service()
    try:
        analysis = await image_svc.analyze_image(image_bytes)
    except Exception as e:
        logger.error(f"Error analizando imagen del activo {asset_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Error analizando imagen: {e}")

    # 2. Generar texto descriptivo a partir del análisis
    search_text = image_svc.generate_search_text(analysis)
    if not search_text.strip():
        raise HTTPException(
            status_code=422,
            detail="Rekognition no extrajo descriptores de la imagen. Verifique la calidad.",
        )

    # 3. Generar embedding del texto descriptivo
    emb_service = get_embedding_service()
    vector = emb_service.encode_text(search_text)

    now = datetime.utcnow().isoformat()
    detected_labels = [l["name"] for l in analysis.get("labels", [])]
    detected_text = [t["text"] for t in analysis.get("texts_detected", [])]

    async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
        # 4. Guardar embedding tipo "image" (idempotente: sobrescribe si ya existe)
        emb_table = await dynamo.Table(settings.DYNAMODB_TABLE_EMBEDDINGS)
        await emb_table.put_item(Item={
            "asset_id": asset_id,
            "embedding_type": "image",
            "vector": [Decimal(str(v)) for v in vector],
            "model_version": "rekognition-labels-v1",
            "source_labels": detected_labels[:20],
            "search_text": search_text[:500],
            "created_at": now,
        })

        # 5. Si vienen metadatos, upsert del activo para enriquecer resultados
        if nombre or codigo or categoria:
            assets_table = await dynamo.Table(settings.DYNAMODB_TABLE_ASSETS)
            existing = (await assets_table.get_item(Key={"asset_id": asset_id})).get("Item", {})
            assets_table_item = {
                "asset_id": asset_id,
                "codigo": codigo or existing.get("codigo", ""),
                "nombre": nombre or existing.get("nombre", ""),
                "descripcion": descripcion or existing.get("descripcion", ""),
                "categoria": categoria or existing.get("categoria", "sin_categoria"),
                "ubicacion": ubicacion or existing.get("ubicacion", "sin_ubicacion"),
                "estado": existing.get("estado", "activo"),
                "marca": existing.get("marca", ""),
                "modelo": existing.get("modelo", ""),
                "tags": existing.get("tags", []),
                "imagen_url": existing.get("imagen_url", ""),
                "updated_at": now,
                "created_at": existing.get("created_at", now),
            }
            await assets_table.put_item(Item=assets_table_item)

    logger.info(f"Activo {asset_id} indexado: {len(detected_labels)} labels, vector {len(vector)}d")

    return IndexResponse(
        asset_id=asset_id,
        indexed=True,
        detected_labels=detected_labels[:20],
        detected_text=detected_text[:10],
        search_text=search_text,
        vector_dim=len(vector),
        message="Imagen indexada correctamente. El activo ya es buscable por imagen.",
    )


# ── Endpoints ─────────────────────────────────

@router.post(
    "/asset/{asset_id}",
    response_model=IndexResponse,
    summary="Indexar imagen de activo (subir archivo)",
    description="La API Activos sube la imagen del activo. Se genera el embedding visual y se habilita la búsqueda por imagen.",
)
async def index_asset_image(
    asset_id: str = Path(..., description="ID del activo en la API Activos"),
    image: UploadFile = File(..., description="Imagen del activo (JPG, PNG, WEBP)"),
    nombre: Optional[str] = Form(None),
    codigo: Optional[str] = Form(None),
    categoria: Optional[str] = Form(None),
    ubicacion: Optional[str] = Form(None),
    descripcion: Optional[str] = Form(None),
):
    # Validar formato
    ext = image.filename.rsplit(".", 1)[-1].lower() if image.filename else ""
    if ext not in settings.ALLOWED_IMAGE_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Formato '{ext}' no soportado. Use: {settings.ALLOWED_IMAGE_FORMATS}",
        )

    # Validar tamaño
    content = await image.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > settings.MAX_IMAGE_SIZE_MB:
        raise HTTPException(
            status_code=400,
            detail=f"Imagen excede {settings.MAX_IMAGE_SIZE_MB}MB (recibido: {size_mb:.1f}MB)",
        )

    return await _index_image(
        asset_id, content, nombre, codigo, categoria, ubicacion, descripcion
    )


@router.post(
    "/asset/{asset_id}/from-url",
    response_model=IndexResponse,
    summary="Indexar imagen de activo (desde URL)",
    description="La API Activos envía la URL de la imagen. Este servicio la descarga, la procesa y la indexa.",
)
async def index_asset_image_from_url(
    asset_id: str = Path(..., description="ID del activo en la API Activos"),
    body: IndexFromUrlRequest = ...,
):
    # Descargar imagen desde la URL
    try:
        async with aiohttp.ClientSession() as http:
            async with http.get(body.image_url, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                if resp.status != 200:
                    raise HTTPException(
                        status_code=400,
                        detail=f"No se pudo descargar la imagen (HTTP {resp.status})",
                    )
                content = await resp.read()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error descargando imagen: {e}")

    size_mb = len(content) / (1024 * 1024)
    if size_mb > settings.MAX_IMAGE_SIZE_MB:
        raise HTTPException(
            status_code=400,
            detail=f"Imagen excede {settings.MAX_IMAGE_SIZE_MB}MB (recibido: {size_mb:.1f}MB)",
        )

    return await _index_image(
        asset_id, content,
        body.nombre, body.codigo, body.categoria, body.ubicacion, body.descripcion,
    )


@router.delete(
    "/asset/{asset_id}",
    summary="Eliminar índice de imagen de un activo",
    description="Borra el embedding de imagen. Usar cuando la API Activos elimina o despublica un activo.",
)
async def delete_asset_index(asset_id: str = Path(...)):
    async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
        emb_table = await dynamo.Table(settings.DYNAMODB_TABLE_EMBEDDINGS)
        await emb_table.delete_item(Key={"asset_id": asset_id, "embedding_type": "image"})
    return {"asset_id": asset_id, "deleted": True, "message": "Índice de imagen eliminado."}