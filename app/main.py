"""
MS Inteligencia Artificial y Búsqueda Inteligente
Microservicio para búsqueda de activos fijos por texto, audio e imagen.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import init_dynamodb_tables
from app.api.v1 import search_text, search_audio, search_image, assets, index_assets


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa recursos al arrancar y limpia al cerrar."""
    await init_dynamodb_tables()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Microservicio de IA para búsqueda inteligente de activos fijos",
    version=settings.VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Routers ---
app.include_router(assets.router, prefix="/api/v1/assets", tags=["Activos Fijos"])
app.include_router(search_text.router, prefix="/api/v1/search/text", tags=["CU-07 Buscar por Texto"])
app.include_router(search_audio.router, prefix="/api/v1/search/audio", tags=["CU-08 Buscar por Audio"])
app.include_router(search_image.router, prefix="/api/v1/search/image", tags=["CU-09 Buscar por Imagen"])
app.include_router(index_assets.router, prefix="/api/v1/index", tags=["Indexación de Imágenes"])

@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok", "service": settings.PROJECT_NAME, "version": settings.VERSION}
