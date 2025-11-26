#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
列出数据库中所有PDF文件的读取序号和对应页数
"""

import os
import sys
from datetime import datetime
from tqdm import tqdm

# 添加项目根目录到路径
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, base_dir)
sys.path.insert(0, os.path.join(base_dir, "utils"))

from utils import ReadFiles, PDFProcessor


def get_pdf_page_count(file_path: str) -> int:
    """
    获取PDF文件页数

    Args:
        file_path: PDF文件路径

    Returns:
        int: PDF页数，失败返回0
    """
    return PDFProcessor._get_pdf_page_count(file_path)


def list_pdf_pages(data_path: str, output_file: str = None):
    """
    列出指定目录下所有PDF文件的序号和页数

    Args:
        data_path: 数据目录路径
        output_file: 输出文件路径（可选）
    """
    print("=" * 80)
    print("📋 PDF文件页数统计工具")
    print("=" * 80)
    print(f"\n📁 扫描目录: {data_path}")

    if not os.path.exists(data_path):
        print(f"❌ 目录不存在: {data_path}")
        return

    # 使用ReadFiles类获取文件列表
    reader = ReadFiles(data_path)
    all_files = reader.file_list

    # 筛选出PDF文件
    pdf_files = [f for f in all_files if f.lower().endswith(".pdf")]

    print(f"✅ 找到 {len(pdf_files)} 个PDF文件")
    print(f"📊 正在获取页数信息...\n")

    # 准备输出内容
    lines = []
    lines.append("=" * 80)
    lines.append(
        f"PDF文件页数统计 - 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    lines.append(f"扫描目录: {data_path}")
    lines.append(f"文件总数: {len(pdf_files)}")
    lines.append("=" * 80)
    lines.append("")
    lines.append(f"{'序号':<6} {'页数':<8} {'文件大小':<12} {'文件名':<60}")
    lines.append("-" * 80)

    # 统计信息
    total_pages = 0
    total_size = 0
    failed_files = []

    # 按目录分组统计
    pdf_by_dir = {}
    for pdf_path in pdf_files:
        dir_path = os.path.dirname(pdf_path)
        rel_dir = os.path.relpath(dir_path, data_path)
        if rel_dir not in pdf_by_dir:
            pdf_by_dir[rel_dir] = []
        pdf_by_dir[rel_dir].append(pdf_path)

    # 按目录排序处理
    all_pdf_list = []
    for dir_path in sorted(pdf_by_dir.keys()):
        for pdf_path in sorted(pdf_by_dir[dir_path]):
            all_pdf_list.append((dir_path, pdf_path))

    # 获取每个PDF的页数
    pdf_info_list = []
    for idx, (dir_path, pdf_path) in enumerate(tqdm(all_pdf_list, desc="读取页数"), 1):
        try:
            page_count = get_pdf_page_count(pdf_path)
            file_size = os.path.getsize(pdf_path) / 1024  # KB
            filename = os.path.basename(pdf_path)

            pdf_info_list.append(
                {
                    "index": idx,
                    "page_count": page_count,
                    "file_size": file_size,
                    "filename": filename,
                    "dir_path": dir_path,
                    "full_path": pdf_path,
                }
            )

            total_pages += page_count
            total_size += file_size

            if page_count == 0:
                failed_files.append(pdf_path)

        except Exception as e:
            print(f"\n⚠️  读取 {os.path.basename(pdf_path)} 失败: {str(e)}")
            failed_files.append(pdf_path)
            pdf_info_list.append(
                {
                    "index": idx,
                    "page_count": 0,
                    "file_size": (
                        os.path.getsize(pdf_path) / 1024
                        if os.path.exists(pdf_path)
                        else 0
                    ),
                    "filename": os.path.basename(pdf_path),
                    "dir_path": dir_path,
                    "full_path": pdf_path,
                }
            )

    # 输出详细信息
    for info in pdf_info_list:
        lines.append(
            f"{info['index']:<6} {info['page_count']:<8} {info['file_size']:>10.1f} KB  {info['filename']:<60}"
        )

    # 按目录分组输出（可选）
    lines.append("\n" + "=" * 80)
    lines.append("按目录分组统计:")
    lines.append("=" * 80)

    dir_stats = {}
    for info in pdf_info_list:
        dir_path = info["dir_path"]
        if dir_path not in dir_stats:
            dir_stats[dir_path] = {"count": 0, "pages": 0, "size": 0}
        dir_stats[dir_path]["count"] += 1
        dir_stats[dir_path]["pages"] += info["page_count"]
        dir_stats[dir_path]["size"] += info["file_size"]

    for dir_path in sorted(dir_stats.keys()):
        stats = dir_stats[dir_path]
        lines.append(
            f"📂 {dir_path:<50} {stats['count']:>3} 个文件, {stats['pages']:>5} 页, {stats['size']:>10.1f} KB"
        )

    # 输出统计摘要
    lines.append("\n" + "=" * 80)
    lines.append("统计摘要:")
    lines.append("=" * 80)
    lines.append(f"总文件数: {len(pdf_files)}")
    lines.append(f"总页数: {total_pages:,}")
    lines.append(f"总大小: {total_size / 1024:.2f} MB ({total_size:.1f} KB)")
    if len(pdf_files) > 0:
        lines.append(f"平均页数: {total_pages / len(pdf_files):.1f} 页/文件")
        lines.append(f"平均大小: {total_size / len(pdf_files):.1f} KB/文件")

    if failed_files:
        lines.append(f"\n⚠️  读取失败的文件数: {len(failed_files)}")
        for failed_file in failed_files:
            lines.append(f"   - {os.path.basename(failed_file)}")

    lines.append("=" * 80)

    # 打印到控制台
    for line in lines:
        print(line)

    # 保存到文件
    if output_file is None:
        output_file = os.path.join(
            base_dir,
            "scripts",
            f"pdf_pages_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
        )

    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\n💾 列表已保存到: {output_file}")

    # 返回统计信息
    return {
        "total": len(pdf_files),
        "total_pages": total_pages,
        "total_size": total_size,
        "failed_count": len(failed_files),
        "files": pdf_info_list,
    }


def list_pdf_pages_simple(data_path: str):
    """简单列表模式 - 仅显示序号、文件名和页数"""
    reader = ReadFiles(data_path)
    pdf_files = [f for f in reader.file_list if f.lower().endswith(".pdf")]

    print(f"\n找到 {len(pdf_files)} 个PDF文件:\n")
    print(f"{'序号':<6} {'页数':<8} {'文件名':<60}")
    print("-" * 80)

    total_pages = 0
    for idx, pdf_path in enumerate(tqdm(pdf_files, desc="读取页数"), 1):
        try:
            page_count = get_pdf_page_count(pdf_path)
            total_pages += page_count
            filename = os.path.basename(pdf_path)
            print(f"{idx:<6} {page_count:<8} {filename:<60}")
        except Exception as e:
            print(
                f"{idx:<6} {'失败':<8} {os.path.basename(pdf_path):<60} ({str(e)[:30]})"
            )

    print("-" * 80)
    print(f"总计: {len(pdf_files)} 个文件, {total_pages:,} 页")


def main():
    """主函数"""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "AI_database")

    print(
        """
🎯 PDF文件页数统计工具
====================

选择模式:
1. 详细列表（包含文件大小、按目录分组统计）
2. 简单列表（仅序号、页数、文件名）
3. 自定义目录

请输入选择 (1/2/3):
"""
    )

    choice = input().strip()

    if choice == "1":
        list_pdf_pages(data_dir)

    elif choice == "2":
        list_pdf_pages_simple(data_dir)

    elif choice == "3":
        custom_dir = input("请输入目录路径: ").strip()
        if os.path.exists(custom_dir):
            list_pdf_pages(custom_dir)
        else:
            print(f"❌ 目录不存在: {custom_dir}")

    else:
        print("❌ 无效选择，使用默认详细模式")
        list_pdf_pages(data_dir)


if __name__ == "__main__":
    # 如果有命令行参数，直接使用
    if len(sys.argv) > 1:
        data_path = sys.argv[1]
        output_file = sys.argv[2] if len(sys.argv) > 2 else None
        list_pdf_pages(data_path, output_file)
    else:
        main()
