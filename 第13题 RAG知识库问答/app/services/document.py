import uuid
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import asyncio
from sqlalchemy import select
from app.models.db import Document, DocumentChunk, KnowledgeBase, DocumentStatus
from app.db.session import AsyncSessionLocal
from app.db.vector_store import VectorStore
from app.services.embedding import EmbeddingService
from app.core.config import settings
from app.core.logger import logger
from langchain_text_splitters import RecursiveCharacterTextSplitter

# 进程池用于 CPU 密集型任务（文档解析、embedding、ChromaDB），避免阻塞事件循环
_process_pool = None


def _init_process_pool_worker():
    """子进程启动时预加载 Embedding 模型，避免后续任务触发冷启动"""
    from app.services.embedding import EmbeddingService
    EmbeddingService.preload_model()


def _get_process_pool():
    global _process_pool
    if _process_pool is None:
        _process_pool = ProcessPoolExecutor(
            max_workers=1,
            initializer=_init_process_pool_worker,  # 每个子进程启动时执行预加载
        )
    return _process_pool


# =============================================================================
# 进程池中执行的同步函数（所有 CPU/IO 密集型操作在这里）
# =============================================================================

def _sync_process_doc(doc_id: int):
    """
    同步函数，运行在进程池中，执行文档解析 → 分块 → 向量化。
    返回 (True, chunks_data) 或 (False, error_msg)。
    ChromaDB 和 MySQL 写入在主进程中完成，避免进程隔离问题。
    """
    from sqlalchemy.orm import Session
    from app.db.session import sync_engine
    from app.models.db import Document
    from app.parsers import get_parser
    from app.services.embedding import EmbeddingService
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    import uuid as _uuid

    session = Session(sync_engine)
    try:
        doc = session.execute(
            select(Document).where(Document.id == doc_id)
        ).scalar_one_or_none()

        if not doc:
            return False, "文档不存在"

        logger.info(f"[进程池] 开始处理文档 [{doc_id}]: {doc.filename}")

        # 1. 解析文档
        parser = get_parser(doc.file_type)
        parsed = parser.parse(doc.file_path)

        if not parsed.pages:
            return False, "文档解析结果为空"

        # 2. 分块
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", "。", "！", "？", ".", "!", "?", " ", ""],
        )

        all_chunks = []
        for page in parsed.pages:
            if not page.content.strip():
                continue
            splits = splitter.split_text(page.content)
            for split in splits:
                if split.strip():
                    all_chunks.append((split.strip(), page.page_num))

        if not all_chunks:
            return False, "文档分块结果为空"

        logger.info(f"[进程池] 文档 [{doc_id}] 分块完成，共 {len(all_chunks)} 块")

        # 3. 向量化（CPU 密集，保留在子进程）
        texts = [c[0] for c in all_chunks]
        embeddings = EmbeddingService.embed_texts(texts)

        # 4. 构建返回数据（只返回数据，不写入数据库）
        chunks_data = []
        for i, ((content, page_num), embedding) in enumerate(zip(all_chunks, embeddings)):
            chroma_id = f"doc{doc_id}_chunk{i}_{_uuid.uuid4().hex[:8]}"
            chunks_data.append({
                "chroma_id": chroma_id,
                "content": content,
                "embedding": embedding,
                "page_num": page_num or 0,
                "chunk_index": i,
            })

        logger.info(f"[进程池] 文档 [{doc_id}] 向量化完成，返回 {len(chunks_data)} 个 chunk")
        session.close()
        return True, {
            "doc_id": doc_id,
            "kb_id": doc.kb_id,
            "filename": doc.filename,
            "file_type": doc.file_type,
            "tags": doc.tags or "",
            "chunks": chunks_data,
        }

    except Exception as e:
        session.close()
        err_msg = str(e)
        if "未识别到文字内容" in err_msg or "图片文件无效" in err_msg or "图片中未识别到文字" in err_msg:
            err_msg = "图片中未识别到文字内容，无法入库，请上传包含文字的图片"
        if "扫描件" in err_msg or "PDF 页面渲染" in err_msg:
            err_msg = "PDF 扫描件中未识别到文字内容，无法入库，请确保 PDF 包含可识别文字"
        logger.error(f"[进程池] 文档 [{doc_id}] 处理失败: {err_msg}")
        return False, err_msg


