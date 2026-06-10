import boto3

# === Credenciales (las del usuario IAM de la Fase 1) ===
AWS_ACCESS_KEY = 'AKIAZFXEWTK7JZQALCUK'        # tu Access Key ID
AWS_SECRET_KEY = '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'       # tu Secret Access Key
REGION = 'us-east-1'
BUCKET = 'ms-ia-busqueda-temp'  # nombre único tuyo

# Pasar credenciales explícitas a boto3
dynamodb = boto3.client(
    'dynamodb',
    region_name=REGION,
    aws_access_key_id=AWS_ACCESS_KEY,
    aws_secret_access_key=AWS_SECRET_KEY,
)
s3 = boto3.client(
    's3',
    region_name=REGION,
    aws_access_key_id=AWS_ACCESS_KEY,
    aws_secret_access_key=AWS_SECRET_KEY,
)

tablas = [
    {'TableName': 'activos_fijos',
     'KeySchema': [{'AttributeName': 'asset_id', 'KeyType': 'HASH'}],
     'AttributeDefinitions': [
         {'AttributeName': 'asset_id', 'AttributeType': 'S'},
         {'AttributeName': 'categoria', 'AttributeType': 'S'},
         {'AttributeName': 'ubicacion', 'AttributeType': 'S'}],
     'GlobalSecondaryIndexes': [
         {'IndexName': 'gsi_categoria', 'KeySchema': [{'AttributeName': 'categoria', 'KeyType': 'HASH'}], 'Projection': {'ProjectionType': 'ALL'}},
         {'IndexName': 'gsi_ubicacion', 'KeySchema': [{'AttributeName': 'ubicacion', 'KeyType': 'HASH'}], 'Projection': {'ProjectionType': 'ALL'}}],
     'BillingMode': 'PAY_PER_REQUEST'},
    {'TableName': 'embeddings_activos',
     'KeySchema': [{'AttributeName': 'asset_id', 'KeyType': 'HASH'}, {'AttributeName': 'embedding_type', 'KeyType': 'RANGE'}],
     'AttributeDefinitions': [{'AttributeName': 'asset_id', 'AttributeType': 'S'}, {'AttributeName': 'embedding_type', 'AttributeType': 'S'}],
     'BillingMode': 'PAY_PER_REQUEST'},
    {'TableName': 'busquedas_log',
     'KeySchema': [{'AttributeName': 'search_id', 'KeyType': 'HASH'}, {'AttributeName': 'timestamp', 'KeyType': 'RANGE'}],
     'AttributeDefinitions': [
         {'AttributeName': 'search_id', 'AttributeType': 'S'},
         {'AttributeName': 'timestamp', 'AttributeType': 'S'},
         {'AttributeName': 'search_type', 'AttributeType': 'S'}],
     'GlobalSecondaryIndexes': [
         {'IndexName': 'gsi_search_type', 'KeySchema': [{'AttributeName': 'search_type', 'KeyType': 'HASH'}, {'AttributeName': 'timestamp', 'KeyType': 'RANGE'}], 'Projection': {'ProjectionType': 'ALL'}}],
     'BillingMode': 'PAY_PER_REQUEST'},
]

for t in tablas:
    try:
        dynamodb.create_table(**t)
        print(f"OK tabla {t['TableName']}")
    except Exception as e:
        print(f"Tabla {t['TableName']}: {'ya existe' if 'ResourceInUse' in str(e) else e}")

try:
    s3.create_bucket(Bucket=BUCKET)
    print(f"OK bucket {BUCKET}")
except Exception as e:
    print(f"Bucket: {e}")

print("Tablas:", dynamodb.list_tables()['TableNames'])