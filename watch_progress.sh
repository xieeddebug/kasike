#!/bin/bash
# 多Agent系统进度监控脚本

LOG_FILE="log/multi_agent_build_20251121_133256.log"
cd "/Users/a11/Desktop/比赛/喀斯特"

echo "========================================"
echo "📊 多Agent系统运行监控"
echo "========================================"
echo ""

# 检查进程是否在运行
if pgrep -f "run_multi_agent_system.py" > /dev/null; then
    echo "✅ 系统正在运行中..."
else
    echo "⚠️  系统未运行"
fi

echo ""
echo "========================================"
echo "📈 向量库构建进度"
echo "========================================"

# 统计已完成的向量库
COMPLETED=$(grep -c "✅.*构建完成" "$LOG_FILE" 2>/dev/null || echo "0")
echo "已完成: $COMPLETED/8 个向量库"

# 显示当前正在处理的
CURRENT=$(grep "📂" "$LOG_FILE" | tail -1 2>/dev/null)
if [ ! -z "$CURRENT" ]; then
    echo "当前: $CURRENT"
fi

echo ""
echo "========================================"
echo "📷 OCR识别状态"
echo "========================================"

# 统计OCR相关信息
OCR_INIT=$(grep -c "✅ PaddleOCR 初始化完成" "$LOG_FILE" 2>/dev/null || echo "0")
OCR_SUCCESS=$(grep -c "📷 检测到扫描版PDF.*尝试使用OCR识别" "$LOG_FILE" 2>/dev/null || echo "0")
OCR_FAIL=$(grep -c "⚠️  OCR识别失败" "$LOG_FILE" 2>/dev/null || echo "0")

echo "OCR初始化: $OCR_INIT 次"
echo "OCR尝试: $OCR_SUCCESS 次"
echo "OCR失败: $OCR_FAIL 次"

echo ""
echo "========================================"
echo "📝 最新日志 (最后20行)"
echo "========================================"
tail -20 "$LOG_FILE" 2>/dev/null | grep -E "📂|✅|❌|🔄|测试问题" || echo "等待日志生成..."

echo ""
echo "========================================"
echo "💡 实时监控命令:"
echo "   tail -f $LOG_FILE"
echo "========================================"

