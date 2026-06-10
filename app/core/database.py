"""Conexión y gestión de tablas DynamoDB."""
import logging
import aioboto3
from botocore.exceptions import ClientError
from app.core.config import settings

logger = logging.getLogger(__name__)

session = aioboto3.Session(
    aws_access_key_id=settings.AWS_ACCESS_KEY_ID or None,
    aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY or None,
    region_name=settings.AWS_REGION,
)


def _dynamodb_kwargs() -> dict:
    """Argumentos de conexión; usa endpoint local en desarrollo."""
    kwargs = {}
    if settings.DYNAMODB_ENDPOINT_URL:
        kwargs["endpoint_url"] = settings.DYNAMODB_ENDPOINT_URL
    return kwargs


async def get_dynamodb_resource():
    """Obtiene recurso DynamoDB asíncrono."""
    async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
        yield dynamo


async def get_dynamodb_table(table_name: str):
    """Obtiene referencia a una tabla específica."""
    async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
        table = await dynamo.Table(table_name)
        yield table


# ──────────────────────────────────────────────
# Definición de tablas
# ──────────────────────────────────────────────

TABLE_DEFINITIONS = [
    {
        "TableName": settings.DYNAMODB_TABLE_ASSETS,
        "KeySchema": [
            {"AttributeName": "asset_id", "KeyType": "HASH"},
        ],
        "AttributeDefinitions": [
            {"AttributeName": "asset_id", "AttributeType": "S"},
            {"AttributeName": "categoria", "AttributeType": "S"},
            {"AttributeName": "ubicacion", "AttributeType": "S"},
        ],
        "GlobalSecondaryIndexes": [
            {
                "IndexName": "gsi_categoria",
                "KeySchema": [
                    {"AttributeName": "categoria", "KeyType": "HASH"},
                ],
                "Projection": {"ProjectionType": "ALL"},
                "ProvisionedThroughput": {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5},
            },
            {
                "IndexName": "gsi_ubicacion",
                "KeySchema": [
                    {"AttributeName": "ubicacion", "KeyType": "HASH"},
                ],
                "Projection": {"ProjectionType": "ALL"},
                "ProvisionedThroughput": {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5},
            },
        ],
        "ProvisionedThroughput": {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5},
    },
    {
        "TableName": settings.DYNAMODB_TABLE_EMBEDDINGS,
        "KeySchema": [
            {"AttributeName": "asset_id", "KeyType": "HASH"},
            {"AttributeName": "embedding_type", "KeyType": "RANGE"},
        ],
        "AttributeDefinitions": [
            {"AttributeName": "asset_id", "AttributeType": "S"},
            {"AttributeName": "embedding_type", "AttributeType": "S"},
        ],
        "ProvisionedThroughput": {"ReadCapacityUnits": 10, "WriteCapacityUnits": 5},
    },
    {
        "TableName": settings.DYNAMODB_TABLE_SEARCH_LOG,
        "KeySchema": [
            {"AttributeName": "search_id", "KeyType": "HASH"},
            {"AttributeName": "timestamp", "KeyType": "RANGE"},
        ],
        "AttributeDefinitions": [
            {"AttributeName": "search_id", "AttributeType": "S"},
            {"AttributeName": "timestamp", "AttributeType": "S"},
            {"AttributeName": "search_type", "AttributeType": "S"},
        ],
        "GlobalSecondaryIndexes": [
            {
                "IndexName": "gsi_search_type",
                "KeySchema": [
                    {"AttributeName": "search_type", "KeyType": "HASH"},
                    {"AttributeName": "timestamp", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
                "ProvisionedThroughput": {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5},
            },
        ],
        "ProvisionedThroughput": {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5},
    },
]


async def init_dynamodb_tables():
    """Crea tablas si no existen (idempotente)."""
    async with session.resource("dynamodb", **_dynamodb_kwargs()) as dynamo:
        existing = []
        try:
            existing = [t.name async for t in (await dynamo.tables.all())]
        except Exception:
            pass

        for table_def in TABLE_DEFINITIONS:
            name = table_def["TableName"]
            if name in existing:
                logger.info(f"Tabla '{name}' ya existe, omitiendo creación.")
                continue
            try:
                await dynamo.create_table(**table_def)
                logger.info(f"Tabla '{name}' creada exitosamente.")
            except ClientError as e:
                if e.response["Error"]["Code"] == "ResourceInUseException":
                    logger.info(f"Tabla '{name}' ya existe.")
                else:
                    logger.error(f"Error creando tabla '{name}': {e}")
                    raise
