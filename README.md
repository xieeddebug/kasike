# 喀斯特比赛 - 铁路轨道交通 RAG 问答系统

## 📋 项目简介

这是一个基于 RAG（检索增强生成）技术的自动问答系统，用于回答铁路/轨道交通领域的专业问题。

### 核心功能
- 📚 处理 100+ 份 PDF 技术文档（支持OCR识别扫描版PDF）
- 🔍 智能文档检索（基于语义向量，支持详细日志记录）
- 🤖 AI 自动问答（支持多轮推理）
- 📊 支持基础题、中级题、高级题三个难度
- 📝 完整的RAG检索日志系统
- 🎯 模块化Prompt管理

---

## 🏗️ 系统架构

```
喀斯特/
├── kasik/                      # 核心业务代码
│   ├── main_runner.py          # 主运行入口
│   ├── qa_engine.py            # 问答引擎（核心逻辑）
│   ├── database_manager.py     # 向量数据库管理
│   ├── result_manager.py       # 结果管理与导出
│   ├── rag_logger.py          # RAG检索日志记录
│   ├── text_cleaner.py        # 文本清理（支持IEEE标准）
│   └── config.py              # 配置管理
├── utils/                      # 工具模块
│   ├── LLM.py                 # 语言模型接口
│   ├── Embeddings.py          # 嵌入模型
│   ├── VectorBase.py          # 向量数据库
│   └── utils.py               # 工具函数（支持OCR）
├── prompts/                    # Prompt模板管理
│   ├── prompt_loader.py       # Prompt加载器
│   ├── expert_rag_prompt.txt  # 专家RAG提示
│   └── basic_rag_prompt.txt   # 基础RAG提示
├── log/                        # RAG检索日志
├── result/                     # 答题结果
├── storage/                    # 向量数据库
└── AI_database/                # 原始文档
```

---

## 🚀 一键复现方案

### 快速复现（推荐）

如果你只想快速复现答题结果，按以下步骤操作：

```bash
# 1. 进入项目目录
cd 喀斯特

# 2. 激活虚拟环境
source kasik/venv/bin/activate

# 3. 配置API密钥（创建 .env 文件）
cat > .env << 'EOF'
CLOUD_MODEL=DeepSeek-R1
CLOUD_API_KEY=你的API_KEY
CLOUD_BASE_URL=https://ai.api.coregpu.cn/v1
EOF

# 4. 运行答题系统
cd kasik
python main_runner.py

# 5. 转换为提交格式
cd ..
python scripts/convert_to_template.py result/answers_最新时间戳.json
```

运行完成后，提交文件位于：`result/template_format.json`

### ⚠️ 模型缓存说明

本项目默认启用**离线模式**（`HF_HUB_OFFLINE=1`），优先使用本地缓存的 HuggingFace 模型。

**如果本地没有模型缓存**，首次运行前需要先下载模型：

```bash
# 方法1：临时禁用离线模式运行一次（会自动下载模型）
cd kasik
HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0 python -c "
from sentence_transformers import SentenceTransformer, CrossEncoder
print('下载 Embedding 模型...')
SentenceTransformer('BAAI/bge-large-zh-v1.5')
print('下载 Reranker 模型...')
CrossEncoder('BAAI/bge-reranker-v2-m3')
print('✅ 模型下载完成！')
"

# 方法2：手动设置离线模式为关闭（修改 main_runner.py）
# 将 os.environ["HF_HUB_OFFLINE"] = "1" 改为 "0"
# 将 os.environ["TRANSFORMERS_OFFLINE"] = "1" 改为 "0"
# 首次运行后再改回 "1"
```

**模型缓存位置**：`~/.cache/huggingface/hub/`

**所需模型**：
- `BAAI/bge-large-zh-v1.5` - Embedding模型（约1.3GB）
- `BAAI/bge-reranker-v2-m3` - Reranker模型（约1.1GB）

---

## 📦 完整安装步骤

### 1. 环境准备

```bash
# 克隆项目
git clone <repository-url>
cd 喀斯特

# 创建虚拟环境
python3 -m venv kasik/venv
source kasik/venv/bin/activate  # Windows: kasik\venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 可选：安装OCR支持（用于处理扫描版PDF）
pip install paddleocr pdf2image
brew install poppler  # macOS
# Ubuntu/Debian: sudo apt-get install poppler-utils
```

### 2. 配置 API

创建 `.env` 文件（项目根目录）：

```bash
# LLM 模型配置
CLOUD_MODEL=DeepSeek-R1
CLOUD_API_KEY=你的API_KEY
CLOUD_BASE_URL=https://ai.api.coregpu.cn/v1

# 或使用OpenAI格式
# OPENAI_API_MODEL=DeepSeek-R1
# OPENAI_API_KEY=你的API_KEY
# OPENAI_BASE_URL=https://ai.api.coregpu.cn/v1
```

