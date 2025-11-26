#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
OCR处理 era spd 2025-2027.pdf 文件
"""

import os
import sys
import time

# 添加项目路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(project_root, "utils"))

from utils_v3 import PDFProcessor, TextSplitter

def main():
    # 目标文件
    pdf_path = os.path.join(
        project_root, 
        "AI_database/行业报告/era spd 2025-2027.pdf"
    )
    
    # 输出目录
    output_dir = os.path.join(project_root, "result")
    os.makedirs(output_dir, exist_ok=True)
    
    print("=" * 80)
    print("🔍 OCR处理: era spd 2025-2027.pdf")
    print("=" * 80)
    
    if not os.path.exists(pdf_path):
        print(f"❌ 文件不存在: {pdf_path}")
        return
    
    # 获取文件信息
    file_size = os.path.getsize(pdf_path) / (1024 * 1024)  # MB
    print(f"📄 文件路径: {pdf_path}")
    print(f"📦 文件大小: {file_size:.2f} MB")
    
    # 获取页数
    page_count = PDFProcessor._get_pdf_page_count(pdf_path)
    print(f"📑 总页数: {page_count}")
    print("=" * 80)
    
    # 开始OCR处理
    print("\n🚀 开始OCR处理（无超时限制）...\n")
    start_time = time.time()
    
    try:
        # 使用OCR提取文本
        text = PDFProcessor.read_pdf_ocr(pdf_path, lang="eng", dpi=150)
        
        elapsed = time.time() - start_time
        
        print("\n" + "=" * 80)
        print("✅ OCR处理完成！")
        print("=" * 80)
        print(f"⏱️  总耗时: {elapsed:.1f} 秒 ({elapsed/60:.1f} 分钟)")
        print(f"📝 提取字符数: {len(text)}")
        
        # 保存原始文本
        output_file = os.path.join(output_dir, "era_spd_2025-2027_ocr.txt")
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"💾 原始文本已保存: {output_file}")
        
        # 分块
        chunks = TextSplitter.get_chunk(text, max_token_len=600, cover_content=150)
        print(f"📦 分块数量: {len(chunks)}")
        
        # 保存分块结果
        chunks_file = os.path.join(output_dir, "era_spd_2025-2027_chunks.txt")
        with open(chunks_file, "w", encoding="utf-8") as f:
            for i, chunk in enumerate(chunks, 1):
                f.write(f"\n{'='*60}\n")
                f.write(f"[Chunk {i}/{len(chunks)}]\n")
                f.write(f"{'='*60}\n")
                f.write(chunk)
                f.write("\n")
        print(f"💾 分块结果已保存: {chunks_file}")
        
        # 显示前几个块的预览
        print("\n" + "=" * 80)
        print("📖 前3个块预览:")
        print("=" * 80)
        for i, chunk in enumerate(chunks[:3], 1):
            print(f"\n--- Chunk {i} (长度: {len(chunk)} 字符) ---")
            print(chunk[:500] + "..." if len(chunk) > 500 else chunk)
        
    except Exception as e:
        print(f"\n❌ OCR处理失败: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()

