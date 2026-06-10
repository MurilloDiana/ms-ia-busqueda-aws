"""CU-08: Buscar Activo por Audio."""
from fastapi import APIRouter, UploadFile, File, HTTPException, Query

from app.core.config import settings
from app.schemas.search import SearchResponse, ErrorResponse
from app.services.audio_service import get_audio_service
from app.services.search_service import get_search_service

router = APIRouter()


@router.post(
    "/",
    response_model=SearchResponse,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    summary="Buscar activos fijos por audio",
    description="Recibe un archivo de audio, lo transcribe a texto y busca activos por similitud semántica.",
)
async def search_by_audio(
    audio: UploadFile = File(..., description="Archivo de audio (WAV, MP3, OGG, M4A)"),
    limit: int = Query(default=10, ge=1, le=50),
):
    # Validar formato
    ext = audio.filename.rsplit(".", 1)[-1].lower() if audio.filename else ""
    if ext not in settings.ALLOWED_AUDIO_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Formato '{ext}' no soportado. Use: {settings.ALLOWED_AUDIO_FORMATS}",
        )

    # Validar tamaño
    content = await audio.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > settings.MAX_AUDIO_SIZE_MB:
        raise HTTPException(
            status_code=400,
            detail=f"Archivo excede {settings.MAX_AUDIO_SIZE_MB}MB (recibido: {size_mb:.1f}MB)",
        )

    # Transcribir
    audio_svc = get_audio_service()
    transcribed = await audio_svc.transcribe_audio(content, audio.filename)

    if not transcribed:
        raise HTTPException(
            status_code=422,
            detail="No se pudo transcribir el audio. Verifique calidad y claridad.",
        )

    # Buscar por texto transcrito
    search_svc = get_search_service()
    return await search_svc.search_by_transcription(
        transcribed_text=transcribed,
        limit=limit,
    )
