#!/usr/bin/env python3
# -*- coding: utf-8 -*- 

import sys
import os
import logging
import argparse
from typing import Optional

# 获取项目根目录路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 动态添加Python模块搜索路径
user_site_packages = os.path.expanduser("~/.local/lib/python3.10/site-packages")
system_dist_packages = "/usr/lib/python3/dist-packages"

# 将路径添加到sys.path开头，优先级更高
if user_site_packages not in sys.path:
    sys.path.insert(0, user_site_packages)
if system_dist_packages not in sys.path:
    sys.path.insert(0, system_dist_packages)

from dotenv import load_dotenv
import questionary

# 导入同步相关模块
from config_manager import ConfigManager
from bidirectional_sync import BidirectionalSync

load_dotenv()
logger = logging.getLogger()
DEBUG = False  # 全局调试标志

# 创建logs目录（如果不存在）
logs_dir = os.path.join(project_root, 'logs')
os.makedirs(logs_dir, exist_ok=True)

# 日志文件路径
log_file = os.path.join(logs_dir, 'fitSync.log')

# 自定义Stream类，同时输出到控制台和文件
class TeeOutput:
    """同时输出到控制台和文件的类"""
    def __init__(self, file_path, original_stdout):
        self.file = open(file_path, 'a', encoding='utf-8')
        self.original_stdout = original_stdout
    
    def write(self, text):
        # 写入控制台
        self.original_stdout.write(text)
        # 写入文件
        self.file.write(text)
        self.file.flush()
    
    def flush(self):
        self.original_stdout.flush()
        self.file.flush()
    
    def close(self):
        if self.file:
            self.file.close()
    
    def isatty(self):
        """检查是否是终端，返回原始stdout的isatty结果"""
        return self.original_stdout.isatty()
    
    def fileno(self):
        """返回文件描述符，返回原始stdout的fileno"""
        return self.original_stdout.fileno()
    
    def readable(self):
        """检查是否可读"""
        return self.original_stdout.readable()
    
    def writable(self):
        """检查是否可写"""
        return self.original_stdout.writable()
    
    def seekable(self):
        """检查是否可搜索"""
        return self.original_stdout.seekable()

