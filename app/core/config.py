"""Configuración centralizada del microservicio — 100% AWS."""
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # --- General ---
    PROJECT_NAME: str = "MS-IA-Busqueda-Inteligente"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    ALLOWED_ORIGINS: List[str] = ["*"]

    # --- AWS General ---
    AWS_REGION: str = "us-east-1"
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""

    # --- DynamoDB ---
    DYNAMODB_ENDPOINT_URL: str = "http://localhost:8000"  # Local dev
    DYNAMODB_TABLE_ASSETS: str = "activos_fijos"
    DYNAMODB_TABLE_EMBEDDINGS: str = "embeddings_activos"
    DYNAMODB_TABLE_SEARCH_LOG: str = "busquedas_log"

    # --- Amazon Transcribe (Free Tier: 60 min/mes, 12 meses) ---
    TRANSCRIBE_LANGUAGE_CODE: str = "es-US"  # es-US soporta español latinoamericano
    TRANSCRIBE_MEDIA_FORMAT: str = "wav"

    # --- Amazon Rekognition (Free Tier: 5,000 imgs/mes, 12 meses) ---
    REKOGNITION_MAX_LABELS: int = 20
    REKOGNITION_MIN_CONFIDENCE: float = 70.0

    # --- Amazon S3 (para audio temporal) ---
    S3_BUCKET_TEMP: str = "ms-ia-busqueda-temp"
    S3_ENDPOINT_URL: str = ""  # Vacío para AWS real, URL para LocalStack

    # --- ML / Embeddings ---
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    EMBEDDING_DIMENSION: int = 384
    SIMILARITY_THRESHOLD: float = 0.65
    MAX_SEARCH_RESULTS: int = 20

    # --- Archivos ---
    MAX_AUDIO_SIZE_MB: int = 10
    MAX_IMAGE_SIZE_MB: int = 5
    ALLOWED_AUDIO_FORMATS: List[str] = ["wav", "mp3", "ogg", "flac"]
    ALLOWED_IMAGE_FORMATS: List[str] = ["jpg", "jpeg", "png", "webp"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
