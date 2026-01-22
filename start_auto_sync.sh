#!/bin/bash

# 自动同步脚本启动脚本
# 用于启动Strava到佳明国际的自动同步服务

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 设置默认参数
INTERVAL=${1:-2}  # 默认每2小时同步一次
DIRECTIONS=${2:-"strava_to_garmin"}  # 默认同步方向
BATCH_SIZE=${3:-50}  # 默认批处理大小

# 进入项目根目录
cd "$SCRIPT_DIR"

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到python3命令"
    exit 1
fi

# 检查同步脚本是否存在
if [ ! -f "src/auto_sync_scheduler.py" ]; then
    echo "错误: 未找到自动同步调度器脚本 src/auto_sync_scheduler.py"
    exit 1
fi

# 检查配置文件是否存在
if [ ! -f ".app_config.json" ]; then
    echo "错误: 未找到配置文件 .app_config.json"
    echo "请先运行交互式配置程序创建配置文件"
    exit 1
fi

echo "启动自动同步调度器..."
echo "同步间隔: ${INTERVAL} 小时"
echo "同步方向: ${DIRECTIONS}"
echo "批处理大小: ${BATCH_SIZE}"
echo "日志文件: logs/auto_sync_scheduler.log"
echo ""
echo "按 Ctrl+C 停止调度器"
echo ""

# 启动自动同步调度器
python3 src/auto_sync_scheduler.py \
    --interval "$INTERVAL" \
    --directions $DIRECTIONS \
    --batch-size "$BATCH_SIZE"
