from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import uuid
import shutil

from fastapi import UploadFile
from pypdf import PdfReader
from rapidocr import RapidOCR
from docx import Document as DocxDocument

try:
    import pymupdf
except ModuleNotFoundError:
    import fitz as pymupdf


BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
KNOWLEDGE_DOC_DIR = DATA_DIR / "knowledge_docs"
DOCUMENT_META_FILE = DATA_DIR / "documents.json"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
KNOWLEDGE_DOC_DIR.mkdir(parents=True, exist_ok=True)

# 如果一页直接提取出来的文字少于这个长度，就认为可能是扫描页
MIN_TEXT_LENGTH = 30

ocr_engine = None


def get_ocr_engine():
    """
    懒加载 OCR 引擎。
    只有真正需要 OCR 时才初始化，避免 FastAPI 启动太慢。
    """
    global ocr_engine

    if ocr_engine is None:
        ocr_engine = RapidOCR()

    return ocr_engine


def load_metadata() -> dict:
    """
    读取文档元数据。
    documents.json 用来记录已经上传过的文档。
    """
    if not DOCUMENT_META_FILE.exists():
        return {}

    try:
        return json.loads(DOCUMENT_META_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_metadata(metadata: dict):
    """
    保存文档元数据。
    """
    DOCUMENT_META_FILE.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def list_documents() -> list[dict]:
    """
    返回已经上传的文档列表。
    """
    metadata = load_metadata()

    documents = list(metadata.values())

    documents.sort(
        key=lambda item: item.get("created_at", ""),
        reverse=True
    )

    return documents


def clean_filename_part(text: str) -> str:
    """
    清理文件名中的特殊字符，避免生成非法路径。
    """
    text = re.sub(r"[^\w\u4e00-\u9fff.-]+", "_", text)
    return text[:60] if text else "document"


def make_doc_id(original_name: str) -> str:
    """
    生成文档 ID。
    即使上传同名文件，也不会冲突。
    """
    stem = Path(original_name).stem
    clean_stem = clean_filename_part(stem)

    return f"{datetime.now():%Y%m%d_%H%M%S}_{clean_stem}_{uuid.uuid4().hex[:8]}"


def get_texts_from_rapidocr_result(result):
    """
    兼容 RapidOCR 不同版本的返回结果。
    """
    if result is None:
        return []

    if hasattr(result, "txts"):
        return [
            str(text).strip()
            for text in result.txts
            if str(text).strip()
        ]

    if isinstance(result, tuple):
        result = result[0]

    texts = []

    if isinstance(result, list):
        for item in result:
            # 常见格式：[box, text, score]
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                text = item[1]

                if text:
                    texts.append(str(text).strip())

    return texts


def merge_texts(*texts):
    """
    合并多段文本，并按行去重。

    用于合并：
    - pypdf 提取文本
    - OCR 识别文本
    - Word 段落
    - Word 表格
    """
    seen = set()
    lines = []

    for text in texts:
        if not text:
            continue

        for line in text.splitlines():
            line = line.strip()

            if line and line not in seen:
                seen.add(line)
                lines.append(line)

    return "\n".join(lines)


def clean_extracted_text(text: str) -> str:
    """
    清洗 PDF / OCR / Word 提取出来的文本。

    主要处理：
    1. 多余空格
    2. 中文字符之间被错误插入的空格
    3. 过多空行
    4. OCR 导致的短句断行
    5. 基础格式混乱
    """
    if not text:
        return ""

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u3000", " ")

    raw_lines = text.splitlines()

    lines = []

    for line in raw_lines:
        line = line.strip()

        if not line:
            continue

        # 压缩连续空格
        line = re.sub(r"[ \t]+", " ", line)

        # 去掉中文之间错误出现的空格，例如 “文 档 问 答” -> “文档问答”
        line = re.sub(
            r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])",
            "",
            line
        )

        lines.append(line)

    if not lines:
        return ""

    merged_lines = []

    for line in lines:
        if not merged_lines:
            merged_lines.append(line)
            continue

        previous = merged_lines[-1]

        previous_ends_sentence = bool(
            re.search(r"[。！？；：.!?;:]$", previous)
        )

        current_is_list_item = bool(
            re.match(
                r"^(\d+[\.、]|[一二三四五六七八九十]+[、\.]|[（(]\d+[）)])",
                line
            )
        )

        current_is_title_like = len(line) <= 20 and not re.search(
            r"[。！？.!?]$",
            line
        )

        # 如果上一行不像完整句子，当前行也不是编号/标题，就尝试合并
        if (
            not previous_ends_sentence
            and not current_is_list_item
            and not current_is_title_like
            and len(previous) < 100
        ):
            if re.search(r"[\u4e00-\u9fff]$", previous) and re.match(
                r"^[\u4e00-\u9fff]",
                line
            ):
                merged_lines[-1] = previous + line
            else:
                merged_lines[-1] = previous + " " + line
        else:
            merged_lines.append(line)

    cleaned = "\n".join(merged_lines)

    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    return cleaned.strip()


