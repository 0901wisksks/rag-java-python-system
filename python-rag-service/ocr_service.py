import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    import pymupdf
except ModuleNotFoundError:
    import fitz as pymupdf

from paddleocr import PaddleOCR


BASE_DIR = Path(__file__).resolve().parent
PREVIEW_FILE = BASE_DIR / "data" / "ocr_preview.txt"

ocr_engine = None


def get_ocr_engine():
    global ocr_engine

    if ocr_engine is None:
        ocr_engine = PaddleOCR(
            lang="ch",
            device="cpu",

            # 换成轻量模型
            text_detection_model_name="PP-OCRv6_tiny_det",
            text_recognition_model_name="PP-OCRv6_tiny_rec",

            # 保留：避免之前 oneDNN 报错
            enable_mkldnn=False,
            cpu_threads=4,

            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False
        )

    return ocr_engine

def get_texts_from_result(result):
    """
    从 PaddleOCR 3.x 的识别结果中取出 rec_texts。
    """
    result_json = result.json

    if callable(result_json):
        result_json = result_json()

    if isinstance(result_json, str):
        result_json = json.loads(result_json)

    data = result_json.get("res", result_json)

    texts = data.get("rec_texts", [])

    return [
        str(text).strip()
        for text in texts
        if str(text).strip()
    ]


def extract_text_from_scanned_pdf(pdf_path):
    """
    扫描版 PDF：
    PDF 每页 -> PNG 图片 -> PaddleOCR -> 文字
    """
    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        raise FileNotFoundError(f"找不到 PDF：{pdf_path}")

    ocr = get_ocr_engine()
    document = pymupdf.open(str(pdf_path))

    page_results = []

    try:
        with TemporaryDirectory(prefix="rag_ocr_") as temp_dir:
            temp_dir = Path(temp_dir)

            for page_index in range(len(document)):
                print(f"正在识别第 {page_index + 1}/{len(document)} 页……")
                
                page = document.load_page(page_index)

                # 200 DPI：清晰度和速度比较均衡
                pixmap = page.get_pixmap(dpi=120, alpha=False)

                import time

                start_time = time.time()

                for result in ocr.predict(
                    str(image_path),
                    text_det_limit_side_len=960,
                    text_det_limit_type="max"
                ):
                    page_texts.extend(get_texts_from_result(result))

                print(f"第 {page_index + 1} 页识别完成，耗时 {time.time() - start_time:.1f} 秒")
                
                page_texts = []

                for result in ocr.predict(str(image_path)):
                    page_texts.extend(get_texts_from_result(result))

                text = "\n".join(page_texts).strip()

                if text:
                    page_results.append({
                        "page": page_index + 1,
                        "text": text
                    })

    finally:
        document.close()

    return page_results


def save_preview(pdf_name, page_results):
    lines = [f"OCR 文件：{pdf_name}", "=" * 50]

    for item in page_results:
        lines.append(f"\n[第 {item['page']} 页]")
        lines.append(item["text"])

    PREVIEW_FILE.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("用法：python ocr_service.py PDF文件路径")
        sys.exit(1)

    pdf_file = sys.argv[1]

    print("开始 OCR，第一次运行会下载识别模型，请稍等……")

    pages = extract_text_from_scanned_pdf(pdf_file)

    if not pages:
        print("没有识别到文字。PDF 可能过于模糊，或页面本身没有文字。")
        sys.exit(0)

    save_preview(Path(pdf_file).name, pages)

    print(f"识别完成，共识别到 {len(pages)} 页文字。")
    print(f"预览文件已生成：{PREVIEW_FILE}")