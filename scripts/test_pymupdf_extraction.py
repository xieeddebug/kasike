#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试 PyMuPDF 对特定 PDF 的文本提取能力
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

try:
    import fitz  # PyMuPDF
except ImportError:
    print("❌ PyMuPDF 未安装，请运行: pip install pymupdf")
    sys.exit(1)


def extract_text_with_pymupdf(pdf_path: str, output_log: str):
    """
    使用 PyMuPDF 提取 PDF 文本并保存到日志文件

    Args:
        pdf_path: PDF 文件路径
        output_log: 输出日志文件路径
    """
    print(f"📄 正在处理: {pdf_path}")
    print(f"📝 日志输出: {output_log}")

    try:
        # 打开 PDF
        doc = fitz.open(pdf_path)
        total_pages = len(doc)
        print(f"📊 总页数: {total_pages}")

        # 打开日志文件
        with open(output_log, "w", encoding="utf-8") as log_file:
            log_file.write(f"=== PyMuPDF 文本提取测试 ===\n")
            log_file.write(f"文件: {pdf_path}\n")
            log_file.write(f"总页数: {total_pages}\n")
            log_file.write(f"=" * 80 + "\n\n")

            total_chars = 0
            empty_pages = 0

            # 逐页提取
            for page_num in range(total_pages):
                page = doc[page_num]
                text = page.get_text()

                log_file.write(f"\n{'='*80}\n")
                log_file.write(f"第 {page_num + 1} 页 (共 {total_pages} 页)\n")
                log_file.write(f"{'='*80}\n")

                if text.strip():
                    log_file.write(text)
                    log_file.write(f"\n\n[页面字符数: {len(text)}]\n")
                    total_chars += len(text)
                else:
                    log_file.write("[此页无文本内容或为图片]\n")
                    empty_pages += 1

                # 进度提示
                if (page_num + 1) % 10 == 0:
                    print(f"   处理进度: {page_num + 1}/{total_pages} 页")

            # 写入统计信息
            log_file.write(f"\n\n{'='*80}\n")
            log_file.write(f"=== 提取统计 ===\n")
            log_file.write(f"{'='*80}\n")
            log_file.write(f"总页数: {total_pages}\n")
            log_file.write(f"空白页数: {empty_pages}\n")
            log_file.write(f"有效页数: {total_pages - empty_pages}\n")
            log_file.write(f"总字符数: {total_chars:,}\n")
            log_file.write(
                f"平均每页字符数: {total_chars / total_pages if total_pages > 0 else 0:.1f}\n"
            )

        doc.close()

        print(f"\n✅ 提取完成！")
        print(f"📊 统计信息:")
        print(f"   - 总页数: {total_pages}")
        print(f"   - 空白页数: {empty_pages}")
        print(f"   - 有效页数: {total_pages - empty_pages}")
        print(f"   - 总字符数: {total_chars:,}")
        print(
            f"   - 平均每页字符数: {total_chars / total_pages if total_pages > 0 else 0:.1f}"
        )
        print(f"\n📝 详细日志已保存到: {output_log}")

    except Exception as e:
        error_msg = f"❌ 提取失败: {str(e)}"
        print(error_msg)
        with open(output_log, "w", encoding="utf-8") as log_file:
            log_file.write(error_msg + "\n")
        raise


if __name__ == "__main__":
    # 目标 PDF 文件
    pdf_path = (
        "/Users/a11/Desktop/比赛/喀斯特/AI_database/行业报告/era spd 2025-2027.pdf"
    )

    # 输出日志文件
    output_log = "/Users/a11/Desktop/比赛/喀斯特/log/pymupdf_extraction_test.log"

    # 执行提取
    extract_text_with_pymupdf(pdf_path, output_log)
