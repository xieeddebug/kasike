#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   database_manager.py
@Time    :   2025/11/18
@Desc    :   向量数据库管理模块
"""

import os
import sys

# 添加utils目录到路径
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
utils_dir = os.path.join(base_dir, "utils")
if utils_dir not in sys.path:
    sys.path.insert(0, utils_dir)

from VectorBase import VectorStore
from utils import ReadFiles  # 使用utils.py
from Embeddings import LocalEmbedding
from config import config
from text_cleaner import clean_documents_for_embedding


class VectorDatabaseManager:
    """向量数据库管理器"""

    def __init__(self):
        self.storage_path = config.STORAGE_PATH
        self.data_path = config.DATA_PATH
        self.embedding_model = None

    def load_or_build_vector_db(self, force_rebuild=False):
        """加载或构建向量数据库

        Args:
            force_rebuild (bool): 是否强制重建数据库

        Returns:
            VectorStore: 向量数据库实例
        """
        print("📂 加载已有向量数据库...")

        # 检查是否存在现有数据库
        # 使用新的向量库备份文件
        #  document_file = os.path.join(self.storage_path, "document.json")
        # vectors_file = os.path.join(self.storage_path, "vectors.json")
        document_file = os.path.join(
            self.storage_path, "document_backup_20251128_141405.json"
        )
        vectors_file = os.path.join(
            self.storage_path, "vectors_backup_20251128_141405.json"
        )

        if (
            os.path.exists(document_file)
            and os.path.exists(vectors_file)
            and not force_rebuild
        ):
            try:
                vector = VectorStore()
                vector.load_vector(self.storage_path)
                print(f"✅ 加载完成，共 {len(vector.document)} 个文档块")
                return vector
            except Exception as e:
                print(f"⚠️  加载现有数据库失败: {str(e)}")
                print("🔄 尝试重新构建数据库...")
                return self._build_new_vector_db()
        else:
            print("📚 发现需要新建向量数据库...")
            return self._build_new_vector_db()

    def _build_new_vector_db(self):
        """构建新的向量数据库"""
        print("🔄 正在构建新向量数据库...")
        print("📖 正在读取文档文件...")

        # 读取并处理文档
        try:
            reader = ReadFiles(self.data_path)
            docs = reader.get_content(
                max_token_len=config.MAX_TOKEN_LEN, cover_content=config.COVER_CONTENT
            )
            print(f"✅ 文档分块完成，共 {len(docs)} 个块")

            # 清理文档用于embedding
            print("🔧 正在清理文档内容用于embedding...")
            cleaned_docs = clean_documents_for_embedding(docs)
            print(f"✅ 文档清理完成")

            # 创建向量存储
            vector = VectorStore(cleaned_docs)

            # 初始化embedding模型
            print("🔄 正在初始化 embedding 模型...")
            embedding = LocalEmbedding(model_name=config.EMBEDDING_MODEL)
            self.embedding_model = embedding

            # 生成向量
            print("🔄 正在生成向量（这可能需要一些时间）...")
            vector.get_vector(EmbeddingModel=embedding)

            # 持久化存储
            vector.persist(path=self.storage_path)
            print(f"✅ 向量数据库已保存到 {self.storage_path} 目录")

            return vector

        except Exception as e:
            print(f"❌ 构建向量数据库失败: {str(e)}")
            raise

    def get_embedding_model(self):
        """获取或创建embedding模型"""
        if self.embedding_model is None:
            print("🔄 正在加载 embedding 模型...")
            self.embedding_model = LocalEmbedding(model_name=config.EMBEDDING_MODEL)
            print(f"✅ Embedding模型加载完成: {config.EMBEDDING_MODEL}")
        return self.embedding_model

    def validate_database(self):
        """验证数据库完整性"""
        try:
            document_file = os.path.join(self.storage_path, "document.json")
            vectors_file = os.path.join(self.storage_path, "vectors.json")

            if not os.path.exists(document_file) or not os.path.exists(vectors_file):
                return False

            # 检查文件大小和内容
            import json

            with open(document_file, "r", encoding="utf-8") as f:
                documents = json.load(f)

            with open(vectors_file, "r", encoding="utf-8") as f:
                vectors = json.load(f)

            # 验证文档数和向量数一致
            return len(documents) == len(vectors) and len(documents) > 0

        except Exception as e:
            print(f"⚠️  数据库验证失败: {str(e)}")
            return False

    def get_database_stats(self):
        """获取数据库统计信息"""
        try:
            document_file = os.path.join(self.storage_path, "document.json")

            if os.path.exists(document_file):
                import json

                with open(document_file, "r", encoding="utf-8") as f:
                    documents = json.load(f)

                return {
                    "document_count": len(documents),
                    "total_tokens": sum(len(doc.split()) for doc in documents),
                    "storage_size": os.path.getsize(document_file),
                }
            else:
                return {"document_count": 0, "total_tokens": 0, "storage_size": 0}

        except Exception as e:
            print(f"⚠️  获取数据库统计信息失败: {str(e)}")
            return {"document_count": 0, "total_tokens": 0, "storage_size": 0}


# 全局数据库管理器实例
db_manager = VectorDatabaseManager()
