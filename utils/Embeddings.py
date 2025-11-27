#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   Embedding.py
@Time    :   2025/11/10
@Ref   :   不要葱姜蒜
"""

import os
from copy import copy
from typing import Dict, List, Optional, Tuple, Union
import numpy as np
from openai import OpenAI

from dotenv import load_dotenv, find_dotenv

_ = load_dotenv(find_dotenv())


class BaseEmbeddings:
    """
    Base class for embeddings
    """

    def __init__(self, path: str, is_api: bool) -> None:
        """
        初始化嵌入基类
        Args:
            path (str): 模型或数据的路径
            is_api (bool): 是否使用API方式。True表示使用在线API服务，False表示使用本地模型
        """
        self.path = path
        self.is_api = is_api

    def get_embedding(self, text: str, model: str) -> List[float]:
        """
        获取文本的嵌入向量表示
        Args:
            text (str): 输入文本
            model (str): 使用的模型名称
        Returns:
            List[float]: 文本的嵌入向量
        Raises:
            NotImplementedError: 该方法需要在子类中实现
        """
        raise NotImplementedError

    @classmethod
    def cosine_similarity(cls, vector1: List[float], vector2: List[float]) -> float:
        """
        计算两个向量之间的余弦相似度
        Args:
            vector1 (List[float]): 第一个向量
            vector2 (List[float]): 第二个向量
        Returns:
            float: 两个向量的余弦相似度，范围在[-1,1]之间
        """
        # 将输入列表转换为numpy数组，并指定数据类型为float32
        v1 = np.array(vector1, dtype=np.float32)
        v2 = np.array(vector2, dtype=np.float32)

        # 检查向量中是否包含无穷大或NaN值
        if not np.all(np.isfinite(v1)) or not np.all(np.isfinite(v2)):
            return 0.0

        # 计算向量的点积
        dot_product = np.dot(v1, v2)
        # 计算向量的范数（长度）
        norm_v1 = np.linalg.norm(v1)
        norm_v2 = np.linalg.norm(v2)

        # 计算分母（两个向量范数的乘积）
        magnitude = norm_v1 * norm_v2
        # 处理分母为0的特殊情况
        if magnitude == 0:
            return 0.0

        # 返回余弦相似度
        return dot_product / magnitude


class OpenAIEmbedding(BaseEmbeddings):
    """
    class for OpenAI embeddings
    """

    def __init__(self, path: str = "", is_api: bool = True) -> None:
        super().__init__(path, is_api)
        if self.is_api:
            self.client = OpenAI()
            self.client.api_key = os.getenv("OPENAI_API_KEY")
            self.client.base_url = os.getenv("OPENAI_BASE_URL")

    def get_embedding(
        self, text: str, model: str = os.getenv("OPENAI_API_MODEL")
    ) -> List[float]:
        if self.is_api:
            text = text.replace("\n", " ")
            return (
                self.client.embeddings.create(input=[text], model=model)
                .data[0]
                .embedding
            )
        else:
            raise NotImplementedError


class LocalEmbedding(BaseEmbeddings):
    """
    使用本地 sentence-transformers 模型的 embedding
    """

    def __init__(self, model_name: str = None, use_local_cache: bool = None) -> None:
        """
        初始化本地 embedding 模型
        Args:
            model_name: 模型名称，默认从 config 读取
            use_local_cache: 是否优先使用本地缓存，默认从 config 读取
        """
        super().__init__(path="", is_api=False)

        # 尝试从 config 加载默认值
        try:
            import sys

            kasik_dir = os.path.join(
                os.path.dirname(os.path.dirname(__file__)), "kasik"
            )
            if kasik_dir not in sys.path:
                sys.path.insert(0, kasik_dir)
            from config import config

            model_name = model_name or config.EMBEDDING_MODEL
            use_local_cache = (
                use_local_cache
                if use_local_cache is not None
                else config.USE_LOCAL_MODEL_CACHE
            )
        except ImportError:
            model_name = model_name or "BAAI/bge-large-zh-v1.5"
            use_local_cache = use_local_cache if use_local_cache is not None else True

        print(f"正在加载本地 embedding 模型: {model_name}")
        from sentence_transformers import SentenceTransformer

        # 根据配置决定是否优先使用本地缓存
        if use_local_cache:
            try:
                self.model = SentenceTransformer(model_name, local_files_only=True)
                print(f"✅ 模型从本地缓存加载完成")
            except Exception as e:
                print(f"⚠️ 本地缓存不存在，尝试下载...")
                self.model = SentenceTransformer(model_name)
                print(f"✅ 模型下载并加载完成")
        else:
            self.model = SentenceTransformer(model_name)
            print(f"✅ 模型加载完成")

    def get_embedding(self, text: str, model: str = "") -> List[float]:
        """
        获取文本的 embedding
        """
        # 使用本地模型生成 embedding
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist()


if __name__ == "__main__":
    # 测试本地 embedding
    print("测试本地 embedding...")
    embedding_model = LocalEmbedding()
    vector1 = embedding_model.get_embedding("你好，世界！")
    vector2 = embedding_model.get_embedding("Hello, world!")
    similarity = LocalEmbedding.cosine_similarity(vector1, vector2)
    print(f"向量维度: {len(vector1)}")
    print(f"Cosine Similarity: {similarity}")
