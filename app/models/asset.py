"""Modelos de dominio para activos fijos."""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class EstadoActivo(str, Enum):
    ACTIVO = "activo"
    BAJA = "baja"
    MANTENIMIENTO = "mantenimiento"
    TRANSFERIDO = "transferido"


class ActivoFijo(BaseModel):
    """Modelo principal de activo fijo."""
    asset_id: str = Field(..., description="Identificador único del activo")
    codigo: str = Field(..., description="Código interno del activo")
    nombre: str = Field(..., description="Nombre descriptivo del activo")
    descripcion: str = Field("", description="Descripción detallada")
    categoria: str = Field(..., description="Categoría: mobiliario, equipo_computo, vehiculo, etc.")
    ubicacion: str = Field(..., description="Ubicación física del activo")
    estado: EstadoActivo = Field(default=EstadoActivo.ACTIVO)
    marca: Optional[str] = None
    modelo: Optional[str] = None
    numero_serie: Optional[str] = None
    valor_adquisicion: Optional[float] = None
    fecha_adquisicion: Optional[str] = None
    imagen_url: Optional[str] = None
    tags: List[str] = Field(default_factory=list, description="Etiquetas para búsqueda")
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class EmbeddingRecord(BaseModel):
    """Vector embedding asociado a un activo."""
    asset_id: str
    embedding_type: str = Field(..., description="text | image | combined")
    vector: List[float] = Field(..., description="Vector de embedding")
    model_version: str = Field(default="v1")
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class SearchLog(BaseModel):
    """Registro de auditoría de búsquedas."""
    search_id: str
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    search_type: str = Field(..., description="text | audio | image")
    query_text: Optional[str] = None
    audio_duration_sec: Optional[float] = None
    image_features: Optional[str] = None
    results_count: int = 0
    top_score: Optional[float] = None
    response_time_ms: Optional[float] = None
    user_id: Optional[str] = None
