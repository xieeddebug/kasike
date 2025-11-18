# Claude AI 使用习惯记录

## 项目环境信息
- **工作目录**: /Users/a11/Desktop/比赛/喀斯特
- **Python版本**: 3.13 (Homebrew安装)
- **虚拟环境**: ./kasik/venv
- **激活方式**: `source ./kasik/venv/bin/activate`
- **主项目**: kasik - 铁路轨道交通RAG问答系统

## 使用习惯

### 环境切换习惯
1. 总是需要切换到虚拟环境后再执行Python命令
2. 虚拟环境位于: `./kasik/venv`
3. 正确的启动方式: `source ./kasik/venv/bin/activate && python 命令`

### 项目结构理解
- `kasik/` - 主要项目代码目录
- `utils/` - 工具模块
- `AI_database/` - 技术文档数据目录
- `storage/` - 向量数据库存储
- `result/` - 答题结果输出

### 已知的问题和优化需求
1. **HTTP 400错误**: 特殊字符导致的大模型API调用失败
2. **多语言文档**: PDF中文本混杂多种语言
3. **字符处理问题**: Unicode控制字符和特殊格式字符

### 最近的工作
- ✅ 创建了文本清理函数 `clean_text_for_llm()`
- ✅ 修改了 `answer_question()` 函数集成文本清理
- ✅ 添加了测试函数验证清理效果
- ✅ 解决了特殊字符导致的400错误问题

### 项目运行命令
```bash
# 激活虚拟环境
source ./kasik/venv/bin/activate

# 运行测试
cd kasik && python answer_questions.py test

# 运行主程序
cd kasik && python answer_questions.py

# 安装依赖
source ./kasik/venv/bin/activate && pip install -r requirements.txt
```

## 初始化时间记录
- **首次运行环境检查**: 2025-11-18
- **文本清理功能实现**: 2025-11-18
- **虚拟环境配置确认**: 2025-11-18

## 注意事项
- 每次运行Python相关命令前必须激活虚拟环境
- 重要修改已集成到主流程中，可正常使用
- 文本清理功能可以有效减少API调用错误
- 项目使用RAG技术处理轨道交通技术文档问答