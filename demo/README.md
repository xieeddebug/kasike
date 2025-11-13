# 喀斯特比赛 - RAG 答题系统

## 📋 系统说明

这是一个基于 RAG（检索增强生成）技术的自动答题系统，用于回答初赛的 10 道题目。

### 系统架构
- **文档处理**: `utils.py` - 读取和分块 PDF/Markdown/文本文件
- **向量存储**: `VectorBase.py` - 向量数据库的构建和检索
- **嵌入模型**: `Embeddings.py` - 文本向量化
- **语言模型**: `LLM.py` - 生成答案
- **答题脚本**: `answer_questions.py` - 完整的答题流程

## 🔧 配置步骤

### 1. 获取 API Key

访问 **CoreGPU AI** 平台获取您的 API Key：
- 网址：https://ai.api.coregpu.cn/
- 注册并获取 API Key

### 2. 配置环境变量

编辑 `demo/.env` 文件，替换 `YOUR_API_KEY_HERE` 为您的实际 API Key：

```bash
# OpenAI Embedding API 配置
OPENAI_API_KEY=你的实际API_KEY
OPENAI_BASE_URL=https://ai.api.coregpu.cn/v1
OPENAI_API_MODEL=text-embedding-3-small

# LLM 模型配置 (CoreGPU DeepSeek-R1)
CLOUD_MODEL=DeepSeek-R1
CLOUD_API_KEY=你的实际API_KEY
CLOUD_BASE_URL=https://ai.api.coregpu.cn/v1
```

### 3. 激活虚拟环境

```bash
cd demo
source venv/bin/activate
```

### 4. 测试环境

```bash
python test_env.py
```

如果看到 ✅ 表示配置成功。

## 🚀 运行答题系统

### 方式一：运行完整答题脚本（推荐）

```bash
cd demo
source venv/bin/activate
python answer_questions.py
```

这将：
1. 首次运行时构建向量数据库（需要约 10-20 分钟）
2. 自动回答所有 10 道题目
3. 将答案保存到 `answers.json`

### 方式二：测试单个问题

```bash
cd demo
source venv/bin/activate
python demo.py
```

## 📊 题目分类

### 基础题（5道）- 检索深度 k=8
- 直接从文档中检索答案
- 例如：中标金额、百分比进度等

### 中级题（3道）- 检索深度 k=15
- 需要综合单个文档的多处信息
- 例如：南京地铁排名、场景要素分析等

### 高级题（2道）- 检索深度 k=20
- 需要跨多个文档整合信息
- 例如：CBTC 互联互通、ERTMS 版本对比等

## 📁 数据库结构

```
AI_database/
├── 事故报告/        # 11份事故调查报告
├── 技术报告/        # 25+份技术文档
├── 标准规范/        # 60+份标准文件
│   ├── 01-安全规范/
│   ├── 02_CBTC规范/
│   ├── 03_全自动规范/
│   ├── 04_互联互通规范/
│   └── 05_ERTMS/
└── 行业报告/        # 6份行业统计报告
```

## 🔄 优化建议

如果答案不准确，可以调整以下参数：

### 1. 调整检索参数
在 `answer_questions.py` 中修改 `k` 值（检索文档数量）：

```python
# 第 111-113 行
result = answer_question(
    question, vector, embedding, chat, 
    k=10,  # 增加这个值可以获得更多上下文
    question_type=f"基础题{i}"
)
```

### 2. 调整文档分块参数
在 `answer_questions.py` 第 70 行：

```python
docs = ReadFiles('../AI_database').get_content(
    max_token_len=600,    # 每块的最大长度
    cover_content=150     # 块之间的重叠长度
)
```

### 3. 调整 LLM 参数
在 `LLM.py` 第 49-51 行：

```python
temperature=0.7,      # 降低以提高准确性（0.0-2.0）
max_tokens=4096,      # 增加以生成更长答案
```

## 📝 输出格式

答案保存在 `answers.json`：

```json
{
  "基础题": [
    {
      "question": "题目内容",
      "answer": "答案内容",
      "retrieved_chunks": 8
    }
  ],
  "中级题": [...],
  "高级题": [...]
}
```

## ⚠️ 常见问题

### 1. API Key 验证失败
- 检查 `.env` 文件中的 API Key 是否正确
- 确认 API Key 有足够的额度

### 2. 向量数据库构建慢
- 首次运行需要处理 100+ 份 PDF 文档
- 预计耗时：10-20 分钟
- 之后运行会直接加载本地数据库（秒级）

### 3. 内存不足
- 减小 `max_token_len` 参数
- 减小检索数量 `k`

### 4. PDF 解析错误
- 某些复杂 PDF 可能解析不完整
- 可以考虑使用 pymupdf 替代 PyPDF2

## 📞 技术支持

- 比赛官方文档：`初赛题目_20251108.md`
- API 文档：见用户提供的文档
- 框架说明：`demo/` 目录下的各个 `.py` 文件

## ✅ 完成检查清单

- [ ] 获取 CoreGPU API Key
- [ ] 配置 `.env` 文件
- [ ] 运行 `test_env.py` 验证配置
- [ ] 运行 `answer_questions.py` 生成答案
- [ ] 检查 `answers.json` 中的答案
- [ ] 根据需要调整参数并重新运行

祝比赛顺利！🎉

