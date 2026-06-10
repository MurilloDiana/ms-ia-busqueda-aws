"""CU-07: Buscar Activo por Texto."""
from fastapi import APIRouter, HTTPException

from app.schemas.search import TextSearchRequest, SearchResponse, ErrorResponse
from app.services.search_service import get_search_service

router = APIRouter()


@router.post(
    "/",
    response_model=SearchResponse,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    summary="Buscar activos fijos por texto",
    description="Recibe una consulta en texto libre y retorna activos ordenados por similitud semántica.",
)
async def search_by_text(request: TextSearchRequest):
    try:
        service = get_search_service()
        return await service.search_by_text(
            query=request.query,
            categoria=request.categoria,
            ubicacion=request.ubicacion,
            limit=request.limit,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
