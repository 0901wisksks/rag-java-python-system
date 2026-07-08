import os
from dotenv import load_dotenv
from openai import OpenAI

# 读取 .env
load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com"
)

def ask_llm(prompt: str):
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.3
    )

    return response.choices[0].message.content

#测试api
if __name__ == "__main__":
    result = ask_llm("你好，请介绍一下你自己。")
    print(result)