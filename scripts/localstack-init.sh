#!/bin/bash
# Script de inicialización para LocalStack
# Se ejecuta automáticamente cuando LocalStack está listo

echo "=== Inicializando servicios AWS locales ==="

# Crear bucket S3 temporal para audio
awslocal s3 mb s3://ms-ia-busqueda-temp
echo "✓ Bucket S3 'ms-ia-busqueda-temp' creado"

# Crear tabla activos_fijos
awslocal dynamodb create-table \
  --table-name activos_fijos \
  --attribute-definitions \
    AttributeName=asset_id,AttributeType=S \
    AttributeName=categoria,AttributeType=S \
    AttributeName=ubicacion,AttributeType=S \
  --key-schema AttributeName=asset_id,KeyType=HASH \
  --global-secondary-indexes \
    '[{"IndexName":"gsi_categoria","KeySchema":[{"AttributeName":"categoria","KeyType":"HASH"}],"Projection":{"ProjectionType":"ALL"},"ProvisionedThroughput":{"ReadCapacityUnits":5,"WriteCapacityUnits":5}},
      {"IndexName":"gsi_ubicacion","KeySchema":[{"AttributeName":"ubicacion","KeyType":"HASH"}],"Projection":{"ProjectionType":"ALL"},"ProvisionedThroughput":{"ReadCapacityUnits":5,"WriteCapacityUnits":5}}]' \
  --provisioned-throughput ReadCapacityUnits=5,WriteCapacityUnits=5
echo "✓ Tabla 'activos_fijos' creada"

# Crear tabla embeddings_activos
awslocal dynamodb create-table \
  --table-name embeddings_activos \
  --attribute-definitions \
    AttributeName=asset_id,AttributeType=S \
    AttributeName=embedding_type,AttributeType=S \
  --key-schema \
    AttributeName=asset_id,KeyType=HASH \
    AttributeName=embedding_type,KeyType=RANGE \
  --provisioned-throughput ReadCapacityUnits=10,WriteCapacityUnits=5
echo "✓ Tabla 'embeddings_activos' creada"

# Crear tabla busquedas_log
awslocal dynamodb create-table \
  --table-name busquedas_log \
  --attribute-definitions \
    AttributeName=search_id,AttributeType=S \
    AttributeName=timestamp,AttributeType=S \
    AttributeName=search_type,AttributeType=S \
  --key-schema \
    AttributeName=search_id,KeyType=HASH \
    AttributeName=timestamp,KeyType=RANGE \
  --global-secondary-indexes \
    '[{"IndexName":"gsi_search_type","KeySchema":[{"AttributeName":"search_type","KeyType":"HASH"},{"AttributeName":"timestamp","KeyType":"RANGE"}],"Projection":{"ProjectionType":"ALL"},"ProvisionedThroughput":{"ReadCapacityUnits":5,"WriteCapacityUnits":5}}]' \
  --provisioned-throughput ReadCapacityUnits=5,WriteCapacityUnits=5
echo "✓ Tabla 'busquedas_log' creada"

echo "=== Inicialización completa ==="
