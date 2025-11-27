#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   utils_pymupdf.py
@Time    :   2025/11/27
@Desc    :   使用纯 PyMuPDF 进行 PDF 文本提取，并增量添加到向量库
"""

import os
import sys
import json
import fitz  # PyMuPDF
from datetime import datetime
from tqdm import tqdm

# 添加路径
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
kasik_dir = os.path.join(base_dir, "kasik")
utils_dir = os.path.join(base_dir, "utils")

if kasik_dir not in sys.path:
    sys.path.insert(0, kasik_dir)
if utils_dir not in sys.path:
    sys.path.insert(0, utils_dir)

from config import config


class PyMuPDFExtractor:
    """使用 PyMuPDF 进行 PDF 文本提取"""

    def __init__(self):
        self.supported_extensions = [".pdf"]

    def extract_text_from_pdf(self, pdf_path: str) -> str:
        """
        从 PDF 提取文本

        Args:
            pdf_path: PDF 文件路径

        Returns:
            提取的文本内容
        """
        try:
            doc = fitz.open(pdf_path)
            text_parts = []

            for page_num, page in enumerate(doc, 1):
                page_text = page.get_text("text")
                if page_text.strip():
                    text_parts.append(f"第{page_num}页内容：\n{page_text}")

            doc.close()
            return "\n\n".join(text_parts)

        except Exception as e:
            print(f"⚠️ 提取失败 {pdf_path}: {e}")
            return ""

    def extract_from_directory(self, directory: str) -> dict:
        """
        从目录中提取所有 PDF 文本

        Args:
            directory: 目录路径

        Returns:
            {文件名: 文本内容} 的字典
        """
        results = {}

        # 获取所有 PDF 文件
        pdf_files = []
        for root, dirs, files in os.walk(directory):
            for file in files:
                if file.lower().endswith(".pdf"):
                    pdf_files.append(os.path.join(root, file))

        print(f"📂 找到 {len(pdf_files)} 个 PDF 文件")

        for pdf_path in tqdm(pdf_files, desc="提取文本"):
            text = self.extract_text_from_pdf(pdf_path)
            if text:
                filename = os.path.basename(pdf_path)
                results[filename] = text

        print(f"✅ 成功提取 {len(results)} 个文件")
        return results


class IncrementalVectorUpdater:
    """增量更新向量库"""

    def __init__(self, backup_vectors_path: str, backup_document_path: str):
        """
        初始化

        Args:
            backup_vectors_path: 备份的向量文件路径
            backup_document_path: 备份的文档文件路径
        """
        self.vectors_path = backup_vectors_path
        self.document_path = backup_document_path

        # 加载现有数据
        self.vectors = []
        self.documents = []
        self.doc_hashes = set()

        self._load_existing_data()

    def _load_existing_data(self):
        """加载现有的向量库数据"""
        try:
            if os.path.exists(self.vectors_path):
                with open(self.vectors_path, "r", encoding="utf-8") as f:
                    self.vectors = json.load(f)
                print(f"📂 加载向量: {len(self.vectors)} 个")

            if os.path.exists(self.document_path):
                with open(self.document_path, "r", encoding="utf-8") as f:
                    self.documents = json.load(f)
                print(f"📂 加载文档: {len(self.documents)} 个")

                # 计算现有文档的 hash
                for doc in self.documents:
                    self.doc_hashes.add(hash(doc))

        except Exception as e:
            print(f"⚠️ 加载数据失败: {e}")

    def chunk_text(self, text: str, max_tokens: int = 600, overlap: int = 150) -> list:
        """
        将文本分块

        Args:
            text: 原始文本
            max_tokens: 每块最大 token 数（约等于字符数/2）
            overlap: 重叠字符数

        Returns:
            分块后的文本列表
        """
        # 简化处理：按字符数估算（中文约 2 字符/token）
        max_chars = max_tokens * 2
        overlap_chars = overlap * 2

        chunks = []
        start = 0

        while start < len(text):
            end = start + max_chars
            chunk = text[start:end]

            if chunk.strip():
                chunks.append(chunk.strip())

            start = end - overlap_chars
            if start < 0:
                start = 0

        return chunks

    def add_documents(self, texts: dict, embedding_model) -> int:
        """
        添加新文档到向量库

        Args:
            texts: {文件名: 文本内容} 的字典
            embedding_model: embedding 模型

        Returns:
            添加的文档数量
        """
        added_count = 0
        new_chunks = []
        new_vectors = []

        for filename, text in tqdm(texts.items(), desc="处理文档"):
            # 分块
            chunks = self.chunk_text(
                text,
                max_tokens=config.MAX_TOKEN_LEN,
                overlap=config.COVER_CONTENT,
            )

            for chunk in chunks:
                # 去重检查
                chunk_hash = hash(chunk)
                if chunk_hash in self.doc_hashes:
                    continue

                # 添加文件名前缀
                chunk_with_source = f"[来源: {filename}]\n{chunk}"
                new_chunks.append(chunk_with_source)
                self.doc_hashes.add(chunk_hash)

        if not new_chunks:
            print("⚠️ 所有文档已存在，无需添加")
            return 0

        print(f"📝 正在为 {len(new_chunks)} 个新文档块生成向量...")

        # 批量生成向量
        for chunk in tqdm(new_chunks, desc="生成向量"):
            try:
                vector = embedding_model.get_embedding(chunk)
                new_vectors.append(vector)
            except Exception as e:
                print(f"⚠️ 向量生成失败: {e}")
                continue

        # 更新数据
        self.documents.extend(new_chunks)
        self.vectors.extend(new_vectors)
        added_count = len(new_vectors)

        print(f"✅ 成功添加 {added_count} 个文档块")
        return added_count

    def save(self):
        """保存更新后的向量库"""
        try:
            with open(self.vectors_path, "w", encoding="utf-8") as f:
                json.dump(self.vectors, f, ensure_ascii=False)
            print(f"✅ 向量已保存: {self.vectors_path}")

            with open(self.document_path, "w", encoding="utf-8") as f:
                json.dump(self.documents, f, ensure_ascii=False)
            print(f"✅ 文档已保存: {self.document_path}")

        except Exception as e:
            print(f"❌ 保存失败: {e}")

    def stats(self):
        """打印统计信息"""
        print(f"\n📊 向量库统计:")
        print(f"   - 文档块数: {len(self.documents)}")
        print(f"   - 向量数: {len(self.vectors)}")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="PyMuPDF 文本提取并增量更新向量库")
    parser.add_argument("input_dir", help="输入目录（包含 PDF 文件）")
    parser.add_argument(
        "--vectors",
        default=None,
        help="向量文件路径（默认使用最新备份）",
    )
    parser.add_argument(
        "--documents",
        default=None,
        help="文档文件路径（默认使用最新备份）",
    )

    args = parser.parse_args()

    # 查找最新备份
    storage_dir = os.path.join(base_dir, "storage")

    if args.vectors is None:
        # 找最新的备份文件
        backup_files = [
            f for f in os.listdir(storage_dir) if f.startswith("vectors_backup_")
        ]
        if backup_files:
            backup_files.sort(reverse=True)
            args.vectors = os.path.join(storage_dir, backup_files[0])
        else:
            args.vectors = os.path.join(storage_dir, "vectors.json")

    if args.documents is None:
        backup_files = [
            f for f in os.listdir(storage_dir) if f.startswith("document_backup_")
        ]
        if backup_files:
            backup_files.sort(reverse=True)
            args.documents = os.path.join(storage_dir, backup_files[0])
        else:
            args.documents = os.path.join(storage_dir, "document.json")

    print(f"📂 输入目录: {args.input_dir}")
    print(f"📂 向量文件: {args.vectors}")
    print(f"📂 文档文件: {args.documents}")

    # 1. 提取文本
    extractor = PyMuPDFExtractor()
    texts = extractor.extract_from_directory(args.input_dir)

    if not texts:
        print("❌ 没有提取到任何文本")
        return

    # 2. 加载 embedding 模型
    print("\n🔧 加载 Embedding 模型...")
    from Embeddings import LocalEmbedding

    embedding_model = LocalEmbedding()

    # 3. 增量更新向量库
    updater = IncrementalVectorUpdater(args.vectors, args.documents)
    added = updater.add_documents(texts, embedding_model)

    if added > 0:
        updater.save()

    updater.stats()

    print("\n✅ 完成!")


if __name__ == "__main__":
    main()
