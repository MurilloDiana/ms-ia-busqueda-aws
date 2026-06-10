"""
Servicio de análisis de imagen usando Amazon Rekognition + OpenCV.
Free Tier: 5,000 imágenes/mes durante 12 meses.
Rekognition no requiere S3 — acepta bytes directamente.
"""
import logging
import cv2
import numpy as np
from typing import Optional, List, Dict
from io import BytesIO

import aioboto3

from app.core.config import settings

logger = logging.getLogger(__name__)


class ImageAnalysisService:
    """
    Analiza imágenes para extraer descriptores y generar texto descriptivo.
    Amazon Rekognition Free Tier: 5,000 imgs/mes.
    OpenCV se usa para preprocesamiento local (resize, normalización).
    """

    def __init__(self):
        self._session = aioboto3.Session(
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID or None,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY or None,
            region_name=settings.AWS_REGION,
        )

    def preprocess_image(self, image_bytes: bytes) -> bytes:
        """
        Preprocesa imagen con OpenCV antes de enviar a Rekognition.
        - Redimensiona si es muy grande (max 5MB para Rekognition)
        - Normaliza iluminación con CLAHE
        - Convierte a JPEG optimizado
        """
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if img is None:
            raise ValueError("No se pudo decodificar la imagen")

        # Redimensionar si excede límites de Rekognition
        h, w = img.shape[:2]
        max_dim = 2048
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

        # Normalizar iluminación con CLAHE
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        l_channel, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_channel = clahe.apply(l_channel)
        lab = cv2.merge([l_channel, a, b])
        img = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)

        # Codificar a JPEG (Rekognition acepta JPEG y PNG)
        _, buffer = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return buffer.tobytes()

    async def analyze_image(self, image_bytes: bytes) -> Dict:
        """
        Analiza imagen con Amazon Rekognition.
        Combina: detect_labels + detect_text para máxima información.
        Retorna: labels, textos detectados, colores dominantes.
        """
        processed = self.preprocess_image(image_bytes)

        result = {
            "description": "",
            "tags": [],
            "labels": [],
            "texts_detected": [],
            "objects": [],
        }

        async with self._session.client("rekognition") as rek:
            # --- DetectLabels: objetos, escenas, conceptos ---
            labels_response = await rek.detect_labels(
                Image={"Bytes": processed},
                MaxLabels=settings.REKOGNITION_MAX_LABELS,
                MinConfidence=settings.REKOGNITION_MIN_CONFIDENCE,
            )

            for label in labels_response.get("Labels", []):
                label_info = {
                    "name": label["Name"],
                    "confidence": round(label["Confidence"] / 100, 3),
                    "parents": [p["Name"] for p in label.get("Parents", [])],
                }
                result["labels"].append(label_info)
                result["tags"].append({
                    "name": label["Name"],
                    "confidence": label_info["confidence"],
                })

                # Instancias con bounding box
                for instance in label.get("Instances", []):
                    bbox = instance.get("BoundingBox", {})
                    result["objects"].append({
                        "name": label["Name"],
                        "confidence": round(instance.get("Confidence", 0) / 100, 3),
                        "bounding_box": {
                            "left": round(bbox.get("Left", 0), 4),
                            "top": round(bbox.get("Top", 0), 4),
                            "width": round(bbox.get("Width", 0), 4),
                            "height": round(bbox.get("Height", 0), 4),
                        },
                    })

            # --- DetectText: texto visible en la imagen (número de serie, etiquetas) ---
            try:
                text_response = await rek.detect_text(
                    Image={"Bytes": processed},
                )
                for text_det in text_response.get("TextDetections", []):
                    if text_det["Type"] == "LINE" and text_det["Confidence"] > 80:
                        result["texts_detected"].append({
                            "text": text_det["DetectedText"],
                            "confidence": round(text_det["Confidence"] / 100, 3),
                        })
            except Exception as e:
                logger.warning(f"DetectText falló (no crítico): {e}")

        # Generar descripción a partir de labels
        top_labels = [l["name"] for l in result["labels"][:5]]
        result["description"] = ", ".join(top_labels) if top_labels else ""

        return result

    def generate_search_text(self, analysis: Dict) -> str:
        """Convierte análisis de imagen en texto para búsqueda por embeddings."""
        parts = []

        # Labels de Rekognition
        if analysis.get("labels"):
            label_names = [l["name"] for l in analysis["labels"][:10]]
            parts.append(" ".join(label_names))

        # Texto detectado (número de serie, marca visible)
        if analysis.get("texts_detected"):
            texts = [t["text"] for t in analysis["texts_detected"][:5]]
            parts.append(" ".join(texts))

        # Descripción generada
        if analysis.get("description"):
            parts.append(analysis["description"])

        return " ".join(parts)

    def extract_features_local(self, image_bytes: bytes) -> List[float]:
        """
        Extrae features locales con OpenCV (ORB) como fallback.
        Útil si Rekognition no está disponible.
        """
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return []

        img = cv2.resize(img, (256, 256))
        orb = cv2.ORB_create(nfeatures=500)
        keypoints, descriptors = orb.detectAndCompute(img, None)

        if descriptors is None:
            return [0.0] * 32

        feature_vector = np.mean(descriptors, axis=0).tolist()
        return feature_vector


_image_service: Optional[ImageAnalysisService] = None


def get_image_service() -> ImageAnalysisService:
    global _image_service
    if _image_service is None:
        _image_service = ImageAnalysisService()
    return _image_service