def _sync_process_audio_doc(doc_id: int, asr_text: str):
    """处理 ASR 识别文本（分块+向量化），运行在进程池中。返回 chunk 数据，不写入数据库。"""
    from sqlalchemy.orm import Session
    from app.db.session import sync_engine
    from app.models.db import Document
    from app.services.embedding import EmbeddingService
    from app.parsers.voice import VoiceParser
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    import uuid as _uuid

    session = Session(sync_engine)
    try:
        doc = session.execute(
            select(Document).where(Document.id == doc_id)
        ).scalar_one_or_none()
        if not doc:
            return False, "文档不存在"

        parsed = VoiceParser(asr_text=asr_text).parse(doc.file_path)
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", "。", "！", "？", ".", "!", "?", " ", ""],
        )

        all_chunks = []
        for page in parsed.pages:
            if not page.content.strip():
                continue
            splits = splitter.split_text(page.content)
            for split in splits:
                if split.strip():
                    all_chunks.append((split.strip(), page.page_num or 0))

        if not all_chunks:
            return False, "文档分块结果为空"

        texts = [c[0] for c in all_chunks]
        embeddings = EmbeddingService.embed_texts(texts)

        # 构建返回数据（只返回数据，不写入数据库）
        chunks_data = []
        for i, ((content, page_num), embedding) in enumerate(zip(all_chunks, embeddings)):
            chroma_id = f"doc{doc_id}_chunk{i}_{_uuid.uuid4().hex[:8]}"
            chunks_data.append({
                "chroma_id": chroma_id,
                "content": content,
                "embedding": embedding,
                "page_num": page_num,
                "chunk_index": i,
            })

        session.close()
        return True, {
            "doc_id": doc_id,
            "kb_id": doc.kb_id,
            "filename": doc.filename,
            "file_type": doc.file_type,
            "tags": doc.tags or "",
            "chunks": chunks_data,
        }

    except Exception as e:
        session.close()
        err_msg = str(e)
        logger.error(f"[进程池] 语音文档 [{doc_id}] 处理失败: {err_msg}")
        return False, err_msg


# =============================================================================
# 语音识别（线程池执行，支撑 async 语音服务）
# =============================================================================

def _run_async_in_thread(coro):
    """在当前线程中运行协程（用于 ThreadPoolExecutor 中调用 async 函数）"""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # 已有事件循环，直接运行
            future = asyncio.ensure_future(coro)
            return loop.run_until_complete(future)
        else:
            return loop.run_until_complete(coro)
    except RuntimeError:
        # 没有事件循环，创建新的
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()


def _sync_voice_asr(doc_id: int, provider: str, api_key: str, api_secret: str, extra: dict) -> str:
    """在线程池中执行同步 ASR（内部通过新事件循环调用 async voice service）"""
    from app.services.voice_asr import VoiceASRService
    from sqlalchemy.orm import Session
    from app.db.session import sync_engine
    from app.models.db import Document
    from sqlalchemy import select

    # 从 DB 读取文件路径
    session = Session(sync_engine)
    try:
        doc = session.execute(select(Document).where(Document.id == doc_id)).scalar_one_or_none()
        file_path = doc.file_path if doc else ""
    finally:
        session.close()

    if not file_path:
        raise RuntimeError(f"文档 {doc_id} 文件路径不存在")

    # 构造协程，在新线程的事件循环中运行
    async def _do():
        return await VoiceASRService.recognize(
            file_path=file_path,
            provider=provider,
            api_key=api_key,
            api_secret=api_secret,
            extra_params=extra,
        )

    return _run_async_in_thread(_do())


# =============================================================================
# ASGI 事件循环中调用的 async 入口
# =============================================================================

