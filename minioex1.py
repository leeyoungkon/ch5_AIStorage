from minio import Minio

client = Minio(
    "localhost:19443",
    access_key="admin",
    secret_key="admin1234",
    secure=True,
    cert_check=False
)

bucket_name = "documents"

if not client.bucket_exists(bucket_name):
    client.make_bucket(bucket_name)

client.fput_object(
    bucket_name,
    "report.pdf",
    "report.pdf"
)

print("File uploaded successfully.")