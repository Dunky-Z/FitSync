#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""自动同步调度器

每隔指定时间自动调用同步脚本，进行Strava到佳明国际的活动同步。
支持配置化的同步参数和日志记录。
"""

import sys
import os
import time
import signal
import logging
import argparse
from datetime import datetime, timedelta
from typing import Optional, List

# 获取项目根目录路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 添加src目录到路径
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 导入同步相关模块
from config_manager import ConfigManager
from bidirectional_sync import BidirectionalSync

# 创建logs目录（如果不存在）
logs_dir = os.path.join(project_root, 'logs')
os.makedirs(logs_dir, exist_ok=True)

# 日志文件路径
scheduler_log_file = os.path.join(logs_dir, 'auto_sync_scheduler.log')

# 配置日志
logger = logging.getLogger('auto_sync_scheduler')
logger.setLevel(logging.INFO)

# 文件处理器（追加模式）
file_handler = logging.FileHandler(scheduler_log_file, mode='a', encoding='utf-8')
file_handler.setLevel(logging.INFO)

# 控制台处理器
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)

# 配置日志格式
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

# 配置日志记录器
logger.addHandler(file_handler)
logger.addHandler(console_handler)

# 禁用一些第三方库的日志
logging.getLogger('urllib3').setLevel(logging.WARNING)
logging.getLogger('requests').setLevel(logging.WARNING)


class AutoSyncScheduler:
    """自动同步调度器类"""

    def __init__(self, interval_hours: int = 2, directions: Optional[List[str]] = None, 
                 batch_size: int = 50, debug: bool = False):
        """初始化自动同步调度器

        Args:
            interval_hours: 同步间隔时间（小时）
            directions: 同步方向列表，默认为 ["strava_to_garmin"]
            batch_size: 批处理大小
            debug: 是否启用调试模式
        """
        self.interval_hours = interval_hours
        self.directions = directions or ["strava_to_garmin"]
        self.batch_size = batch_size
        self.debug = debug
        self.running = False
        
        # 初始化同步引擎
        logger.info("初始化同步引擎...")
        self.config_manager = ConfigManager()
        self.sync_engine = BidirectionalSync(self.config_manager, debug)
        
        # 设置信号处理
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)
        
        logger.info(f"自动同步调度器初始化完成")
        logger.info(f"同步间隔: {interval_hours} 小时")
        logger.info(f"同步方向: {', '.join(directions)}")
        logger.info(f"批处理大小: {batch_size}")

    def _handle_signal(self, signum, frame):
        """处理中断信号"""
        logger.info(f"收到信号 {signum}，准备停止调度器...")
        self.running = False

    def perform_sync(self) -> bool:
        """执行一次同步操作

        Returns:
            同步是否成功
        """
        try:
            logger.info("=" * 60)
            logger.info(f"开始执行同步任务 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info("=" * 60)
            
            # 检查前提条件
            if not self._check_prerequisites():
                logger.warning("前提条件检查失败，跳过本次同步")
                return False
            
            # 执行同步
            logger.info(f"同步方向: {', '.join(self.directions)}")
            logger.info(f"批处理大小: {self.batch_size}")
            
            results = self.sync_engine.run_sync(self.directions, self.batch_size, migration_mode=False)
            
            if results:
                logger.info("同步任务完成")
                return True
            else:
                logger.warning("同步任务未返回结果")
                return False
                
        except Exception as e:
            logger.error(f"同步过程中发生错误: {e}", exc_info=self.debug)
            if self.debug:
                import traceback
                traceback.print_exc()
            return False

    def _check_prerequisites(self) -> bool:
        """检查同步前提条件

        Returns:
            是否满足同步前提条件
        """
        logger.info("检查同步前提条件...")
        
        issues = []
        required_platforms = set()
        
        # 根据同步方向确定需要检查的平台
        for direction in self.directions:
            if "_to_" in direction:
                source, target = direction.split("_to_")
                required_platforms.add(source)
                required_platforms.add(target)
        
        # 检查Strava配置
        if "strava" in required_platforms:
            if not self.sync_engine.strava_client.is_configured():
                issues.append("Strava API未配置")
        
        # 检查Garmin配置
        if "garmin" in required_platforms:
            try:
                logger.info("检查Garmin Global配置...")
                garmin_config = self.sync_engine.config_manager.get_platform_config("garmin")
                if not garmin_config.get("username") or not garmin_config.get("password"):
                    issues.append("Garmin Global配置不完整")
                else:
                    logger.info("Garmin Global配置检查通过")
            except Exception as e:
                issues.append(f"Garmin Global配置问题: {e}")
        
        if issues:
            logger.warning("发现以下问题:")
            for issue in issues:
                logger.warning(f"  - {issue}")
            logger.warning("请先解决这些问题再进行同步")
            return False
        
        logger.info("前提条件检查通过")
        return True

    def run(self):
        """运行自动同步调度器"""
        self.running = True
        logger.info("自动同步调度器启动")
        
        # 立即执行一次同步
        logger.info("执行首次同步...")
        self.perform_sync()
        
        # 计算间隔时间（秒）
        interval_seconds = self.interval_hours * 3600
        
        # 计算下次同步时间
        next_sync_time = datetime.now()
        
        while self.running:
            try:
                # 计算下次同步时间
                next_sync_time = datetime.now() + timedelta(seconds=interval_seconds)
                logger.info(f"下次同步时间: {next_sync_time.strftime('%Y-%m-%d %H:%M:%S')}")
                
                # 等待间隔时间
                # 使用循环等待，每隔一段时间检查停止信号
                check_interval = 60  # 每60秒检查一次
                elapsed = 0
                while elapsed < interval_seconds and self.running:
                    time.sleep(min(check_interval, interval_seconds - elapsed))
                    elapsed += check_interval
                
                if not self.running:
                    logger.info("调度器收到停止信号")
                    break
                
                # 执行同步
                self.perform_sync()
                
            except Exception as e:
                logger.error(f"调度器运行错误: {e}", exc_info=self.debug)
                if self.debug:
                    import traceback
                    traceback.print_exc()
                # 发生错误后等待一段时间再继续
                time.sleep(300)  # 等待5分钟
        
        logger.info("自动同步调度器已停止")

    def stop(self):
        """停止自动同步调度器"""
        logger.info("请求停止调度器...")
        self.running = False


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='自动同步调度器 - 定时同步Strava到佳明国际')
    parser.add_argument('--interval', type=int, default=2, 
                       help='同步间隔时间（小时），默认为2小时')
    parser.add_argument('--directions', nargs='+', 
                       choices=['strava_to_garmin', 'garmin_to_strava', 'strava_to_onedrive', 
                               'garmin_to_onedrive', 'strava_to_igpsport', 'igpsport_to_intervals_icu',
                               'garmin_cn_to_garmin', 'garmin_to_garmin_cn', 'garmin_cn_to_strava'],
                       default=['strava_to_garmin'],
                       help='同步方向，默认为 strava_to_garmin')
    parser.add_argument('--batch-size', type=int, default=50,
                       help='批处理大小，默认为50')
    parser.add_argument('--debug', action='store_true', help='启用调试模式')
    parser.add_argument('--once', action='store_true', help='只执行一次同步后退出')
    
    args = parser.parse_args()
    
    try:
        # 创建调度器
        scheduler = AutoSyncScheduler(
            interval_hours=args.interval,
            directions=args.directions,
            batch_size=args.batch_size,
            debug=args.debug
        )
        
        if args.once:
            # 只执行一次
            logger.info("单次同步模式")
            success = scheduler.perform_sync()
            sys.exit(0 if success else 1)
        else:
            # 持续运行
            scheduler.run()
            
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
        sys.exit(0)
    except Exception as e:
        logger.error(f"程序运行失败: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
