#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   __init__.py
@Time    :   2025/11/18
@Desc    :   问答系统模块包初始化文件
"""

from .config import config, Config
from .text_cleaner import clean_text_for_llm, clean_documents_for_embedding
from .database_manager import VectorDatabaseManager, db_manager
from .qa_engine import QAEngine, qa_engine
from .result_manager import ResultManager, ResultManagerFunctions

__version__ = "2.0.0"
__author__ = "AI Assistant"
__description__ = "基于RAG技术的铁路轨道交通问答系统"

__all__ = [
    # 配置相关
    'config',
    'Config',

    # 文本清理相关
    'clean_text_for_llm',
    'clean_documents_for_embedding',

    # 数据库管理相关
    'VectorDatabaseManager',
    'db_manager',

    # 问答引擎相关
    'QAEngine',
    'qa_engine',

    # 结果管理相关
    'ResultManager',
    'ResultManagerFunctions',
]