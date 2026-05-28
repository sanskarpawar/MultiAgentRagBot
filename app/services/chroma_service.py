import chromadb
from chromadb.api.models.Collection import Collection

from app.config import Settings
from app.services.embedding_service import EmbeddingService

FAQ_COLLECTION = "faq"


class ChromaService:
    def __init__(self, settings: Settings, embedding_service: EmbeddingService) -> None:
        self._settings = settings
        self._embedding_service = embedding_service
        settings.chroma_path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(settings.chroma_path))

    def _get_or_create_collection(self) -> Collection:
        return self._client.get_or_create_collection(
            name=FAQ_COLLECTION,
            metadata={"hnsw:space": "cosine"},
        )

    def replace_faq_documents(
        self,
        *,
        ids: list[str],
        documents: list[str],
        metadatas: list[dict],
        embeddings: list[list[float]],
    ) -> int:
        try:
            self._client.delete_collection(FAQ_COLLECTION)
        except Exception:
            pass
        collection = self._get_or_create_collection()
        collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        return len(ids)

    def is_faq_collection_empty(self) -> bool:
        collection = self._get_or_create_collection()
        return collection.count() == 0

    def query_faq(self, query_text: str, top_k: int | None = None) -> list[dict]:
        collection = self._get_or_create_collection()
        if collection.count() == 0:
            return []

        k = top_k or self._settings.rag_top_k
        query_embedding = self._embedding_service.embed_query(query_text)
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=min(k, collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        documents = results.get("documents") or [[]]
        metadatas = results.get("metadatas") or [[]]
        distances = results.get("distances") or [[]]

        hits: list[dict] = []
        for doc, meta, dist in zip(documents[0], metadatas[0], distances[0]):
            hits.append(
                {
                    "document": doc,
                    "metadata": meta or {},
                    "distance": dist,
                }
            )
        return hits