def ocr_pdf_page(document, page_index: int, temp_dir: Path) -> str:
    """
    对 PDF 的某一页进行 OCR。

    流程：
    PDF 页面 -> PNG 图片 -> RapidOCR -> 清洗后的文本
    """
    page = document.load_page(page_index)

    # 150 DPI：速度和清晰度比较均衡
    pixmap = page.get_pixmap(dpi=150, alpha=False)

    image_path = temp_dir / f"page_{page_index + 1}.png"
    pixmap.save(str(image_path))

    engine = get_ocr_engine()

    result = engine(str(image_path))

    texts = get_texts_from_rapidocr_result(result)

    return clean_extracted_text("\n".join(texts))


def extract_pdf_text_with_auto_ocr(
    pdf_path: Path,
    original_name: str,
    start_page: int | None = None,
    end_page: int | None = None
):
    """
    自动解析 PDF。

    支持：
    1. 普通文字 PDF
    2. 扫描版 PDF
    3. 文字 + 图片混合 PDF
    4. 按页码范围分段处理
    5. 单页失败不影响整份 PDF
    6. OCR 结果清洗
    """
    reader = PdfReader(str(pdf_path))
    document = pymupdf.open(str(pdf_path))

    total_pages = len(reader.pages)

    real_start_page = start_page or 1
    real_end_page = end_page or total_pages

    if real_start_page < 1:
        raise ValueError("start_page 不能小于 1。")

    if real_end_page > total_pages:
        raise ValueError(f"end_page 不能大于 PDF 总页数：{total_pages}。")

    if real_start_page > real_end_page:
        raise ValueError("start_page 不能大于 end_page。")

    page_blocks = []

    direct_pages = 0
    ocr_pages = 0
    mixed_pages = 0
    failed_pages = []

    try:
        with TemporaryDirectory(prefix="rag_pdf_ocr_") as temp_dir:
            temp_dir = Path(temp_dir)

            for page_index in range(real_start_page - 1, real_end_page):
                page_no = page_index + 1

                print(f"正在处理第 {page_no}/{total_pages} 页……")

                direct_text = ""

                try:
                    direct_text = clean_extracted_text(
                        reader.pages[page_index].extract_text() or ""
                    )
                except Exception as e:
                    failed_pages.append({
                        "page": page_no,
                        "stage": "text_extract",
                        "error": str(e)
                    })

                clean_text_len = len(
                    direct_text
                    .replace(" ", "")
                    .replace("\n", "")
                    .replace("\t", "")
                )

                pymupdf_page = document.load_page(page_index)

                has_images = len(pymupdf_page.get_images(full=True)) > 0

                # 如果文字太少，或者页面包含图片，就走 OCR
                need_ocr = clean_text_len < MIN_TEXT_LENGTH or has_images

                ocr_text = ""

                if need_ocr:
                    try:
                        print(f"第 {page_no} 页需要 OCR，开始识别……")
                        ocr_text = ocr_pdf_page(document, page_index, temp_dir)
                    except Exception as e:
                        failed_pages.append({
                            "page": page_no,
                            "stage": "ocr",
                            "error": str(e)
                        })

                final_text = clean_extracted_text(
                    merge_texts(direct_text, ocr_text)
                )

                if not final_text:
                    continue

                method_parts = []

                if direct_text:
                    direct_pages += 1
                    method_parts.append("文本提取")

                if ocr_text:
                    ocr_pages += 1
                    method_parts.append("OCR识别")

                if direct_text and ocr_text:
                    mixed_pages += 1

                method = "+".join(method_parts) if method_parts else "未知"

                page_blocks.append(
                    f"[来源：{original_name}，第 {page_no} 页，方式：{method}]\n"
                    f"{final_text}"
                )

    finally:
        document.close()

    return {
        "file_type": "pdf",
        "total_pages": total_pages,
        "processed_start_page": real_start_page,
        "processed_end_page": real_end_page,
        "processed_pages": real_end_page - real_start_page + 1,
        "direct_pages": direct_pages,
        "ocr_pages": ocr_pages,
        "mixed_pages": mixed_pages,
        "failed_pages": failed_pages,
        "page_blocks": page_blocks
    }


