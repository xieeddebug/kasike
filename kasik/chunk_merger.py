#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   chunk_merger.py
@Time    :   2025/11/27
@Desc    :   相邻文档块合并器
"""

import re
from typing import List, Dict


class ChunkMerger:
    """相邻文档块合并器"""

    def __init__(self, max_merged_length: int = 2000):
        """
        初始化合并器

        Args:
            max_merged_length: 合并后的最大字符长度
        """
        self.max_merged_length = max_merged_length
        # 页码提取正则
        self.page_pattern = re.compile(r"第(\d+)页内容[:：]")
        # 文档标识提取正则（尝试匹配文件名或标题）
        self.doc_patterns = [
            re.compile(r"([A-Za-z0-9_\-]+\.pdf)", re.IGNORECASE),
            re.compile(r"(GB/T\s*\d+[\.\-]\d+)", re.IGNORECASE),
            re.compile(r"(IEEE\s*\d+[\.\-]?\d*)", re.IGNORECASE),
            re.compile(r"(SUBSET-\d+)", re.IGNORECASE),
        ]

    def extract_chunk_info(self, chunk: str) -> Dict:
        """
        从文档块中提取信息

        Returns:
            {"page": int or None, "doc_id": str or None, "content": str}
        """
        info = {"page": None, "doc_id": None, "content": chunk}

        # 提取页码
        page_match = self.page_pattern.search(chunk)
        if page_match:
            info["page"] = int(page_match.group(1))

        # 提取文档标识
        for pattern in self.doc_patterns:
            doc_match = pattern.search(chunk[:500])  # 只在开头查找
            if doc_match:
                info["doc_id"] = doc_match.group(1)
                break

        # 如果没找到明确的文档ID，用前100字符的hash
        if info["doc_id"] is None:
            first_line = chunk.split("\n")[0][:100] if chunk else ""
            info["doc_id"] = hash(first_line)

        return info

    def merge_adjacent_chunks(self, chunks: List[str]) -> List[str]:
        """
        合并相邻的文档块

        Args:
            chunks: 检索到的文档块列表

        Returns:
            合并后的文档块列表
        """
        if len(chunks) <= 1:
            return chunks

        # 提取每个块的信息
        chunk_infos = []
        for i, chunk in enumerate(chunks):
            info = self.extract_chunk_info(chunk)
            info["original_idx"] = i
            info["original_content"] = chunk
            chunk_infos.append(info)

        # 按文档ID和页码排序
        def sort_key(info):
            doc_id = info["doc_id"] if info["doc_id"] else ""
            page = info["page"] if info["page"] else 0
            return (str(doc_id), page)

        sorted_infos = sorted(chunk_infos, key=sort_key)

        # 合并连续的块
        merged_chunks = []
        current_merge = None

        for info in sorted_infos:
            if current_merge is None:
                current_merge = {
                    "doc_id": info["doc_id"],
                    "start_page": info["page"],
                    "end_page": info["page"],
                    "content": info["original_content"],
                    "original_indices": [info["original_idx"]],
                }
            else:
                # 检查是否可以合并
                same_doc = current_merge["doc_id"] == info["doc_id"]
                adjacent_page = (
                    current_merge["end_page"] is not None
                    and info["page"] is not None
                    and info["page"] == current_merge["end_page"] + 1
                )
                within_length = (
                    len(current_merge["content"]) + len(info["original_content"])
                    <= self.max_merged_length
                )

                if same_doc and adjacent_page and within_length:
                    # 合并
                    current_merge["end_page"] = info["page"]
                    current_merge["content"] += "\n\n" + info["original_content"]
                    current_merge["original_indices"].append(info["original_idx"])
                else:
                    # 保存当前合并，开始新的
                    merged_chunks.append(current_merge)
                    current_merge = {
                        "doc_id": info["doc_id"],
                        "start_page": info["page"],
                        "end_page": info["page"],
                        "content": info["original_content"],
                        "original_indices": [info["original_idx"]],
                    }

        # 添加最后一个
        if current_merge is not None:
            merged_chunks.append(current_merge)

        # 按原始索引排序，保持相关性顺序
        merged_chunks.sort(key=lambda x: min(x["original_indices"]))

        # 返回合并后的内容
        result = [m["content"] for m in merged_chunks]

        # 打印合并统计
        if len(result) < len(chunks):
            print(f"📎 文档块合并: {len(chunks)} -> {len(result)} 块")

        return result


# 便捷函数
def merge_chunks(chunks: List[str], max_length: int = 2000) -> List[str]:
    """合并相邻文档块"""
    merger = ChunkMerger(max_merged_length=max_length)
    return merger.merge_adjacent_chunks(chunks)
