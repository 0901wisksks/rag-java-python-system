from pathlib import Path
from tempfile import TemporaryDirectory

try:
    import pymupdf
except ModuleNotFoundError:
    import fitz as pymupdf

from rapidocr import RapidOCR


engine = RapidOCR()


def get_texts(result):
    """
    兼容不同版本 RapidOCR 的返回结果
    """
    if result is None:
        return []

    # 新版本可能有 txts 属性
    if hasattr(result, "txts"):
        return [t for t in result.txts if t]

    # 老版本可能是 tuple/list
    if isinstance(result, tuple):
        result = result[0]

    texts = []

    if isinstance(result, list):
        for item in result:
            # 常见结构：[[box], text, score]
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                text = item[1]
                if text:
                    texts.append(str(text))

    return texts


def ocr_pdf(pdf_path):
    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        raise FileNotFoundError(f"找不到文件：{pdf_path}")

    doc = pymupdf.open(str(pdf_path))

    all_texts = []

    with TemporaryDirectory() as temp_dir:
        temp_dir = Path(temp_dir)

        for i in range(len(doc)):
            print(f"正在识别第 {i + 1}/{len(doc)} 页……")

            page = doc.load_page(i)

            # 先用 150 dpi，速度和清晰度比较均衡
            pix = page.get_pixmap(dpi=150, alpha=False)

            image_path = temp_dir / f"page_{i + 1}.png"
            pix.save(str(image_path))

            result = engine(str(image_path))
            texts = get_texts(result)

            page_text = "\n".join(texts).strip()

            if page_text:
                all_texts.append(f"[第 {i + 1} 页]\n{page_text}")

    doc.close()

    return "\n\n".join(all_texts)


if __name__ == "__main__":
    pdf_file = "data/uploads/test-scan.pdf"

    text = ocr_pdf(pdf_file)

    if text:
        output_path = Path("data/ocr_preview.txt")
        output_path.write_text(text, encoding="utf-8")

        print("OCR 完成！")
        print(f"结果已保存到：{output_path}")
    else:
        print("没有识别到文字。")