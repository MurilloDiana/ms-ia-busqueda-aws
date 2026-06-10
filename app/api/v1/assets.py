"""CRUD de Activos Fijos + generación automática de embeddings."""
import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.core.database import session, _dynamodb_kwargs
from app.schemas.search import AssetCreateRequest, AssetResponse, ErrorResponse
from app.services.embedding_service import get_embedding_service

router = APIRouter()


@router.post(
    "/",
    response_model=AssetResponse,
    status_code=201,
    responses={500: {"model": ErrorResponse}},
    summary="Registrar nuevo activo fijo",
)
async def create_asset(request: AssetCreateRequest):
    asset_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    item = {
        "asset_id": asset_id,
        "codigo": request.codigo,
        "nombre": request.nombre,
        "descripcion": request.descripcion,
        "categoria": request.categoria,
        "ubicacion": request.ubicacion,
        "estado": request.estado,
        "marca": request.marca or "",
        "modelo": request.modelo or "",
        "numero_serie": request.numero_serie or "",
        "valor_adquisicion": Decimal(str(request.valor_adquisicion)) if request.valor_adquisicion else Decimal("0"),
        "fecha_adquisicion": request.fecha_adquisicion or "",
        "imagen_url": request.imagen_url or "",
        "tags": request.tags,
        "created_at": now,
        "updated_at": now,
    }

    async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
        # Guardar activo
        table = await dynamo.Table(settings.DYNAMODB_TABLE_ASSETS)
        await table.put_item(Item=item)

        # Generar y almacenar embedding de texto
        emb_service = get_embedding_service()
        text_for_embedding = (
            f"{request.nombre} {request.descripcion} {request.categoria} "
            f"{request.ubicacion} {request.marca or ''} {request.modelo or ''} "
            f"{' '.join(request.tags)}"
        )
        vector = emb_service.encode_text(text_for_embedding)

        emb_table = await dynamo.Table(settings.DYNAMODB_TABLE_EMBEDDINGS)
        await emb_table.put_item(Item={
            "asset_id": asset_id,
            "embedding_type": "text",
            "vector": [Decimal(str(v)) for v in vector],
            "model_version": "v1",
            "created_at": now,
        })

    return AssetResponse(
        asset_id=asset_id,
        codigo=request.codigo,
        nombre=request.nombre,
        descripcion=request.descripcion,
        categoria=request.categoria,
        ubicacion=request.ubicacion,
        estado=request.estado,
        marca=request.marca,
        modelo=request.modelo,
        tags=request.tags,
        imagen_url=request.imagen_url,
    )


@router.get(
    "/{asset_id}",
    response_model=AssetResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Obtener activo por ID",
)
async def get_asset(asset_id: str):
    async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
        table = await dynamo.Table(settings.DYNAMODB_TABLE_ASSETS)
        resp = await table.get_item(Key={"asset_id": asset_id})
        item = resp.get("Item")
        if not item:
            raise HTTPException(status_code=404, detail="Activo no encontrado")

    return AssetResponse(
        asset_id=item["asset_id"],
        codigo=item.get("codigo", ""),
        nombre=item.get("nombre", ""),
        descripcion=item.get("descripcion", ""),
        categoria=item.get("categoria", ""),
        ubicacion=item.get("ubicacion", ""),
        estado=item.get("estado", "activo"),
        marca=item.get("marca"),
        modelo=item.get("modelo"),
        tags=item.get("tags", []),
        imagen_url=item.get("imagen_url"),
    )
