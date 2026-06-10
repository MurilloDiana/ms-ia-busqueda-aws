"""CU-09: Buscar Activo por Imagen."""
from fastapi import APIRouter, UploadFile, File, HTTPException, Query

from app.core.config import settings
from app.schemas.search import SearchResponse, ErrorResponse
from app.services.image_service import get_image_service
from app.services.search_service import get_search_service

router = APIRouter()


@router.post(
    "/",
    response_model=SearchResponse,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    summary="Buscar activos fijos por imagen",
    description="Recibe una imagen, extrae descriptores con IA y busca activos similares.",
)
async def search_by_image(
    image: UploadFile = File(..., description="Imagen del activo (JPG, PNG, WEBP)"),
    limit: int = Query(default=10, ge=1, le=50),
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

    # Analizar imagen
    image_svc = get_image_service()
    try:
        analysis = await image_svc.analyze_image(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analizando imagen: {e}")

    # Generar texto descriptivo para búsqueda
    search_text = image_svc.generate_search_text(analysis)
    if not search_text.strip():
        raise HTTPException(
            status_code=422,
            detail="No se pudieron extraer descriptores de la imagen.",
        )

    # Buscar por texto derivado de imagen
    search_svc = get_search_service()
    response = await search_svc.search_by_image_text(
        image_description=search_text,
        limit=limit,
    )

    # Incluir metadata de análisis en query_interpreted
    response.query_interpreted = (
        f"[Imagen analizada] {analysis.get('description', '')} | "
        f"Tags: {', '.join(t['name'] for t in analysis.get('tags', [])[:5])}"
    )

    return response
