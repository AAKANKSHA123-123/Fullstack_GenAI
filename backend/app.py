from fastapi import FastAPI, UploadFile, File
from pydantic import BaseModel
import os, requests
import weaviate
from sentence_transformers import SentenceTransformer
from PyPDF2 import PdfReader

WEAVIATE_URL = os.getenv("WEAVIATE_URL", "http://weaviate:8080")
MODEL_API_URL = os.getenv("MODEL_API_URL", "http://gpu-vm:8000/generate")
TOP_K = int(os.getenv("TOP_K", "5"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))

app = FastAPI()
embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
client = weaviate.Client(WEAVIATE_URL)

CLASS_NAME = "DocumentChunk"

def ensure_schema():
    schema = {
        "class": CLASS_NAME,
        "vectorizer": "none",
        "properties": [
            {"name": "text", "dataType": ["text"]},
            {"name": "source", "dataType": ["text"]},
            {"name": "page", "dataType": ["int"]},
        ],
    }
    existing = [c["class"] for c in client.schema.get()["classes"]]
    if CLASS_NAME not in existing:
        client.schema.create_class(schema)

def chunk_text(text, size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(n, start + size)
        chunk = text[start:end]
        chunks.append(chunk)
        start = end - overlap
        if start < 0:
            start = 0
        if start >= n:
            break
    return chunks

def pdf_to_chunks(file_path, source_name):
    reader = PdfReader(file_path)
    out = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        for ch in chunk_text(text):
            out.append({"text": ch, "source": source_name, "page": i})
    return out

def upsert_chunks(chunks):
    with client.batch(batch_size=64) as batch:
        for ch in chunks:
            vec = embedder.encode(ch["text"]).tolist()
            batch.add_data_object(
                ch,
                class_name=CLASS_NAME,
                vector=vec,
            )

class ChatRequest(BaseModel):
    prompt: str

class ChatResponse(BaseModel):
    answer: str
    context: list

@app.on_event("startup")
def startup():
    ensure_schema()

@app.post("/ingest")
async def ingest(files: list[UploadFile] = File(...)):
    ensure_schema()
    for f in files:
        tmp = f"/tmp/{f.filename}"
        with open(tmp, "wb") as w:
            w.write(await f.read())
        chunks = pdf_to_chunks(tmp, f.filename)
        upsert_chunks(chunks)
        os.remove(tmp)
    return {"status": "ok", "files": [f.filename for f in files]}

@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    ensure_schema()
    vec = embedder.encode(req.prompt).tolist()
    results = client.query.get(CLASS_NAME, ["text", "source", "page"]) \
        .with_near_vector({"vector": vec}) \
        .with_limit(TOP_K).do()

    hits = results.get("data", {}).get("Get", {}).get(CLASS_NAME, []) or []
    context = [h["text"] for h in hits]
    merged_context = "\n\n".join(context)

    payload = {
        "prompt": req.prompt,
        "context": merged_context,
        "max_tokens": 512,
        "temperature": 0.2,
    }
    r = requests.post(MODEL_API_URL, json=payload, timeout=60)
    r.raise_for_status()
    answer = r.json().get("text", r.text)
    return ChatResponse(answer=answer, context=context)

@app.get("/healthz")
def health():
    return {"status": "ok"}
