from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from vector_store import build_index, search
from llm import ask_llm
from pdf_service import (
    save_and_extract_file,
    list_documents,
    delete_document,
    clear_all_documents
)


app = FastAPI(title="RAG 文档问答服务")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Question(BaseModel):
    question: str
    top_k: int | None = None


index, chunks = build_index()


def rebuild_index():
    global index, chunks
    index, chunks = build_index()


def get_dynamic_top_k(query: str) -> int:
    """
    根据问题类型动态决定检索多少段上下文。
    """

    summary_keywords = [
        "总结", "概括", "主要内容", "讲了什么", "全文",
        "归纳", "整理", "大概内容", "中心思想"
    ]

    compare_keywords = [
        "对比", "区别", "优缺点", "分别", "有哪些",
        "列出", "分析", "说明", "原因", "影响"
    ]

    if any(word in query for word in summary_keywords):
        return 10

    if any(word in query for word in compare_keywords):
        return 8

    if len(query) >= 50:
        return 6

    return 4


def format_context_for_prompt(context_list):
    """
    把检索到的上下文整理成 prompt。
    每段上下文都带来源，方便模型回答时参考。
    """

    parts = []

    for item in context_list:
        file_name = item.get("file_name") or "未知文件"
        page = item.get("page")
        method = item.get("method") or "未知方式"
        text = item.get("text") or ""

        source_line = f"来源文件：{file_name}"

        if page is not None:
            source_line += f"，页码：第 {page} 页"

        source_line += f"，提取方式：{method}"

        parts.append(
            f"{source_line}\n原文片段：\n{text}"
        )

    return "\n\n---\n\n".join(parts)


def build_references(context_list):
    """
    生成前端可展示的来源引用。
    """

    references = []

    seen = set()

    for item in context_list:
        file_name = item.get("file_name") or "未知文件"
        page = item.get("page")
        method = item.get("method") or "未知方式"
        text = item.get("text") or ""

        key = (
            file_name,
            page,
            method,
            text[:80]
        )

        if key in seen:
            continue

        seen.add(key)

        references.append({
            "file_name": file_name,
            "page": page,
            "method": method,
            "score": item.get("score"),
            "rank": item.get("rank"),
            "snippet": text[:220]
        })

    return references


@app.get("/")
def home():
    return {
        "msg": "RAG service running",
        "chunk_count": len(chunks)
    }


@app.get("/documents")
def get_documents():
    """
    查看已经上传并加入知识库的文档。
    """
    documents = list_documents()

    return {
        "documents": documents,
        "document_count": len(documents),
        "chunk_count": len(chunks)
    }

@app.delete("/documents")
def clear_documents():
    """
    清空所有文档及知识库内容。
    """
    try:
        result = clear_all_documents()

        rebuild_index()

        return {
            "message": "知识库已清空，并已重新建立向量索引",
            **result,
            "chunk_count": len(chunks)
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"清空知识库失败：{str(e)}"
        )

@app.delete("/documents/{doc_id}")
def remove_document(doc_id: str):
    """
    删除某个文档及其对应知识库内容。
    """
    try:
        result = delete_document(doc_id)

        rebuild_index()

        return {
            "message": "文档已删除，并已重新建立向量索引",
            **result,
            "chunk_count": len(chunks)
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除文档失败：{str(e)}"
        )


@app.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    start_page: int | None = Form(None),
    end_page: int | None = Form(None)
):
    try:
        result = await save_and_extract_file(
            file,
            start_page=start_page,
            end_page=end_page
        )

        rebuild_index()

        return {
            "message": "文档上传、解析并建立向量索引成功",
            **result,
            "chunk_count": len(chunks)
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"文档处理失败：{str(e)}"
        )


@app.post("/ask")
def ask(req: Question):
    query = req.question.strip()

    if not query:
        raise HTTPException(status_code=400, detail="问题不能为空")

    if req.top_k is not None:
        top_k = req.top_k
    else:
        top_k = get_dynamic_top_k(query)

    top_k = max(1, min(top_k, 12))

    context = search(query, index, chunks, top_k=top_k)

    if not context:
        return {
            "question": query,
            "top_k": top_k,
            "context_count": 0,
            "context": [],
            "references": [],
            "answer": "知识库中暂时没有可用内容。请先上传 PDF 或 Word 文档。"
        }

    context_text = format_context_for_prompt(context)

    prompt = f"""
你是一名严谨的私有文档问答助手。

你需要根据下面检索到的文档资料回答用户问题。
这些资料可能来自 PDF 文本提取、扫描版 PDF 的 OCR 识别、Word 文档解析。
其中 OCR 资料可能存在错别字、断行、空格混乱、标点缺失、表格顺序错乱或少量识别错误。

回答原则：
1. 必须以资料中的可识别信息为主要依据。
2. 允许你根据上下文修正明显的 OCR 错字、断句和格式混乱，让回答更通顺。
3. 允许你对资料内容进行概括、整理、归纳和解释。
4. 不要编造资料中没有的信息。
5. 如果资料只有部分相关内容，请使用“根据可识别内容来看”这类表达。
6. 如果资料明显不足以回答问题，请直接说明“当前知识库中没有足够信息回答这个问题”。
7. 不要把来源文件和页码硬塞进正文里，系统会在回答后单独展示来源。
8. 如果用户要求总结，请在不脱离资料的前提下整理成清晰结构。
9. 如果用户要求解释，请用更容易理解的话解释资料中的内容。
资料：
{context_text}

用户问题：
{query}
"""

    answer = ask_llm(prompt)

    references = build_references(context)

    return {
        "question": query,
        "top_k": top_k,
        "context_count": len(context),
        "context": context,
        "references": references,
        "answer": answer
    }