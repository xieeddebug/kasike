#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
数据模型定义
包含枚举类和数据类
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Dict, Any


class DocumentCategory(Enum):
    """文档类别枚举"""

    ACCIDENT_REPORTS = "事故报告"
    TECHNICAL_REPORTS = "技术报告"
    SAFETY_STANDARDS = "安全规范"
    CBTC_STANDARDS = "CBTC规范"
    AUTOMATION_STANDARDS = "全自动规范"
    INTEROP_STANDARDS = "互联互通规范"
    ERTMS_STANDARDS = "ERTMS规范"
    INDUSTRY_REPORTS = "行业报告"


@dataclass
class AgentResponse:
    """Agent响应数据结构"""

    agent_name: str
    category: DocumentCategory
    content: str
    context_docs: List[str]
    confidence: float
    metadata: Dict[str, Any]