**注意**：本项目使用本地 Embedding 模型（`BAAI/bge-large-zh-v1.5`），首次运行会自动下载（约1.3GB）。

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
# 激活虚拟环境（每次新开终端都需要）
source kasik/venv/bin/activate

# 进入运行目录
cd kasik

# 运行主程序
python main_runner.py

# 其他命令
python main_runner.py --list   # 列出所有题目
python main_runner.py --test   # 测试系统模块
```

**首次运行**：
- 下载 BGE embedding 模型（约 1.3GB）
- 处理 100+ PDF 文档（自动检测扫描版并OCR）
- 生成 9550 个文档块的向量
- 预计耗时：20-30 分钟

**后续运行**：
- 直接加载本地向量数据库
- 秒级启动
- 自动生成RAG检索日志

### 5. 格式转换与提交

答题完成后，需要将结果转换为比赛要求的格式：

```bash
# 回到项目根目录
cd ..

# 转换为提交格式（替换为实际的文件名）
python scripts/convert_to_template.py result/answers_20251125_173645.json

# 输出文件
# result/template_format.json  ← 这就是提交文件
```

**转换脚本说明**：
- 输入：`answers_*.json`（包含完整信息）
- 输出：`template_format.json`（仅保留 question, retrieved_contexts, answer）
- 自动统计：问题数量、召回片段数、平均召回数

---

## 📊 答题结果

运行完成后，系统会生成多个输出文件：

### 答案文件（result/）
```bash
result/
├── answers_20251120_184255.json      # 完整答案（JSON格式）
└── qa_pairs_20251120_184255.csv      # 问答对（CSV格式）
```

### RAG日志（log/）
```bash
log/
├── rag_log_20251120_183504.jsonl           # 原始检索日志
├── rag_log_readable_20251120_183504.txt    # 可读格式日志
└── rag_summary_20251120_183504.json        # 统计摘要
```

**答案JSON格式：**
```json
{
  "items": [
    {
      "question": "问题内容",
      "answer": "答案内容",
      "question_type": "基础题",
      "top_k": 10,
      "token_count": 4164,
      "char_count": 4552
    }
  ],
  "statistics": {
    "基础题": 5,
    "中级题": 3,
    "高级题": 2
  }
}
```

---

## 🔧 技术栈

| 组件 | 技术选型 | 说明 |
|------|---------|------|
| **Embedding** | BAAI/bge-large-zh-v1.5 | 本地中文语义模型（1.3GB），支持离线加载 |
| **Reranker** | BAAI/bge-reranker-v2-m3 | 多语言重排序模型，支持离线加载 |
| **LLM** | DeepSeek-R1 | CoreGPU API，带自动重试机制 |
| **混合检索** | Vector + BM25 | 语义检索+关键词检索融合 |
| **向量检索** | Cosine Similarity | NumPy高效实现 |
| **PDF 解析** | PyPDF2 + PaddleOCR | 支持文本层+OCR扫描版 |
| **文本清理** | 自定义规则 | IEEE标准文档优化 |
| **框架** | LangChain | 对话管理 |
| **日志系统** | 自研RAG Logger | 详细记录检索过程 |
| **Prompt管理** | 文件化模板 | 支持热更新 |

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

编辑 `kasik/config.py`：

```python
# 检索配置
RETRIEVAL_CONFIG = {
    "基础题": {"k": 10, "max_tokens": 6000},
    "中级题": {"k": 10, "max_tokens": 8000},
    "高级题": {"k": 10, "max_tokens": 10000}
}
```

### 调整文档分块

编辑 `kasik/database_manager.py`：

```python
docs = ReadFiles(database_path).get_content(
    max_token_len=600,    # 每块最大 token 数
    cover_content=150     # 块之间重叠长度
)
```

### 调整 LLM 参数

编辑 `utils/LLM.py`：

```python
llm = ChatOpenAI(
temperature=0.7,      # 降低以提高准确性（0.0-2.0）
max_tokens=4096,      # 最大生成长度
streaming=False       # 是否流式输出
)
```

### 自定义 Prompt

编辑 `prompts/expert_rag_prompt.txt` 或创建新的prompt文件：

```python
from prompt_loader import load_prompt
my_prompt = load_prompt("expert_rag_prompt")
```

### 启用/禁用 OCR

编辑 `utils/utils.py` 的 `read_pdf` 方法：

```python
def read_pdf(cls, file_path: str, enable_ocr: bool = True):
    # enable_ocr=False 可以禁用OCR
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
- ✅ 已添加错误处理，会自动跳过问题文件
- ✅ 支持OCR识别扫描版PDF
- 查看日志确认跳过了哪些文件

