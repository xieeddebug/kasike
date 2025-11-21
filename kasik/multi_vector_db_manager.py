#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
多向量数据库管理器
按文档路径划分和管理多个向量库
"""

import os
import sys
import pickle
from typing import Dict, List, Optional
from pathlib import Path

# 添加utils目录到路径
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
utils_dir = os.path.join(base_dir, "utils")
if utils_dir not in sys.path:
    sys.path.insert(0, utils_dir)

from VectorBase import VectorStore
from utils import ReadFiles
from config import config
from kasik.agents.models import DocumentCategory


class MultiVectorDBManager:
    """多向量数据库管理器"""

    def __init__(self, data_path: str = None, storage_path: str = None):
        """
        初始化多向量库管理器

        Args:
            data_path: 数据文件夹路径
            storage_path: 向量库存储路径
        """
        self.data_path = data_path or os.path.join(base_dir, "AI_database")
        self.storage_path = storage_path or os.path.join(
            base_dir, "storage", "multi_db"
        )

        # 创建存储目录
        os.makedirs(self.storage_path, exist_ok=True)

        # 定义文档类别到文件夹的映射
        self.category_paths = {
            DocumentCategory.ACCIDENT_REPORTS: "事故报告",
            DocumentCategory.TECHNICAL_REPORTS: "技术报告",
            DocumentCategory.SAFETY_STANDARDS: "标准规范/01-安全规范",
            DocumentCategory.CBTC_STANDARDS: "标准规范/02_CBTC规范",
            DocumentCategory.AUTOMATION_STANDARDS: "标准规范/03_全自动规范",
            DocumentCategory.INTEROP_STANDARDS: "标准规范/04_互联互通规范",
            DocumentCategory.ERTMS_STANDARDS: "标准规范/05_ERTMS",
            DocumentCategory.INDUSTRY_REPORTS: "行业报告",
        }

        # 向量库字典
        self.vector_dbs: Dict[DocumentCategory, VectorStore] = {}

        # 统计信息
        self.stats = {
            cat: {"doc_count": 0, "token_count": 0} for cat in DocumentCategory
        }

    def build_all_vector_dbs(
        self,
        force_rebuild: bool = False,
        max_token_len: int = 600,
        cover_content: int = 150,
    ):
        """
        构建所有类别的向量数据库

        Args:
            force_rebuild: 是否强制重建
            max_token_len: 最大token长度
            cover_content: 重叠内容长度
        """
        print(f"\n{'='*80}")
        print(f"🏗️  开始构建多向量数据库")
        print(f"{'='*80}")
        print(f"数据路径: {self.data_path}")
        print(f"存储路径: {self.storage_path}")
        print(f"强制重建: {force_rebuild}\n")

        for category, relative_path in self.category_paths.items():
            category_data_path = os.path.join(self.data_path, relative_path)

            if not os.path.exists(category_data_path):
                print(f"⚠️  [{category.value}] 路径不存在，跳过: {relative_path}")
                continue

            print(f"\n{'='*80}")
            print(f"📂 [{category.value}]")
            print(f"{'='*80}")

            # 检查是否已存在向量库
            db_file = os.path.join(
                self.storage_path, f"{category.name.lower()}_vector.pkl"
            )

            if os.path.exists(db_file) and not force_rebuild:
                print(f"📥 加载已有向量库: {db_file}")
                try:
                    with open(db_file, "rb") as f:
                        vector_db = pickle.load(f)

                    self.vector_dbs[category] = vector_db
                    doc_count = len(vector_db.document)
                    self.stats[category]["doc_count"] = doc_count
                    print(f"✅ 加载完成，文档数: {doc_count}")
                    continue

                except Exception as e:
                    print(f"⚠️  加载失败: {str(e)}，将重新构建")

            # 构建新的向量库
            try:
                vector_db = self._build_category_vector_db(
                    category, category_data_path, max_token_len, cover_content
                )

                # 保存向量库
                print(f"💾 保存向量库到: {db_file}")
                with open(db_file, "wb") as f:
                    pickle.dump(vector_db, f)

                self.vector_dbs[category] = vector_db
                print(f"✅ [{category.value}] 构建完成")

            except Exception as e:
                print(f"❌ [{category.value}] 构建失败: {str(e)}")

        # 打印总结
        self._print_summary()

    def _build_category_vector_db(
        self,
        category: DocumentCategory,
        data_path: str,
        max_token_len: int,
        cover_content: int,
    ) -> VectorStore:
        """构建单个类别的向量库"""

        print(f"📁 读取文档: {data_path}")

        # 使用 ReadFiles 读取并分块文档
        try:
            reader = ReadFiles(data_path)
            docs = reader.get_content(
                max_token_len=max_token_len, cover_content=cover_content
            )
            print(f"✅ 文档分块完成，共 {len(docs)} 个块")
        except Exception as e:
            print(f"❌ 读取文档失败: {str(e)}")
            return VectorStore(document=[])

        if not docs:
            print(f"⚠️  没有有效文档，创建空向量库")
            return VectorStore(document=[])

        # 构建向量库
        print(f"🔨 正在构建向量库...")
        vector_db = VectorStore(document=docs)

        # 更新统计
        self.stats[category]["doc_count"] = len(vector_db.document)
        total_tokens = sum(len(chunk) for chunk in vector_db.document)
        self.stats[category]["token_count"] = total_tokens

        print(f"   文档块数: {self.stats[category]['doc_count']}")
        print(f"   总Token数: {total_tokens:,}")

        return vector_db

    def load_embedding_model(self, embedding_model):
        """
        为所有向量库加载embedding模型

        Args:
            embedding_model: embedding模型实例
        """
        print(f"\n🔄 正在为所有向量库加载embedding模型...")

        loaded_count = 0
        regenerated_count = 0

        for category, vector_db in self.vector_dbs.items():
            try:
                # 检查是否需要生成向量
                needs_generation = (
                    not hasattr(vector_db, "vectors") or vector_db.vectors is None
                )

                if needs_generation:
                    print(f"   🔄 [{category.value}] 正在生成向量...")
                    vector_db.get_vector(EmbeddingModel=embedding_model)
                    regenerated_count += 1

                    # 重新保存包含vectors的向量库
                    db_file = os.path.join(
                        self.storage_path, f"{category.name.lower()}_vector.pkl"
                    )
                    print(f"   💾 保存embedding到: {db_file}")
                    with open(db_file, "wb") as f:
                        pickle.dump(vector_db, f)
                else:
                    print(f"   ✅ [{category.value}] 向量已存在，跳过生成")

                loaded_count += 1

            except Exception as e:
                print(f"   ❌ [{category.value}] embedding加载失败: {str(e)}")

        print(f"✅ 成功加载 {loaded_count}/{len(self.vector_dbs)} 个向量库的embedding")
        if regenerated_count > 0:
            print(f"   ({regenerated_count} 个向量库重新生成并保存了embedding)")

    def get_vector_db(self, category: DocumentCategory) -> Optional[VectorStore]:
        """获取指定类别的向量库"""
        return self.vector_dbs.get(category)

    def get_all_vector_dbs(self) -> Dict[DocumentCategory, VectorStore]:
        """获取所有向量库"""
        return self.vector_dbs

    def _print_summary(self):
        """打印构建总结"""
        print(f"\n{'='*80}")
        print(f"📊 多向量库构建总结")
        print(f"{'='*80}")

        total_docs = 0
        total_tokens = 0

        print(f"{'类别':<25} {'文档块数':<12} {'Token数'}")
        print("-" * 80)

        for category in DocumentCategory:
            if category in self.vector_dbs:
                doc_count = self.stats[category]["doc_count"]
                token_count = self.stats[category]["token_count"]
                total_docs += doc_count
                total_tokens += token_count

                status = "✅"
                print(f"{status} {category.value:<23} {doc_count:<12,} {token_count:,}")
            else:
                print(f"⚠️  {category.value:<23} {'未构建':<12} -")

        print("-" * 80)
        print(f"{'总计':<25} {total_docs:<12,} {total_tokens:,}")
        print(f"{'='*80}")
        print(f"✅ 成功构建 {len(self.vector_dbs)}/{len(DocumentCategory)} 个向量库")

    def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            "total_categories": len(self.vector_dbs),
            "total_documents": sum(s["doc_count"] for s in self.stats.values()),
            "total_tokens": sum(s["token_count"] for s in self.stats.values()),
            "categories": {
                cat.value: {
                    "doc_count": self.stats[cat]["doc_count"],
                    "token_count": self.stats[cat]["token_count"],
                    "storage_path": self.category_paths.get(cat, ""),
                }
                for cat in DocumentCategory
                if cat in self.vector_dbs
            },
        }


# 全局多向量库管理器实例
multi_db_manager: Optional[MultiVectorDBManager] = None


def get_multi_db_manager(force_rebuild: bool = False) -> MultiVectorDBManager:
    """获取或创建多向量库管理器实例"""
    global multi_db_manager

    if multi_db_manager is None or force_rebuild:
        multi_db_manager = MultiVectorDBManager()

    return multi_db_manager
