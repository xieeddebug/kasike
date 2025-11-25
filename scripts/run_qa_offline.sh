#!/bin/bash
# 离线模式运行问答系统

cd /Users/a11/Desktop/比赛/喀斯特

# 激活虚拟环境
source kasik/venv/bin/activate

# 设置离线模式环境变量
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1

# 运行问答系统
echo "🚀 开始运行问答系统（离线模式）..."
python kasik/main_runner.py 2>&1 | tee log/final_qa_run_offline.log

echo "✅ 运行完成！日志已保存到 log/final_qa_run_offline.log"

