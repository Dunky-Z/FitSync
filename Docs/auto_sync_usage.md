# 自动同步调度器使用说明

## 概述

自动同步调度器是一个定时同步工具，可以每隔指定时间自动调用同步脚本，将Strava的活动数据同步到佳明国际。

## 功能特性

- 支持自定义同步间隔时间（默认为2小时）
- 支持多方向同步配置
- 自动记录同步日志
- 优雅的停止机制（支持SIGINT和SIGTERM信号）
- 可配置的批处理大小
- 支持单次执行模式

## 安装与配置

### 1. 前置条件

确保已经完成以下配置：
- Strava API配置
- Garmin Connect账号配置
- 环境变量文件配置（.app_config.json）

### 2. 启动方式

#### 方式一：使用启动脚本（推荐）

```bash
# 默认配置（每2小时同步一次，从Strava到Garmin）
./start_auto_sync.sh

# 自定义同步间隔（例如每4小时）
./start_auto_sync.sh 4

# 自定义同步方向和间隔
./start_auto_sync.sh 3 "strava_to_garmin garmin_to_strava" 30
```

#### 方式二：直接运行Python脚本

```bash
# 基本用法
python3 src/auto_sync_scheduler.py

# 自定义参数
python3 src/auto_sync_scheduler.py \
    --interval 3 \
    --directions strava_to_garmin \
    --batch-size 30 \
    --debug

# 只执行一次同步
python3 src/auto_sync_scheduler.py --once
```

## 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| --interval | 同步间隔时间（小时） | 2 |
| --directions | 同步方向，多个方向用空格分隔 | strava_to_garmin |
| --batch-size | 批处理大小 | 50 |
| --debug | 启用调试模式 | False |
| --once | 只执行一次同步后退出 | False |

## 支持的同步方向

- strava_to_garmin: Strava -> 佳明国际
- garmin_to_strava: 佳明国际 -> Strava
- strava_to_onedrive: Strava -> OneDrive
- garmin_to_onedrive: 佳明国际 -> OneDrive
- strava_to_igpsport: Strava -> IGPSPort
- igpsport_to_intervals_icu: IGPSPort -> Intervals.icu
- garmin_cn_to_garmin: 佳明中国 -> 佳明国际
- garmin_to_garmin_cn: 佳明国际 -> 佳明中国
- garmin_cn_to_strava: 佳明中国 -> Strava

## 日志管理

### 日志文件位置

- 调度器日志: logs/auto_sync_scheduler.log
- 同步日志: logs/fitSync.log

### 日志格式

```
2026-01-22 10:00:00 - INFO - 自动同步调度器启动
2026-01-22 10:00:01 - INFO - 执行首次同步...
2026-01-22 10:00:02 - INFO - 开始执行同步任务 - 2026-01-22 10:00:02
```

## 系统服务配置（可选）

### Linux systemd服务配置

1. 创建服务文件:

```bash
sudo nano /etc/systemd/system/fitsync-auto.service
```

2. 添加以下内容:

```ini
[Unit]
Description=FitSync Auto Sync Scheduler
After=network.target

[Service]
Type=simple
User=your_username
WorkingDirectory=/home/nic/develop/FitSync
ExecStart=/usr/bin/python3 /home/nic/develop/FitSync/src/auto_sync_scheduler.py --interval 2 --directions strava_to_garmin --batch-size 50
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

3. 启用并启动服务:

```bash
sudo systemctl daemon-reload
sudo systemctl enable fitsync-auto.service
sudo systemctl start fitsync-auto.service
sudo systemctl status fitsync-auto.service
```

4. 查看服务日志:

```bash
sudo journalctl -u fitsync-auto.service -f
```

### Windows任务计划程序

1. 打开"任务计划程序"
2. 创建基本任务
3. 设置触发器: 每2小时
4. 设置操作: 启动程序
   - 程序: python.exe 的完整路径
   - 参数: src/auto_sync_scheduler.py --interval 2 --directions strava_to_garmin
   - 起始于: 项目根目录路径

## 停止调度器

### 方式一：按Ctrl+C（交互式）

直接在运行终端按Ctrl+C停止。

### 方式二：使用kill命令

```bash
# 查找进程ID
ps aux | grep auto_sync_scheduler

# 停止进程
kill <PID>
```

### 方式三：systemd服务

```bash
sudo systemctl stop fitsync-auto.service
```

## 常见问题

### 1. 同步失败

**问题**: 同步过程中出现错误

**解决方案**:
- 检查日志文件 logs/auto_sync_scheduler.log
- 确认配置文件 .app_config.json 正确
- 验证API凭证是否有效
- 使用 --debug 参数查看详细错误信息

### 2. API限制

**问题**: Strava API调用次数超限

**解决方案**:
- 调整同步间隔时间，减少API调用频率
- 增加批处理大小，减少同步次数
- 检查Strava API配额

### 3. 权限问题

**问题**: 无法写入日志文件

**解决方案**:
- 确保对logs目录有写入权限
- 检查文件系统权限设置

### 4. 网络问题

**问题**: 无法连接到Strava或Garmin服务器

**解决方案**:
- 检查网络连接
- 验证代理设置（如果使用）
- 检查防火墙设置

## 性能优化建议

1. **调整批处理大小**: 根据网络状况和API限制调整 --batch-size 参数
2. **同步间隔**: 根据活动频率调整同步间隔，建议2-4小时
3. **日志轮转**: 定期清理旧日志文件，避免日志文件过大
4. **监控**: 定期检查日志，确保同步正常运行

## 安全建议

1. 不要将配置文件提交到版本控制系统
2. 定期更新API凭证
3. 使用强密码保护账号
4. 限制日志文件的访问权限
