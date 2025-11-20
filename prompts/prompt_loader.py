#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   prompt_loader.py
@Time    :   2025/11/20
@Desc    :   提示词加载器 - 统一管理所有prompt模板
"""

import os
from typing import Dict

# 获取prompts目录的绝对路径
PROMPTS_DIR = os.path.dirname(os.path.abspath(__file__))


class PromptLoader:
    """提示词加载器"""
    
    def __init__(self, prompts_dir: str = None):
        """
        初始化提示词加载器
        
        Args:
            prompts_dir: prompt文件夹路径，默认为当前目录
        """
        self.prompts_dir = prompts_dir or PROMPTS_DIR
        self._cache = {}  # 缓存加载的prompt
        
    def load_prompt(self, prompt_name: str) -> str:
        """
        加载指定的prompt模板
        
        Args:
            prompt_name: prompt文件名（不含.txt后缀）
            
        Returns:
            str: prompt模板内容
            
        Raises:
            FileNotFoundError: 如果prompt文件不存在
        """
        # 检查缓存
        if prompt_name in self._cache:
            return self._cache[prompt_name]
        
        # 构建文件路径
        file_path = os.path.join(self.prompts_dir, f"{prompt_name}.txt")
        
        # 检查文件是否存在
        if not os.path.exists(file_path):
            raise FileNotFoundError(
                f"Prompt文件不存在: {file_path}\n"
                f"可用的prompt: {self.list_prompts()}"
            )
        
        # 读取文件
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 缓存并返回
        self._cache[prompt_name] = content
        return content
    
    def list_prompts(self) -> list:
        """
        列出所有可用的prompt文件
        
        Returns:
            list: prompt名称列表（不含.txt后缀）
        """
        if not os.path.exists(self.prompts_dir):
            return []
        
        prompts = []
        for filename in os.listdir(self.prompts_dir):
            if filename.endswith('.txt') and not filename.startswith('.'):
                prompts.append(filename[:-4])  # 去掉.txt后缀
        
        return sorted(prompts)
    
    def reload_prompt(self, prompt_name: str) -> str:
        """
        重新加载指定的prompt（清除缓存）
        
        Args:
            prompt_name: prompt文件名
            
        Returns:
            str: prompt模板内容
        """
        if prompt_name in self._cache:
            del self._cache[prompt_name]
        return self.load_prompt(prompt_name)
    
    def get_prompt_info(self) -> Dict[str, str]:
        """
        获取所有prompt的信息
        
        Returns:
            dict: prompt名称到文件路径的映射
        """
        info = {}
        for prompt_name in self.list_prompts():
            file_path = os.path.join(self.prompts_dir, f"{prompt_name}.txt")
            info[prompt_name] = file_path
        return info


# 全局加载器实例
_global_loader = None


def get_prompt_loader(prompts_dir: str = None) -> PromptLoader:
    """
    获取全局prompt加载器实例
    
    Args:
        prompts_dir: prompt文件夹路径
        
    Returns:
        PromptLoader实例
    """
    global _global_loader
    if _global_loader is None:
        _global_loader = PromptLoader(prompts_dir=prompts_dir)
    return _global_loader


def load_prompt(prompt_name: str) -> str:
    """
    便捷函数：加载prompt
    
    Args:
        prompt_name: prompt文件名
        
    Returns:
        str: prompt内容
    """
    loader = get_prompt_loader()
    return loader.load_prompt(prompt_name)


def list_available_prompts() -> list:
    """
    便捷函数：列出所有可用的prompt
    
    Returns:
        list: prompt名称列表
    """
    loader = get_prompt_loader()
    return loader.list_prompts()


# 预定义的prompt名称常量
class PromptNames:
    """Prompt名称常量"""
    EXPERT_RAG = "expert_rag_prompt"  # 专家RAG提示
    BASIC_RAG = "basic_rag_prompt"    # 基础RAG提示


if __name__ == "__main__":
    # 测试代码
    print("=" * 80)
    print("Prompt加载器测试")
    print("=" * 80)
    
    loader = get_prompt_loader()
    
    print(f"\n📁 Prompts目录: {loader.prompts_dir}")
    print(f"\n📋 可用的Prompt列表:")
    for i, name in enumerate(loader.list_prompts(), 1):
        print(f"  {i}. {name}")
    
    print(f"\n" + "=" * 80)
    print("加载示例: expert_rag_prompt")
    print("=" * 80)
    
    try:
        prompt = loader.load_prompt("expert_rag_prompt")
        print(f"\n内容预览（前200字符）:")
        print(prompt[:200] + "...")
        print(f"\n✅ 加载成功！总长度: {len(prompt)} 字符")
    except Exception as e:
        print(f"\n❌ 加载失败: {str(e)}")
    
    print(f"\n" + "=" * 80)
    print("Prompt信息:")
    print("=" * 80)
    for name, path in loader.get_prompt_info().items():
        print(f"  {name}: {path}")

