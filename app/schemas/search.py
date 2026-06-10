"""Esquemas de request/response para la API."""
from pydantic import BaseModel, Field
from typing import Optional, List


# ── Requests ──────────────────────────────────

class TextSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500, description="Texto de búsqueda")
    categoria: Optional[str] = Field(None, description="Filtro por categoría")
    ubicacion: Optional[str] = Field(None, description="Filtro por ubicación")
    limit: int = Field(default=10, ge=1, le=50)


class AssetCreateRequest(BaseModel):
    codigo: str
    nombre: str
    descripcion: str = ""
    categoria: str
    ubicacion: str
    estado: str = "activo"
    marca: Optional[str] = None
    modelo: Optional[str] = None
    numero_serie: Optional[str] = None
    valor_adquisicion: Optional[float] = None
    fecha_adquisicion: Optional[str] = None
    imagen_url: Optional[str] = None
    tags: List[str] = []


# ── Responses ─────────────────────────────────

class SearchResult(BaseModel):
    asset_id: str
    codigo: str
    nombre: str
    descripcion: str
    categoria: str
    ubicacion: str
    estado: str
    similarity_score: float = Field(..., description="Puntuación de similitud [0..1]")
    imagen_url: Optional[str] = None


class SearchResponse(BaseModel):
    search_type: str
    query_interpreted: Optional[str] = None
    total_results: int
    results: List[SearchResult]
    response_time_ms: float


class AssetResponse(BaseModel):
    asset_id: str
    codigo: str
    nombre: str
    descripcion: str
    categoria: str
    ubicacion: str
    estado: str
    marca: Optional[str] = None
    modelo: Optional[str] = None
    tags: List[str] = []
    imagen_url: Optional[str] = None


class ErrorResponse(BaseModel):
    detail: str
    error_code: Optional[str] = None
