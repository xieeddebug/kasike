#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
处理 uic_work_programme_2023-2025.pdf
分别进行OCR和文字提取，然后添加到向量库
"""

import os
import sys
import json
import time
from datetime import datetime

# 添加项目路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(project_root, "utils"))
sys.path.insert(0, os.path.join(project_root, "kasik"))

from utils import PDFProcessor, TextSplitter
from utils_pymupdf import PyMuPDFExtractor, IncrementalVectorUpdater
from Embeddings import LocalEmbedding
from config import config


def main():
    # 目标文件
    pdf_path = os.path.join(
        project_root, "AI_database/行业报告/uic_work_programme_2023-2025.pdf"
    )
    filename = os.path.basename(pdf_path)

    print("=" * 80)
    print(f"📄 处理文件: {filename}")
    print("=" * 80)

    if not os.path.exists(pdf_path):
        print(f"❌ 文件不存在: {pdf_path}")
        return

    # 获取文件信息
    file_size = os.path.getsize(pdf_path) / (1024 * 1024)  # MB
    print(f"📦 文件大小: {file_size:.2f} MB")

    # 获取页数
    page_count = PDFProcessor._get_pdf_page_count(pdf_path)
    print(f"📑 总页数: {page_count}")
    print("=" * 80)

    # ========== 1. PyMuPDF 文字提取 ==========
    print("\n🔤 【步骤1】使用 PyMuPDF 进行文字提取...")
    start_time = time.time()

    extractor = PyMuPDFExtractor()
    text_pymupdf = extractor.extract_text_from_pdf(pdf_path)
    pymupdf_time = time.time() - start_time

    print(f"   ⏱️  耗时: {pymupdf_time:.1f} 秒")
    print(f"   📝 提取字符数: {len(text_pymupdf)}")

    # ========== 2. OCR 处理 ==========
    print("\n📷 【步骤2】使用 Tesseract OCR 进行识别...")
    start_time = time.time()

    try:
        # 使用OCR提取文本（英文文档用 eng，混合用 chi_sim+eng）
        text_ocr = PDFProcessor.read_pdf_ocr(pdf_path, lang="eng", dpi=150)
        ocr_time = time.time() - start_time

        print(f"   ⏱️  耗时: {ocr_time:.1f} 秒")
        print(f"   📝 提取字符数: {len(text_ocr)}")
    except Exception as e:
        print(f"   ⚠️ OCR处理失败: {e}")
        text_ocr = ""
        ocr_time = 0

    # ========== 3. 比较和合并结果 ==========
    print("\n📊 【步骤3】比较提取结果...")
    print(f"   PyMuPDF 字符数: {len(text_pymupdf)}")
    print(f"   OCR 字符数: {len(text_ocr)}")

    # 选择更好的结果，或者合并
    # 如果PyMuPDF提取的内容很少（可能是扫描版PDF），则使用OCR结果
    # 否则两者都保留
    texts_to_add = {}

    if len(text_pymupdf) > 1000:
        # PyMuPDF提取成功，添加到结果
        texts_to_add[f"{filename}_文字提取"] = text_pymupdf
        print(f"   ✅ 使用 PyMuPDF 文字提取结果")

    if len(text_ocr) > 1000:
        # OCR提取成功
        # 如果OCR结果比PyMuPDF多很多内容（说明有些内容PyMuPDF提取不到）
        if len(text_ocr) > len(text_pymupdf) * 1.2:
            texts_to_add[f"{filename}_OCR"] = text_ocr
            print(
                f"   ✅ 使用 OCR 结果（比文字提取多 {(len(text_ocr)/max(len(text_pymupdf),1)-1)*100:.0f}% 内容）"
            )
        elif len(text_pymupdf) < 1000:
            # PyMuPDF失败时使用OCR
            texts_to_add[f"{filename}_OCR"] = text_ocr
            print(f"   ✅ 使用 OCR 结果（PyMuPDF提取内容过少）")

    if not texts_to_add:
        # 如果都没有有效内容，尝试用两者合并
        combined_text = text_pymupdf + "\n\n" + text_ocr
        if len(combined_text) > 500:
            texts_to_add[f"{filename}"] = combined_text
            print(f"   ⚠️ 内容较少，合并两种提取结果")
        else:
            print(f"   ❌ 无法提取有效内容")
            return

    # ========== 4. 保存提取结果到临时文件 ==========
    output_dir = os.path.join(project_root, "tmp")
    os.makedirs(output_dir, exist_ok=True)

    for key, text in texts_to_add.items():
        output_file = os.path.join(output_dir, f"{key.replace('.pdf', '')}.txt")
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"   💾 已保存: {output_file}")

    # ========== 5. 添加到向量库 ==========
    print("\n🔧 【步骤4】加载 Embedding 模型...")
    embedding_model = LocalEmbedding()

    print("\n📚 【步骤5】更新向量库...")

    # 找最新的备份文件
    storage_dir = os.path.join(project_root, "storage")

    # 向量文件
    backup_files = [
        f for f in os.listdir(storage_dir) if f.startswith("vectors_backup_")
    ]
    if backup_files:
        backup_files.sort(reverse=True)
        vectors_path = os.path.join(storage_dir, backup_files[0])
    else:
        vectors_path = os.path.join(storage_dir, "vectors.json")

    # 文档文件
    backup_files = [
        f for f in os.listdir(storage_dir) if f.startswith("document_backup_")
    ]
    if backup_files:
        backup_files.sort(reverse=True)
        document_path = os.path.join(storage_dir, backup_files[0])
    else:
        document_path = os.path.join(storage_dir, "document.json")

    print(f"   📂 向量文件: {vectors_path}")
    print(f"   📂 文档文件: {document_path}")

    # 创建更新器
    updater = IncrementalVectorUpdater(vectors_path, document_path)

    # 添加文档
    added = updater.add_documents(texts_to_add, embedding_model)

    if added > 0:
        # 保存到新的备份文件
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        new_vectors_path = os.path.join(storage_dir, f"vectors_backup_{timestamp}.json")
        new_document_path = os.path.join(
            storage_dir, f"document_backup_{timestamp}.json"
        )

        updater.vectors_path = new_vectors_path
        updater.document_path = new_document_path
        updater.save()

    # 显示统计
    updater.stats()

    print("\n" + "=" * 80)
    print("✅ 处理完成！")
    print("=" * 80)
    print(f"📊 统计:")
    print(f"   - PyMuPDF 耗时: {pymupdf_time:.1f} 秒")
    if ocr_time > 0:
        print(f"   - OCR 耗时: {ocr_time:.1f} 秒")
    print(f"   - 新增文档块: {added} 个")


if __name__ == "__main__":
    main()
