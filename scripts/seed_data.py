"""
Script para poblar DynamoDB con datos de ejemplo.
Ejecutar: python scripts/seed_data.py
"""
import asyncio
import uuid
from datetime import datetime
from decimal import Decimal

import aioboto3

ENDPOINT = "http://localhost:8000"
REGION = "us-east-1"

SAMPLE_ASSETS = [
    {
        "codigo": "AF-MOB-001",
        "nombre": "Escritorio ejecutivo de madera",
        "descripcion": "Escritorio de madera de cedro con 3 cajones laterales, color caoba, 160x80cm",
        "categoria": "mobiliario",
        "ubicacion": "Oficina Central - Piso 3",
        "marca": "OfficeMax",
        "modelo": "EX-160",
        "tags": ["escritorio", "madera", "ejecutivo", "oficina"],
        "valor_adquisicion": 1500.00,
    },
    {
        "codigo": "AF-COM-001",
        "nombre": "Laptop HP ProBook 450 G10",
        "descripcion": "Laptop HP ProBook 450 G10, Intel i7, 16GB RAM, 512GB SSD, pantalla 15.6 pulgadas",
        "categoria": "equipo_computo",
        "ubicacion": "Departamento TI - Piso 2",
        "marca": "HP",
        "modelo": "ProBook 450 G10",
        "tags": ["laptop", "computadora", "portatil", "hp"],
        "valor_adquisicion": 4200.00,
    },
    {
        "codigo": "AF-COM-002",
        "nombre": "Monitor Dell UltraSharp 27 pulgadas",
        "descripcion": "Monitor LED Dell UltraSharp U2723QE, 4K UHD, USB-C, 27 pulgadas IPS",
        "categoria": "equipo_computo",
        "ubicacion": "Departamento TI - Piso 2",
        "marca": "Dell",
        "modelo": "U2723QE",
        "tags": ["monitor", "pantalla", "dell", "4k"],
        "valor_adquisicion": 2800.00,
    },
    {
        "codigo": "AF-VEH-001",
        "nombre": "Camioneta Toyota Hilux 4x4",
        "descripcion": "Camioneta Toyota Hilux 2023, doble cabina, motor 2.8L diesel, color blanco",
        "categoria": "vehiculo",
        "ubicacion": "Parqueo Central",
        "marca": "Toyota",
        "modelo": "Hilux 2.8 DC",
        "tags": ["camioneta", "toyota", "vehiculo", "4x4"],
        "valor_adquisicion": 45000.00,
    },
    {
        "codigo": "AF-MOB-002",
        "nombre": "Silla ergonómica de oficina",
        "descripcion": "Silla ergonómica con soporte lumbar, reposabrazos ajustable, mesh transpirable, color negro",
        "categoria": "mobiliario",
        "ubicacion": "Oficina Central - Piso 3",
        "marca": "Herman Miller",
        "modelo": "Aeron",
        "tags": ["silla", "ergonomica", "oficina"],
        "valor_adquisicion": 3500.00,
    },
    {
        "codigo": "AF-EQP-001",
        "nombre": "Impresora multifuncional HP LaserJet",
        "descripcion": "Impresora multifuncional láser HP Color LaserJet Pro MFP M283fdw, wifi, escáner, copiadora",
        "categoria": "equipo_oficina",
        "ubicacion": "Oficina Central - Piso 1",
        "marca": "HP",
        "modelo": "M283fdw",
        "tags": ["impresora", "laser", "multifuncional", "hp"],
        "valor_adquisicion": 2100.00,
    },
    {
        "codigo": "AF-EQP-002",
        "nombre": "Proyector Epson PowerLite",
        "descripcion": "Proyector Epson PowerLite X51+, 3800 lúmenes, XGA, HDMI, para sala de reuniones",
        "categoria": "equipo_oficina",
        "ubicacion": "Sala de Reuniones A - Piso 4",
        "marca": "Epson",
        "modelo": "PowerLite X51+",
        "tags": ["proyector", "epson", "presentacion", "reunion"],
        "valor_adquisicion": 1800.00,
    },
    {
        "codigo": "AF-COM-003",
        "nombre": "Servidor Dell PowerEdge R750",
        "descripcion": "Servidor rack Dell PowerEdge R750, Xeon Gold, 64GB RAM, 2TB SSD RAID, 2U",
        "categoria": "equipo_computo",
        "ubicacion": "Data Center - Sótano",
        "marca": "Dell",
        "modelo": "PowerEdge R750",
        "tags": ["servidor", "rack", "dell", "datacenter"],
        "valor_adquisicion": 28000.00,
    },
]


async def seed():
    session = aioboto3.Session(
        aws_access_key_id="dummy",
        aws_secret_access_key="dummy",
        region_name=REGION,
    )

    # Importar embedding service
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

    async with session.resource("dynamodb", endpoint_url=ENDPOINT) as dynamo:
        assets_table = await dynamo.Table("activos_fijos")
        emb_table = await dynamo.Table("embeddings_activos")

        for asset_data in SAMPLE_ASSETS:
            asset_id = str(uuid.uuid4())
            now = datetime.utcnow().isoformat()

            item = {
                "asset_id": asset_id,
                "estado": "activo",
                "numero_serie": "",
                "fecha_adquisicion": "2024-01-15",
                "imagen_url": "",
                "created_at": now,
                "updated_at": now,
                **asset_data,
            }
            item["valor_adquisicion"] = Decimal(str(item["valor_adquisicion"]))

            await assets_table.put_item(Item=item)
            print(f"✓ Activo creado: {asset_data['nombre']}")

            # Generar embedding
            text = (
                f"{asset_data['nombre']} {asset_data['descripcion']} "
                f"{asset_data['categoria']} {asset_data['ubicacion']} "
                f"{asset_data.get('marca', '')} {asset_data.get('modelo', '')} "
                f"{' '.join(asset_data.get('tags', []))}"
            )
            vector = model.encode(text, normalize_embeddings=True).tolist()

            await emb_table.put_item(Item={
                "asset_id": asset_id,
                "embedding_type": "text",
                "vector": [Decimal(str(v)) for v in vector],
                "model_version": "v1",
                "created_at": now,
            })
            print(f"  → Embedding generado ({len(vector)} dims)")

    print(f"\n✅ {len(SAMPLE_ASSETS)} activos insertados exitosamente.")


if __name__ == "__main__":
    asyncio.run(seed())
