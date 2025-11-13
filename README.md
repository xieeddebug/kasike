# 喀斯特比赛 - 铁路轨道交通 RAG 问答系统

## 📋 项目简介

这是一个基于 RAG（检索增强生成）技术的自动问答系统，用于回答铁路/轨道交通领域的专业问题。

### 核心功能
- 📚 处理 100+ 份 PDF 技术文档
- 🔍 智能文档检索（基于语义向量）
- 🤖 AI 自动问答（支持多轮推理）
- 📊 支持基础题、中级题、高级题三个难度

---

## 🏗️ 系统架构

```
demo/
├── answer_questions.py    # 主答题脚本
├── VectorBase.py         # 向量数据库
├── Embeddings.py         # 嵌入模型（支持本地/API）
├── LLM.py               # 语言模型接口
├── utils.py             # 工具函数（PDF解析、文本分块）
├── .env                 # 环境配置（不提交）
├── requirements.txt     # Python 依赖
└── storage/            # 向量数据库存储（不提交）
```

---

## 🚀 快速开始

### 1. 环境准备

```bash
# 克隆项目
git clone <repository-url>
cd 喀斯特

# 创建虚拟环境
cd demo
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置 API

创建 `demo/.env` 文件：

```bash
# LLM 模型配置
CLOUD_MODEL=DeepSeek-R1
CLOUD_API_KEY=你的API_KEY
CLOUD_BASE_URL=https://ai.api.coregpu.cn/v1
```

**注意**：本项目使用本地 Embedding 模型（`BAAI/bge-large-zh-v1.5`），首次运行会自动下载。

### 3. 准备数据

确保 `AI_database/` 目录包含所有 PDF 文档：

```bash
# 解压数据库（如果是压缩包）
unzip AI_database.zip

# 验证数据结构
ls AI_database/
# 应包含：事故报告/、技术报告/、标准规范/、行业报告/
```

### 4. 运行答题系统

```bash
cd demo
source venv/bin/activate
python answer_questions.py
```

**首次运行**：
- 下载 BGE embedding 模型（约 1.3GB）
- 处理 100+ PDF 文档
- 生成 9550 个文档块的向量
- 预计耗时：20-30 分钟

**后续运行**：
- 直接加载本地向量数据库
- 秒级启动

---

## 📊 答题结果

运行完成后，答案保存在 `demo/answers.json`：

```json
{
  "基础题": [/* 5道题的答案 */],
  "中级题": [/* 3道题的答案 */],
  "高级题": [/* 2道题的答案 */]
}
```

---

## 🔧 技术栈

| 组件 | 技术选型 | 说明 |
|------|---------|------|
| **Embedding** | BAAI/bge-large-zh-v1.5 | 本地中文语义模型 |
| **LLM** | DeepSeek-R1 | CoreGPU API |
| **向量检索** | Cosine Similarity | NumPy 实现 |
| **PDF 解析** | PyPDF2 | 支持加密 PDF |
| **框架** | LangChain | 对话管理 |

---

## 📁 数据说明

### 输入数据（AI_database/）

- **事故报告**：11 份
- **技术报告**：25+ 份
- **标准规范**：60+ 份
  - 安全规范（GB/T 20438、ISO 26262）
  - CBTC 规范（IEEE 1474.1、CZJST）
  - 互联互通规范（32 份）
  - ERTMS/ETCS 标准
- **行业报告**：6 份

### 输出数据（storage/）

- `document.json`：9550 个文档块（12MB）
- `vectors.json`：向量数据（207MB）

---

## ⚙️ 配置说明

### 调整检索参数

编辑 `answer_questions.py`：

```python
# 第 125 行 - 基础题检索深度
k=8,  # 增加可获得更多上下文

# 第 137 行 - 中级题检索深度
k=15,

# 第 149 行 - 高级题检索深度
k=20,
```

### 调整文档分块

编辑 `answer_questions.py` 第 48 行：

```python
docs = ReadFiles('../AI_database').get_content(
    max_token_len=600,    # 每块最大 token 数
    cover_content=150     # 块之间重叠长度
)
```

### 调整 LLM 参数

编辑 `LLM.py` 第 49-51 行：

```python
temperature=0.7,      # 降低以提高准确性（0.0-2.0）
max_tokens=4096,      # 最大生成长度
streaming=False       # 是否流式输出
```

---

## 📝 题目说明

详见 `初赛题目_20251108.md`

### 基础题（5道）
- 直接检索即可找到答案
- 考察"大海捞针"能力

### 中级题（3道）
- 需要综合单个文档多处信息
- 考察信息整合能力

### 高级题（2道）
- 需要跨多个文档整合
- 考察复杂推理能力

---

## 🛠️ 常见问题

### Q1: 向量数据库构建失败

**问题**：某些 PDF 无法解析

**解决**：
- 已添加错误处理，会自动跳过问题文件
- 查看日志确认跳过了哪些文件

### Q2: LLM 调用失败（Error 400）

**问题**：上下文过长

**解决**：
- 已添加自动重试机制
- 会自动减少检索结果数量重试

### Q3: 内存不足

**解决**：
- 减小 `max_token_len` 参数
- 减小检索数量 `k`
- 关闭其他应用程序

### Q4: API Key 额度不足

**解决**：
- 向量数据库已保存，只需重新生成答案
- 或使用其他 LLM API

---

## 📈 性能指标

- **文档处理速度**：约 0.5-2 秒/文件
- **向量生成速度**：约 8-10 块/秒
- **检索速度**：< 1 秒（9550 个向量）
- **答题速度**：5-15 秒/题（取决于 LLM）

---

## 🔐 安全说明

- `.env` 文件包含敏感信息，**不要提交到 Git**
- API Key 应妥善保管
- 向量数据库文件较大，建议本地存储

---

## 📚 参考文档

- [初赛题目](./初赛题目_20251108.md)
- [比赛说明](./赛程介绍.docx)
- [API 文档](./AI%20STORE-在线模型API调用服务.docx)
- [Demo 说明](./demo/README.md)

---

## 🤝 贡献指南

1. Fork 本项目
2. 创建特性分支：`git checkout -b feature/your-feature`
3. 提交更改：`git commit -am 'Add some feature'`
4. 推送到分支：`git push origin feature/your-feature`
5. 提交 Pull Request

---

## 📄 许可证

本项目仅用于比赛目的。

---

## 👥 联系方式

如有问题，请联系项目维护者。

---

## 🎯 TODO

- [ ] 优化 PDF 解析（使用 pymupdf）
- [ ] 添加 Rerank 机制
- [ ] 支持多轮对话
- [ ] 添加答案置信度评分
- [ ] Web UI 界面

---

**最后更新**：2025-11-13

