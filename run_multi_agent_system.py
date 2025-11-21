#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
多Agent RAG系统运行脚本
"""

import os
import sys
import json
from datetime import datetime

# 添加kasik目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "kasik"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "utils"))

from kasik.multi_vector_db_manager import get_multi_db_manager
from kasik.agents import get_multi_agent_system, DocumentCategory
from kasik.config import config


def initialize_multi_agent_system(force_rebuild: bool = False):
    """
    初始化多Agent系统

    Args:
        force_rebuild: 是否强制重建向量库
    """
    print("=" * 80)
    print("🚀 初始化多Agent RAG系统")
    print("=" * 80)

    # 1. 初始化多向量库管理器
    print("\n步骤1: 初始化多向量库管理器...")
    db_manager = get_multi_db_manager(force_rebuild=force_rebuild)

    # 2. 构建所有向量库
    print("\n步骤2: 构建向量库...")
    db_manager.build_all_vector_dbs(
        force_rebuild=force_rebuild,
        max_token_len=config.MAX_TOKEN_LEN,
        cover_content=config.COVER_CONTENT,
    )

    # 3. 加载embedding模型
    print("\n步骤3: 加载embedding模型...")
    from Embeddings import LocalEmbedding

    embedding_model = LocalEmbedding(model_name=config.EMBEDDING_MODEL)
    db_manager.load_embedding_model(embedding_model)

    # 4. 初始化多Agent系统
    print("\n步骤4: 初始化多Agent协调器...")
    vector_dbs = db_manager.get_all_vector_dbs()
    multi_agent_sys = get_multi_agent_system(vector_dbs, embedding_model)

    print("\n" + "=" * 80)
    print("✅ 多Agent系统初始化完成！")
    print("=" * 80)

    # 打印统计信息
    stats = db_manager.get_stats()
    print(f"\n📊 系统统计:")
    print(f"   - 文档库数量: {stats['total_categories']}")
    print(f"   - 文档块总数: {stats['total_documents']:,}")
    print(f"   - Token总数: {stats['total_tokens']:,}")

    return multi_agent_sys, db_manager


def run_example_questions(multi_agent_sys):
    """运行示例问题测试"""

    # 使用配置文件中的全部10道题
    question_constants = config.get_question_constants()
    test_questions = []
    test_questions.extend(question_constants["BASIC_QUESTIONS"])  # 5道基础题
    test_questions.extend(question_constants["MEDIUM_QUESTIONS"])  # 3道中级题
    test_questions.extend(question_constants["ADVANCED_QUESTIONS"])  # 2道高级题

    print(f"📋 共加载 {len(test_questions)} 道测试问题")
    print(f"   - 基础题: {len(question_constants['BASIC_QUESTIONS'])} 道")
    print(f"   - 中级题: {len(question_constants['MEDIUM_QUESTIONS'])} 道")
    print(f"   - 高级题: {len(question_constants['ADVANCED_QUESTIONS'])} 道")

    results = []

    for i, question in enumerate(test_questions, 1):
        print(f"\n\n{'='*80}")
        print(f"测试问题 {i}/{len(test_questions)}")
        print(f"{'='*80}")

        try:
            result = multi_agent_sys.answer_question(
                question=question,
                max_categories=3,  # 最多查询3个类别
                k_per_agent=10,  # 每个Agent检索10个文档
            )

            results.append(result)

            # 打印答案
            print(f"\n📝 最终答案:")
            print(f"{'-'*80}")
            print(result["answer"])
            print(f"{'-'*80}")

            # 打印统计
            print(f"\n📊 检索统计:")
            print(f"   - 查询的文档库: {', '.join(result['selected_categories'])}")
            print(f"   - 总检索文档数: {result['total_retrieved']}")
            for resp in result["agent_responses"]:
                print(
                    f"   - {resp['agent']}: {resp['retrieved_count']}个文档, 置信度{resp['confidence']:.2f}"
                )

        except Exception as e:
            print(f"\n❌ 处理问题时出错: {str(e)}")
            import traceback

            traceback.print_exc()

    return results


def save_results(results, output_dir="result"):
    """保存结果到文件"""
    os.makedirs(output_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(output_dir, f"multi_agent_results_{timestamp}.json")

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 结果已保存到: {output_file}")


def interactive_mode(multi_agent_sys):
    """交互模式"""
    print(f"\n{'='*80}")
    print("🎮 进入交互模式")
    print("=" * 80)
    print("输入问题，系统将使用多Agent进行回答")
    print("输入 'quit' 或 'exit' 退出\n")

    while True:
        try:
            question = input("\n❓ 请输入问题: ").strip()

            if question.lower() in ["quit", "exit", "q"]:
                print("👋 再见！")
                break

            if not question:
                continue

            # 使用多Agent系统回答
            result = multi_agent_sys.answer_question(
                question=question, max_categories=3, k_per_agent=15
            )

            # 打印答案
            print(f"\n📝 答案:")
            print(f"{'-'*80}")
            print(result["answer"])
            print(f"{'-'*80}")

            # 打印来源
            print(f"\n📚 信息来源:")
            for cat in result["selected_categories"]:
                print(f"   - {cat}")

        except KeyboardInterrupt:
            print("\n\n👋 再见！")
            break
        except Exception as e:
            print(f"\n❌ 错误: {str(e)}")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="多Agent RAG系统")
    parser.add_argument("--rebuild", action="store_true", help="强制重建向量数据库")
    parser.add_argument("--test", action="store_true", help="运行测试问题")
    parser.add_argument("--interactive", "-i", action="store_true", help="交互模式")

    args = parser.parse_args()

    try:
        # 初始化系统
        multi_agent_sys, db_manager = initialize_multi_agent_system(
            force_rebuild=args.rebuild
        )

        # 根据参数选择模式
        if args.test:
            print("\n" + "=" * 80)
            print("🧪 运行测试问题")
            print("=" * 80)
            results = run_example_questions(multi_agent_sys)
            save_results(results)

        elif args.interactive:
            interactive_mode(multi_agent_sys)

        else:
            # 默认：显示系统信息
            print("\n" + "=" * 80)
            print("ℹ️  多Agent系统已就绪")
            print("=" * 80)
            print("\n使用方式:")
            print("  python run_multi_agent_system.py --test          # 运行测试")
            print("  python run_multi_agent_system.py --interactive   # 交互模式")
            print("  python run_multi_agent_system.py --rebuild       # 重建向量库")

    except Exception as e:
        print(f"\n❌ 系统初始化失败: {str(e)}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
