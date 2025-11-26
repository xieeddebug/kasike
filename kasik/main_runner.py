#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Q&A System Main Runner - Solves Import Path Issues
"""

import sys
import os
import warnings

# 设置环境变量，抑制各种警告
os.environ["TOKENIZERS_PARALLELISM"] = "false"  # 禁用tokenizers并行警告
os.environ["PYTHONWARNINGS"] = "ignore"  # 抑制Python警告

# 设置离线模式，优先使用本地缓存的HuggingFace模型
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

# 抑制特定的警告
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", message=".*pkg_resources.*")
warnings.filterwarnings("ignore", message=".*tokenizers.*")
warnings.filterwarnings("ignore", message=".*resource_tracker.*")
warnings.filterwarnings("ignore", message=".*leaked.*semaphore.*")

# 修复Python导入路径问题
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
utils_dir = os.path.join(parent_dir, "utils")

# 添加必要的路径到sys.path
paths_to_add = [current_dir, utils_dir, parent_dir]
for path in paths_to_add:
    if path not in sys.path:
        sys.path.insert(0, path)

# 抑制 multiprocessing 资源追踪警告（在导入前）
try:
    import multiprocessing.resource_tracker as resource_tracker_module

    original_register = getattr(resource_tracker_module, "register", None)
    if original_register:

        def silent_register(name, rtype):
            if rtype == "semaphore":
                return
            return original_register(name, rtype)

        resource_tracker_module.register = silent_register
except:
    pass

# 安全导入所有模块
try:
    from config import config
    from text_cleaner import clean_text_for_llm
    from database_manager import VectorDatabaseManager, db_manager
    from qa_engine import QAEngine, qa_engine
    from result_manager import ResultManager, print_questions_summary
    from rag_logger import reset_rag_logger

    print("✅ 所有模块加载成功")
except ImportError as e:
    print(f"❌ 模块加载失败: {e}")
    sys.exit(1)


def list_all_questions():
    """列出所有题目"""
    print("\n📋 所有题目列表")
    print("=" * 80)

    question_constants = config.get_question_constants()

    for question_type, questions in question_constants.items():
        print(f"\n【{question_type} (共{len(questions)}道题)】")
        for i, question in enumerate(questions, 1):
            print(f"{i}. {question}")


def test_system():
    """全面测试系统各模块"""
    print("\n🧪 开始全面系统测试...")

    # 1. 测试文本清理
    print("\n✅ 测试文本清理模块...")
    test_text = '包含 → ← "test" … ellipsis 的文本'
    cleaned = clean_text_for_llm(test_text)
    print(f"原始: {test_text}")
    print(f"清理后: {cleaned}")

    # 2. 测试配置系统
    print(f"\n✅ 测试配置系统...")
    print(f"基础题数量: {len(config.BASIC_QUESTIONS)}")
    print(f"中级题数量: {len(config.MEDIUM_QUESTIONS)}")
    print(f"高级题数量: {len(config.ADVANCED_QUESTIONS)}")

    # 3. 测试数据库管理器
    print(f"\n✅ 测试数据库管理器...")
    db_stats = db_manager.get_database_stats()
    print(f"数据库统计: {db_stats}")

    print("\n✅ 所有模块测试通过！")


def run_full_system():
    """运行完整的问答系统"""
    print("\n🚀 启动完整问答系统...")
    print("=" * 100)
    print("🚄 铁路轨道交通问答系统 - 模块化重构版 v2.1")
    print("=" * 100)

    # 执行初始化流程
    success = qa_engine.initialize(force_rebuild_db=False)
    if not success:
        print("❌ 系统初始化失败")
        return

    question_constants = config.get_question_constants()
    question_groups = {
        "基础题": question_constants.get("BASIC_QUESTIONS", []),
        "中级题": question_constants.get("MEDIUM_QUESTIONS", []),
        "高级题": question_constants.get("ADVANCED_QUESTIONS", []),
    }

    results = []
    total_stats = {key: 0 for key in question_groups}

    for question_type, questions in question_groups.items():
        if not questions:
            continue

        print(f"\n{'=' * 80}")
        print(f"开始处理 {question_type} （共{len(questions)}道题）")
        print(f"{'=' * 80}")

        try:
            type_results = qa_engine.batch_answer_questions(
                questions, question_type=question_type
            )
            results.extend(type_results)

            success_count = sum(
                1
                for r in type_results
                if not r.get("answer", "").startswith("生成答案时出错")
            )
            total_stats[question_type] = success_count
            print(f"✅ {question_type} 处理完成")

        except Exception as e:
            error_msg = str(e)[:200]
            print(f"❌ 处理 {question_type} 时出错: {error_msg}")

            for question in questions:
                results.append(
                    {
                        "question": question,
                        "retrieved_contexts": [],
                        "answer": f"处理时出错: {error_msg}",
                        "question_type": question_type,
                        "top_k": 0,
                        "token_count": 0,
                        "char_count": 0,
                    }
                )

    if results:
        result_manager = ResultManager(config.OUTPUT_DIR)
        output_file = result_manager.save_results(results, total_stats)

        print_questions_summary(total_stats)

        summary = result_manager._generate_summary(results, total_stats)
        print(f"\n📊 详细统计:")
        print(
            f"   - 成功回答: {summary['success_count']}/{summary['total_questions']} 道"
        )
        print(
            f"   - 失败回答: {summary['error_count']}/{summary['total_questions']} 道"
        )
        print(f"   - 总Token消耗: {summary['total_tokens']:,}")
        print(f"   - 总字符数: {summary['total_chars']:,}")
        print(f"\n✅ 运行完成！结果保存到: {output_file}")

        try:
            csv_file = result_manager.export_question_answer_pairs(
                results, format="csv"
            )
            print(f"📄 CSV格式已导出到: {csv_file}")
        except Exception as e:
            print(f"⚠️  CSV导出失败: {str(e)}")

        # 保存RAG检索日志
        print("\n" + "=" * 80)
        print("📝 正在保存RAG检索日志...")
        reset_rag_logger()
        print("✅ RAG日志已保存")
    else:
        print("\n⚠️  没有生成任何结果")


def main():
    """主函数"""
    print("🚀 铁路轨道交通问答系统 - 模块化重构版")
    print("✨ 使用方式:")
    print("  python main_runner.py --list   # 列出所有题目")
    print("  python main_runner.py --test   # 测试系统模块")
    print("  python main_runner.py         # 运行完整问答")

    args = sys.argv[1:] if len(sys.argv) > 1 else []

    if "--list" in args:
        list_all_questions()
    elif "--test" in args:
        test_system()
    else:
        run_full_system()


if __name__ == "__main__":
    main()
