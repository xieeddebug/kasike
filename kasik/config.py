#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@File    :   config.py
@Time    :   2025/11/18
@Desc    :   问答系统配置管理
"""

import os

# 初赛题目配置（整合初赛一期+二期）
BASIC_QUESTIONS = [
    # 初赛一期 - 基础题（5道）
    "2024年，株洲中车时代电气股份有限公司中标金额是多少？",
    "根据欧洲铁路局2025-2027年单一规划文件，机构注册系统迁移到知识图谱（knowledge graph）方法的目标进度在2025年底应达到多少百分比？",
    "在UIC的报告里，根据国际能源署的分析，铁路的市场份额需要增长多少才能在本十年内实现《巴黎协定》的目标？",
    '参照IEEE 1474.1的定义，附件D (Typical safe braking model)中对安全制动模型的描述，在"滑行时间(Coast time, C)"期间，列车被假定处于什么状态？',
    "在Manresa车站的事件调查报告中，列车78443被授权越过3023进站信号机后，何时（日期和时间）发生了列车95218最终启动了行驶，并最终导致两列车存在碰撞风险？",
]

MEDIUM_QUESTIONS = [
    # 初赛一期 - 中级题（3道）
    "南京地铁S7号线的运营里程，在江苏省内已运营地铁长度中排第几？",
    "车辆外部移动实体的场景要素：根据GB/T 43267—2023（预期功能安全），在场景要素结构中，可移动实体的第2层要素和第3层要素分别是什么？（需完整列出第3层中所有实体类型）",
    "根据文档《2024_Communications-Based Train Control》，图5.11所示的网状控制回路结构，ATO子系统是如何实现自身的控制回路的？请阐述其如何获取输入（Messglieder），如何形成车辆轨迹（Fahrzeugtrajektorie），以及如何将轨迹作为目标值传递给列车的控制设备（Steuergerät）。",
    # 初赛二期 - 中级题（2道）
    'R2DATO项目D13.1可交付成果的安全分析部分（Part 3）采用了哪种专注于"不安全控制行为"（UCA）的新型分析方法？该方法的结果与D13.1的系统规格部分（Part 2）在哪个工作包（WP）中得到了持续跟进和更新？',
    '根据《道路车辆 预期功能安全》中的图11回答，当对已知危害场景的风险（步骤 10）和未知场景的残余风险（步骤 11）进行评估后，必须满足什么条件才能达到最终"预期功能安全发布"（步骤 12）的目标？',
]

ADVANCED_QUESTIONS = [
    # 初赛一期 - 高级题（2道）
    "在CBTC互联互通规范体系中，关于列车启动、加速、巡航和制动的自动控制功能，其在《系统总体要求》中的分配归属于哪个子系统？并在《CBTC部分测试及验证》中体现在哪个功能的测试中，测试需求编号是什么？",
    "ERTMS/ETCS列车牵引系统数据定义演变：比较SUBSET-026 Baseline 3 (v3.4.0)和Baseline 4 (v4.0.0)版本中Validated Train Data (Packet 11)的内容定义：1）请指出该数据包中用于表示牵引系统标识的变量名称？2）当该变量不为零时，需要包含哪些额外的牵引数据变量？",
    # 初赛二期 - 高级题（3道）
    "请比较在Subset-026的v3.4.0和v4.0.0中，对于安全紧急制动建立时间（Safe brake build up time）的定义有什么区别，请按照相同点、不同点的方式进行回答。",
    "请比较《城市轨道交通全自动运行系统 通用技术条件》和《城市轨道交通全自动运行系统运营技术和管理规范（试行）》中，对于全自动列车列车过标或欠标时的处置原则有何异同。",
    '北京地铁昌平线"7·25"脱轨事故调查报告指出，市地铁公司汲取"12·14"追尾事故教训不深刻。请结合两份事故报告，总结市地铁公司在行车调度员满岗要求和突发情况处置流程细化两个方面，具体哪些整改要求在"7·25"事故中被查明落实不到位或存在缺陷？',
]


# 系统配置类
class Config:
    """系统配置管理"""

    def __init__(self):
        # 题目配置（提供实例属性，便于外部访问）
        self.BASIC_QUESTIONS = BASIC_QUESTIONS
        self.MEDIUM_QUESTIONS = MEDIUM_QUESTIONS
        self.ADVANCED_QUESTIONS = ADVANCED_QUESTIONS

        # ==================== 路径配置 ====================
        self.BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self.STORAGE_PATH = os.path.join(self.BASE_DIR, "storage")
        self.DATA_PATH = os.path.join(self.BASE_DIR, "AI_database")
        self.OUTPUT_DIR = os.path.join(self.BASE_DIR, "result")
        self.LOG_DIR = os.path.join(self.BASE_DIR, "log")
        self.UTILS_DIR = os.path.join(self.BASE_DIR, "utils")
        self.PROMPTS_DIR = os.path.join(self.BASE_DIR, "prompts")

        # ==================== LLM 配置 ====================
        self.MODEL_NAME = "DeepSeek-R1"
        self.TEMPERATURE = 0.1  # 低温度，更精确的技术问答
        self.MAX_TOKENS = 4096  # 输出上限
        self.REQUEST_TIMEOUT = 120  # 请求超时时间（秒）
        self.LLM_MAX_RETRIES = 3  # LLM调用最大重试次数
        self.LLM_RETRY_DELAY = 5.0  # LLM重试间隔（秒）

        # ==================== Embedding 配置 ====================
        self.EMBEDDING_MODEL = "BAAI/bge-large-zh-v1.5"
        self.USE_LOCAL_MODEL_CACHE = True  # 优先使用本地缓存

        # ==================== Reranker 配置 ====================
        self.ENABLE_RERANK = True
        self.RERANK_MODEL = "bge-reranker-v2-m3"  # 多语言reranker
        self.RERANK_MODEL_PATH = "BAAI/bge-reranker-v2-m3"
        self.RERANK_SCORE_THRESHOLD = None  # 不过滤，保留所有文档

        # ==================== 混合检索配置 ====================
        self.HYBRID_ALPHA = 0.6  # 向量检索权重 (BM25权重 = 1 - alpha)
        self.ENABLE_DYNAMIC_WEIGHT = True  # 启用动态权重调整
        self.ENABLE_CHUNK_MERGE = True  # 启用相邻块合并
        self.ENABLE_QUERY_EXPAND = True  # 启用查询扩展

        # ==================== 上下文压缩配置 ====================
        self.ENABLE_CONTEXT_COMPRESS = False  # 暂时停用上下文压缩
        self.COMPRESS_TARGET_LENGTH = 15000  # 压缩目标字符数
        self.COMPRESS_PRESERVE_TOP_K = 5  # 保持完整的前k个块

        # ==================== 置信度评估配置 ====================
        self.ENABLE_CONFIDENCE_SCORE = False  # 暂时关闭置信度评估
        self.CONFIDENCE_USE_LLM = False  # 是否使用LLM评估（更准确但更慢）

        # ==================== 检索数量配置 ====================
        self.BASIC_K = 60  # 增加基础题检索数量，提高召回率
        self.MEDIUM_K = 60  # 增加中级题检索数量，覆盖更多统计数据
        self.ADVANCED_K = 50

        # ==================== Token 限制配置 ====================
        self.MAX_CONTEXT_TOKENS_BASIC = int(
            os.getenv("MAX_CONTEXT_TOKENS_BASIC", "128000")
        )
        self.MAX_CONTEXT_TOKENS_MEDIUM = int(
            os.getenv("MAX_CONTEXT_TOKENS_MEDIUM", "128000")
        )
        self.MAX_CONTEXT_TOKENS_ADVANCED = int(
            os.getenv("MAX_CONTEXT_TOKENS_ADVANCED", "128000")
        )
        self.TOKEN_ENCODING = "cl100k_base"

        # ==================== 文本处理配置 ====================
        self.MAX_TOKEN_LEN = 600  # 每个文档块的最大 token 数
        self.COVER_CONTENT = 150  # 块之间重叠长度

        # ==================== 重试配置 ====================
        self.RETRY_FRAGMENT_COUNTS = [
            60,
            50,
            40,
            35,
            30,
            25,
            20,
            15,
            10,
            9,
            8,
            7,
            6,
            5,
            4,
            3,
            2,
            1,
        ]
        self.MIN_FRAGMENT_TOKENS = 100
        self.PROMPT_BUFFER_TOKENS = 500

        # ==================== 环境变量配置 ====================
        self.HF_OFFLINE_MODE = True  # HuggingFace 离线模式

        # 路径管理
        self.ensure_dirs()

    def get_question_constants(self):
        """获取题目常量"""
        return {
            "BASIC_QUESTIONS": BASIC_QUESTIONS,
            "MEDIUM_QUESTIONS": MEDIUM_QUESTIONS,
            "ADVANCED_QUESTIONS": ADVANCED_QUESTIONS,
        }

    def get_retrieval_config(self, question_type):
        """获取检索配置

        Args:
            question_type: 问题类型，如"基础"、"中级"、"高级"或带序号的如"基础题1"
        """
        # 提取问题类型的前缀（去掉题号）
        type_prefix = question_type
        for prefix in ["基础", "中级", "高级"]:
            if question_type.startswith(prefix):
                type_prefix = prefix
                break

        config_map = {
            "基础": {"k": self.BASIC_K, "max_tokens": self.MAX_CONTEXT_TOKENS_BASIC},
            "中级": {"k": self.MEDIUM_K, "max_tokens": self.MAX_CONTEXT_TOKENS_MEDIUM},
            "高级": {
                "k": self.ADVANCED_K,
                "max_tokens": self.MAX_CONTEXT_TOKENS_ADVANCED,
            },
        }
        return config_map.get(
            type_prefix,
            {"k": self.BASIC_K, "max_tokens": self.MAX_CONTEXT_TOKENS_BASIC},
        )

    def ensure_dirs(self):
        """确保必要的目录存在"""
        os.makedirs(self.STORAGE_PATH, exist_ok=True)
        os.makedirs(self.OUTPUT_DIR, exist_ok=True)
        os.makedirs(self.DATA_PATH, exist_ok=True)
        os.makedirs(self.LOG_DIR, exist_ok=True)

    def to_dict(self):
        """转换为字典格式"""
        return {
            # 路径配置
            "base_dir": self.BASE_DIR,
            "storage_path": self.STORAGE_PATH,
            "data_path": self.DATA_PATH,
            "output_dir": self.OUTPUT_DIR,
            "log_dir": self.LOG_DIR,
            # LLM 配置
            "model_name": self.MODEL_NAME,
            "temperature": self.TEMPERATURE,
            "max_tokens": self.MAX_TOKENS,
            "request_timeout": self.REQUEST_TIMEOUT,
            "llm_max_retries": self.LLM_MAX_RETRIES,
            "llm_retry_delay": self.LLM_RETRY_DELAY,
            # Embedding 配置
            "embedding_model": self.EMBEDDING_MODEL,
            "use_local_model_cache": self.USE_LOCAL_MODEL_CACHE,
            # Reranker 配置
            "enable_rerank": self.ENABLE_RERANK,
            "rerank_model": self.RERANK_MODEL,
            # 混合检索配置
            "hybrid_alpha": self.HYBRID_ALPHA,
            "enable_dynamic_weight": self.ENABLE_DYNAMIC_WEIGHT,
            # 检索数量配置
            "basic_k": self.BASIC_K,
            "medium_k": self.MEDIUM_K,
            "advanced_k": self.ADVANCED_K,
            # Token 配置
            "max_tokens_basic": self.MAX_CONTEXT_TOKENS_BASIC,
            "max_tokens_medium": self.MAX_CONTEXT_TOKENS_MEDIUM,
            "max_tokens_advanced": self.MAX_CONTEXT_TOKENS_ADVANCED,
            "token_encoding": self.TOKEN_ENCODING,
            # 文本处理配置
            "max_token_len": self.MAX_TOKEN_LEN,
            "cover_content": self.COVER_CONTENT,
        }

    def setup_environment(self):
        """设置环境变量"""
        if self.HF_OFFLINE_MODE:
            os.environ["HF_HUB_OFFLINE"] = "1"
            os.environ["TRANSFORMERS_OFFLINE"] = "1"
        else:
            os.environ["HF_HUB_OFFLINE"] = "0"
            os.environ["TRANSFORMERS_OFFLINE"] = "0"

        # 抑制 tokenizers 并行警告
        os.environ["TOKENIZERS_PARALLELISM"] = "false"


# 全局配置实例
config = Config()