def extract_docx_text(docx_path: Path, original_name: str):
    """
    解析 Word docx 文档。

    支持：
    1. 段落文字
    2. 表格文字

    暂不支持：
    1. 老式 .doc
    2. Word 图片里的 OCR
    """
    document = DocxDocument(str(docx_path))

    paragraph_lines = []

    for paragraph in document.paragraphs:
        text = clean_extracted_text(paragraph.text)

        if text:
            paragraph_lines.append(text)

    table_blocks = []

    for table_index, table in enumerate(document.tables, start=1):
        rows = []

        for row in table.rows:
            cells = []

            for cell in row.cells:
                cell_text = clean_extracted_text(
                    cell.text.strip().replace("\n", " ")
                )

                if cell_text:
                    cells.append(cell_text)

            if cells:
                rows.append(" | ".join(cells))

        if rows:
            table_blocks.append(
                f"[表格 {table_index}]\n" + "\n".join(rows)
            )

    final_text = clean_extracted_text(
        merge_texts(
            "\n".join(paragraph_lines),
            "\n\n".join(table_blocks)
        )
    )

    if not final_text:
        raise ValueError("没有从 Word 文档中提取到文字。")

    page_blocks = [
        f"[来源：{original_name}，类型：Word文档，方式：文本提取]\n"
        f"{final_text}"
    ]

    return {
        "file_type": "docx",
        "total_pages": None,
        "processed_start_page": None,
        "processed_end_page": None,
        "processed_pages": None,
        "direct_pages": 1,
        "ocr_pages": 0,
        "mixed_pages": 0,
        "failed_pages": [],
        "paragraph_count": len(paragraph_lines),
        "table_count": len(table_blocks),
        "page_blocks": page_blocks
    }


