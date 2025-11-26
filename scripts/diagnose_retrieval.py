#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
检索诊断脚本：分析为什么特定问题检索不到相关文档
"""

import os
import sys
import json

# 设置路径
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(base_dir, "kasik"))
sys.path.insert(0, os.path.join(base_dir, "utils"))

from VectorBase import VectorStore
from Embeddings import LocalEmbedding


def diagnose_question(question: str, target_keywords: list):
    """诊断特定问题的检索情况"""
    
    print("=" * 80)
    print(f"🔍 检索诊断")
    print("=" * 80)
    print(f"\n📝 问题: {question}\n")
    print(f"🎯 目标关键词: {target_keywords}\n")
    
    # 加载向量数据库
    storage_path = os.path.join(base_dir, "storage")
    print("📂 加载向量数据库...")
    
    vector_db = VectorStore()
    vector_db.load_vector(storage_path)
    
    documents = vector_db.document
    print(f"✅ 加载完成，共 {len(documents)} 个文档块\n")
    
    # 1. 首先检查目标关键词在文档库中是否存在
    print("=" * 80)
    print("🔍 步骤1: 检查目标关键词在文档库中的分布")
    print("=" * 80)
    
    keyword_hits = {}
    for kw in target_keywords:
        hits = []
        for i, doc in enumerate(documents):
            if kw.lower() in doc.lower():
                hits.append(i)
        keyword_hits[kw] = hits
        print(f"  '{kw}': 命中 {len(hits)} 个文档块")
    
    # 找到同时包含多个关键词的文档
    print("\n📊 关键词共现分析:")
    if len(target_keywords) > 1:
        all_hits = set(range(len(documents)))
        for kw, hits in keyword_hits.items():
            if hits:
                all_hits &= set(hits)
        print(f"  同时包含所有关键词的文档块: {len(all_hits)} 个")
        
        if all_hits:
            print("\n  📄 这些文档块的内容预览:")
            for idx in list(all_hits)[:5]:  # 只显示前5个
                preview = documents[idx][:200].replace('\n', ' ')
                print(f"\n  [{idx}] {preview}...")
    
    # 2. 检查特定文件名的文档块
    print("\n" + "=" * 80)
    print("🔍 步骤2: 检查来源文件 (era spd 2025-2027)")
    print("=" * 80)
    
    era_docs = []
    for i, doc in enumerate(documents):
        # 检查是否包含ERA SPD相关内容
        if any(kw in doc.lower() for kw in ['era', 'spd', '2025-2027', 'single programming']):
            era_docs.append(i)
    
    print(f"  可能来自ERA SPD的文档块: {len(era_docs)} 个")
    
    # 检查这些文档中是否包含knowledge graph
    kg_in_era = []
    for idx in era_docs:
        if 'knowledge graph' in documents[idx].lower() or '知识图谱' in documents[idx]:
            kg_in_era.append(idx)
    
    print(f"  其中包含'knowledge graph'的: {len(kg_in_era)} 个")
    
    if kg_in_era:
        print("\n  📄 包含knowledge graph的ERA文档块:")
        for idx in kg_in_era[:3]:
            preview = documents[idx][:300].replace('\n', ' ')
            print(f"\n  [{idx}] {preview}...")
    
    # 3. 进行向量检索测试
    print("\n" + "=" * 80)
    print("🔍 步骤3: 向量检索测试")
    print("=" * 80)
    
    embedding = LocalEmbedding()
    
    # 原始问题检索
    print(f"\n原始问题检索 (top-50):")
    results = vector_db.query(question, EmbeddingModel=embedding, k=50)
    
    # 检查检索结果中是否包含目标关键词
    results_with_kg = []
    for i, doc in enumerate(results):
        if 'knowledge graph' in doc.lower() or '知识图谱' in doc:
            results_with_kg.append((i, doc[:100]))
    
    print(f"  检索到的50个结果中包含'knowledge graph'的: {len(results_with_kg)} 个")
    
    if results_with_kg:
        print("\n  命中位置:")
        for rank, preview in results_with_kg:
            print(f"    第{rank+1}名: {preview}...")
    else:
        print("\n  ⚠️  原始问题检索未命中包含'knowledge graph'的文档！")
        
        # 尝试更精确的查询
        print("\n  尝试更精确的查询...")
        
        refined_queries = [
            "ERA SPD 2025-2027 knowledge graph migration target percentage",
            "机构注册系统 知识图谱 迁移 目标进度 2025",
            "agency register knowledge graph approach target 2025",
            "ERA single programming document knowledge graph percentage"
        ]
        
        for rq in refined_queries:
            print(f"\n  查询: '{rq[:50]}...'")
            r_results = vector_db.query(rq, EmbeddingModel=embedding, k=20)
            r_hits = sum(1 for doc in r_results if 'knowledge graph' in doc.lower() or '知识图谱' in doc)
            print(f"    命中: {r_hits}/20")
    
    # 4. 分析问题
    print("\n" + "=" * 80)
    print("📋 诊断结论")
    print("=" * 80)
    
    issues = []
    
    # 检查关键词是否存在于文档库
    kg_total = len(keyword_hits.get('knowledge graph', []))
    if kg_total == 0:
        issues.append("❌ 文档库中不存在包含'knowledge graph'的文档块 -> 可能是OCR问题或分块问题")
    elif kg_total < 5:
        issues.append(f"⚠️  'knowledge graph'仅出现在{kg_total}个文档块中 -> 信息稀疏")
    
    # 检查检索是否命中
    if not results_with_kg:
        issues.append("❌ 向量检索未能召回包含'knowledge graph'的文档 -> 需要优化检索策略")
    
    if issues:
        print("\n发现的问题:")
        for issue in issues:
            print(f"  {issue}")
    else:
        print("\n✅ 未发现明显问题，可能是排序或融合策略问题")
    
    print("\n" + "=" * 80)
    print("💡 建议")
    print("=" * 80)
    
    if kg_total == 0:
        print("""
1. 检查 era spd 2025-2027.pdf 的OCR结果是否正确识别了 "knowledge graph"
2. 可能需要重新OCR该文件，或检查分块是否把关键信息切断
3. 查看storage/document.json中是否有相关内容
""")
    else:
        print("""
1. 关键词提取器需要添加 "knowledge graph" 作为技术术语
2. 检索时可以尝试中英文混合查询
3. 可以增加top-k值，确保召回更多候选
4. 考虑对特定专业术语进行查询扩展
""")
    
    return keyword_hits, results_with_kg


if __name__ == "__main__":
    question = "根据欧洲铁路局2025-2027年单一规划文件，机构注册系统迁移到知识图谱（knowledge graph）方法的目标进度在2025年底应达到多少百分比？"
    
    target_keywords = [
        "knowledge graph",
        "知识图谱", 
        "2025",
        "ERA",
        "SPD",
        "percentage",
        "target"
    ]
    
    diagnose_question(question, target_keywords)

