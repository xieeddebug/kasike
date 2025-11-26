#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试脚本：OCR处理 era spd 2025-2027.pdf 并回答基础题第二题
"""

import os
import sys
import json
import time

# 添加项目路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(project_root, "utils"))
sys.path.insert(0, os.path.join(project_root, "kasik"))

# 创建 tmp 目录
TMP_DIR = os.path.join(project_root, "tmp")
os.makedirs(TMP_DIR, exist_ok=True)

print("=" * 80)
print("🧪 ERA SPD 2025-2027 OCR + QA 测试")
print("=" * 80)

# 基础题第二题
QUESTION = "根据欧洲铁路局2025-2027年单一规划文件，机构注册系统迁移到知识图谱（knowledge graph）方法的目标进度在2025年底应达到多少百分比？"

print(f"\n📋 测试问题: {QUESTION}\n")

# =====================
# Step 1: OCR处理PDF
# =====================
print("=" * 80)
print("Step 1: OCR处理PDF文件")
print("=" * 80)

from utils_v3 import PDFProcessor, TextSplitter

pdf_path = os.path.join(project_root, "AI_database/行业报告/era spd 2025-2027.pdf")

if not os.path.exists(pdf_path):
    print(f"❌ 文件不存在: {pdf_path}")
    sys.exit(1)

# 检查是否已有缓存
doc_cache_file = os.path.join(TMP_DIR, "era_spd_docs.json")
if os.path.exists(doc_cache_file):
    print(f"📂 发现缓存文件，直接加载...")
    with open(doc_cache_file, "r", encoding="utf-8") as f:
        docs = json.load(f)
    print(f"✅ 加载完成: {len(docs)} 个文档块")
else:
    print(f"📄 文件: {os.path.basename(pdf_path)}")
    page_count = PDFProcessor._get_pdf_page_count(pdf_path)
    print(f"📑 总页数: {page_count}")

    start_time = time.time()
    print("\n🚀 开始OCR处理...\n")

    # OCR处理（使用英文，因为是英文文档）
    text = PDFProcessor.read_pdf_ocr(pdf_path, lang="eng", dpi=150)

    print(f"\n✅ OCR完成，耗时: {time.time()-start_time:.1f}秒")
    print(f"📝 提取字符数: {len(text)}")

    # 分块
    docs = TextSplitter.get_chunk(text, max_token_len=600, cover_content=150)
    print(f"📦 分块数量: {len(docs)}")

    # 保存缓存
    with open(doc_cache_file, "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False)
    print(f"💾 已缓存到: {doc_cache_file}")

# =====================
# Step 2: 构建向量数据库
# =====================
print("\n" + "=" * 80)
print("Step 2: 构建向量数据库")
print("=" * 80)

from Embeddings import LocalEmbedding
from VectorBase import VectorStore

# 输出文件路径
document_file = os.path.join(TMP_DIR, "document_tmp.json")
vector_file = os.path.join(TMP_DIR, "vectors_tmp.json")

# 检查是否已有向量
if os.path.exists(document_file) and os.path.exists(vector_file):
    print(f"📂 发现向量文件，直接加载...")
    vector_db = VectorStore()
    vector_db.load_vector(vector_file)
    print(f"✅ 加载完成: {len(vector_db.document)} 个向量")
else:
    print("🔧 初始化Embedding模型...")
    embedding_model = LocalEmbedding()

    print("📊 生成向量...")
    start_time = time.time()

    vector_db = VectorStore(docs)
    vector_db.get_vector(EmbeddingModel=embedding_model)

    print(f"✅ 向量生成完成，耗时: {time.time()-start_time:.1f}秒")

    # 保存文档和向量
    with open(document_file, "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False, indent=2)
    print(f"💾 文档已保存: {document_file}")

    vector_db.persist(vector_file)
    print(f"💾 向量已保存: {vector_file}")

# =====================
# Step 3: 检索相关文档
# =====================
print("\n" + "=" * 80)
print("Step 3: 检索相关文档")
print("=" * 80)

embedding_model = LocalEmbedding()

# 检索
k = 10
print(f"🔍 检索 top-{k} 相关文档...")
results = vector_db.query(QUESTION, EmbeddingModel=embedding_model, k=k)

print(f"\n📖 检索到 {len(results)} 个相关文档块:\n")
for i, doc in enumerate(results, 1):
    print(f"--- 文档 {i} (长度: {len(doc)} 字符) ---")
    print(doc[:300] + "..." if len(doc) > 300 else doc)
    print()

# =====================
# Step 4: 调用LLM回答
# =====================
print("=" * 80)
print("Step 4: 调用LLM回答问题")
print("=" * 80)

from LLM import OpenAIChat

# 构建上下文
context = "\n\n---\n\n".join(results)

# 构建问题
question = (
    QUESTION
    + "\n\n【要求】\n1. 请仔细阅读参考资料，找出与knowledge graph和2025年底目标进度百分比相关的内容\n2. 给出准确的百分比数字\n3. 如果资料中没有找到答案，请说明"
)

print(f"\n📤 发送请求到LLM...\n")
start_time = time.time()

try:
    llm = OpenAIChat()
    answer = llm.chat(question, [], context)

    print(f"⏱️  LLM响应耗时: {time.time()-start_time:.1f}秒")
    print("\n" + "=" * 80)
    print("📝 LLM回答:")
    print("=" * 80)
    print(answer)

    # 保存结果
    result_file = os.path.join(TMP_DIR, "qa_result.json")
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(
            {
                "question": QUESTION,
                "answer": answer,
                "retrieved_contexts": results,
                "context_count": len(results),
            },
            f,
            ensure_ascii=False,
            indent=2,
        )
    print(f"\n💾 结果已保存: {result_file}")

except Exception as e:
    print(f"❌ LLM调用失败: {str(e)}")
    import traceback

    traceback.print_exc()

print("\n" + "=" * 80)
print("✅ 测试完成!")
print("=" * 80)
print(f"\n📁 输出文件位置: {TMP_DIR}/")
print(f"   - document_tmp.json  (文档块)")
print(f"   - vectors_tmp.json   (向量)")
print(f"   - qa_result.json     (问答结果)")
