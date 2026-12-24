import hashlib
from pathlib import Path
from threading import RLock

from app.core.safety import contains_secret
from app.integrations.embeddings import LocalMiniLM
from app.schemas.knowledge import KnowledgeDocument


class KnowledgeService:
    """Lazy persistent Chroma collection; explicit local embeddings, no Chroma cloud."""

    def __init__(self, data_dir: Path, embedding=None, known_secret: str = ""):
        self.data_dir = data_dir
        self.embedding = embedding or LocalMiniLM(data_dir / "models" / "minilm")
        self.known_secret = known_secret
        self._collection = None
        self.lock = RLock()

    def collection(self):
        if self._collection is None:
            import chromadb
            from chromadb.config import Settings
            self.data_dir.mkdir(parents=True, exist_ok=True)
            client = chromadb.PersistentClient(
                path=str(self.data_dir / "chroma"), settings=Settings(anonymized_telemetry=False),
            )
            collection = client.get_or_create_collection(
                name="runbooks_v1", embedding_function=None,
                metadata={"hnsw:space": "cosine", "embedding_model": self.embedding.name},
            )
            if collection.metadata.get("embedding_model") != self.embedding.name:
                raise ValueError("Embedding model mismatch; use a separate data directory")
            self._collection = collection
        return self._collection

    def ingest(self, document: KnowledgeDocument) -> dict:
        text = document.title + "\n" + document.content
        if contains_secret(text) or (self.known_secret and self.known_secret in text):
            raise ValueError("Document rejected: possible credentials")
        chunks = [text[offset:offset + 900] for offset in range(0, len(text), 750)]
        digest = hashlib.sha256(text.encode()).hexdigest()[:12]
        ids = [f"{document.document_id}:{index}:{digest}" for index in range(len(chunks))]
        with self.lock:
            collection = self.collection()
            documents = self.list_documents()
            if len(documents) >= 100 and document.document_id not in {
                item["document_id"] for item in documents
            }:
                raise ValueError("Knowledge capacity reached (100 documents)")
            old = collection.get(where={"document_id": document.document_id})["ids"]
            vectors = self.embedding.embed(chunks)
            collection.upsert(ids=ids, documents=chunks, embeddings=vectors, metadatas=[{
                "document_id": document.document_id, "title": document.title,
                "scenario": document.scenario, "chunk": index, "trust": "untrusted_reference",
            } for index in range(len(chunks))])
            stale = sorted(set(old) - set(ids))
            if stale:
                collection.delete(ids=stale)
        return {"document_id": document.document_id, "chunks": len(chunks)}

    def list_documents(self) -> list[dict]:
        with self.lock:
            result = self.collection().get(include=["metadatas"])
            documents = {}
            for metadata in result["metadatas"]:
                item = documents.setdefault(metadata["document_id"], {
                    "document_id": metadata["document_id"], "title": metadata["title"],
                    "scenario": metadata["scenario"], "chunks": 0,
                })
                item["chunks"] += 1
            return sorted(documents.values(), key=lambda item: item["document_id"])

    def delete(self, document_id: str):
        with self.lock:
            self.collection().delete(where={"document_id": document_id})

    def search(self, query: str, scenario: str | None = None, limit: int = 3) -> list[dict]:
        if contains_secret(query) or (self.known_secret and self.known_secret in query):
            raise ValueError("Query rejected: possible credentials")
        with self.lock:
            collection = self.collection()
            if not collection.count():
                return []
            result = collection.query(query_embeddings=self.embedding.embed([query]),
                                      n_results=min(limit, collection.count()),
                                      where={"scenario": scenario} if scenario else None,
                                      include=["documents", "metadatas", "distances"])
            return [{"id": source_id, "text": result["documents"][0][index],
                     "distance": float(result["distances"][0][index]),
                     **result["metadatas"][0][index]}
                    for index, source_id in enumerate(result["ids"][0])]

    def seed(self) -> list[dict]:
        root = Path(__file__).resolve().parents[3] / "data" / "runbooks"
        return [self.ingest(KnowledgeDocument(document_id=path.stem.replace("_", "-"),
                                              title=path.stem.replace("_", " ").title(),
                                              scenario=path.stem,
                                              content=path.read_text(encoding="utf-8")))
                for path in sorted(root.glob("*.md"))]
