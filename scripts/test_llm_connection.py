#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试 LLM API 连接
"""

import os
from dotenv import load_dotenv

# 加载 .env
load_dotenv("/Users/a11/Desktop/比赛/喀斯特/.env")

# 获取配置
api_key = os.getenv("CLOUD_API_KEY") or os.getenv("OPENAI_API_KEY")
base_url = os.getenv("CLOUD_BASE_URL") or os.getenv("OPENAI_BASE_URL")

print(f"API Key: {api_key[:20]}..." if api_key else "API Key: 未设置")
print(f"Base URL: {base_url}")

# 测试不同的模型名称
model_names = [
    "deepseek-v3",
    "DeepSeek-V3",
    "deepseek-chat",
    "deepseek",
    "DeepSeek",
    "DeepSeek-R1",
    "deepseek-r1",
]

from openai import OpenAI

client = OpenAI(api_key=api_key, base_url=base_url)

print("\n🔍 测试不同模型名称...\n")

for model in model_names:
    try:
        print(f"测试模型: {model}...", end=" ")
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "你好，请回复'连接成功'"}],
            max_tokens=20,
            timeout=30,
        )
        result = response.choices[0].message.content
        print(f"✅ 成功! 响应: {result[:50]}")
    except Exception as e:
        error_msg = str(e)
        if "无可用渠道" in error_msg:
            print(f"❌ 模型不可用")
        elif "not found" in error_msg.lower():
            print(f"❌ 模型不存在")
        else:
            print(f"❌ 错误: {error_msg[:80]}")

print("\n📋 测试完成!")

