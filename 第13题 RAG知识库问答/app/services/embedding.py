import gc
import time
from typing import List
from app.core.config import settings
from app.core.logger import logger
from app.core.device import detect_device

# 动态检测推理设备（auto: 自动检测, cpu: 强制CPU, cuda: 强制GPU）
_EMBEDDING_DEVICE: str = "cpu"
_EMBEDDING_IS_GPU: bool = False

# 模块级模型缓存（每个 worker 进程只加载一次，避免每次请求 8s+ 的加载开销）
_cached_model = None
_cached_model_name: str = ""


def _resolve_device() -> str:
    """根据配置决定推理设备。"""
    global _EMBEDDING_DEVICE, _EMBEDDING_IS_GPU
    configured = getattr(settings, "EMBEDDING_DEVICE", "auto").lower()
    if configured == "cuda":
        _EMBEDDING_DEVICE = "cuda"
    elif configured == "cpu":
        _EMBEDDING_DEVICE = "cpu"
    else:  # "auto" or default
        _EMBEDDING_DEVICE = detect_device()
    _EMBEDDING_IS_GPU = _EMBEDDING_DEVICE == "cuda"
    return _EMBEDDING_DEVICE


def _get_local_model():
    """单例：全局缓存 SentenceTransformer 模型，避免每次请求重新加载（加载耗时 8s+）"""
    global _cached_model, _cached_model_name
    if _cached_model is None or _cached_model_name != settings.EMBEDDING_MODEL:
        from sentence_transformers import SentenceTransformer
        device = _resolve_device()
        logger.info(f"Embedding 模型首次加载: {settings.EMBEDDING_MODEL}（设备: {device}，耗时较长，后续请求直接复用）")
        _cached_model = SentenceTransformer(settings.EMBEDDING_MODEL, device=device)
        _cached_model_name = settings.EMBEDDING_MODEL
        logger.info(f"Embedding 模型加载完成，已缓存（设备: {device}）")
    return _cached_model


class EmbeddingService:
    @classmethod
    def embed_texts(cls, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        if settings.EMBEDDING_PROVIDER == "openai":
            return cls._openai_embed(texts)
        return cls._local_embed(texts)

    @classmethod
    def embed_query(cls, query: str) -> List[float]:
        return cls.embed_texts([query])[0]

    @classmethod
    def preload_model(cls):
        """供 main.py 启动预热调用（与 _get_local_model 共用同一缓存）"""
        _get_local_model()
        logger.info(f"Embedding 模型 {settings.EMBEDDING_MODEL} 预加载完成")

    @classmethod
    def _local_embed(cls, texts: List[str]) -> List[List[float]]:
        """使用缓存的模型编码文本块。GPU 每批 32 条，CPU 每批 4 条。"""
        model = _get_local_model()

        results = []
        BATCH = 32 if _EMBEDDING_IS_GPU else 4
        t_encode_total = time.perf_counter()
        for i in range(0, len(texts), BATCH):
            batch = texts[i:i + BATCH]
            t_batch = time.perf_counter()
            vecs = model.encode(
                batch,
                normalize_embeddings=True,
                show_progress_bar=False,
                convert_to_numpy=True,
            )
            batch_ms = (time.perf_counter() - t_batch) * 1000
            print(f"  [Embedding] 批次 {i//BATCH+1} encode: {batch_ms:.1f}ms | batch_size={len(batch)}")
            results.extend(vecs.tolist())
            del vecs
            gc.collect()

        encode_total_ms = (time.perf_counter() - t_encode_total) * 1000
        print(f"  [Embedding] 总encode耗时: {encode_total_ms:.1f}ms | 总文本数={len(texts)}")
        return results

    @classmethod
    def _openai_embed(cls, texts: List[str]) -> List[List[float]]:
        from openai import OpenAI
        t_api = time.perf_counter()
        client = OpenAI(api_key=settings.OPENAI_API_KEY, base_url=settings.OPENAI_BASE_URL)
        response = client.embeddings.create(
            model=settings.OPENAI_EMBEDDING_MODEL,
            input=texts,
        )
        api_ms = (time.perf_counter() - t_api) * 1000
        print(f"  [Embedding-OpenAI] API调用: {api_ms:.1f}ms | texts={len(texts)}")
        return [item.embedding for item in response.data]
