#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   test_env.py
@Time    :   2025/11/13
@Desc    :   测试环境配置
"""

import os
from dotenv import load_dotenv, find_dotenv

# 加载环境变量
_ = load_dotenv(find_dotenv())

print("🔍 检查环境配置...")
print("="*60)

# 检查必要的环境变量
required_vars = [
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL", 
    "OPENAI_API_MODEL",
    "CLOUD_MODEL",
    "CLOUD_API_KEY",
    "CLOUD_BASE_URL"
]

all_ok = True
for var in required_vars:
    value = os.getenv(var)
    if value:
        # 只显示 API key 的前后几位
        if "KEY" in var:
            display_value = f"{value[:10]}...{value[-4:]}" if len(value) > 14 else "****"
        else:
            display_value = value
        print(f"✅ {var}: {display_value}")
    else:
        print(f"❌ {var}: 未设置")
        all_ok = False

print("="*60)

if all_ok:
    print("\n✅ 所有环境变量已配置")
    print("\n📝 测试 Embedding API...")
    
    try:
        from Embeddings import OpenAIEmbedding
        embedding = OpenAIEmbedding()
        test_vector = embedding.get_embedding("测试文本")
        print(f"✅ Embedding API 正常 (向量维度: {len(test_vector)})")
    except Exception as e:
        print(f"❌ Embedding API 错误: {e}")
    
    print("\n📝 测试 LLM API...")
    try:
        from LLM import OpenAIChat
        chat = OpenAIChat()
        response = chat.chat("你好，请简单回复'收到'", [], "")
        print(f"✅ LLM API 正常")
        print(f"   回复: {response[:50]}...")
    except Exception as e:
        print(f"❌ LLM API 错误: {e}")
    
    print("\n🎉 环境测试完成！")
else:
    print("\n❌ 请先配置缺失的环境变量")


