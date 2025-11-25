#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
将answers文件转换为符合示例模板格式的输出
"""

import json
import sys
from pathlib import Path


def convert_to_template(input_file: str, output_file: str = None):
    """
    转换答案文件为模板格式
    
    Args:
        input_file: 输入的答案文件路径
        output_file: 输出文件路径（可选），默认为 result/template_format.json
    """
    # 读取输入文件
    print(f"📖 正在读取文件: {input_file}")
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # 转换格式
    template_data = {
        "items": []
    }
    
    for item in data.get("items", []):
        # 只保留必要的字段
        template_item = {
            "question": item.get("question", ""),
            "retrieved_contexts": item.get("retrieved_contexts", []),
            "answer": item.get("answer", "")
        }
        template_data["items"].append(template_item)
    
    # 确定输出文件路径
    if output_file is None:
        output_file = "result/template_format.json"
    
    # 写入输出文件
    print(f"💾 正在保存到: {output_file}")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(template_data, f, ensure_ascii=False, indent=2)
    
    print(f"✅ 转换完成！")
    print(f"   - 问题数量: {len(template_data['items'])}")
    print(f"   - 输出文件: {output_file}")
    
    # 显示统计信息
    total_contexts = sum(len(item["retrieved_contexts"]) for item in template_data["items"])
    avg_contexts = total_contexts / len(template_data["items"]) if template_data["items"] else 0
    
    print(f"\n📊 统计信息:")
    print(f"   - 总召回片段数: {total_contexts}")
    print(f"   - 平均每题召回片段: {avg_contexts:.1f}")


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("❌ 用法: python convert_to_template.py <输入文件> [输出文件]")
        print("\n示例:")
        print("  python convert_to_template.py result/answers_20251121_173627.json")
        print("  python convert_to_template.py result/answers_20251121_173627.json result/my_output.json")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None
    
    # 检查输入文件是否存在
    if not Path(input_file).exists():
        print(f"❌ 错误: 输入文件不存在: {input_file}")
        sys.exit(1)
    
    # 执行转换
    try:
        convert_to_template(input_file, output_file)
    except Exception as e:
        print(f"❌ 转换失败: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

