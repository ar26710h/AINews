"""大模型连通性自检：读 .env 的 Key，做一次最小对话调用。

用法（拿到 Key 后）：
    copy env\.env.example .env    然后填写 DASHSCOPE_API_KEY
    env\python-venv\Scripts\python.exe tools\install\09_llm_check.py
"""
import os
import sys
import time

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(r"D:\DSHworkspace\.env")
load_dotenv(r"D:\DSHworkspace\AINews\env\.env")

key = os.getenv("DASHSCOPE_API_KEY", "").strip()
base = os.getenv("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1").strip()
model = os.getenv("LLM_MODEL", "qwen-plus").strip()

if not key or key.startswith("sk-填入") or len(key) < 12:
    print("[SKIP] 还没有配置 DASHSCOPE_API_KEY")
    print("       1) 复制 env\\.env.example 为 .env")
    print("       2) 填 DASHSCOPE_API_KEY=sk-xxxx")
    print("       3) 重跑本脚本")
    sys.exit(2)

print(f"base_url = {base}")
print(f"model    = {model}")
print(f"api_key  = {key[:6]}...{key[-4:]} (len={len(key)})")

client = OpenAI(api_key=key, base_url=base)
t0 = time.time()
try:
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "你是结构化信息抽取助手，只输出JSON。"},
            {"role": "user", "content": "从这句话抽取事件：2024年3月5日，国务院总理李强在人民大会堂作政府工作报告。"},
        ],
        temperature=0.1,
    )
except Exception as e:
    print("FAIL", type(e).__name__, str(e)[:300])
    sys.exit(1)

dt = time.time() - t0
content = resp.choices[0].message.content
print(f"latency = {dt:.2f}s")
print("usage   =", resp.usage)
print("---- 返回 ----")
print(content[:800])
print("DONE llm")
