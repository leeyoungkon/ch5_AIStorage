from minio import Minio
import pymupdf
import chromadb
import requests
import os


# ==========================================
# Configuration
# ==========================================

MINIO_ENDPOINT = "localhost:19443"
MINIO_ACCESS_KEY = "admin"
MINIO_SECRET_KEY = "admin1234"

BUCKET_NAME = "documents"

PDF_FILE = "AI-Act.pdf"
OBJECT_NAME = "AI-Act.pdf"

OLLAMA_URL = "http://localhost:11434"

EMBEDDING_MODEL = "nomic-embed-text"
LLM_MODEL = "gemma4:26b"


# ==========================================
# 1. Connect to MinIO
# ==========================================

minio_client = Minio(
    MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=True,
    cert_check=False
)


# ==========================================
# 2. Create a bucket
# ==========================================

if not minio_client.bucket_exists(BUCKET_NAME):
    minio_client.make_bucket(BUCKET_NAME)
    print("Bucket created:", BUCKET_NAME)
else:
    print("Bucket already exists:", BUCKET_NAME)


# ==========================================
# 3. Upload PDF to MinIO
# ==========================================

minio_client.fput_object(
    BUCKET_NAME,
    OBJECT_NAME,
    PDF_FILE
)

print("MinIO upload completed:", OBJECT_NAME)


# ==========================================
# 4. Download PDF from MinIO
# ==========================================

download_file = "downloaded_workplan.pdf"

minio_client.fget_object(
    BUCKET_NAME,
    OBJECT_NAME,
    download_file
)

print("MinIO download completed:", download_file)


# ==========================================
# 5. PDF parsing
# ==========================================

doc = pymupdf.open(download_file)

text = ""

for page in doc:
    text += page.get_text()

doc.close()

print("\n===== PDF TEXT =====")
print(text[:1000])


# ==========================================
# 6. Text chunking
# ==========================================

def split_text(text, chunk_size=500, overlap=100):

    chunks = []

    start = 0

    while start < len(text):

        end = start + chunk_size

        chunk = text[start:end]

        chunks.append(chunk)

        start += chunk_size - overlap

    return chunks


chunks = split_text(
    text,
    chunk_size=500,
    overlap=100
)

print("\nChunk count:", len(chunks))


# ==========================================
# 7. Generate embeddings using Ollama
# ==========================================

def create_embedding(text):

    response = requests.post(
        f"{OLLAMA_URL}/api/embed",
        json={
            "model": EMBEDDING_MODEL,
            "input": text
        }
    )

    response.raise_for_status()

    data = response.json()

    return data["embeddings"][0]


# ==========================================
# 8. Create Chroma Vector DB
# ==========================================

chroma_client = chromadb.PersistentClient(
    path="./chroma_db"
)


# Delete the existing collection if it exists

try:
    chroma_client.delete_collection(
        name="documents"
    )
except Exception:
    pass


collection = chroma_client.create_collection(
    name="documents"
)


# ==========================================
# 9. Store chunks and embeddings in ChromaDB
# ==========================================

for i, chunk in enumerate(chunks):

    embedding = create_embedding(chunk)

    collection.add(

        ids=[
            f"chunk-{i}"
        ],

        documents=[
            chunk
        ],

        embeddings=[
            embedding
        ],

        metadatas=[
            {
                "source": OBJECT_NAME,
                "chunk": i
            }
        ]
    )

    print(
        f"Chunk {i} stored successfully"
    )


print("\nVector DB storage completed")


# ==========================================
# 10. Interactive question and answer loop
# ==========================================

print("\n====================================")
print("Starting PDF RAG Q&A.")
print("To exit, type 'exit' or 'quit'.")
print("====================================")


while True:

    # --------------------------------------
    # 1. Receive a user question
    # --------------------------------------

    question = input("\nEnter your question: ").strip()


    # --------------------------------------
    # 2. Check for exit commands
    # --------------------------------------

    if question.lower() in ["exit", "quit"]:
        print("\nExiting the program.")
        break


    # Handle empty questions

    if not question:
        print("Please enter a question.")
        continue


    # ======================================
    # 11. Generate question embedding
    # ======================================

    question_embedding = create_embedding(
        question
    )


    # ======================================
    # 12. Perform similarity search
    # ======================================

    results = collection.query(

        query_embeddings=[
            question_embedding
        ],

        n_results=3
    )


    retrieved_chunks = results["documents"][0]


    print("\n===== RETRIEVED DOCUMENTS =====")

    for i, chunk in enumerate(
        retrieved_chunks,
        start=1
    ):

        print(
            f"\n--- Search Result {i} ---"
        )

        print(chunk)


    # ======================================
    # 13. Create context
    # ======================================

    context = "\n\n".join(
        retrieved_chunks
    )


    # ======================================
    # 14. Create prompt
    # ======================================

    prompt = f"""
Answer the question using the following documents.

[Documents]

{context}

[Question]

{question}

[Answer Guidelines]

1. Answer based on the provided documents.
2. Do not speculate or provide information
   that is not supported by the documents.
3. If the answer cannot be found in the documents,
   respond with:
   "The requested information could not be found
   in the provided documents."
4. Provide a clear and concise answer in English.
"""


    # ======================================
    # 15. Call the Gemma model
    # ======================================

    response = requests.post(

        f"{OLLAMA_URL}/api/generate",

        json={
            "model": LLM_MODEL,
            "prompt": prompt,
            "stream": False
        }
    )


    response.raise_for_status()

    answer = response.json()["response"]


    # ======================================
    # 16. Display the final answer
    # ======================================

    print("\n===== ANSWER =====")

    print(answer)