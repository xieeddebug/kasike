#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   qa_engine.py
@Time    :   2025/11/18
@Desc    :   问答引擎模块，负责处理问答逻辑
"""

import sys
import os
import json
import tiktoken
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor, as_completed

# 添加utils目录到路径
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
utils_dir = os.path.join(base_dir, "utils")
if utils_dir not in sys.path:
    sys.path.insert(0, utils_dir)

from LLM import OpenAIChat
from config import config
from text_cleaner import clean_text_for_llm
from database_manager import db_manager
from rag_logger import get_rag_logger
from hybrid_retriever import HybridRetriever
from table_aware_processor import TableAwareProcessor

# 导入prompt加载器
import sys

prompts_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")
sys.path.insert(0, prompts_dir)
from prompt_loader import load_prompt, PromptNames


class QAEngine:
    """问答引擎核心类"""

    def __init__(self):
        # 初始化token编码器
        self.enc = tiktoken.get_encoding(config.TOKEN_ENCODING)

        # 初始化LLM客户端
        self.llm_client = OpenAIChat(model=config.MODEL_NAME)

        # 初始化数据库
        self.vector_db = None
        self.embedding_model = None
        self.hybrid_retriever = None  # 混合检索器

        # 初始化RAG日志记录器
        log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "log")
        self.rag_logger = get_rag_logger(log_dir=log_dir)

        # 初始化表格感知处理器
        self.table_processor = TableAwareProcessor()

        # 加载RAG提示模板（从外部文件）
        try:
            self.RAG_PROMPT_TEMPLATE = load_prompt(PromptNames.EXPERT_RAG)
            print("✅ 已加载专家RAG提示模板")
        except Exception as e:
            print(f"⚠️  加载专家prompt失败: {str(e)}")
            # 最后的硬编码后备，防止程序崩溃
            self.RAG_PROMPT_TEMPLATE = "基于以下文档回答问题：\n{question}\n"
            print("⚠️  已启用极简后备提示模板")

    def initialize(self, force_rebuild_db=False):
        """初始化问答引擎

        Args:
            force_rebuild_db (bool): 是否强制重建向量数据库

        Returns:
            bool: 初始化是否成功
        """
        try:
            print("🚀 初始化问答引擎...")

            # 加载向量数据库
            self.vector_db = db_manager.load_or_build_vector_db(
                force_rebuild=force_rebuild_db
            )

            # 获取embedding模型
            self.embedding_model = db_manager.get_embedding_model()

            # 初始化混合检索器（向量检索 + BM25关键词检索 + Rerank重排序）
            print("\n🔧 正在初始化混合检索器...")
            self.hybrid_retriever = HybridRetriever(
                vector_db=self.vector_db,
                embedding_model=self.embedding_model,
                alpha=config.HYBRID_ALPHA,
                enable_rerank=config.ENABLE_RERANK,
                rerank_model=config.RERANK_MODEL,
                rerank_score_threshold=config.RERANK_SCORE_THRESHOLD,
                enable_chunk_merge=config.ENABLE_CHUNK_MERGE,
                enable_query_expand=config.ENABLE_QUERY_EXPAND,
            )

            # 获取数据库统计信息
            stats = db_manager.get_database_stats()
            print(
                f"📊 数据库统计: 文档数={stats['document_count']}, Token数={stats['total_tokens']:,}"
            )

            print("✅ 问答引擎初始化完成")
            return True

        except Exception as e:
            print(f"❌ 问答引擎初始化失败: {str(e)}")
            return False

    def answer_single_question(
        self, question, k=None, question_type="基础", max_context_tokens=None
    ):
        """回答单个问题

        Args:
            question (str): 问题文本
            k (int): 检索文档数量，默认None使用配置文件中的值
            question_type (str): 问题类型（基础/中级/高级）
            max_context_tokens (int): 上下文最大token数

        Returns:
            dict: 回答结果包含问题、答案、检索上下文等
        """
        # 获取检索配置
        retrieval_config = config.get_retrieval_config(question_type)
        if max_context_tokens is None:
            max_context_tokens = retrieval_config["max_tokens"]
        k = k if k is not None else retrieval_config["k"]

        print(f"\n{'='*80}")
        print(f"📝 【{question_type}题】{question}")
        print(f"{'='*80}")

        # 检索相关文档（使用混合检索：向量+关键词）
        print(f"🔍 正在使用混合检索 (top-{k})...")
        print(f"   ├─ 向量检索（语义相似性）")
        print(f"   └─ BM25检索（关键词匹配）")
        contents = self.hybrid_retriever.retrieve(
            query=question, k=k, use_keyword_boost=True
        )

        # 清理检索到的文档内容
        print(f"🔧 正在清理文档内容...")
        cleaned_contents = [clean_text_for_llm(content) for content in contents]

        # 上下文压缩（如果启用）
        if config.ENABLE_CONTEXT_COMPRESS:
            try:
                from context_compressor import ContextCompressor

                compressor = ContextCompressor()
                cleaned_contents = compressor.compress_chunks(
                    cleaned_contents,
                    question,
                    target_total_length=config.COMPRESS_TARGET_LENGTH,
                    preserve_top_k=config.COMPRESS_PRESERVE_TOP_K,
                )
            except ImportError:
                pass  # 压缩模块不可用时跳过

        # 📝 记录RAG检索日志
        self.rag_logger.log_retrieval(
            question=question,
            question_type=question_type,
            top_k=k,
            retrieved_contexts=cleaned_contents,
            metadata={
                "original_count": len(contents),
                "cleaned_count": len(cleaned_contents),
            },
        )
        print(f"📝 已记录RAG检索日志 (top-{k})")

        # 🔍 表格感知处理：对于数值类查询，提取表格数据
        table_data_summary = None
        if self.table_processor.is_numeric_query(question):
            print(f"🔍 检测到数值类查询，启用表格感知处理...")
            cleaned_contents, table_data_summary = (
                self.table_processor.enhance_context_for_query(
                    cleaned_contents, question
                )
            )
            if table_data_summary:
                print(f"   ✅ 已提取表格数据摘要")

        # 合并检索结果
        combined_content = "\n\n---分隔符---\n\n".join(
            [f"文档片段{i+1}:\n{content}" for i, content in enumerate(cleaned_contents)]
        )

        # 计算token数量
        token_count = len(self.enc.encode(combined_content))
        char_count = len(combined_content)

        # 检查并截断过长的上下文
        if token_count > max_context_tokens:
            cleaned_contents, combined_content = self._truncate_context(
                cleaned_contents, max_context_tokens
            )
            token_count = len(self.enc.encode(combined_content))

        # 生成答案
        import time

        start_time = time.time()
        answer = self._generate_answer(question, cleaned_contents, combined_content)
        generation_time = time.time() - start_time

        # 📝 记录答案生成日志
        answer_tokens = len(self.enc.encode(answer))
        self.rag_logger.log_answer_generation(
            question=question,
            answer=answer,
            context_tokens=token_count,
            answer_tokens=answer_tokens,
            generation_time=generation_time,
        )

        # 置信度评估（如果启用）
        confidence_result = None
        if config.ENABLE_CONFIDENCE_SCORE:
            try:
                from confidence_scorer import ConfidenceScorer

                scorer = ConfidenceScorer()
                confidence_result = scorer.score(question, answer, cleaned_contents)
                print(
                    f"📊 置信度: {confidence_result['confidence_level']} ({confidence_result['confidence_score']:.0%})"
                )
            except ImportError:
                pass

        result = {
            "question": question,
            "retrieved_contexts": cleaned_contents,
            "answer": answer,
            "question_type": question_type,
            "top_k": len(cleaned_contents),
            "token_count": token_count,
            "char_count": char_count,
        }

        if confidence_result:
            result["confidence"] = confidence_result

        return result

    def _truncate_context(self, cleaned_contents, max_context_tokens):
        """截断上下文内容"""
        print(
            f"⚠️  上下文token数 ({len(self.enc.encode('<a>'.join(cleaned_contents))):,}) 超过限制 ({max_context_tokens:,})，正在自动截断..."
        )

        # 计算token成本
        separator_tokens = len(self.enc.encode("\n\n---分隔符---\n\n"))
        prefix_tokens = len(self.enc.encode("文档片段X:\n"))

        truncated_contents = []
        current_tokens = 0

        for i, content in enumerate(cleaned_contents):
            content_tokens = len(self.enc.encode(content))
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
                    content_tokens_list = self.enc.encode(content)
                    truncated_tokens = content_tokens_list[:remaining_tokens]
                    truncated_text = self.enc.decode(truncated_tokens)
                    truncated_contents.append(truncated_text + "...[已截断]")
                    current_tokens = max_context_tokens
                break

        # 重新构建合并内容
        combined_content = "\n\n---分隔符---\n\n".join(
            [
                f"文档片段{i+1}:\n{content}"
                for i, content in enumerate(truncated_contents)
            ]
        )

        print(f"✅ 已截断为 {len(truncated_contents)} 个片段")
        return truncated_contents, combined_content

    def _generate_answer(self, question, contexts, combined_content):
        """生成答案

        Args:
            question (str): 问题
            contexts (List[str]): 上下文片段列表
            combined_content (str): 合并后的上下文

        Returns:
            str: 答案文本
        """
        print(f"\n{'='*80}")
        print(f"📄 传递给大模型的上下文统计")
        print(f"{'='*80}")
        print(f"📊 统计信息：")
        print(f"   - 检索片段数：{len(contexts)}")
        print(f"   - 合并字符数：{len(combined_content):,}")
        print(f"   - 估算Token数：{len(self.enc.encode(combined_content)):,}")

        # 构建完整的prompt（包含上下文）
        full_prompt = self.RAG_PROMPT_TEMPLATE.format(
            question=question, context=combined_content
        )

        # 计算实际传给模型的总token数
        total_tokens = len(self.enc.encode(full_prompt))
        print(f"📊 实际传给模型的总token数（估算）: {total_tokens:,}")

        try:
            # 调用LLM生成答案（直接传递完整prompt，跳过LLM内部模板包装）
            print("\n🤖 正在生成答案...")
            answer = self.llm_client.chat(full_prompt, [], "", use_template=False)

            if not answer or not answer.strip():
                return "生成答案时返回空内容"

            print(f"\n💡 答案：\n{answer}")
            print(f"\n{'='*80}\n")
            return answer

        except Exception as e:
            error_msg = str(e)[:200]
            print(f"\n❌ LLM 调用失败: {error_msg}")
            print("⚠️  尝试使用更短的上下文重新生成...")

            # 如果失败，尝试减少检索内容
            return self._retry_with_shorter_context(question, contexts)

    def _retry_with_shorter_context(self, question, contexts):
        """使用更短的上下文重试"""
        retry_fragment_counts = config.RETRY_FRAGMENT_COUNTS
        max_context_tokens = config.get_retrieval_config("基础")["max_tokens"]

        for num_fragments in retry_fragment_counts:
            if len(contexts) >= num_fragments:
                selected_contexts = contexts[:num_fragments]
                short_combined = "\n\n---分隔符---\n\n".join(
                    [
                        f"文档片段{i+1}:\n{content}"
                        for i, content in enumerate(selected_contexts)
                    ]
                )

                # 构建完整prompt并检查token数
                retry_prompt = self.RAG_PROMPT_TEMPLATE.format(
                    question=question, context=short_combined
                )
                total_tokens = len(self.enc.encode(retry_prompt))

                if total_tokens > max_context_tokens:
                    continue

                print(f"\n📄 缩减后的检索结果（仅保留前{num_fragments}个片段）")
                print(f"   - 检索片段数：{num_fragments}")
                print(f"   - 总token数（含prompt）：{total_tokens:,}")

                try:
                    answer = self.llm_client.chat(
                        retry_prompt, [], "", use_template=False
                    )
                    if answer and answer.strip():
                        print("✅ 使用缩减上下文成功生成答案")
                        print(f"\n💡 答案：\n{answer}")
                        print(f"\n{'='*80}\n")
                        return answer
                    else:
                        print(f"⚠️  使用{num_fragments}个片段返回了空答案，继续尝试...")
                        continue

                except Exception as e2:
                    error_msg2 = str(e2)[:200]
                    print(f"\n❌ 使用{num_fragments}个片段也失败: {error_msg2}")
                    if num_fragments == 1:
                        return f"生成答案时出错: {error_msg2}"
                    continue

        # 所有重试都失败
        return f"生成答案时出错: 已尝试所有上下文缩减策略仍失败"

    def batch_answer_questions(self, questions, question_type="基础"):
        """批量回答问题

        Args:
            questions (List[str]): 问题列表
            question_type (str): 问题类型

        Returns:
            List[dict]: 回答结果列表
        """
        results = []
        for i, question in enumerate(questions, 1):
            try:
                result = self.answer_single_question(
                    question=question, question_type=f"{question_type}{i}"
                )
                results.append(result)
                print(f"✅ 完成问题 {i}/{len(questions)}")
            except Exception as e:
                error_msg = str(e)[:200]
                print(f"❌ 处理问题{i}失败: {error_msg}")

                # 记录失败结果但不中断流程
                results.append(
                    {
                        "question": question,
                        "retrieved_contexts": [],
                        "answer": f"处理问题时出错: {error_msg}",
                        "question_type": f"{question_type}{i}",
                        "top_k": 0,
                        "token_count": 0,
                        "char_count": 0,
                    }
                )

        return results

    def get_system_status(self):
        """获取系统状态信息"""
        if not self.vector_db or not self.embedding_model:
            return {"status": "未初始化", "error": "系统未初始化"}

        try:
            db_stats = db_manager.get_database_stats()
            return {
                "status": "正常运行",
                "database": {
                    "document_count": db_stats.get("document_count", 0),
                    "total_tokens": db_stats.get("total_tokens", 0),
                    "storage_size": db_stats.get("storage_size", 0),
                },
                "model": {
                    "llm_model": config.MODEL_NAME,
                    "embedding_model": config.EMBEDDING_MODEL,
                    "temperature": config.TEMPERATURE,
                },
                "config": {
                    "max_tokens_basic": config.MAX_CONTEXT_TOKENS_BASIC,
                    "max_tokens_medium": config.MAX_CONTEXT_TOKENS_MEDIUM,
                    "max_tokens_advanced": config.MAX_CONTEXT_TOKENS_ADVANCED,
                },
            }
        except Exception as e:
            return {"status": "异常", "error": str(e)}


# 全局问答引擎实例
qa_engine = QAEngine()
