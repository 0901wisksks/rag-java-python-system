def load_knowledge():
    with open("data/knowledge.txt", "r", encoding="utf-8") as f:
        return f.read()


import re

def retrieve(query: str, text: str):
    sentences = text.split("。")

    # 提取中文、英文、数字关键词
    keywords = re.findall(r'[\u4e00-\u9fa5A-Za-z0-9]+', query)

    results = []

    for s in sentences:
        score = 0
        for k in keywords:
            if k.lower() in s.lower():
                score += 1

        if score > 0:
            results.append((score, s))

    results.sort(reverse=True)

    return "。".join([x[1] for x in results[:3]])