import os
import tempfile
import fitz  # PyMuPDF
from app.parsers.base import BaseParser, ParsedDocument, ParsedPage
from app.services.ocr import OCRService
from app.core.logger import logger


class PDFParser(BaseParser):
    """
    PDF 解析器，支持两种模式：
    1. 文字提取：直接调用 PyMuPDF 从 PDF 文字层读取文本（适合原生 PDF）
    2. OCR 识别：当文字层内容极少（扫描件/图片型 PDF）时，
       将 PDF 页面渲染为图片后调用 RapidOCR 识别（兼容中英文）
    """

    # 文字提取结果低于此阈值（字符数），认为该页是扫描件，需要 OCR
    TEXT_MIN_CHARS: int = 20
    # OCR 渲染 DPI，越高识别越准确但越慢，默认 200
    OCR_DPI: int = 200

    def parse(self, file_path: str) -> ParsedDocument:
        doc = ParsedDocument()
        pdf = fitz.open(file_path)

        for page_num, page in enumerate(pdf, start=1):
            text = page.get_text("text")
            cleaned = self.clean_text(text)

            # 文字层内容极少，降级到 OCR（扫描件 / 图片型 PDF）
            if len(cleaned) < self.TEXT_MIN_CHARS:
                logger.info(f"[PDFParser] 第 {page_num} 页文字层内容极少（{len(cleaned)} 字符），尝试 OCR")
                try:
                    ocr_text = self._ocr_page(page, page_num)
                    if ocr_text:
                        doc.pages.append(ParsedPage(page_num=page_num, content=ocr_text))
                        doc.metadata["_ocr_applied"] = True
                    else:
                        # OCR 也未识别到文字，仍保留文字层结果（避免整页丢失）
                        if cleaned:
                            doc.pages.append(ParsedPage(page_num=page_num, content=cleaned))
                except Exception as e:
                    logger.warning(f"[PDFParser] 第 {page_num} 页 OCR 失败: {e}，保留文字层结果")
                    if cleaned:
                        doc.pages.append(ParsedPage(page_num=page_num, content=cleaned))
            else:
                doc.pages.append(ParsedPage(page_num=page_num, content=cleaned))

        doc.metadata["total_pages"] = len(pdf)
        pdf.close()
        return doc

    def _ocr_page(self, page, page_num: int) -> str:
        """
        将 PDF 指定页面渲染为图片并调用 RapidOCR 识别文字。
        使用临时文件避免内存占用过大，处理完后自动清理。
        """
        # 临时目录使用系统默认（进程结束时自动回收）
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=True)
        tmp_path = tmp.name
        tmp.close()  # 立即关闭，让后续写入覆盖

        try:
            # 计算渲染尺寸（DPI 驱动）
            mat = fitz.Matrix(self.OCR_DPI / 72, self.OCR_DPI / 72)
            pix = page.get_pixmap(matrix=mat)
            pix.save(tmp_path)

            # 校验渲染结果
            if not os.path.exists(tmp_path) or os.path.getsize(tmp_path) == 0:
                raise ValueError("PDF 页面渲染结果为空")

            ocr_text = OCRService.recognize(tmp_path)
            logger.info(f"[PDFParser] 第 {page_num} 页 OCR 成功，提取 {len(ocr_text)} 字符")
            return ocr_text

        finally:
            # 确保临时图片被删除
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
