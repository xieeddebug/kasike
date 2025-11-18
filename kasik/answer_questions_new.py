#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   answer_questions_new.py
@Time    :   2025/11/18
@Desc    :   重构后的主入口脚本，使用模块化架构
"""

import sys
import os
from datetime import datetime

# 添加当前到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import config
from qa_engine import qa_engine
from result_manager import ResultManager, print_questions_summary


def main(force_rebuild_db=False):
    """主函数"""
    print("🚀 铁路轨道交通问答系统 - 重新启动")
    print("=" * 80)
    print(f"系统版本: v2.0 (重构版)")
    print(f"配置信息: {config.MODEL_NAME} + {config.EMBEDDING_MODEL}")
    print(f"数据目录: {config.DATA_PATH}")
    print(f"存储目录: {config.STORAGE_PATH}")
    print("=" * 80)

    # 1. 初始化问答引擎
    print("\n1. 初始化问答引擎...")
    if not qa_engine.initialize(force_rebuild_db):
        return

    # 2. 获取系统状态
    status = qa_engine.get_system_status()
    if status["status"] == "正常运行":
        print(f"\n2. 系统状态: ✅ {status['status']}")
        print(f"   - 文档数: {status['database']['document_count']:,}")
        print(f"   - 总Token: {status['database']['total_tokens']:,}")
        print(f"   - LLM模型: {status['model']['llm_model']}")
        print(f"   - 嵌入模型: {status['model']['embedding_model']}")
    else:
        print(f"\n2. 系统状态: ❌ {status['status']} - {status['error']}")
        return

    # 3. 获取题目数据
    question_constants = config.get_question_constants()
    all_questions = {
        "基础题": question_constants["BASIC_QUESTIONS"],
        "中级题": question_constants["MEDIUM_QUESTIONS"],
        "高级题": question_constants["ADVANCED_QUESTIONS"],
    }

    # 4. 初始化结果管理器
    result_manager = ResultManager(config.OUTPUT_DIR)
    all_results = []
    stats = {"基础题": 0, "中级题": 0, "高级题": 0}

    # 5. 处理所有题目
    for question_type, questions in all_questions.items():
        if not questions:
            continue

        print(f"\n{'=' * 80}")
        print(f"开始处理 {question_type} （共{len(questions)}道题）")
        print(f"{'=' * 80}")

        try:
            # 批处理问题
            results = qa_engine.batch_answer_questions(
                questions=questions, question_type=question_type
            )

            all_results.extend(results)
            stats[question_type] = len(
                [
                    r
                    for r in results
                    if r.get("answer", "").startswith("生成答案时出错") == False
                ]
            )

            print(f"✅ {question_type} 处理完成")

        except Exception as e:
            error_msg = str(e)[:200]
            print(f"❌ 处理 {question_type} 时出错: {error_msg}")

            # 为失败的题目添加错误结果
            for question in questions:
                all_results.append(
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

    # 6. 保存结果
    if all_results:
        print(f"\n{'=' * 80}")
        print("6. 保存结果...")
        print(f"{'=' * 80}")

        output_file = result_manager.save_results(all_results, stats)

        # 7. 显示摘要
        print_questions_summary(stats)

        # 显示统计摘要
        summary = result_manager._generate_summary(all_results, stats)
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

    else:
        print("\n⚠️  没有生成任何结果")

    # 8. 可选：保存CSV格式
    if len(all_results) > 0:
        try:
            csv_file = result_manager.export_question_answer_pairs(
                all_results, format="csv"
            )
            print(f"📄 CSV格式已导出到: {csv_file}")
        except Exception as e:
            print(f"⚠️  CSV导出失败: {str(e)}")


def test_and_benchmark():
    """测试和性能评估"""
    print("🧪 运行测试和性能评估...")

    # 测试文本清理功能
    from text_cleaner import clean_text_for_llm

    test_text = """
    Test special chars: "test" — arrow → ← "quotes" … ellipsis
    Test Unicode: 你好世界 γεια σου κόσμος مرحبا بالعالم
 Test control chars: null bytes removed
    Test PDF artifacts: ThisIsATestWord-randomBreak-continuation
    """

    print("\n1. 测试文本清理功能...")
    cleaned = clean_text_for_llm(test_text)
    print(f"   - 原始长度: {len(test_text)}")
    print(f"   - 清理长度: {len(cleaned)}")
    print("   - 特殊字符已处理")

    # 测试数据库连接
    print("\n2. 测试数据库连接...")
    from database_manager import db_manager

    status = db_manager.validate_database()
    print(f"   - 数据库状态: {'有效' if status else '无效'}")

    # 测试系统状态
    print("\n3. 获取系统状态...")
    system_status = qa_engine.get_system_status()
    print(f"   - 系统状态: {system_status['status']}")
    if system_status["status"] == "正常运行":
        print(f"   - 文档数: {system_status['database']['document_count']:,}")

    print("\n✅ 测试完成")


def list_questions():
    """列出所有题目"""
    print("📋 所有题目列表:")
    print("=" * 80)

    question_constants = config.get_question_constants()

    for question_type, questions in question_constants.items():
        print(f"\n【{question_type} (共{len(questions)}道题)】")
        for i, question in enumerate(questions, 1):
            print(f"{i}. {question}")


if __name__ == "__main__":
    import argparse

    # 创建参数解析器
    parser = argparse.ArgumentParser(description="铁路轨道交通问答系统")
    parser.add_argument("--rebuild", action="store_true", help="强制重建向量数据库")
    parser.add_argument("--test", action="store_true", help="运行测试模式")
    parser.add_argument("--list", action="store_true", help="列出所有题目")
    parser.add_argument("--questions", help='指定特定题号或范围，如 "1-5" 或 "基础题"')

    args = parser.parse_args()

    try:
        if args.list:
            list_questions()
        elif args.test:
            test_and_benchmark()
        else:
            rebuild = args.rebuild
            specific_questions = args.questions

            if specific_questions:
                print(f"🎯 指定题目模式: {specific_questions}")
                main(force_rebuild_db=rebuild, specific_questions=specific_questions)
            else:
                main(force_rebuild_db=rebuild)

    except KeyboardInterrupt:
        print("\n\n⏹️  用户中断了程序")
    except Exception as e:
        print(f"\n\n❌ 程序运行出错: {str(e)}")
        print("📖 请查看详细错误信息或联系技术支持")

    print("\n\n 👋 感谢使用铁路轨道交通问答系统!")
    print("=" * 80)
