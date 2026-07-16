from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.vector_store import VectorStore
from app.models.db import DocumentChunk, Document
from app.models.schemas import SearchResult
from app.services.embedding import EmbeddingService
from app.core.config import settings
from app.core.logger import logger
import jieba
import time


class RetrievalService:

    @staticmethod
    async def search(
        kb_id: int,
        query: str,
        top_k: int = None,
        score_threshold: float = None,
        file_type: Optional[str] = None,
        tags: Optional[str] = None,
        db: AsyncSession = None,
    ) -> List[SearchResult]:
        top_k = top_k or settings.RETRIEVAL_TOP_K
        score_threshold = score_threshold if score_threshold is not None else settings.RETRIEVAL_SCORE_THRESHOLD

        # 1. Query Embedding
        t0 = time.perf_counter()
        query_embedding = EmbeddingService.embed_query(query)
        embed_ms = (time.perf_counter() - t0) * 1000
        print(f"  [检索细分] Query embedding: {embed_ms:.1f}ms")

        # 2. ChromaDB 向量检索
        t1 = time.perf_counter()
        where_filter = _build_where(kb_id, file_type, tags)
        vector_results = VectorStore.query(
            kb_id=kb_id,
            query_embedding=query_embedding,
            top_k=top_k * 2,
            where=where_filter,
        )
        chroma_ms = (time.perf_counter() - t1) * 1000
        vec_count = len(vector_results.get("ids", [[]])[0]) if vector_results else 0
        print(f"  [检索细分] ChromaDB 查询: {chroma_ms:.1f}ms | 命中向量={vec_count} 条")

        # 3. 解析向量检索结果
        t_parse = time.perf_counter()
        vec_scores: Dict[str, float] = {}
        vec_docs: Dict[str, dict] = {}

        if vector_results["ids"] and vector_results["ids"][0]:
            for chroma_id, distance, doc_text, metadata in zip(
                vector_results["ids"][0],
                vector_results["distances"][0],
                vector_results["documents"][0],
                vector_results["metadatas"][0],
            ):
                similarity = 1.0 - distance
                vec_scores[chroma_id] = similarity
                vec_docs[chroma_id] = {"text": doc_text, "metadata": metadata}
        parse_ms = (time.perf_counter() - t_parse) * 1000
        print(f"  [检索细分] 解析向量结果: {parse_ms:.1f}ms | vec_scores={len(vec_scores)}")

        # 4. BM25 检索
        t_bm25 = time.perf_counter()
        bm25_scores = await _bm25_search(kb_id, query, top_k * 2, db)
        bm25_ms = (time.perf_counter() - t_bm25) * 1000
        print(f"  [检索细分] BM25检索: {bm25_ms:.1f}ms | bm25命中={len(bm25_scores)} 条")

        # 5. 合并所有候选
        all_ids = set(vec_scores.keys()) | set(bm25_scores.keys())

        # 6. 计算加权混合分数，按此排序取 Top-K
        t_fusion = time.perf_counter()
        combined_scores: Dict[str, float] = {}
        for chroma_id in all_ids:
            vec_s = vec_scores.get(chroma_id, 0.0)
            bm25_s = bm25_scores.get(chroma_id, 0.0)
            combined_scores[chroma_id] = vec_s * settings.VECTOR_WEIGHT + bm25_s * settings.BM25_WEIGHT

        sorted_ids = sorted(combined_scores.keys(), key=lambda x: combined_scores[x], reverse=True)[:top_k]
        fusion_ms = (time.perf_counter() - t_fusion) * 1000
        print(f"  [检索细分] 分数融合: {fusion_ms:.1f}ms | 候选数={len(all_ids)} | vec_weight={settings.VECTOR_WEIGHT} | bm25_weight={settings.BM25_WEIGHT}")

        # 7. 过滤低分，构建返回结果
        results = []
        for chroma_id in sorted_ids:
            score = combined_scores[chroma_id]
            if score < score_threshold:
                continue

            info = vec_docs.get(chroma_id)
            if not info:
                continue

            meta = info["metadata"]
            results.append(SearchResult(
                doc_id=meta.get("doc_id", 0),
                filename=meta.get("filename", ""),
                file_type=meta.get("file_type", ""),
                chunk_index=meta.get("chunk_index", 0),
                page_num=meta.get("page_num") or None,
                content=info["text"],
                score=round(score, 4),
                tags=meta.get("tags") or None,
            ))

        logger.debug(f"检索完成: kb={kb_id}, query={query[:30]}, 命中={len(results)}")
        return results


async def _bm25_search(
    kb_id: int, query: str, top_k: int, db: AsyncSession
) -> Dict[str, float]:
    """基于 BM25 的关键词检索"""
    if not db:
        return {}

    try:
        from rank_bm25 import BM25Okapi

        # 获取该知识库所有 chunks
        t_db = time.perf_counter()
        result = await db.execute(
            select(DocumentChunk).where(DocumentChunk.kb_id == kb_id)
        )
        chunks = result.scalars().all()
        db_ms = (time.perf_counter() - t_db) * 1000
        if not chunks:
            return {}

        # 中文分词
        t_jieba = time.perf_counter()
        tokenized_corpus = [list(jieba.cut(c.content)) for c in chunks]
        query_tokens = list(jieba.cut(query))
        jieba_ms = (time.perf_counter() - t_jieba) * 1000
        print(f"    [BM25细分] DB查询: {db_ms:.1f}ms | jieba分词: {jieba_ms:.1f}ms | corpus_chunks={len(chunks)}")

        bm25 = BM25Okapi(tokenized_corpus)
        t_score = time.perf_counter()
        scores = bm25.get_scores(query_tokens)
        score_ms = (time.perf_counter() - t_score) * 1000
        print(f"    [BM25细分] BM25打分: {score_ms:.1f}ms")

        # 取 top_k 并归一化
        max_score = max(scores) if max(scores) > 0 else 1.0
        bm25_result = {}
        for i, chunk in enumerate(chunks):
            if scores[i] > 0:
                bm25_result[chunk.chroma_id] = scores[i] / max_score

        # 只取前 top_k
        sorted_ids = sorted(bm25_result.keys(), key=lambda x: bm25_result[x], reverse=True)[:top_k]
        return {k: bm25_result[k] for k in sorted_ids}

    except Exception as e:
        logger.warning(f"BM25 检索失败，降级为纯向量检索: {e}")
        return {}


def _build_where(kb_id: int, file_type: Optional[str], tags: Optional[str]) -> Optional[Dict]:
    conditions = []
    if file_type:
        conditions.append({"file_type": {"$eq": file_type}})
    if tags:
        conditions.append({"tags": {"$contains": tags}})

    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}
