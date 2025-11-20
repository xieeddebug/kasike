#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   rag_logger.py
@Time    :   2025/11/20
@Desc    :   RAG检索日志记录模块
"""

import os
import json
from datetime import datetime
from typing import List, Dict, Any


class RAGLogger:
    """RAG检索日志记录器"""

    def __init__(self, log_dir: str = "../log"):
        """
        初始化日志记录器

        Args:
            log_dir: 日志保存目录
        """
        self.log_dir = log_dir
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = os.path.join(log_dir, f"rag_log_{self.session_id}.jsonl")

        # 确保日志目录存在
        os.makedirs(log_dir, exist_ok=True)

        # 初始化日志统计
        self.stats = {
            "total_queries": 0,
            "total_retrievals": 0,
            "avg_top_k": 0,
            "start_time": datetime.now().isoformat(),
        }

        print(f"📝 RAG日志记录器已启动，日志文件: {self.log_file}")

    def log_retrieval(
        self,
        question: str,
        question_type: str,
        top_k: int,
        retrieved_contexts: List[str],
        similarity_scores: List[float] = None,
        metadata: Dict[str, Any] = None,
    ):
        """
        记录一次RAG检索

        Args:
            question: 问题文本
            question_type: 问题类型（基础题/中级题/高级题）
            top_k: 检索的文档数量
            retrieved_contexts: 检索到的文档上下文列表
            similarity_scores: 相似度分数列表（可选）
            metadata: 其他元数据（可选）
        """
        try:
            # 构建日志条目
            log_entry = {
                "timestamp": datetime.now().isoformat(),
                "session_id": self.session_id,
                "question": question,
                "question_type": question_type,
                "top_k": top_k,
                "retrieved_count": len(retrieved_contexts),
                "retrieved_contexts": [
                    {
                        "rank": i + 1,
                        "content": ctx,
                        "length": len(ctx),
                        "similarity": (
                            similarity_scores[i]
                            if similarity_scores and i < len(similarity_scores)
                            else None
                        ),
                    }
                    for i, ctx in enumerate(retrieved_contexts)
                ],
                "metadata": metadata or {},
            }

            # 写入日志文件（JSONL格式，每行一个JSON对象）
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

            # 更新统计
            self.stats["total_queries"] += 1
            self.stats["total_retrievals"] += len(retrieved_contexts)

        except Exception as e:
            print(f"⚠️  记录RAG日志时出错: {str(e)}")

    def log_answer_generation(
        self,
        question: str,
        answer: str,
        context_tokens: int,
        answer_tokens: int,
        generation_time: float = None,
    ):
        """
        记录答案生成信息

        Args:
            question: 问题文本
            answer: 生成的答案
            context_tokens: 上下文token数
            answer_tokens: 答案token数
            generation_time: 生成耗时（秒）
        """
        try:
            log_entry = {
                "timestamp": datetime.now().isoformat(),
                "session_id": self.session_id,
                "type": "answer_generation",
                "question": question,
                "answer_length": len(answer),
                "context_tokens": context_tokens,
                "answer_tokens": answer_tokens,
                "total_tokens": context_tokens + answer_tokens,
                "generation_time": generation_time,
            }

            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

        except Exception as e:
            print(f"⚠️  记录答案生成日志时出错: {str(e)}")

    def save_session_summary(self):
        """保存会话摘要"""
        try:
            self.stats["end_time"] = datetime.now().isoformat()

            if self.stats["total_queries"] > 0:
                self.stats["avg_top_k"] = (
                    self.stats["total_retrievals"] / self.stats["total_queries"]
                )

            summary_file = os.path.join(
                self.log_dir, f"rag_summary_{self.session_id}.json"
            )

            with open(summary_file, "w", encoding="utf-8") as f:
                json.dump(self.stats, f, ensure_ascii=False, indent=2)

            print(f"📊 RAG日志摘要已保存: {summary_file}")

        except Exception as e:
            print(f"⚠️  保存日志摘要时出错: {str(e)}")

    def export_readable_log(self, output_file: str = None):
        """
        导出可读的日志格式

        Args:
            output_file: 输出文件路径，默认为自动生成
        """
        try:
            if output_file is None:
                output_file = os.path.join(
                    self.log_dir, f"rag_log_readable_{self.session_id}.txt"
                )

            # 读取所有日志条目
            log_entries = []
            if os.path.exists(self.log_file):
                with open(self.log_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            log_entries.append(json.loads(line))

            # 写入可读格式
            with open(output_file, "w", encoding="utf-8") as f:
                f.write("=" * 100 + "\n")
                f.write(f"RAG检索日志 - 会话ID: {self.session_id}\n")
                f.write("=" * 100 + "\n\n")

                for i, entry in enumerate(log_entries, 1):
                    if entry.get("type") == "answer_generation":
                        # 答案生成日志
                        f.write(f"\n{'=' * 100}\n")
                        f.write(f"[{i}] 答案生成 - {entry.get('timestamp', 'N/A')}\n")
                        f.write(f"{'=' * 100}\n")
                        f.write(f"问题: {entry.get('question', 'N/A')}\n")
                        f.write(f"上下文Token数: {entry.get('context_tokens', 0)}\n")
                        f.write(f"答案Token数: {entry.get('answer_tokens', 0)}\n")
                        f.write(f"总Token数: {entry.get('total_tokens', 0)}\n")
                        if entry.get("generation_time"):
                            f.write(
                                f"生成耗时: {entry.get('generation_time', 0):.2f}秒\n"
                            )
                    else:
                        # RAG检索日志
                        f.write(f"\n{'=' * 100}\n")
                        f.write(f"[{i}] RAG检索 - {entry.get('timestamp', 'N/A')}\n")
                        f.write(f"{'=' * 100}\n")
                        f.write(f"问题类型: {entry.get('question_type', 'N/A')}\n")
                        f.write(f"问题: {entry.get('question', 'N/A')}\n")
                        f.write(f"Top-K: {entry.get('top_k', 0)}\n")
                        f.write(f"实际检索数量: {entry.get('retrieved_count', 0)}\n")
                        f.write(f"\n检索到的文档:\n")
                        f.write("-" * 100 + "\n")

                        for ctx_info in entry.get("retrieved_contexts", []):
                            rank = ctx_info.get("rank", 0)
                            content = ctx_info.get("content", "")
                            length = ctx_info.get("length", 0)
                            similarity = ctx_info.get("similarity")

                            f.write(f"\n[文档 {rank}]\n")
                            if similarity is not None:
                                f.write(f"相似度: {similarity:.4f}\n")
                            f.write(f"长度: {length} 字符\n")
                            f.write(f"内容:\n{content}\n")
                            f.write("-" * 100 + "\n")

                # 写入统计信息
                f.write(f"\n\n{'=' * 100}\n")
                f.write("统计摘要\n")
                f.write(f"{'=' * 100}\n")
                f.write(f"总查询次数: {self.stats['total_queries']}\n")
                f.write(f"总检索文档数: {self.stats['total_retrievals']}\n")
                f.write(f"平均Top-K: {self.stats['avg_top_k']:.2f}\n")
                f.write(f"开始时间: {self.stats['start_time']}\n")
                if "end_time" in self.stats:
                    f.write(f"结束时间: {self.stats['end_time']}\n")

            print(f"📄 可读日志已导出: {output_file}")

        except Exception as e:
            print(f"⚠️  导出可读日志时出错: {str(e)}")

    def get_statistics(self) -> Dict[str, Any]:
        """获取日志统计信息"""
        return self.stats.copy()


# 全局日志记录器实例
_global_logger = None


def get_rag_logger(log_dir: str = "../log") -> RAGLogger:
    """
    获取全局RAG日志记录器实例

    Args:
        log_dir: 日志目录

    Returns:
        RAGLogger实例
    """
    global _global_logger
    if _global_logger is None:
        _global_logger = RAGLogger(log_dir=log_dir)
    return _global_logger


def reset_rag_logger():
    """重置全局日志记录器"""
    global _global_logger
    if _global_logger:
        _global_logger.save_session_summary()
        _global_logger.export_readable_log()
    _global_logger = None