async def _do_voice_asr(doc_id: int, provider: str, api_key: str, api_secret: str, extra: dict) -> str:
    """在事件循环中调用，在线程池执行同步 ASR"""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        ThreadPoolExecutor(max_workers=1),
        _sync_voice_asr,
        doc_id, provider, api_key, api_secret, extra
    )


# =============================================================================
# 文档处理服务（async 入口，供路由层调用）
# =============================================================================

class DocumentService:

    @staticmethod
    async def _get_voice_config(doc_id: int) -> dict:
        """查询已启用的语音配置"""
        from app.models.db import VoiceConfig
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(VoiceConfig)
                .where(VoiceConfig.is_enabled == True)
                .order_by(VoiceConfig.is_default.desc())
                .limit(1)
            )
            cfg = result.scalar_one_or_none()
        return cfg

    @staticmethod
    async def process_document(doc_id: int):
        """
        文档处理入口（async，供 asyncio.create_task 调用）。
        流程：查询文档信息 → 路由到进程池执行 CPU 密集型任务。
        事件循环始终保持空闲，不阻塞其他请求。
        """
        loop = asyncio.get_running_loop()
        pool = _get_process_pool()

        # 查询文档基本信息
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(Document).where(Document.id == doc_id))
            doc = result.scalar_one_or_none()
            if not doc:
                return
            kb_id = doc.kb_id
            file_type = doc.file_type
            file_path = doc.file_path

        AUDIO_TYPES = {"mp3", "wav", "m4a", "aac", "ogg", "wma", "flac", "pcm"}

        if file_type.lower() in AUDIO_TYPES:
            # 语音文件：先 ASR，再进进程池处理
            cfg = await DocumentService._get_voice_config(doc_id)
            if not cfg:
                await _mark_failed_async(doc_id, "未找到已启用的语音识别配置，请前往「语音配置」页面添加并启用")
                return

            import json as _json
            extra = _json.loads(cfg.extra_params) if cfg.extra_params else {}

            # 验证配置完整性
            missing = []
            if not cfg.api_key: missing.append("API Key")
            if not cfg.api_secret: missing.append("Secret Key")
            if cfg.provider == "baidu" and not extra.get("app_id"): missing.append("App ID")
            if cfg.provider == "aliyun" and not extra.get("app_key"): missing.append("AppKey")
            if missing:
                await _mark_failed_async(doc_id, f"{cfg.provider} ASR 配置不完整，缺少: {', '.join(missing)}")
                return

            try:
                logger.info(f"[voice] 开始 ASR 识别文档 [{doc_id}]，provider={cfg.provider}")
                asr_text = await _do_voice_asr(doc_id, cfg.provider, cfg.api_key, cfg.api_secret, extra)
                logger.info(f"[voice] ASR 识别完成，文档 [{doc_id}]，结果长度={len(asr_text)}")
            except Exception as e:
                await _mark_failed_async(doc_id, f"语音识别失败: {e}")
                return

            # ASR 文本进进程池处理（分块+向量化），主进程负责数据库写入
            try:
                result = await loop.run_in_executor(pool, _sync_process_audio_doc, doc_id, asr_text)
                success, data_or_err = result

                if not success:
                    await _mark_failed_async(doc_id, data_or_err)
                    return

                # 主进程写入 ChromaDB（避免子进程写入导致的进程隔离问题）
                chunks = data_or_err["chunks"]
                chroma_ids = [c["chroma_id"] for c in chunks]
                embeddings = [c["embedding"] for c in chunks]
                texts = [c["content"] for c in chunks]
                chroma_metadatas = [{
                    "doc_id": data_or_err["doc_id"],
                    "kb_id": data_or_err["kb_id"],
                    "filename": data_or_err["filename"],
                    "file_type": data_or_err["file_type"],
                    "page_num": c["page_num"],
                    "chunk_index": c["chunk_index"],
                    "tags": data_or_err["tags"],
                } for c in chunks]

                VectorStore.add_documents(
                    kb_id=data_or_err["kb_id"],
                    ids=chroma_ids,
                    embeddings=embeddings,
                    documents=texts,
                    metadatas=chroma_metadatas,
                )

                # 主进程写入 MySQL
                async with AsyncSessionLocal() as db:
                    doc = await db.get(Document, doc_id)
                    if doc:
                        for c in chunks:
                            db.add(DocumentChunk(
                                doc_id=doc_id,
                                kb_id=data_or_err["kb_id"],
                                chroma_id=c["chroma_id"],
                                content=c["content"],
                                chunk_index=c["chunk_index"],
                                page_num=c["page_num"],
                                token_count=len(c["content"]),
                            ))

                        doc.status = DocumentStatus.completed
                        doc.chunk_count = len(chunks)

                        kb = await db.execute(
                            select(KnowledgeBase).where(KnowledgeBase.id == data_or_err["kb_id"])
                        )
                        kb = kb.scalar_one_or_none()
                        if kb:
                            kb.doc_count = (kb.doc_count or 0) + 1

                        await db.commit()
                        logger.info(f"[主进程] 语音文档 [{doc_id}] 入库完成，{len(chunks)} 个向量已写入")

            except Exception as e:
                await _mark_failed_async(doc_id, str(e))
        else:
            # 普通文档：子进程负责解析+向量化，主进程负责数据库写入
            try:
                result = await loop.run_in_executor(pool, _sync_process_doc, doc_id)
                success, data_or_err = result

                if not success:
                    await _mark_failed_async(doc_id, data_or_err)
                    return

                # 主进程写入 ChromaDB（避免子进程写入导致的进程隔离问题）
                chunks = data_or_err["chunks"]
                chroma_ids = [c["chroma_id"] for c in chunks]
                embeddings = [c["embedding"] for c in chunks]
                texts = [c["content"] for c in chunks]
                chroma_metadatas = [{
                    "doc_id": data_or_err["doc_id"],
                    "kb_id": data_or_err["kb_id"],
                    "filename": data_or_err["filename"],
                    "file_type": data_or_err["file_type"],
                    "page_num": c["page_num"],
                    "chunk_index": c["chunk_index"],
                    "tags": data_or_err["tags"],
                } for c in chunks]

                VectorStore.add_documents(
                    kb_id=data_or_err["kb_id"],
                    ids=chroma_ids,
                    embeddings=embeddings,
                    documents=texts,
                    metadatas=chroma_metadatas,
                )

                # 主进程写入 MySQL
                async with AsyncSessionLocal() as db:
                    doc = await db.get(Document, doc_id)
                    if doc:
                        for c in chunks:
                            db.add(DocumentChunk(
                                doc_id=doc_id,
                                kb_id=data_or_err["kb_id"],
                                chroma_id=c["chroma_id"],
                                content=c["content"],
                                chunk_index=c["chunk_index"],
                                page_num=c["page_num"],
                                token_count=len(c["content"]),
                            ))

                        doc.status = DocumentStatus.completed
                        doc.chunk_count = len(chunks)

                        kb = await db.execute(
                            select(KnowledgeBase).where(KnowledgeBase.id == data_or_err["kb_id"])
                        )
                        kb = kb.scalar_one_or_none()
                        if kb:
                            kb.doc_count = (kb.doc_count or 0) + 1

                        await db.commit()
                        logger.info(f"[主进程] 文档 [{doc_id}] 入库完成，{len(chunks)} 个向量已写入")

            except Exception as e:
                await _mark_failed_async(doc_id, str(e))


async def _mark_failed_async(doc_id: int, err_msg: str):
    """异步方式将文档状态标记为失败"""
    if "未识别到文字内容" in err_msg or "图片文件无效" in err_msg or "图片中未识别到文字" in err_msg:
        err_msg = "图片中未识别到文字内容，无法入库，请上传包含文字的图片"
    if "扫描件" in err_msg or "PDF 页面渲染" in err_msg:
        err_msg = "PDF 扫描件中未识别到文字内容，无法入库，请确保 PDF 包含可识别文字"
    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(Document).where(Document.id == doc_id))
            doc = result.scalar_one_or_none()
            if doc:
                doc.status = DocumentStatus.failed
                doc.error_msg = err_msg[:500]
                await db.commit()
    except Exception:
        pass
