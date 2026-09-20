import chromadb
client = chromadb.Client()
collection = client.create_collection(
    name="products"
)
collection.add(
    documents=[
        "고성능 게이밍 노트북",
        "사무용 데스크탑 컴퓨터",
        "무선 블루투스 마우스"
    ],
    ids=[
        "p1",
        "p2",
        "p3"
    ]
)
result = collection.query(    query_texts=[        "마우스"    ],    n_results=2)
print(result)
