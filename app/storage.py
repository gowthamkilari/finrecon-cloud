import os
from pathlib import Path

def store_bytes(data: bytes, key: str) -> str:
    bucket=os.getenv('S3_BUCKET','').strip()
    if bucket:
        import boto3
        boto3.client('s3',region_name=os.getenv('AWS_REGION') or None).put_object(Bucket=bucket,Key=key,Body=data)
        return f's3://{bucket}/{key}'
    p=Path(os.getenv('LOCAL_UPLOAD_DIR','uploads'))/key; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data); return str(p)
