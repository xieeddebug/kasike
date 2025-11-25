#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
列出数据库中所有PDF文件
"""

import os
import sys
from datetime import datetime

# 添加utils目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "utils"))

from utils import ReadFiles


def list_all_pdfs(data_path: str, output_file: str = None):
    """
    列出指定目录下的所有PDF文件

    Args:
        data_path: 数据目录路径
        output_file: 输出文件路径（可选）
    """
    print("=" * 80)
    print("📋 PDF文件列表工具")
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

    print(f"✅ 找到 {len(pdf_files)} 个PDF文件\n")

    # 准备输出内容
    lines = []
    lines.append("=" * 80)
    lines.append(
        f"PDF文件列表 - 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    lines.append(f"扫描目录: {data_path}")
    lines.append(f"文件总数: {len(pdf_files)}")
    lines.append("=" * 80)
    lines.append("")

    # 按目录分组
    pdf_by_dir = {}
    for pdf_path in pdf_files:
        dir_path = os.path.dirname(pdf_path)
        rel_dir = os.path.relpath(dir_path, data_path)

        if rel_dir not in pdf_by_dir:
            pdf_by_dir[rel_dir] = []
        pdf_by_dir[rel_dir].append(os.path.basename(pdf_path))

    # 按目录排序输出
    for dir_path in sorted(pdf_by_dir.keys()):
        lines.append(f"\n📂 {dir_path}")
        lines.append("-" * 80)

        for i, filename in enumerate(sorted(pdf_by_dir[dir_path]), 1):
            full_path = os.path.join(data_path, dir_path, filename)
            file_size = os.path.getsize(full_path) / 1024  # KB
            lines.append(f"  {i:3d}. {filename:<60} ({file_size:>8.1f} KB)")

        lines.append(f"  小计: {len(pdf_by_dir[dir_path])} 个文件")

    lines.append("\n" + "=" * 80)
    lines.append(f"总计: {len(pdf_files)} 个PDF文件")
    lines.append("=" * 80)

    # 打印到控制台
    for line in lines:
        print(line)

    # 保存到文件
    if output_file is None:
        output_file = f"pdf_list_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\n💾 列表已保存到: {output_file}")

    # 返回统计信息
    return {
        "total": len(pdf_files),
        "by_dir": {k: len(v) for k, v in pdf_by_dir.items()},
        "files": pdf_files,
    }


def list_pdfs_simple(data_path: str):
    """简单列表模式 - 仅显示文件名"""
    reader = ReadFiles(data_path)
    pdf_files = [f for f in reader.file_list if f.lower().endswith(".pdf")]

    print(f"\n找到 {len(pdf_files)} 个PDF文件:\n")
    for i, pdf_path in enumerate(pdf_files, 1):
        filename = os.path.basename(pdf_path)
        print(f"{i:3d}. {filename}")

    return pdf_files


def main():
    """主函数"""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base_dir, "AI_database")

    print(
        """
🎯 PDF文件列表工具
==================

选择模式:
1. 详细列表（按目录分组，包含文件大小）
2. 简单列表（仅文件名）
3. 自定义目录

请输入选择 (1/2/3):
"""
    )

    choice = input().strip()

    if choice == "1":
        list_all_pdfs(data_dir)

    elif choice == "2":
        list_pdfs_simple(data_dir)

    elif choice == "3":
        custom_dir = input("请输入目录路径: ").strip()
        if os.path.exists(custom_dir):
            list_all_pdfs(custom_dir)
        else:
            print(f"❌ 目录不存在: {custom_dir}")

    else:
        print("❌ 无效选择，使用默认详细模式")
        list_all_pdfs(data_dir)


if __name__ == "__main__":
    # 如果有命令行参数，直接使用
    if len(sys.argv) > 1:
        data_path = sys.argv[1]
        output_file = sys.argv[2] if len(sys.argv) > 2 else None
        list_all_pdfs(data_path, output_file)
    else:
        main()
