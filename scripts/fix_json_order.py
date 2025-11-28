#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
调整JSON文件中的字段顺序
将 answer 放在正确位置：question -> answer (不保留 retrieved_contexts)
或者: question -> retrieved_contexts -> answer
"""

import json
import argparse
from pathlib import Path


def fix_json_order(input_file: str, output_file: str, keep_contexts: bool = False):
    """
    调整JSON文件中每个item的字段顺序
    
    Args:
        input_file: 输入文件路径
        output_file: 输出文件路径
        keep_contexts: 是否保留 retrieved_contexts
    """
    # 读取文件
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # 获取items
    items = data.get('items', data) if isinstance(data, dict) else data
    
    # 调整每个item的字段顺序
    fixed_items = []
    for item in items:
        if keep_contexts:
            # 顺序: question -> retrieved_contexts -> answer
            fixed_item = {
                "question": item.get("question", ""),
                "retrieved_contexts": item.get("retrieved_contexts", []),
                "answer": item.get("answer", "")
            }
        else:
            # 只保留 question 和 answer
            fixed_item = {
                "question": item.get("question", ""),
                "answer": item.get("answer", "")
            }
        fixed_items.append(fixed_item)
    
    # 构建输出数据
    if isinstance(data, dict) and 'items' in data:
        output_data = {"items": fixed_items}
    else:
        output_data = fixed_items
    
    # 写入文件
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)
    
    print(f"✅ 完成！已调整 {len(fixed_items)} 个问答项的字段顺序")
    print(f"📄 输出文件: {output_file}")
    
    if keep_contexts:
        print(f"📋 字段顺序: question -> retrieved_contexts -> answer")
    else:
        print(f"📋 字段顺序: question -> answer (移除了 retrieved_contexts)")


def main():
    parser = argparse.ArgumentParser(description='调整JSON文件中的字段顺序')
    parser.add_argument('-i', '--input', 
                        default='result/answer_803.json',
                        help='输入文件路径')
    parser.add_argument('-o', '--output', 
                        default='result/answer_803_fixed.json',
                        help='输出文件路径')
    parser.add_argument('--keep-contexts', 
                        action='store_true',
                        help='是否保留 retrieved_contexts 字段')
    
    args = parser.parse_args()
    
    # 获取项目根目录
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    
    # 构建完整路径
    input_path = project_root / args.input
    output_path = project_root / args.output
    
    if not input_path.exists():
        print(f"❌ 错误: 输入文件不存在: {input_path}")
        return
    
    fix_json_order(str(input_path), str(output_path), args.keep_contexts)


if __name__ == "__main__":
    main()

