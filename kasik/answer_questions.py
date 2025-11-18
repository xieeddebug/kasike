#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   answer_questions.py
@Time    :   2025/11/13
@Desc    :   回答初赛题目
"""

from VectorBase import VectorStore
from utils import ReadFiles
from LLM import OpenAIChat
from Embeddings import LocalEmbedding  # 使用本地 embedding
import json
import os
import tiktoken
from datetime import datetime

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

    # 合并检索结果
    combined_content = "\n\n---分隔符---\n\n".join(
        [f"文档片段{i+1}:\n{content}" for i, content in enumerate(contents)]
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

        for i, content in enumerate(contents):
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

        contents = truncated_contents
        combined_content = "\n\n---分隔符---\n\n".join(
            [f"文档片段{i+1}:\n{content}" for i, content in enumerate(contents)]
        )
        token_count = len(enc.encode(combined_content))
        print(f"✅ 已截断为 {len(contents)} 个片段，当前token数: {token_count:,}")

    # 打印合并后的检索结果
    print(f"\n{'='*80}")
    print(f"📄 合并后的检索结果（传给大模型前）")
    print(f"{'='*80}")
    print(f"📊 统计信息：")
    print(f"   - 检索到 {len(contents)} 个文档片段")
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
    enhanced_prompt = f"""你是一个铁路和轨道交通领域的专业问答助手。请基于提供的文档内容，准确回答以下问题。

要求：
1. 如果文档中有明确答案，请直接提取关键信息回答
2. 如果需要综合多个片段，请整合后给出完整答案
3. 如果文档中找不到相关信息，明确说明"文档中未找到相关信息"
4. 对于数值、日期、百分比等精确信息，请确保准确性
5. 保持回答简洁专业，避免冗余

问题：{question}
"""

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
        if len(contents) > 3:
            combined_content = "\n\n---分隔符---\n\n".join(
                [f"文档片段{i+1}:\n{content}" for i, content in enumerate(contents[:3])]
            )
            # 重新计算统计信息
            token_count = len(enc.encode(combined_content))
            char_count = len(combined_content)
            print(f"\n📄 缩减后的检索结果（仅保留前3个片段）")
            print(f"   - 检索片段数：3")
            print(f"   - 总字符数：{char_count:,}")
            print(f"   - 估算token数：{token_count:,}")
            print(f"\n📝 内容预览：\n{'─'*80}\n{combined_content}\n{'─'*80}\n")
            try:
                answer = chat.chat(enhanced_prompt, [], combined_content)
                print("✅ 使用缩减上下文成功生成答案")
            except Exception as e2:
                error_msg2 = str(e2)[:200]
                print(f"\n❌ 第二次LLM调用也失败: {error_msg2}")
                answer = f"生成答案时出错: {error_msg2}"
        else:
            answer = f"生成答案时出错: {error_msg}"

    # 确保answer有值
    if answer is None:
        answer = "生成答案时出错: 未知错误"

    print(f"\n💡 答案：\n{answer}")
    print(f"\n{'='*80}\n")

    return {
        "question": question,
        "retrieved_contexts": contents,
        "answer": answer,
        "question_type": question_type,
        "top_k": len(contents),
    }


def main():
    # 初始化
    print("🚀 初始化系统...")
    vector = load_or_build_vector_db(force_rebuild=False)  # 设为True可强制重建

    print("🔄 初始化 embedding 模型...")
    embedding = LocalEmbedding()  # 使用本地模型

    print("🔄 初始化 LLM...")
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

    # 回答基础题
    print("\n" + "=" * 80)
    print("开始回答基础题（5道）")
    print("=" * 80)
    for i, question in enumerate(BASIC_QUESTIONS, 1):
        item = answer_question(
            question,
            vector,
            embedding,
            chat,
            k=8,  # 基础题用8个检索结果
            question_type=f"基础题{i}",
            max_context_tokens=max_context_tokens_basic,
        )
        answer_items.append(item)
        stats["基础题"] += 1

    # 回答中级题
    print("\n" + "=" * 80)
    print("开始回答中级题（3道）")
    print("=" * 80)
    for i, question in enumerate(MEDIUM_QUESTIONS, 1):
        item = answer_question(
            question,
            vector,
            embedding,
            chat,
            k=15,  # 中级题需要更多上下文
            question_type=f"中级题{i}",
            max_context_tokens=max_context_tokens_medium,
        )
        answer_items.append(item)
        stats["中级题"] += 1

    # 回答高级题
    print("\n" + "=" * 80)
    print("开始回答高级题（2道）")
    print("=" * 80)
    for i, question in enumerate(ADVANCED_QUESTIONS, 1):
        item = answer_question(
            question,
            vector,
            embedding,
            chat,
            k=20,  # 高级题需要最多的上下文
            question_type=f"高级题{i}",
            max_context_tokens=max_context_tokens_advanced,
        )
        answer_items.append(item)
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


if __name__ == "__main__":
    main()
