"""
Servicio de transcripción de audio usando Amazon Transcribe.
Free Tier: 60 minutos de audio por mes durante 12 meses.
Flujo: audio → S3 temp → Transcribe job → resultado → limpieza S3.
"""
import logging
import uuid
import asyncio
import json
from typing import Optional

import aioboto3

from app.core.config import settings

logger = logging.getLogger(__name__)


class AudioTranscriptionService:
    """Transcribe audio a texto usando Amazon Transcribe + S3 temporal."""

    def __init__(self):
        self._session = aioboto3.Session(
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID or None,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY or None,
            region_name=settings.AWS_REGION,
        )

    def _s3_kwargs(self) -> dict:
        if settings.S3_ENDPOINT_URL:
            return {"endpoint_url": settings.S3_ENDPOINT_URL}
        return {}

    async def transcribe_audio(self, audio_bytes: bytes, filename: str) -> Optional[str]:
        """
        Transcribe archivo de audio a texto.

        Args:
            audio_bytes: Contenido binario del archivo de audio.
            filename: Nombre original del archivo para detectar formato.

        Returns:
            Texto transcrito o None si falla.
        """
        ext = filename.rsplit(".", 1)[-1].lower() if filename else "wav"
        media_format = {"wav": "wav", "mp3": "mp3", "ogg": "ogg", "flac": "flac", "m4a": "mp4"}.get(ext, "wav")

        job_name = f"transcribe-{uuid.uuid4().hex[:12]}"
        s3_key = f"temp-audio/{job_name}.{ext}"
        s3_uri = f"s3://{settings.S3_BUCKET_TEMP}/{s3_key}"

        try:
            # 1. Subir audio a S3
            async with self._session.client("s3", **self._s3_kwargs()) as s3:
                await s3.put_object(
                    Bucket=settings.S3_BUCKET_TEMP,
                    Key=s3_key,
                    Body=audio_bytes,
                )
            logger.info(f"Audio subido a {s3_uri}")

            # 2. Iniciar job de transcripción
            async with self._session.client("transcribe") as transcribe:
                await transcribe.start_transcription_job(
                    TranscriptionJobName=job_name,
                    Media={"MediaFileUri": s3_uri},
                    MediaFormat=media_format,
                    LanguageCode=settings.TRANSCRIBE_LANGUAGE_CODE,
                    Settings={
                        "ShowSpeakerLabels": False,
                        "ChannelIdentification": False,
                    },
                )
                logger.info(f"Job de transcripción iniciado: {job_name}")

                # 3. Esperar resultado (polling con backoff)
                text = await self._wait_for_transcription(transcribe, job_name)
                return text

        except Exception as e:
            logger.error(f"Error en transcripción: {e}")
            return None

        finally:
            # 4. Limpiar archivo temporal de S3
            try:
                async with self._session.client("s3", **self._s3_kwargs()) as s3:
                    await s3.delete_object(
                        Bucket=settings.S3_BUCKET_TEMP,
                        Key=s3_key,
                    )
                logger.info(f"Audio temporal eliminado de S3: {s3_key}")
            except Exception as e:
                logger.warning(f"No se pudo limpiar S3: {e}")

    async def _wait_for_transcription(
        self, transcribe_client, job_name: str, timeout: int = 120
    ) -> Optional[str]:
        """Espera resultado del job con polling exponencial."""
        elapsed = 0
        wait = 2

        while elapsed < timeout:
            response = await transcribe_client.get_transcription_job(
                TranscriptionJobName=job_name
            )
            status = response["TranscriptionJob"]["TranscriptionJobStatus"]

            if status == "COMPLETED":
                # Obtener URL del resultado
                result_uri = response["TranscriptionJob"]["Transcript"]["TranscriptFileUri"]
                text = await self._fetch_transcript(result_uri)

                # Limpiar job
                try:
                    await transcribe_client.delete_transcription_job(
                        TranscriptionJobName=job_name
                    )
                except Exception:
                    pass

                return text

            elif status == "FAILED":
                reason = response["TranscriptionJob"].get("FailureReason", "Desconocido")
                logger.error(f"Transcripción fallida: {reason}")
                return None

            await asyncio.sleep(wait)
            elapsed += wait
            wait = min(wait * 1.5, 10)

        logger.error(f"Timeout esperando transcripción ({timeout}s)")
        return None

    async def _fetch_transcript(self, result_uri: str) -> Optional[str]:
        """Descarga y parsea el resultado JSON de Transcribe."""
        import aiohttp

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(result_uri) as resp:
                    data = await resp.json()

            transcripts = data.get("results", {}).get("transcripts", [])
            if transcripts:
                text = transcripts[0].get("transcript", "")
                logger.info(f"Transcripción exitosa: '{text[:80]}...'")
                return text if text.strip() else None
            return None

        except Exception as e:
            logger.error(f"Error descargando transcripción: {e}")
            return None


_audio_service: Optional[AudioTranscriptionService] = None


def get_audio_service() -> AudioTranscriptionService:
    global _audio_service
    if _audio_service is None:
        _audio_service = AudioTranscriptionService()
    return _audio_service