# 配置日志输出到文件和控制台
if not logger.handlers:
    # 配置日志格式
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    
    # 文件处理器（追加模式）
    file_handler = logging.FileHandler(log_file, mode='a', encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    
    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    
    # 配置根日志记录器
    logger.setLevel(logging.DEBUG)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    # 禁用一些第三方库的日志
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('requests').setLevel(logging.WARNING)
    
    # 重定向stdout以捕获所有print输出
    original_stdout = sys.stdout
    tee = TeeOutput(log_file, original_stdout)
    sys.stdout = tee


def debug_print(message: str) -> None:
    """只在调试模式下打印信息"""
    if DEBUG:
        print(f"[MainSync] {message}")


def show_main_menu() -> str:
    """显示主菜单"""
    return questionary.select(
        "选择操作:",
        choices=[
            {"name": "开始双向同步", "value": "sync"},
            {"name": "配置同步规则", "value": "config"},
            {"name": "查看同步状态", "value": "status"},
            {"name": "清理缓存文件", "value": "cleanup"},
            {"name": "清除Garmin会话", "value": "clear_garmin_session"},
            {"name": "退出", "value": "exit"}
        ]
    ).ask()


def select_sync_mode() -> str:
    """选择同步模式"""
    return questionary.select(
        "选择同步模式:",
        choices=[
            {"name": "历史迁移模式 - 从最老的活动开始批量迁移所有历史数据", "value": "migration"},
            {"name": "增量同步模式 - 只同步最近的新活动", "value": "incremental"}
        ],
        instruction="(使用方向键选择，回车键确认)"
    ).ask()


def select_sync_directions() -> list:
    """选择同步方向"""
    return questionary.checkbox(
        "选择要执行的同步方向:",
        choices=[
            {"name": "Strava -> Garmin Global", "value": "strava_to_garmin", "checked": False},
            {"name": "Garmin Global -> Strava", "value": "garmin_to_strava", "checked": False},
            {"name": "Strava -> OneDrive", "value": "strava_to_onedrive", "checked": False},
            {"name": "Garmin Global -> OneDrive", "value": "garmin_to_onedrive", "checked": False},
            {"name": "Strava -> IGPSPort", "value": "strava_to_igpsport", "checked": False},
            {"name": "IGPSport -> Intervals.icu", "value": "igpsport_to_intervals_icu", "checked": False},
            {"name": "Garmin CN -> Garmin Global", "value": "garmin_cn_to_garmin", "checked": False},
            {"name": "Garmin Global -> Garmin CN", "value": "garmin_to_garmin_cn", "checked": False},
            {"name": "Garmin CN -> Strava", "value": "garmin_cn_to_strava", "checked": False}
        ],
        instruction="(使用空格键选择，回车键确认)"
    ).ask()


def select_migration_start_time(sync_direction: str) -> str:
    """选择历史迁移的起始时间"""
    import questionary
    from datetime import datetime, timedelta
    
    # 预设选项
    now = datetime.now()
    options = [
        {"name": "1年前", "value": (now - timedelta(days=365)).strftime("%Y-%m-%d")},
        {"name": "2年前", "value": (now - timedelta(days=730)).strftime("%Y-%m-%d")},
        {"name": "3年前", "value": (now - timedelta(days=1095)).strftime("%Y-%m-%d")},
        {"name": "5年前", "value": (now - timedelta(days=1825)).strftime("%Y-%m-%d")},
        {"name": "自定义时间", "value": "custom"}
    ]
    
    choice = questionary.select(
        f"选择{sync_direction}迁移的起始时间:",
        choices=options,
        instruction="(选择从什么时间开始迁移历史数据)"
    ).ask()
    
    if choice == "custom":
        while True:
            custom_date = questionary.text(
                "请输入自定义起始日期 (格式: YYYY-MM-DD):",
                default=(now - timedelta(days=1095)).strftime("%Y-%m-%d")
            ).ask()
            
            try:
                # 验证日期格式
                datetime.strptime(custom_date, "%Y-%m-%d")
                return custom_date
            except ValueError:
                print("日期格式无效，请使用 YYYY-MM-DD 格式")
    
    return choice


def select_batch_size(migration_mode: bool = True) -> int:
    """选择批次大小"""
    if migration_mode:
        batch_choice = questionary.select(
            "选择历史迁移的批次大小:",
            choices=[
                {"name": "调试模式 - 每次10个活动", "value": 10},
                {"name": "正常模式 - 每次50个活动", "value": 50},
                {"name": "快速模式 - 每次100个活动", "value": 100},
                {"name": "自定义批次大小", "value": "custom"}
            ],
            instruction="(建议先用调试模式验证功能)"
        ).ask()
        
        if batch_choice == "custom":
            while True:
                try:
                    custom_size = questionary.text(
                        "请输入自定义批次大小 (1-500):",
                        default="20"
                    ).ask()
                    
                    if not custom_size:
                        print("输入不能为空，请重新输入")
                        continue
                        
                    batch_size = int(custom_size)
                    
                    if batch_size < 1:
                        print("批次大小不能小于1，请重新输入")
                        continue
                    elif batch_size > 500:
                        print("批次大小不能超过500，请重新输入")
                        continue
                    
                    return batch_size
                    
                except ValueError:
                    print("请输入有效的数字")
                    continue
        else:
            return batch_choice
    else:
        batch_choice = questionary.select(
            "选择增量同步的批次大小:",
            choices=[
                {"name": "小批次 - 每次10个活动", "value": 10},
                {"name": "中批次 - 每次30个活动", "value": 30},
                {"name": "大批次 - 每次50个活动", "value": 50},
                {"name": "自定义批次大小", "value": "custom"}
            ]
        ).ask()
        
        if batch_choice == "custom":
            while True:
                try:
                    custom_size = questionary.text(
                        "请输入自定义批次大小 (1-200):",
                        default="20"
                    ).ask()
                    
                    if not custom_size:
                        print("输入不能为空，请重新输入")
                        continue
                        
                    batch_size = int(custom_size)
                    
                    if batch_size < 1:
                        print("批次大小不能小于1，请重新输入")
                        continue
                    elif batch_size > 200:
                        print("批次大小不能超过200，请重新输入")
                        continue
                    
                    return batch_size
                    
                except ValueError:
                    print("请输入有效的数字")
                    continue
        else:
            return batch_choice


def display_sync_status(sync_engine: BidirectionalSync) -> None:
    """显示同步状态"""
    print("\n" + "="*60)
    print("同步状态信息")
    print("="*60)
    
    try:
        status = sync_engine.get_sync_status()
        
        # 基本统计
        print(f"\n总活动记录数: {status['total_activities']}")
        
        # 各平台活动数量
        if status['platform_counts']:
            print("\n各平台活动数量:")
            for platform, count in status['platform_counts'].items():
                print(f"  {platform.upper()}: {count}")
        
        # 同步状态统计
        if status['sync_status']:
            print("\n同步状态统计:")
            for direction, stats in status['sync_status'].items():
                direction_name = direction.replace("_", " -> ").upper()
                print(f"  {direction_name}:")
                for status_type, count in stats.items():
                    print(f"    {status_type}: {count}")
        
        # 最后同步时间
        print("\n最后同步时间:")
        for platform, last_sync in status['last_sync'].items():
            if last_sync:
                print(f"  {platform.upper()}: {last_sync}")
            else:
                print(f"  {platform.upper()}: 从未同步")
        
        # API限制状态
        if 'api_limits' in status:
            print("\nAPI限制状态:")
            for platform, limits in status['api_limits'].items():
                if 'unlimited' in limits:
                    print(f"  {platform.upper()}: 无限制")
                else:
                    print(f"  {platform.upper()}:")
                    print(f"    今日剩余: {limits.get('daily_remaining', 'N/A')}")
                    print(f"    15分钟剩余: {limits.get('quarter_hour_remaining', 'N/A')}")
        
        # 缓存信息
        print(f"\n缓存目录: {status['cache_dir']}")
        print(f"缓存文件数: {status['cache_files']}")
        
    except Exception as e:
        print(f"获取状态信息失败: {e}")
    
    print("="*60)


def cleanup_cache(sync_engine: BidirectionalSync) -> None:
    """清理缓存"""
    print("\n清理缓存文件...")
    
    days = questionary.text(
        "清理多少天前的缓存文件? (默认: 30天)",
        default="30"
    ).ask()
    
    try:
        days = int(days)
        sync_engine.sync_manager.cleanup_old_cache(days)
        print("缓存清理完成！")
    except ValueError:
        print("输入的天数无效")


def clear_garmin_session(sync_engine: BidirectionalSync) -> None:
    """清除Garmin会话"""
    sync_engine.clear_garmin_session()


def check_prerequisites(sync_engine: BidirectionalSync, directions: list = None) -> bool:
    """检查同步前提条件"""
    print("检查同步前提条件...")
    
    if not directions:
        directions = []
    
    issues = []
    required_platforms = set()
    
    # 根据同步方向确定需要检查的平台
    for direction in directions:
        if "_to_" in direction:
            source, target = direction.split("_to_")
            required_platforms.add(source)
            required_platforms.add(target)
    
    # 检查Strava配置（如果需要）
    if "strava" in required_platforms:
        if not sync_engine.strava_client.is_configured():
            issues.append("Strava API未配置")
    
    # 检查Garmin配置（如果需要）
    if "garmin" in required_platforms:
        try:
            print("检查Garmin Global配置...")
            garmin_config = sync_engine.config_manager.get_platform_config("garmin")
            if not garmin_config.get("username") or not garmin_config.get("password"):
                issues.append("Garmin Global配置不完整")
            else:
                print("Garmin Global配置检查通过，连接将在同步时建立")
        except Exception as e:
            issues.append(f"Garmin Global配置问题: {e}")
    
    # 检查Garmin CN配置（如果需要）
    if "garmin_cn" in required_platforms:
        try:
            print("检查Garmin CN配置...")
            garmin_cn_config = sync_engine.config_manager.get_platform_config("garmin_cn")
            if not garmin_cn_config.get("username") or not garmin_cn_config.get("password"):
                issues.append("Garmin CN配置不完整")
            else:
                print("Garmin CN配置检查通过，连接将在同步时建立")
        except Exception as e:
            issues.append(f"Garmin CN配置问题: {e}")
    
    # 检查OneDrive配置（如果需要）
    if "onedrive" in required_platforms:
        try:
            print("检查OneDrive连接状态...")
            if not sync_engine.config_manager.is_platform_configured("onedrive"):
                issues.append("OneDrive未配置")
            elif not sync_engine.onedrive_client.test_connection():
                issues.append("OneDrive连接失败")
        except Exception as e:
            issues.append(f"OneDrive配置问题: {e}")
    
    # 检查IGPSport配置（如果需要）
    if "igpsport" in required_platforms:
        try:
            print("检查IGPSport配置...")
            if not sync_engine.igpsport_client.is_configured():
                issues.append("IGPSport未配置")
            elif not sync_engine.igpsport_client.test_connection():
                issues.append("IGPSport连接失败")
        except Exception as e:
            issues.append(f"IGPSport配置问题: {e}")
    # 检查Intervals.icu配置（如果需要）
    if "intervals_icu" in required_platforms:
        try:
            print("检查Intervals.icu配置...")
            if not sync_engine.intervals_icu_client.is_configured():
                issues.append("Intervals.icu未配置")
            elif not sync_engine.intervals_icu_client.test_connection():
                issues.append("Intervals.icu连接失败")
        except Exception as e:
            issues.append(f"Intervals.icu配置问题: {e}")
    
    if issues:
        print("\n发现以下问题:")
        for issue in issues:
            print(f"  - {issue}")
        
        print("\n请先解决这些问题再进行同步。")
        print("参考配置文档:")
        if "strava" in required_platforms:
            print("  - Strava API: STRAVA_API_SETUP.md")
        if "garmin" in required_platforms:
            print("  - Garmin Connect: GARMIN_CONNECT_SETUP.md")
        if "onedrive" in required_platforms:
            print("  - OneDrive: 已配置，如有问题请检查访问令牌")
        if "igpsport" in required_platforms:
            print("  - IGPSport: IGPSPORT_SETUP.md")
        if "intervals_icu" in required_platforms:
            print("  - Intervals.icu: INTERVALS_ICU_SETUP.md")
        
        return False
    
    print("前提条件检查通过！")
    return True


def main():
    global DEBUG
    
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='Strava-Garmin双向同步工具')
    parser.add_argument('--debug', action='store_true', help='启用调试模式，显示详细信息')
    parser.add_argument('--auto', action='store_true', help='自动模式，使用默认设置直接同步')
    parser.add_argument('--directions', nargs='+', 
                       choices=['strava_to_garmin', 'garmin_to_strava', 'strava_to_onedrive', 'garmin_to_onedrive', 
                               'strava_to_igpsport', 'igpsport_to_intervals_icu', 'garmin_cn_to_garmin', 
                               'garmin_to_garmin_cn', 'garmin_cn_to_strava'],
                       help='指定同步方向')
    parser.add_argument('--batch-size', type=int, default=10, help='批处理大小')
    args = parser.parse_args()
    
    DEBUG = args.debug
    
    if DEBUG:
        print("调试模式已启用")
    
    try:
        # 初始化配置管理器和同步引擎
        config_manager = ConfigManager()
        sync_engine = BidirectionalSync(config_manager, DEBUG)
        
        print("欢迎使用Strava-Garmin双向同步工具！")
        
        # 自动模式
        if args.auto:
            print("\n自动同步模式")
            
            directions = args.directions or ["strava_to_garmin", "garmin_to_strava"]
            batch_size = args.batch_size
            
            if not check_prerequisites(sync_engine, directions):
                return
            
            print(f"同步方向: {', '.join(directions)}")
            print(f"批处理大小: {batch_size}")
            
            sync_engine.run_sync(directions, batch_size)
            return
        
        # 交互模式
        while True:
            try:
                action = show_main_menu()
                
                if action == "exit":
                    print("再见！")
                    break
                
                elif action == "sync":
                    print("\n准备开始双向同步...")
                    
                    # 选择同步模式
                    sync_mode = select_sync_mode()
                    
                    # 选择同步方向
                    directions = select_sync_directions()
                    
                    if not directions:
                        print("未选择任何同步方向")
                        continue
                    
                    # 检查前提条件
                    if not check_prerequisites(sync_engine, directions):
                        continue
                    
                    # 获取批处理大小
                    batch_size = select_batch_size(sync_mode == "migration")
                    
                    # 如果是历史迁移模式，检查是否需要设置起始时间
                    if sync_mode == "migration":
                        for direction in directions:
                            # 检查是否已有迁移进度
                            progress = sync_engine.sync_manager.get_migration_progress("", direction)
                            custom_start_time = sync_engine.sync_manager.db_manager.get_sync_config(f'migration_start_time_{direction}')
                            
                            if not progress and not custom_start_time:
                                # 首次迁移，让用户选择起始时间
                                print(f"\n{direction} 首次历史迁移设置")
                                start_time = select_migration_start_time(direction)
                                sync_engine.sync_manager.set_migration_start_time(direction, start_time)
                                print(f"已设置{direction}迁移起始时间: {start_time}")
                            elif custom_start_time:
                                # 已有自定义起始时间，显示当前状态
                                if progress:
                                    print(f"{direction} 迁移状态:")
                                    print(f"  初始起始时间: {custom_start_time}")
                                    print(f"  当前迁移进度: {progress}")
                                    print(f"  下次将从进度时间继续迁移")
                                else:
                                    print(f"{direction} 当前起始时间: {custom_start_time}")
                                    print(f"  尚未开始迁移，将从起始时间开始")
                                
                                reset_start_time = questionary.confirm(
                                    f"是否要重新设置 {direction} 的起始时间？",
                                    default=False
                                ).ask()
                                
                                if reset_start_time:
                                    print(f"\n重新设置 {direction} 历史迁移起始时间")
                                    start_time = select_migration_start_time(direction)
                                    sync_engine.sync_manager.set_migration_start_time(direction, start_time)
                                    # 如果有迁移进度且起始时间改变了，清除进度
                                    if progress and start_time != custom_start_time:
                                        sync_engine.sync_manager.db_manager.set_sync_config(f'migration_progress_{direction}', '')
                                        print(f"起始时间已更改，已清除{direction}的迁移进度")
                                    print(f"已设置{direction}迁移起始时间: {start_time}")
                                else:
                                    print(f"{direction} 使用现有起始时间: {custom_start_time}")
                            else:
                                # 有迁移进度但没有自定义起始时间（旧版本数据），询问是否要设置
                                print(f"{direction} 检测到旧版本迁移记录，建议设置起始时间")
                                set_start_time = questionary.confirm(
                                    f"是否要为 {direction} 设置起始时间？",
                                    default=True
                                ).ask()
                                
                                if set_start_time:
                                    print(f"\n设置 {direction} 历史迁移起始时间")
                                    start_time = select_migration_start_time(direction)
                                    sync_engine.sync_manager.set_migration_start_time(direction, start_time)
                                    print(f"已设置{direction}迁移起始时间: {start_time}")
                                else:
                                    print(f"{direction} 将使用默认行为继续迁移")
                    
                    print(f"\n将执行以下同步:")
                    mode_desc = "历史迁移" if sync_mode == "migration" else "增量同步"
                    print(f"- 同步模式: {mode_desc}")
                    print(f"- 同步方向: {', '.join(directions)}")
                    print(f"- 批次大小: {batch_size}")
                    
                    if sync_mode == "migration":
                        print("\n⚠️  历史迁移模式说明:")
                        print("- 将从设定的起始时间开始，逐步迁移历史数据")
                        print("- 每次运行只处理指定数量的活动")
                        print("- 可以多次运行，自动从上次停止的地方继续")
                        print("- 建议先用调试模式（10个活动）验证功能")
                    
                    if not questionary.confirm("确认开始同步?").ask():
                        continue
                    
                    # 执行同步
                    migration_mode = (sync_mode == "migration")
                    results = sync_engine.run_sync(directions, batch_size, migration_mode)
                
                elif action == "config":
                    sync_engine.configure_sync_rules()
                
                elif action == "status":
                    display_sync_status(sync_engine)
                
                elif action == "cleanup":
                    cleanup_cache(sync_engine)
                
                elif action == "clear_garmin_session":
                    clear_garmin_session(sync_engine)
                
            except KeyboardInterrupt:
                print("\n操作被用户中断")
                break
            except Exception as e:
                logger.error(f"操作失败: {e}")
                print(f"操作失败: {e}")
                
                if DEBUG:
                    import traceback
                    traceback.print_exc()
    
    except Exception as e:
        logger.error(f"程序初始化失败: {e}")
        print(f"程序初始化失败: {e}")
        
        if DEBUG:
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main() 