import chromadb
from chromadb.config import Settings as ChromaSettings
from app.core.config import settings
from app.core.logger import logger
from typing import List, Dict, Any, Optional
import time


class VectorStore:
    _client: Optional[chromadb.PersistentClient] = None

    @classmethod
    def get_client(cls) -> chromadb.PersistentClient:
        if cls._client is None:
            cls._client = chromadb.PersistentClient(
                path=settings.CHROMA_PERSIST_DIR,
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            logger.info(f"ChromaDB 已连接，持久化目录: {settings.CHROMA_PERSIST_DIR}")
        return cls._client

    @classmethod
    def get_collection(cls, kb_id: int) -> chromadb.Collection:
        """每个知识库对应一个 Collection"""
        client = cls.get_client()
        name = f"kb_{kb_id}"
        return client.get_or_create_collection(
            name=name,
            metadata={"hnsw:space": "cosine"},
        )

    @classmethod
    def add_documents(
        cls,
        kb_id: int,
        ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[Dict[str, Any]],
    ):
        collection = cls.get_collection(kb_id)
        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
        # ChromaDB >= 0.5 中数据会自动持久化，无需手动调用 persist()
        # 等待 HNSW 索引构建完成，确保数据可检索
        time.sleep(1.0)
        # 调用 heartbeat 触发索引刷新
        cls.get_client().heartbeat()

    @classmethod
    def query(
        cls,
        kb_id: int,
        query_embedding: List[float],
        top_k: int = 5,
        where: Optional[Dict] = None,
    ) -> Dict:
        # 每次查询前强制重新获取 collection，避免缓存问题
        collection = cls.get_collection(kb_id)
        kwargs = {
            "query_embeddings": [query_embedding],
            "n_results": top_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where
        t_query = time.perf_counter()
        result = collection.query(**kwargs)
        query_ms = (time.perf_counter() - t_query) * 1000
        print(f"    [ChromaDB] 向量检索: {query_ms:.1f}ms | kb_id={kb_id} | n_results={top_k}")
        return result

    @classmethod
    def delete_by_doc_id(cls, kb_id: int, doc_id: int):
        collection = cls.get_collection(kb_id)
        collection.delete(where={"doc_id": doc_id})

    @classmethod
    def delete_collection(cls, kb_id: int):
        client = cls.get_client()
        try:
            client.delete_collection(f"kb_{kb_id}")
        except Exception:
            pass

    @classmethod
    def count(cls, kb_id: int) -> int:
        try:
            return cls.get_collection(kb_id).count()
        except Exception:
            return 0