### Q2: LLM 调用失败（Error 400）

**问题**：IEEE标准文档触发API限制

**解决**：
- ✅ 已优化文本清理，自动简化IEEE标准格式
- ✅ 移除版权符号和声明
- ✅ 自动重试机制（减少检索数量）

### Q3: 扫描版PDF无法识别

**问题**：全图片PDF提取不到内容

**解决**：
- ✅ 已集成PaddleOCR自动识别
- 安装：`pip install paddleocr pdf2image`
- 系统依赖：`brew install poppler`（macOS）

### Q4: 内存不足

**解决**：
- 减小 `max_token_len` 参数
- 减小检索数量 `k`
- 关闭其他应用程序
- OCR处理时内存占用较大，可临时禁用

### Q5: API Key 额度不足

**解决**：
- 向量数据库已保存，只需重新生成答案
- 或使用其他 LLM API

### Q6: 如何查看检索细节

**解决**：
- ✅ 自动生成RAG日志（`log/` 目录）
- 查看 `rag_log_readable_*.txt` 了解检索过程
- 查看 `rag_summary_*.json` 了解统计信息

---

## 📈 性能指标

- **文档处理速度**：
  - 普通PDF：约 0.5-2 秒/文件
  - 扫描版PDF（OCR）：约 2-5 秒/页
- **向量生成速度**：约 8-10 块/秒
- **检索速度**：< 1 秒（9550 个向量）
- **答题速度**：5-15 秒/题（取决于 LLM）
- **内存占用**：
  - 基础运行：~2GB
  - OCR识别时：~2.5-3GB
- **存储占用**：
  - 向量数据库：~207MB
  - OCR模型（可选）：~100-150MB

---

## 🔐 安全说明

- `.env` 文件包含敏感信息，**不要提交到 Git**
- API Key 应妥善保管
- 向量数据库文件较大，建议本地存储

---

## 📚 参考文档

### 项目文档
- [初赛题目](./比赛说明/初赛题目_20251108.md)
- [比赛说明](./比赛说明/赛程介绍.docx)
- [Prompt管理](./prompts/README.md)

### 代码模块
- `kasik/main_runner.py` - 主程序入口
- `kasik/qa_engine.py` - 问答引擎
- `kasik/rag_logger.py` - 日志系统
- `utils/utils.py` - 工具函数（含OCR）
- `prompts/prompt_loader.py` - Prompt加载器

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

## 🎯 已完成功能 ✅

- [x] **OCR支持** - 自动识别扫描版PDF（PaddleOCR）
- [x] **RAG日志系统** - 完整记录检索过程
- [x] **Prompt管理** - 模块化提示词模板
- [x] **IEEE标准优化** - 解决400错误问题
- [x] **文本清理增强** - 移除版权符号、简化标准格式
- [x] **模块化重构** - 清晰的代码结构
- [x] **自动重试机制** - API调用失败自动处理（支持502/503/504错误）
- [x] **CSV导出** - 问答对CSV格式导出
- [x] **统计分析** - 详细的性能统计
- [x] **格式转换工具** - 一键转换为比赛提交格式
- [x] **混合检索** - Vector + BM25 融合检索，动态权重调节
- [x] **Rerank重排序** - BGE-Reranker-v2-m3 多语言重排序
- [x] **离线模型加载** - Embedding和Reranker优先使用本地缓存
- [x] **LLM重试机制** - 网络错误自动重试，支持超时处理
- [x] **渐进式召回** - 片段数量按40→30→20→15→10→...→1递减重试

## 🚧 TODO

- [ ] 优化 PDF 解析（考虑pymupdf）
- [ ] 添加 Rerank 机制
- [ ] 支持多轮对话
- [ ] 添加答案置信度评分
- [ ] Web UI 界面
- [ ] 向量数据库增量更新
- [ ] 支持更多OCR引擎（Tesseract）

---

## 📊 项目统计

- **代码行数**：~3000+ 行
- **支持文档**：100+ PDF文件
- **向量数据**：9550 个文档块
- **问答成功率**：100%（15/15题）
- **平均召回片段**：20 个/题

---

## 🌟 特色功能

### 1. 智能文档处理
- ✅ 自动检测扫描版PDF并OCR识别
- ✅ 优化IEEE等标准文档格式
- ✅ 智能文本清理（移除版权符号等）

### 2. 完整日志系统
- ✅ 记录每次检索的top-k内容
- ✅ 记录token使用情况
- ✅ 生成可读格式和统计摘要

### 3. 灵活配置
- ✅ 模块化Prompt管理
- ✅ 分级检索策略（基础/中级/高级）
- ✅ 自动重试机制

---

**最后更新**：2025-11-26
**版本**：v2.1

