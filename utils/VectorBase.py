#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   VectorBase.py
@Time    :   2025/11/10
@Ref   :   不要葱姜蒜
"""

import os
from typing import Dict, List, Optional, Tuple, Union
import json
from Embeddings import BaseEmbeddings, OpenAIEmbedding
import numpy as np
from tqdm import tqdm


class VectorStore:
    def __init__(self, document: List[str] = None) -> None:
        self.document = document if document is not None else []
        self.vectors = []
        # 用于去重的文档哈希集合
        self._doc_hashes = set()

    def get_vector(self, EmbeddingModel: BaseEmbeddings) -> List[List[float]]:
        """为所有文档生成向量"""
        self.vectors = []
        for doc in tqdm(self.document, desc="Calculating embeddings"):
            self.vectors.append(EmbeddingModel.get_embedding(doc))
        # 更新哈希集合
        self._doc_hashes = {hash(doc) for doc in self.document}
        return self.vectors

    def add_documents(
        self,
        new_documents: List[str],
        EmbeddingModel: BaseEmbeddings,
        deduplicate: bool = True,
    ) -> int:
        """
        增量添加新文档到向量库

        Args:
            new_documents: 新文档列表
            EmbeddingModel: embedding模型
            deduplicate: 是否去重（默认True）

        Returns:
            实际添加的文档数量
        """
        if not new_documents:
            return 0

        added_count = 0
        docs_to_add = []

        for doc in new_documents:
            doc_hash = hash(doc)
            # 去重检查
            if deduplicate and doc_hash in self._doc_hashes:
                continue
            docs_to_add.append(doc)
            self._doc_hashes.add(doc_hash)

        if not docs_to_add:
            print("⚠️  所有文档已存在，无需添加")
            return 0

        print(f"📝 正在添加 {len(docs_to_add)} 个新文档...")

        # 生成新文档的向量
        new_vectors = []
        for doc in tqdm(docs_to_add, desc="生成新文档向量"):
            new_vectors.append(EmbeddingModel.get_embedding(doc))

        # 添加到现有数据
        self.document.extend(docs_to_add)
        self.vectors.extend(new_vectors)
        added_count = len(docs_to_add)

        print(f"✅ 成功添加 {added_count} 个文档，当前总数: {len(self.document)}")
        return added_count

    def persist(self, path: str = "storage"):
        """保存向量库到文件"""
        if not os.path.exists(path):
            os.makedirs(path)

        # 判断是文件路径还是目录路径
        if path.endswith(".json"):
            # 如果是文件路径，分别保存到同目录下
            dir_path = os.path.dirname(path)
            if not os.path.exists(dir_path) and dir_path:
                os.makedirs(dir_path)
            vector_path = path
            doc_path = path.replace("vectors", "document")
        else:
            # 目录路径
            vector_path = f"{path}/vectors.json"
            doc_path = f"{path}/document.json"

        with open(doc_path, "w", encoding="utf-8") as f:
            json.dump(self.document, f, ensure_ascii=False)
        if self.vectors:
            with open(vector_path, "w", encoding="utf-8") as f:
                json.dump(self.vectors, f)

        print(f"💾 向量库已保存: {len(self.document)} 个文档")

    def load_vector(self, path: str = "storage"):
        """从文件加载向量库"""
        # 判断是文件路径还是目录路径
        if path.endswith(".json"):
            vector_path = path
            doc_path = path.replace("vectors", "document")
        else:
            vector_path = f"{path}/vectors.json"
            doc_path = f"{path}/document.json"

        with open(vector_path, "r", encoding="utf-8") as f:
            self.vectors = json.load(f)
        with open(doc_path, "r", encoding="utf-8") as f:
            self.document = json.load(f)

        # 重建哈希集合
        self._doc_hashes = {hash(doc) for doc in self.document}
        print(f"📂 向量库已加载: {len(self.document)} 个文档")

    def get_similarity(self, vector1: List[float], vector2: List[float]) -> float:
        return BaseEmbeddings.cosine_similarity(vector1, vector2)

    def query(
        self, query: str, EmbeddingModel: BaseEmbeddings, k: int = 1
    ) -> List[str]:
        query_vector = EmbeddingModel.get_embedding(query)
        result = np.array(
            [self.get_similarity(query_vector, vector) for vector in self.vectors]
        )
        return np.array(self.document)[result.argsort()[-k:][::-1]].tolist()

    def stats(self) -> dict:
        """获取向量库统计信息"""
        return {
            "document_count": len(self.document),
            "vector_count": len(self.vectors),
            "vector_dim": len(self.vectors[0]) if self.vectors else 0,
        }
