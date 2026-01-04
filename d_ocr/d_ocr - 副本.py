import os
import base64
from openai import OpenAI

# === 配置 ===
API_KEY = "sk-huftyogjybcvlbbjqiknmkuuhimpsavisnbfmedxflsfakbd"
BASE_URL = "https://api.siliconflow.cn/v1"
OCR_MODEL = "deepseek-ai/DeepSeek-OCR"
IMAGE_FILENAME = "debug_full_qq.png"

def encode_image(image_path):
    """将图片转换为Base64字符串"""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

def main():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    image_path = os.path.join(current_dir, IMAGE_FILENAME)

    if not os.path.exists(image_path):
        print(f"错误：未找到文件 {image_path}")
        return

    print(f"正在处理图片: {IMAGE_FILENAME} ...")

    try:
        base64_image = encode_image(image_path)
        client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

        response = client.chat.completions.create(
            model=OCR_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{base64_image}"
                            }
                        },
                        {
                            "type": "text",
                            # ⚠️ 关键修改：DeepSeek-OCR 必须使用固定指令，不能用中文对话
                            # 常用指令：
                            # 1. "OCR this image." (提取纯文本)
                            # 2. "Convert the document to markdown." (保留排版格式)
                            "text": "<|grounding|>OCR this image." 
                        }
                    ]
                }
            ],
            # ⚠️ OCR模型建议稍微提高一点温度避免死循环，或者保持 0.1
            temperature=0.1,  
            max_tokens=4096   # OCR 内容可能较多，调大 token 限制
        )

        content = response.choices[0].message.content
        print("\n=== 识别结果 ===\n")
        print(content)
        print("\n================")

    except Exception as e:
        print(f"\n发生错误: {e}")

if __name__ == "__main__":
    main()