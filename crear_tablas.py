import boto3

print("Conectando a DynamoDB Local...")
dynamodb = boto3.client(
    'dynamodb',
    endpoint_url='http://localhost:8000',
    region_name='us-east-1',
    aws_access_key_id='dummy',
    aws_secret_access_key='dummy'
)

print("\nCreando tablas DynamoDB...\n")

# Tabla 1: activos_fijos
try:
    dynamodb.create_table(
        TableName='activos_fijos',
        KeySchema=[{'AttributeName': 'asset_id', 'KeyType': 'HASH'}],
        AttributeDefinitions=[
            {'AttributeName': 'asset_id', 'AttributeType': 'S'},
            {'AttributeName': 'categoria', 'AttributeType': 'S'},
            {'AttributeName': 'ubicacion', 'AttributeType': 'S'}
        ],
        GlobalSecondaryIndexes=[
            {
                'IndexName': 'gsi_categoria',
                'KeySchema': [{'AttributeName': 'categoria', 'KeyType': 'HASH'}],
                'Projection': {'ProjectionType': 'ALL'},
                'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
            },
            {
                'IndexName': 'gsi_ubicacion',
                'KeySchema': [{'AttributeName': 'ubicacion', 'KeyType': 'HASH'}],
                'Projection': {'ProjectionType': 'ALL'},
                'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
            }
        ],
        ProvisionedThroughput={'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
    )
    print("✓ Tabla 'activos_fijos' creada")
except Exception as e:
    if 'ResourceInUseException' in str(e):
        print("✓ Tabla 'activos_fijos' ya existe")
    else:
        print(f"✗ Error creando 'activos_fijos': {e}")

# Tabla 2: embeddings_activos
try:
    dynamodb.create_table(
        TableName='embeddings_activos',
        KeySchema=[
            {'AttributeName': 'asset_id', 'KeyType': 'HASH'},
            {'AttributeName': 'embedding_type', 'KeyType': 'RANGE'}
        ],
        AttributeDefinitions=[
            {'AttributeName': 'asset_id', 'AttributeType': 'S'},
            {'AttributeName': 'embedding_type', 'AttributeType': 'S'}
        ],
        ProvisionedThroughput={'ReadCapacityUnits': 10, 'WriteCapacityUnits': 5}
    )
    print("✓ Tabla 'embeddings_activos' creada")
except Exception as e:
    if 'ResourceInUseException' in str(e):
        print("✓ Tabla 'embeddings_activos' ya existe")
    else:
        print(f"✗ Error creando 'embeddings_activos': {e}")

# Tabla 3: busquedas_log
try:
    dynamodb.create_table(
        TableName='busquedas_log',
        KeySchema=[
            {'AttributeName': 'search_id', 'KeyType': 'HASH'},
            {'AttributeName': 'timestamp', 'KeyType': 'RANGE'}
        ],
        AttributeDefinitions=[
            {'AttributeName': 'search_id', 'AttributeType': 'S'},
            {'AttributeName': 'timestamp', 'AttributeType': 'S'},
            {'AttributeName': 'search_type', 'AttributeType': 'S'}
        ],
        GlobalSecondaryIndexes=[
            {
                'IndexName': 'gsi_search_type',
                'KeySchema': [
                    {'AttributeName': 'search_type', 'KeyType': 'HASH'},
                    {'AttributeName': 'timestamp', 'KeyType': 'RANGE'}
                ],
                'Projection': {'ProjectionType': 'ALL'},
                'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
            }
        ],
        ProvisionedThroughput={'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
    )
    print("✓ Tabla 'busquedas_log' creada")
except Exception as e:
    if 'ResourceInUseException' in str(e):
        print("✓ Tabla 'busquedas_log' ya existe")
    else:
        print(f"✗ Error creando 'busquedas_log': {e}")

# Listar tablas
try:
    response = dynamodb.list_tables()
    print(f"\n✅ TABLAS CREADAS: {response['TableNames']}")
    print(f"Total: {len(response['TableNames'])} tablas")
except Exception as e:
    print(f"✗ Error listando tablas: {e}")