async def save_and_extract_file(
    file: UploadFile,
    start_page: int | None = None,
    end_page: int | None = None
) -> dict:
    """
    保存并解析上传文件。

    支持：
    - .pdf
    - .docx
    """
    original_name = Path(file.filename or "uploaded_file").name
    suffix = Path(original_name).suffix.lower()

    if suffix not in [".pdf", ".docx"]:
        raise ValueError("目前只支持 PDF 文件和 Word 的 .docx 文件。")

    content = await file.read()

    if not content:
        raise ValueError("上传的文件是空文件。")

    doc_id = make_doc_id(original_name)

    saved_name = f"{doc_id}{suffix}"
    saved_path = UPLOAD_DIR / saved_name

    saved_path.write_bytes(content)

    if suffix == ".pdf":
        result = extract_pdf_text_with_auto_ocr(
            saved_path,
            original_name,
            start_page=start_page,
            end_page=end_page
        )
    else:
        if start_page is not None or end_page is not None:
            raise ValueError("Word 文档暂不支持按页分段，请留空 start_page 和 end_page。")

        result = extract_docx_text(saved_path, original_name)

    page_blocks = result["page_blocks"]

    if not page_blocks:
        raise ValueError(
            "没有从文档中提取到文字。可能是文件内容为空，或者识别失败。"
        )

    extracted_text = "\n\n".join(page_blocks)

    knowledge_file = KNOWLEDGE_DOC_DIR / f"{doc_id}.txt"
    knowledge_file.write_text(extracted_text, encoding="utf-8")

    metadata = load_metadata()

    created_at = datetime.now().isoformat(timespec="seconds")

    metadata[doc_id] = {
        "doc_id": doc_id,
        "file_name": original_name,
        "saved_name": saved_name,
        "file_type": result["file_type"],
        "created_at": created_at,

        "total_pages": result["total_pages"],
        "processed_start_page": result["processed_start_page"],
        "processed_end_page": result["processed_end_page"],
        "processed_pages": result["processed_pages"],

        "direct_pages": result["direct_pages"],
        "ocr_pages": result["ocr_pages"],
        "mixed_pages": result["mixed_pages"],

        "failed_pages": result["failed_pages"],
        "failed_page_count": len(result["failed_pages"]),

        "paragraph_count": result.get("paragraph_count"),
        "table_count": result.get("table_count"),

        "text_blocks": len(page_blocks)
    }

    save_metadata(metadata)

    return metadata[doc_id]


def delete_document(doc_id: str) -> dict:
    """
    删除某个文档：

    1. 删除原始上传文件
    2. 删除对应知识库 txt
    3. 删除 documents.json 中的记录
    """
    metadata = load_metadata()

    if doc_id not in metadata:
        raise ValueError("找不到这个文档记录。")

    doc_info = metadata[doc_id]

    knowledge_file = KNOWLEDGE_DOC_DIR / f"{doc_id}.txt"
    upload_file = UPLOAD_DIR / doc_info["saved_name"]

    if knowledge_file.exists():
        knowledge_file.unlink()

    if upload_file.exists():
        upload_file.unlink()

    deleted_file_name = doc_info["file_name"]

    del metadata[doc_id]

    save_metadata(metadata)

    return {
        "deleted_doc_id": doc_id,
        "deleted_file_name": deleted_file_name
    }

def clear_all_documents() -> dict:
    """
    清空整个知识库：

    1. 删除所有上传文件
    2. 删除所有知识库 txt 文件
    3. 清空 documents.json
    """

    metadata = load_metadata()

    deleted_document_count = len(metadata)
    deleted_upload_file_count = 0
    deleted_knowledge_file_count = 0

    if UPLOAD_DIR.exists():
        for item in UPLOAD_DIR.iterdir():
            try:
                if item.is_file():
                    item.unlink()
                    deleted_upload_file_count += 1
                elif item.is_dir():
                    shutil.rmtree(item)
                    deleted_upload_file_count += 1
            except Exception:
                pass

    if KNOWLEDGE_DOC_DIR.exists():
        for item in KNOWLEDGE_DOC_DIR.iterdir():
            try:
                if item.is_file():
                    item.unlink()
                    deleted_knowledge_file_count += 1
                elif item.is_dir():
                    shutil.rmtree(item)
                    deleted_knowledge_file_count += 1
            except Exception:
                pass

    save_metadata({})

    return {
        "deleted_document_count": deleted_document_count,
        "deleted_upload_file_count": deleted_upload_file_count,
        "deleted_knowledge_file_count": deleted_knowledge_file_count
    }