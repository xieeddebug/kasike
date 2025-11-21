# 多Agent RAG系统模块

## 📁 模块结构

```
kasik/agents/
├── __init__.py           # 模块导出
├── models.py             # 数据模型（枚举、数据类）
├── router_agent.py       # 路由Agent - 问题分发
├── retriever_agent.py    # 检索Agent - 文档检索
├── summarizer_agent.py   # 总结Agent - 答案汇总
└── orchestrator.py       # 协调器 - 流程控制
```

## 🧩 各模块说明

### 1. `models.py` - 数据模型

定义系统使用的数据结构：

```python
from kasik.agents.models import DocumentCategory, AgentResponse

# 文档类别枚举
categories = [
    DocumentCategory.ACCIDENT_REPORTS,      # 事故报告
    DocumentCategory.TECHNICAL_REPORTS,     # 技术报告
    DocumentCategory.SAFETY_STANDARDS,      # 安全规范
    DocumentCategory.CBTC_STANDARDS,        # CBTC规范
    DocumentCategory.AUTOMATION_STANDARDS,  # 全自动规范
    DocumentCategory.INTEROP_STANDARDS,     # 互联互通规范
    DocumentCategory.ERTMS_STANDARDS,       # ERTMS规范
    DocumentCategory.INDUSTRY_REPORTS,      # 行业报告
]

# Agent响应数据结构
response = AgentResponse(
    agent_name="技术报告检索Agent",
    category=DocumentCategory.TECHNICAL_REPORTS,
    content="检索到的内容...",
    context_docs=["文档1", "文档2"],
    confidence=0.8,
    metadata={"retrieved_count": 10}
)
```

### 2. `router_agent.py` - 路由Agent

负责分析问题并路由到合适的文档库：

**主要功能**：
- 使用LLM理解问题语义
- 选择1-3个最相关的文档库
- 降级方案：关键词匹配路由

**使用示例**：
```python
from kasik.agents import RouterAgent

router = RouterAgent()
categories = router.route_question(
    question="CBTC系统的ATO功能有哪些？",
    max_categories=3
)
# 返回: [DocumentCategory.TECHNICAL_REPORTS, 
#        DocumentCategory.CBTC_STANDARDS, ...]
```

### 3. `retriever_agent.py` - 检索Agent

负责从特定向量库检索相关文档：

**主要功能**：
- 从指定向量库检索Top-K文档
- 合并检索结果
- 返回置信度评估

**使用示例**：
```python
from kasik.agents import DocumentRetrieverAgent, DocumentCategory

agent = DocumentRetrieverAgent(
    category=DocumentCategory.TECHNICAL_REPORTS,
    vector_db=vector_db,
    embedding_model=embedding_model
)

response = agent.retrieve(
    question="ATO系统如何工作？",
    k=10
)
```

### 4. `summarizer_agent.py` - 总结Agent

负责汇总多个检索Agent的答案：

**主要功能**：
- 接收多个Agent的响应
- 使用LLM综合信息
- 生成完整、准确的答案
- 标注信息来源

**使用示例**：
```python
from kasik.agents import SummarizerAgent

summarizer = SummarizerAgent()
answer = summarizer.summarize(
    question="问题内容",
    agent_responses=[response1, response2, response3]
)
```

### 5. `orchestrator.py` - 协调器

整体流程控制和Agent协调：

**主要功能**：
- 协调所有Agent工作
- 管理完整的问答流程
- 返回结构化结果

**使用示例**：
```python
from kasik.agents import MultiAgentOrchestrator

orchestrator = MultiAgentOrchestrator(
    vector_dbs=vector_dbs,
    embedding_model=embedding_model
)

result = orchestrator.answer_question(
    question="CBTC系统的主要组成部分？",
    max_categories=3,
    k_per_agent=10
)

print(result['answer'])
print(result['selected_categories'])
print(result['total_retrieved'])
```

## 🚀 快速开始

### 完整使用流程

```python
from kasik.agents import get_multi_agent_system, DocumentCategory
from kasik.multi_vector_db_manager import get_multi_db_manager
from utils import EmbeddingModel

# 1. 初始化向量库管理器
db_manager = get_multi_db_manager()
db_manager.build_all_vector_dbs(force_rebuild=False)

# 2. 加载embedding模型
embedding_model = EmbeddingModel("BAAI/bge-large-zh-v1.5")
db_manager.load_embedding_model(embedding_model)

# 3. 获取所有向量库
vector_dbs = db_manager.get_all_vector_dbs()

# 4. 创建多Agent系统
multi_agent_sys = get_multi_agent_system(vector_dbs, embedding_model)

# 5. 提问
result = multi_agent_sys.answer_question(
    question="你的问题",
    max_categories=3,
    k_per_agent=10
)

print(result['answer'])
```

## 📦 导入说明

所有公共接口都从 `kasik.agents` 导出：

```python
from kasik.agents import (
    DocumentCategory,        # 文档类别枚举
    AgentResponse,          # Agent响应数据类
    RouterAgent,            # 路由Agent
    DocumentRetrieverAgent, # 检索Agent
    SummarizerAgent,        # 总结Agent
    MultiAgentOrchestrator, # 协调器
    get_multi_agent_system, # 获取系统实例
)
```

## 🔧 扩展说明

### 添加新的文档类别

1. 在 `models.py` 中添加枚举值：
```python
class DocumentCategory(Enum):
    # ...现有类别...
    NEW_CATEGORY = "新类别名称"
```

2. 在 `router_agent.py` 中添加路由规则：
```python
self.category_patterns = {
    # ...现有规则...
    DocumentCategory.NEW_CATEGORY: {
        "keywords": ["关键词1", "关键词2"],
        "description": "类别描述"
    }
}
```

3. 在 `multi_vector_db_manager.py` 中添加路径映射：
```python
self.category_paths = {
    # ...现有映射...
    DocumentCategory.NEW_CATEGORY: "文件夹路径"
}
```

### 自定义Agent行为

所有Agent都可以通过继承和重写方法来自定义：

```python
from kasik.agents import RouterAgent

class CustomRouterAgent(RouterAgent):
    def route_question(self, question, max_categories=3):
        # 自定义路由逻辑
        return super().route_question(question, max_categories)
```

## 📊 性能特点

- **模块化设计**：各Agent独立，易于维护和扩展
- **解耦架构**：修改单个Agent不影响其他部分
- **可测试性**：每个Agent可以独立测试
- **可扩展性**：轻松添加新的Agent或文档类别

## 🐛 调试建议

每个Agent都有详细的日志输出：

```python
# 路由Agent日志
🎯 分发Agent正在分析问题...
📍 选择的文档库: ['CBTC规范', '技术报告']

# 检索Agent日志
📚 [CBTC规范检索Agent] 正在检索...
   ✅ 检索到 10 个相关片段

# 总结Agent日志
📝 总结Agent正在汇总答案...
✅ 总结完成
```

---

**版本**: v1.0  
**更新日期**: 2025-11-21

