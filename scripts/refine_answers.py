#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   refine_answers.py
@Time    :   2025/11/28
@Desc    :   答案精炼脚本 - 使用大模型对答案进行修正
             删除引用标记、干扰性提示词，使答案更简洁直接
"""

import os
import sys
import json
import time
from tqdm import tqdm

# 添加路径
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
utils_dir = os.path.join(base_dir, "utils")
kasik_dir = os.path.join(base_dir, "kasik")

if utils_dir not in sys.path:
    sys.path.insert(0, utils_dir)
if kasik_dir not in sys.path:
    sys.path.insert(0, kasik_dir)

from LLM import OpenAIChat

# 精炼提示词模板
REFINE_PROMPT = """你是一名专业的答案修正专家，负责对文本进行精炼和优化。请严格按照以下要求处理我提供的文本：

核心任务：
删除原文中所有不重要的引用标记和干扰性提示词，例如"（文档片段X）"、"根据以上分析"、"综上所述"等。你的唯一目标是使答案本身更加流畅、直接、可读，而不是修改答案的实质内容。

必须严格遵守的规则：
1. 绝对保留原意：必须确保修正后的文本与原文的核心意思、事实陈述和逻辑完全一致。
2. 严禁修改数值：所有数字、百分比、日期、统计数据等数值信息必须原封不动地保留，一个字都不能改。
3. 保留核心结构：如果原文是列表，修正后也应是列表；如果原文是段落，则保持其段落结构。只删除指定的干扰信息，不改变整体行文格式。
4. 优化范围：你的工作仅限于删除指定的干扰信息。除非是为了连接因删除而断裂的句子，否则不应添加新内容或重写句子。

操作流程：
1. 仔细阅读全文，识别出所有类似"（文档片段X）"的非实质性参考信息。
2. 将这些识别出的部分直接删除，不留痕迹。
3. 检查删除后的文本是否通顺，必要时进行最小幅度的措辞调整以保证语句连贯。
4. 输出最终的精炼版本。

请直接输出精炼后的答案，不要添加任何解释或说明。

原始答案：
{answer}

精炼后的答案："""


def refine_answer(llm_client, answer: str, max_retries: int = 3) -> str:
    """
    使用LLM精炼单个答案
    
    Args:
        llm_client: LLM客户端
        answer: 原始答案
        max_retries: 最大重试次数
        
    Returns:
        精炼后的答案
    """
    if not answer or not answer.strip():
        return answer
    
    prompt = REFINE_PROMPT.format(answer=answer)
    
    for attempt in range(max_retries):
        try:
            refined = llm_client.chat(prompt, [], "", use_template=False)
            if refined and refined.strip():
                return refined.strip()
        except Exception as e:
            print(f"⚠️ 第{attempt + 1}次尝试失败: {e}")
            if attempt < max_retries - 1:
                time.sleep(2)
    
    # 所有重试都失败，返回原始答案
    print(f"⚠️ 精炼失败，保留原始答案")
    return answer


def process_answers_file(input_file: str, output_file: str, delay: float = 0.5):
    """
    处理答案文件
    
    Args:
        input_file: 输入文件路径
        output_file: 输出文件路径
        delay: 每次API调用间隔（秒）
    """
    print(f"📂 读取输入文件: {input_file}")
    
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    items = data.get('items', [])
    print(f"📊 共有 {len(items)} 个问答项")
    
    # 初始化LLM客户端
    print("🔧 初始化LLM客户端...")
    llm_client = OpenAIChat()
    
    # 处理每个答案
    refined_items = []
    
    for i, item in enumerate(tqdm(items, desc="精炼答案")):
        question = item.get('question', '')
        original_answer = item.get('answer', '')
        
        print(f"\n{'='*60}")
        print(f"问题 {i+1}/{len(items)}: {question[:50]}...")
        print(f"原始答案: {original_answer[:100]}...")
        
        # 精炼答案
        refined_answer = refine_answer(llm_client, original_answer)
        
        print(f"精炼答案: {refined_answer[:100]}...")
        
        # 创建新的item（保留原始结构，只替换answer）
        new_item = {
            'question': question,
            'answer': refined_answer
        }
        
        # 如果原始item包含其他字段，也保留
        if 'retrieved_contexts' in item:
            new_item['retrieved_contexts'] = item['retrieved_contexts']
        
        refined_items.append(new_item)
        
        # 延迟避免API限流
        time.sleep(delay)
    
    # 保存结果
    output_data = {'items': refined_items}
    
    print(f"\n💾 保存到: {output_file}")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)
    
    print(f"✅ 完成！共处理 {len(refined_items)} 个答案")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="答案精炼脚本")
    parser.add_argument(
        '--input', '-i',
        default=os.path.join(base_dir, 'result', '803_副本.json'),
        help='输入文件路径'
    )
    parser.add_argument(
        '--output', '-o',
        default=os.path.join(base_dir, 'result', 'answer_803.json'),
        help='输出文件路径'
    )
    parser.add_argument(
        '--delay', '-d',
        type=float,
        default=0.5,
        help='API调用间隔（秒）'
    )
    
    args = parser.parse_args()
    
    process_answers_file(args.input, args.output, args.delay)


if __name__ == "__main__":
    main()

