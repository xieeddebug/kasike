#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   answer_questions.py
@Time    :   2025/11/13
@Desc    :   回答初赛题目
"""

import sys
import os

# 添加utils目录到路径
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
utils_dir = os.path.join(base_dir, "utils")
if utils_dir not in sys.path:
    sys.path.insert(0, utils_dir)

from VectorBase import VectorStore
from utils import ReadFiles
from LLM import OpenAIChat
from Embeddings import LocalEmbedding  # 使用本地 embedding
import json
import tiktoken
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing
import re
import unicodedata

# 初赛题目
BASIC_QUESTIONS = [
    "2024年，株洲中车时代电气股份有限公司中标金额是多少？",
    "根据欧洲铁路局2025-2027年单一规划文件，机构注册系统迁移到知识图谱（knowledge graph）方法的目标进度在2025年底应达到多少百分比？",
    "在UIC的报告里，根据国际能源署的分析，铁路的市场份额需要增长多少才能在本十年内实现《巴黎协定》的目标？",
    '参照IEEE 1474.1的定义，附件D (Typical safe braking model)中对安全制动模型的描述，在"滑行时间(Coast time, C)"期间，列车被假定处于什么状态？',
    "在Manresa车站的事件调查报告中，列车78443被授权越过3023进站信号机后，何时（日期和时间）发生了列车95218最终启动了行驶，并最终导致两列车存在碰撞风险？",
]

MEDIUM_QUESTIONS = [
    "南京地铁S7号线的运营里程，在江苏省内已运营地铁长度中排第几？",
    "车辆外部移动实体的场景要素：根据GB/T 43267—2023（预期功能安全），在场景要素结构中，可移动实体的第2层要素和第3层要素分别是什么？（需完整列出第3层中所有实体类型）",
    "根据文档《2024_Communications-Based Train Control》，图5.11所示的网状控制回路结构，ATO子系统是如何实现自身的控制回路的？请阐述其如何获取输入（Messglieder），如何形成车辆轨迹（Fahrzeugtrajektorie），以及如何将轨迹作为目标值传递给列车的控制设备（Steuergerät）。",
]

ADVANCED_QUESTIONS = [
    "在CBTC互联互通规范体系中，关于列车启动、加速、巡航和制动的自动控制功能，其在《系统总体要求》中的分配归属于哪个子系统？并在《CBTC部分测试及验证》中体现在哪个功能的测试中，测试需求编号是什么？",
    "ERTMS/ETCS列车牵引系统数据定义演变：比较SUBSET-026 Baseline 3 (v3.4.0)和Baseline 4 (v4.0.0)版本中Validated Train Data (Packet 11)的内容定义：1）请指出该数据包中用于表示牵引系统标识的变量名称？2）当该变量不为零时，需要包含哪些额外的牵引数据变量？",
]


def clean_text_for_llm(text):
    """
    清理文本内容，防止特殊字符导致API错误

    Args:
        text (str): 原始文本

    Returns:
        str: 清理后的文本
    """
    if not text:
        return ""

    # 1. 处理unicode控制字符和零宽字符
    # 移除控制字符（除了空格类控制字符）
    cleaned_text = ''.join(
        char for char in text
        if unicodedata.category(char) not in ['Cc', 'Cf', 'Cs', 'Co', 'Cn',
                                            '​', '‌', '‍',
                                            '﻿', '‎', '‏']
    )

    # 2. 标准化unicode（转换不同的引号、破折号等）
    cleaned_text = (
        cleaned_text
        .replace('"', '"')  # 左双引号
        .replace('"', '"')  # 右双引号
        .replace(''', "'")   # 左单引号
        .replace(''', "'")   # 右单引号
        .replace('—', '-')    # em dash → dash
        .replace('–', '-')    # en dash → dash
        .replace('…', '...')  # 省略号
        .replace('═', '=')   # 双横线
        .replace('║', '|')   # 双竖线
        .replace('█', '#')   # 实心块
        .replace('•', '-')   # 项目符号
        .replace('→', '->')   # 箭头
        .replace('←', '<-')   # 箭头
        .replace('↑', '^')    # 上箭头
        .replace('↓', 'v')    # 下箭头
    )

    # 3. 移除不可打印的ANSI转义字符
    cleaned_text = re.sub(r'\x1b\[[0-9;]*[mK]', '', cleaned_text)  # ANSI转义序列
    cleaned_text = re.sub(r'\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f', '', cleaned_text)  # 其他控制字符

    # 4. 规范化空白字符（不要移除换行符，只移除多余空格）
    # 保留换行符用于分离不同的文档片段
    cleaned_text = re.sub(r'[ \t]+', ' ', cleaned_text)  # 多余空格和制表符
    cleaned_text = re.sub(r'[\r\x0c]', '', cleaned_text) # 回车和换页符
    cleaned_text = re.sub(r'\n\s*\n\s*\n+', '\n\n', cleaned_text)  # 多余的连续换行

    # 5. 清理PDF常见格式问题
    cleaned_text = re.sub(r'([a-z])([A-Z])', r'\1 \2', cleaned_text)  # 单词粘连
    cleaned_text = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', cleaned_text)  # 连字号分行

    # 6. 限制每行长度防止溢出
    lines = cleaned_text.split('\n')
    wrapped_lines = []
    for line in lines:
        # 如果单行太长，进行软换行（但尽量保持自然）
        if len(line) > 200:
            # 在标点或合理位置断行
            segments = []
            while len(line) > 160:
                # 查找最近的标点位置
                break_pos = -1
                for i in range(140, 160):
                    if i < len(line) and line[i] in [',', '.', ';', ':', ' ', ')', ']']:
                        break_pos = i + 1
                        break
                if break_pos == -1:
                    break_pos = 150  # 如果没找到，硬切断
                segments.append(line[:break_pos])
                line = line[break_pos:].lstrip()
            segments.append(line)
            wrapped_lines.extend(segments)
        else:
            wrapped_lines.append(line)

    cleaned_text = '\n'.join(wrapped_lines)

    # 7. 移除前后空白
    return cleaned_text.strip()


def load_or_build_vector_db(force_rebuild=False):
    """加载或构建向量数据库"""
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    storage_path = os.path.join(base_dir, "storage")

    if os.path.exists(f"{storage_path}/document.json") and not force_rebuild:
        print("📂 加载已有向量数据库...")
        vector = VectorStore()
        vector.load_vector(storage_path)
        print(f"✅ 加载完成，共 {len(vector.document)} 个文档块")
    else:
        print("📚 首次运行，正在构建向量数据库...")
        print("正在读取 AI_database 文件...")
        data_path = os.path.join(base_dir, "AI_database")
        docs = ReadFiles(data_path).get_content(max_token_len=600, cover_content=150)
        print(f"✅ 文档分块完成，共 {len(docs)} 个块")

        vector = VectorStore(docs)

        print("🔄 正在初始化 embedding 模型...")
        embedding = LocalEmbedding()  # 使用本地模型

        print("🔄 正在生成向量（这可能需要一些时间）...")
        vector.get_vector(EmbeddingModel=embedding)
        vector.persist(path=storage_path)
        print(f"✅ 向量数据库已保存到 {storage_path} 目录")

    return vector


def answer_question(
    question,
    vector,
    embedding,
    chat,
    k=10,
    question_type="基础",
    max_context_tokens=6000,
):
    """回答单个问题

    Args:
        max_context_tokens: 上下文最大token数，默认为6000（预留空间给prompt和输出）
    """
    print(f"\n{'='*80}")
    print(f"📝 【{question_type}题】{question}")
    print(f"{'='*80}")

    # 检索相关文档
    print(f"🔍 正在检索相关文档 (top-{k})...")
    contents = vector.query(question, EmbeddingModel=embedding, k=k)

    # 清理检索到的文档内容
    print(f"🔧 正在清理文档内容...")
    cleaned_contents = [clean_text_for_llm(content) for content in contents]

    # 合并检索结果
    combined_content = "\n\n---分隔符---\n\n".join(
        [f"文档片段{i+1}:\n{content}" for i, content in enumerate(cleaned_contents)]
    )

    # 计算token数量
    enc = tiktoken.get_encoding("cl100k_base")
    token_count = len(enc.encode(combined_content))
    char_count = len(combined_content)

    # 检查并截断过长的上下文
    if token_count > max_context_tokens:
        print(
            f"⚠️  上下文token数 ({token_count:,}) 超过限制 ({max_context_tokens:,})，正在自动截断..."
        )
        # 从前面开始保留，逐步添加直到接近上限
        truncated_contents = []
        current_tokens = 0
        separator_tokens = len(enc.encode("\n\n---分隔符---\n\n"))
        prefix_tokens = len(enc.encode("文档片段X:\n"))  # 估算前缀token数

        for i, content in enumerate(cleaned_contents):
            content_tokens = len(enc.encode(content))
            needed_tokens = (
                content_tokens
                + prefix_tokens
                + (separator_tokens if truncated_contents else 0)
            )

            if current_tokens + needed_tokens <= max_context_tokens:
                truncated_contents.append(content)
                current_tokens += needed_tokens
            else:
                # 如果当前片段加入会超限，尝试截断片段本身
                remaining_tokens = (
                    max_context_tokens
                    - current_tokens
                    - prefix_tokens
                    - (separator_tokens if truncated_contents else 0)
                )
                if remaining_tokens > 100:  # 至少保留100 tokens才有意义
                    # 截断内容
                    content_tokens_list = enc.encode(content)
                    truncated_tokens = content_tokens_list[:remaining_tokens]
                    truncated_text = enc.decode(truncated_tokens)
                    truncated_contents.append(truncated_text + "...[已截断]")
                    current_tokens = max_context_tokens
                break

        cleaned_contents = truncated_contents
        combined_content = "\n\n---分隔符---\n\n".join(
            [f"文档片段{i+1}:\n{content}" for i, content in enumerate(cleaned_contents)]
        )
        token_count = len(enc.encode(combined_content))
        print(f"✅ 已截断为 {len(cleaned_contents)} 个片段，当前token数: {token_count:,}")

    # 打印合并后的检索结果
    print(f"\n{'='*80}")
    print(f"📄 合并后的检索结果（传给大模型前）")
    print(f"{'='*80}")
    print(f"📊 统计信息：")
    print(f"   - 检索到 {len(cleaned_contents)} 个文档片段")
    print(f"   - 总字符数：{char_count:,}")
    print(f"   - 估算token数：{token_count:,}")
    print(f"   - Token上限：{max_context_tokens:,}")
    if token_count <= max_context_tokens:
        print(f"   - ✅ 未超过限制")
    else:
        print(f"   - ⚠️  已自动截断")
    print(f"\n📝 内容预览：")
    print(f"{'─'*80}")
    print(combined_content)
    print(f"{'─'*80}")

    # 优化的提示词
    enhanced_prompt = f"""你是一名铁路与轨道交通领域的专家。你的任务是基于**且仅基于**提供的文档资料来回答问题。

