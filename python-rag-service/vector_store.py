from pathlib import Path
import re
import json

from sentence_transformers import SentenceTransformer
import faiss
import numpy as np


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
KNOWLEDGE_DOC_DIR = DATA_DIR / "knowledge_docs"
DOCUMENT_META_FILE = DATA_DIR / "documents.json"

KNOWLEDGE_DOC_DIR.mkdir(parents=True, exist_ok=True)

model = SentenceTransformer("all-MiniLM-L6-v2")


def load_metadata() -> dict:
    """
    读取 documents.json，用于补充文件名、类型等信息。
    """
    if not DOCUMENT_META_FILE.exists():
        return {}

    try:
        return json.loads(DOCUMENT_META_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def split_long_text(text: str, max_len=500, overlap=80):
    """
    把过长文本切成多个 chunk。
    overlap 用来保留上下文连续性。
    """
    chunks = []

    start = 0

    while start < len(text):
        end = start + max_len
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = end - overlap

    return chunks


def parse_source_header(block: str, fallback_file_name: str = ""):
    """
    从知识块开头解析来源信息。

    支持这种格式：
    [来源：xxx.pdf，第 3 页，方式：OCR识别]
    [来源：xxx.docx，类型：Word文档，方式：文本提取]
    """

    source_info = {
        "file_name": fallback_file_name,
        "page": None,
        "method": None,
        "file_type": None
    }

    lines = block.splitlines()

    if not lines:
        return source_info, block

    first_line = lines[0].strip()

    if not (first_line.startswith("[来源：") and first_line.endswith("]")):
        return source_info, block

    header = first_line[1:-1]
    content = "\n".join(lines[1:]).strip()

    # 去掉 “来源：”
    header = header.replace("来源：", "", 1)

    parts = [part.strip() for part in header.split("，") if part.strip()]

    if parts:
        source_info["file_name"] = parts[0]

    for part in parts[1:]:
        if part.startswith("第 ") and part.endswith(" 页"):
            page_text = part.replace("第", "").replace("页", "").strip()

            try:
                source_info["page"] = int(page_text)
            except ValueError:
                source_info["page"] = page_text

        elif part.startswith("方式："):
            source_info["method"] = part.replace("方式：", "").strip()

        elif part.startswith("类型："):
            source_info["file_type"] = part.replace("类型：", "").strip()

    return source_info, content


def make_chunk(
    text: str,
    doc_id: str,
    source_info: dict,
    chunk_index: int
):
    """
    构造一个带来源信息的知识块。
    """
    return {
        "text": text,
        "doc_id": doc_id,
        "chunk_index": chunk_index,
        "file_name": source_info.get("file_name"),
        "page": source_info.get("page"),
        "method": source_info.get("method"),
        "file_type": source_info.get("file_type")
    }


def load_chunks():
    """
    从 data/knowledge_docs 中读取所有文档知识。

    返回的不是纯字符串，而是带来源信息的字典：
    {
        text,
        file_name,
        page,
        method,
        doc_id,
        chunk_index
    }
    """

    metadata = load_metadata()

    if not KNOWLEDGE_DOC_DIR.exists():
        return []

    text_files = sorted(KNOWLEDGE_DOC_DIR.glob("*.txt"))

    all_chunks = []

    for text_file in text_files:
        doc_id = text_file.stem

        doc_meta = metadata.get(doc_id, {})
        fallback_file_name = doc_meta.get("file_name", text_file.name)

        text = text_file.read_text(encoding="utf-8").strip()

        if not text:
            continue

        blocks = [
            block.strip()
            for block in re.split(r"\n\s*\n+", text)
            if block.strip()
        ]

        for block in blocks:
            source_info, content = parse_source_header(
                block,
                fallback_file_name=fallback_file_name
            )

            if not content:
                continue

            if len(content) <= 500:
                all_chunks.append(
                    make_chunk(
                        text=content,
                        doc_id=doc_id,
                        source_info=source_info,
                        chunk_index=len(all_chunks)
                    )
                )
            else:
                small_chunks = split_long_text(content)

                for small_chunk in small_chunks:
                    all_chunks.append(
                        make_chunk(
                            text=small_chunk,
                            doc_id=doc_id,
                            source_info=source_info,
                            chunk_index=len(all_chunks)
                        )
                    )

    return all_chunks


def build_index():
    """
    建立 FAISS 向量索引。
    """

    chunks = load_chunks()

    embedding_dim = model.get_sentence_embedding_dimension()

    index = faiss.IndexFlatIP(embedding_dim)

    if not chunks:
        return index, chunks

    texts = [chunk["text"] for chunk in chunks]

    embeddings = model.encode(
        texts,
        normalize_embeddings=True
    )

    index.add(np.array(embeddings, dtype="float32"))

    return index, chunks


def search(query, index, chunks, top_k=3):
    """
    根据用户问题检索最相关的知识片段。
    返回带来源信息的结果。
    """

    if not chunks:
        return []

    query_embedding = model.encode(
        [query],
        normalize_embeddings=True
    )

    scores, indices = index.search(
        np.array(query_embedding, dtype="float32"),
        min(top_k, len(chunks))
    )

    results = []

    for rank, i in enumerate(indices[0]):
        if i == -1:
            continue

        chunk = chunks[i].copy()

        chunk["score"] = float(scores[0][rank])
        chunk["rank"] = rank + 1

        results.append(chunk)

    return results