请严格遵守以下准则：

1.  **信息提取与整合**：
    *   如果答案明确存在于单个文档片段中，请直接、准确地引用关键信息。
    *   如果需要综合多个文档片段才能得出完整答案，请有条理地整合信息，确保逻辑连贯。

2.  **准确性保证**：
    *   对数值、日期、技术参数、百分比等精确信息，必须确保与原文完全一致。
    *   回答需基于事实，避免主观臆断或添加文档未提及的信息。



现在，请回答以下问题：

问题：{question}
"""

    # 计算实际传给模型的总token数（包括prompt模板）
    # LLM.py中会使用RAG_PROMPT_TEMPLATE，所以需要模拟计算
    from LLM import RAG_PROMPT_TEMPLATE

    full_message = RAG_PROMPT_TEMPLATE.format(
        question=enhanced_prompt, context=combined_content
    )
    total_tokens = len(enc.encode(full_message))

    # 如果总token数超过限制，进一步截断context
    if total_tokens > max_context_tokens:
        print(
            f"⚠️  总token数 ({total_tokens:,}) 超过限制 ({max_context_tokens:,})，正在进一步截断context..."
        )
        # 计算prompt部分的token数
        prompt_only = RAG_PROMPT_TEMPLATE.format(question=enhanced_prompt, context="")
        prompt_tokens = len(enc.encode(prompt_only))
        available_tokens = (
            max_context_tokens - prompt_tokens - 500
        )  # 留500 tokens作为缓冲

        if available_tokens > 0:
            # 从前面开始保留，逐步添加直到接近可用token数
            truncated_contents = []
            current_tokens = 0
            separator_tokens = len(enc.encode("\n\n---分隔符---\n\n"))
            prefix_tokens = len(enc.encode("文档片段X:\n"))

            for i, content in enumerate(contents):
                content_tokens = len(enc.encode(content))
                needed_tokens = (
                    content_tokens
                    + prefix_tokens
                    + (separator_tokens if truncated_contents else 0)
                )

                if current_tokens + needed_tokens <= available_tokens:
                    truncated_contents.append(content)
                    current_tokens += needed_tokens
                else:
                    # 如果当前片段加入会超限，尝试截断片段本身
                    remaining_tokens = (
                        available_tokens
                        - current_tokens
                        - prefix_tokens
                        - (separator_tokens if truncated_contents else 0)
                    )
                    if remaining_tokens > 100:
                        content_tokens_list = enc.encode(content)
                        truncated_tokens = content_tokens_list[:remaining_tokens]
                        truncated_text = enc.decode(truncated_tokens)
                        truncated_contents.append(truncated_text + "...[已截断]")
                        current_tokens = available_tokens
                    break

            cleaned_contents = truncated_contents
            combined_content = "\n\n---分隔符---\n\n".join(
                [f"文档片段{i+1}:\n{content}" for i, content in enumerate(cleaned_contents)]
            )
            # 重新计算总token数
            full_message = RAG_PROMPT_TEMPLATE.format(
                question=enhanced_prompt, context=combined_content
            )
            total_tokens = len(enc.encode(full_message))
            print(f"✅ 已截断为 {len(cleaned_contents)} 个片段，总token数: {total_tokens:,}")
        else:
            print(
                f"⚠️  Prompt本身已占用 {prompt_tokens:,} tokens，可用空间不足，将使用最小上下文"
            )
            # 如果prompt本身太大，至少保留第一个片段
            if cleaned_contents:
                combined_content = f"文档片段1:\n{cleaned_contents[0][:500]}...[已截断]"

    print(f"📊 实际传给模型的总token数: {total_tokens:,}")

    # 生成答案
    print("\n🤖 正在生成答案...")
    answer = None
    try:
        answer = chat.chat(enhanced_prompt, [], combined_content)
    except Exception as e:
        error_msg = str(e)[:200]
        print(f"\n❌ LLM 调用失败: {error_msg}")
        print("⚠️  尝试使用更短的上下文重新生成...")
        # 如果失败，尝试减少检索内容
        if len(cleaned_contents) > 1:
            # 使用更少的片段，并检查总token数
            for num_fragments in [3, 2, 1]:
                if len(cleaned_contents) >= num_fragments:
                    combined_content = "\n\n---分隔符---\n\n".join(
                        [
                            f"文档片段{i+1}:\n{content}"
                            for i, content in enumerate(cleaned_contents[:num_fragments])
                        ]
                    )
                    # 计算总token数
                    full_message = RAG_PROMPT_TEMPLATE.format(
                        question=enhanced_prompt, context=combined_content
                    )
                    total_tokens = len(enc.encode(full_message))

                    # 如果还是超过限制，继续减少
                    if total_tokens > max_context_tokens:
                        continue

                    # 重新计算统计信息
                    token_count = len(enc.encode(combined_content))
                    char_count = len(combined_content)
                    print(f"\n📄 缩减后的检索结果（仅保留前{num_fragments}个片段）")
                    print(f"   - 检索片段数：{num_fragments}")
                    print(f"   - 总字符数：{char_count:,}")
                    print(f"   - Context token数：{token_count:,}")
                    print(f"   - 总token数（含prompt）：{total_tokens:,}")
                    print(f"\n📝 内容预览：\n{'─'*80}\n{combined_content}\n{'─'*80}\n")
                    try:
                        answer = chat.chat(enhanced_prompt, [], combined_content)
                        if answer and answer.strip():  # 确保answer有内容
                            print("✅ 使用缩减上下文成功生成答案")
                            break  # 成功则跳出循环
                        else:
                            print(
                                f"⚠️  使用{num_fragments}个片段返回了空答案，继续尝试..."
                            )
                            answer = None  # 重置answer，继续尝试
                    except Exception as e2:
                        error_msg2 = str(e2)[:200]
                        print(f"\n❌ 使用{num_fragments}个片段也失败: {error_msg2}")
                        answer = None  # 重置answer，继续尝试
                        if num_fragments == 1:
                            # 最后一个尝试也失败了
                            answer = f"生成答案时出错: {error_msg2}"
                            break  # 最后一个尝试失败，跳出循环
            else:
                # 所有尝试都失败了
                if answer is None:
                    answer = f"生成答案时出错: {error_msg}"
        else:
            answer = f"生成答案时出错: {error_msg}"

    # 确保answer有值
    if answer is None:
        answer = "生成答案时出错: 未知错误"

    print(f"\n💡 答案：\n{answer}")
    print(f"\n{'='*80}\n")

    return {
        "question": question,
        "retrieved_contexts": cleaned_contents,
        "answer": answer,
        "question_type": question_type,
        "top_k": len(cleaned_contents),
    }


def main():
    

    # 加载或构建向量数据库
    vector = load_or_build_vector_db(force_rebuild=False)

    # 全局复用一个本地 embedding 模型
    print("\n🧠 正在加载本地 embedding 模型（仅加载一次，后续复用）...")
    embedding = LocalEmbedding()

    # 全局复用一个大模型客户端
    print("\n🤖 正在初始化对话模型（仅初始化一次，后续复用）...")
    chat = OpenAIChat(model="DeepSeek")

    # 从环境变量读取token上限，如果没有则使用默认值
    # 默认值：所有题目都设置为128000 tokens（128k）
    max_context_tokens_basic = int(os.getenv("MAX_CONTEXT_TOKENS_BASIC", "128000"))
    max_context_tokens_medium = int(os.getenv("MAX_CONTEXT_TOKENS_MEDIUM", "128000"))
    max_context_tokens_advanced = int(
        os.getenv("MAX_CONTEXT_TOKENS_ADVANCED", "128000")
    )

    print(
        f"📊 Token上限配置：基础题={max_context_tokens_basic}, 中级题={max_context_tokens_medium}, 高级题={max_context_tokens_advanced}"
    )

    answer_items = []
    stats = {"基础题": 0, "中级题": 0, "高级题": 0}

    # 基础题
    print("\n" + "=" * 80)
    print("开始回答基础题（单进程顺序执行，内存占用更可控）")
    print("=" * 80)
    for i, question in enumerate(BASIC_QUESTIONS, 1):
        result = answer_question(
            question,
            vector,
            embedding,
            chat,
            k=8,
            question_type=f"基础题{i}",
            max_context_tokens=max_context_tokens_basic,
        )
        answer_items.append(result)
        stats["基础题"] += 1

    # 中级题
    print("\n" + "=" * 80)
    print("开始回答中级题（单进程顺序执行）")
    print("=" * 80)
    for i, question in enumerate(MEDIUM_QUESTIONS, 1):
        result = answer_question(
            question,
            vector,
            embedding,
            chat,
            k=15,
            question_type=f"中级题{i}",
            max_context_tokens=max_context_tokens_medium,
        )
        answer_items.append(result)
        stats["中级题"] += 1

    # 高级题
    print("\n" + "=" * 80)
    print("开始回答高级题（单进程顺序执行）")
    print("=" * 80)
    for i, question in enumerate(ADVANCED_QUESTIONS, 1):
        result = answer_question(
            question,
            vector,
            embedding,
            chat,
            k=20,
            question_type=f"高级题{i}",
            max_context_tokens=max_context_tokens_advanced,
        )
        answer_items.append(result)
        stats["高级题"] += 1

    # 保存结果（带时间戳）
    output_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "result")
    )
    os.makedirs(output_dir, exist_ok=True)

    # 生成带时间戳的文件名：answers_20250113_143022.json
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(output_dir, f"answers_{timestamp}.json")

    output_payload = {"items": answer_items}
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output_payload, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 所有答案已保存到 {output_file}")

    # 打印摘要
    print("\n" + "=" * 80)
    print("📊 答题摘要")
    print("=" * 80)
    print(f"基础题：{stats['基础题']} 道")
    print(f"中级题：{stats['中级题']} 道")
    print(f"高级题：{stats['高级题']} 道")
    total = sum(stats.values())
    print(f"总计：{total} 道")



def test_text_cleaning():
    """测试文本清理功能"""
    print("🧪 测试文本清理功能...")

    # 测试包含特殊字符的文本
    test_text = """
    During this component of the safe braking model (labeled C in Figure D.1),
    the train is assumed to be coasting at the maximum speed achieved as a result
    of the train accelerating prior to propulsion being disabled. This component
    of the safe braking model ends when emergency braking begins to take effect.

    Test special chars: "test" — arrow → ← "quotes" … ellipsis
    Test Unicode: 你好世界 γεια σου κόσμος مرحبا بالعالم
    Test control chars: null bytes removed
    Test PDF artifacts: ThisIsATestWord-randomBreak-continuation
    """

    print("原始文本: ", repr(test_text[:150]) + "...")

    cleaned = clean_text_for_llm(test_text)
    print("清理后文本: ", repr(cleaned[:150]) + "...")

    # 验证清理结果
    if '\u0000' in cleaned:
        print("⚠️ 警告: 控制字符未完全清除")
    else:
        print("✅ 控制字符清除成功")

    if '→' in cleaned or '←' in cleaned:
        print("⚠️ 警告: 特殊箭头符号未转换")
    else:
        print("✅ 特殊符号转换成功")

    if len(cleaned) < len(test_text) * 0.9:
        print("✅ 明显减少了无效字符")

    print("✅ 文本清理功能测试完成")


if __name__ == "__main__":
    # 可以运行测试或直接运行main
    if len(sys.argv) > 1 and sys.argv[1] == "test" :
        test_text_cleaning()
    else:
        main()
