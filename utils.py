"""
工具模块 - 提供公共工具函数、日志工具、路径处理和异常处理装饰器。

本模块包含所有跨模块共享的通用功能，遵循强约束规范：
- 所有函数使用 snake_case 命名
- 常量使用全大写命名
- 提供完整的类型注解和文档字符串
"""

import os
import sys
import json
import logging
from datetime import datetime
from functools import wraps
from typing import Any, Callable, Dict, List, Optional, TypeVar
from pathlib import Path


DEFAULT_ENCODING = 'utf-8'
LOG_FORMAT = '%(asctime)s [%(levelname)s] [%(name)s] %(message)s'
DATE_FORMAT = '%Y-%m-%d %H:%M:%S'

DATA_RAW_DIR = './data/raw'
CONFIG_DIR = './config'
OUTPUT_ANALYSIS_DIR = './output/analysis'
OUTPUT_REPORT_DIR = './output/report'
LOGS_DIR = './logs'

F = TypeVar('F', bound=Callable[..., Any])


class MeterAnalysisError(Exception):
    """电表数据分析系统基础异常类。"""
    pass


class DataLoadError(MeterAnalysisError):
    """数据加载异常。"""
    pass


class ConfigLoadError(MeterAnalysisError):
    """配置加载异常。"""
    pass


class ValidationError(MeterAnalysisError):
    """数据校验异常。"""
    pass


class ReportGenerationError(MeterAnalysisError):
    """报告生成异常。"""
    pass


def setup_logger(name: str, log_file: Optional[str] = None) -> logging.Logger:
    """
    设置并返回配置好的日志记录器。
    
    Args:
        name: 日志记录器名称
        log_file: 可选的日志文件路径，如果不提供则只输出到控制台
        
    Returns:
        配置好的日志记录器实例
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    
    if logger.hasHandlers():
        logger.handlers.clear()
    
    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)
    
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    if log_file:
        ensure_directory_exists(os.path.dirname(log_file))
        file_handler = logging.FileHandler(log_file, encoding=DEFAULT_ENCODING)
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger


def get_log_file_path() -> str:
    """
    生成日志文件路径，按日期命名。
    
    Returns:
        日志文件的完整相对路径
    """
    today = datetime.now().strftime('%Y%m%d')
    return os.path.join(LOGS_DIR, f'meter_analysis_{today}.txt')


def ensure_directory_exists(directory_path: str) -> None:
    """
    确保指定目录存在，如果不存在则创建。
    
    Args:
        directory_path: 目录路径
    """
    if directory_path and not os.path.exists(directory_path):
        os.makedirs(directory_path, exist_ok=True)


def load_json_config(config_path: str, readonly: bool = True) -> Dict[str, Any]:
    """
    加载JSON配置文件。
    
    Args:
        config_path: 配置文件路径
        readonly: 是否为只读配置，用于日志记录
        
    Returns:
        配置字典
        
    Raises:
        ConfigLoadError: 配置文件加载失败时抛出
    """
    logger = logging.getLogger(__name__)
    
    try:
        if not os.path.exists(config_path):
            raise ConfigLoadError(f"配置文件不存在: {config_path}")
        
        with open(config_path, 'r', encoding=DEFAULT_ENCODING) as f:
            config = json.load(f)
        
        readonly_msg = " [只读]" if readonly else ""
        logger.debug(f"成功加载配置文件{readonly_msg}: {config_path}")
        return config
        
    except json.JSONDecodeError as e:
        raise ConfigLoadError(f"配置文件JSON格式错误 {config_path}: {e}")
    except Exception as e:
        raise ConfigLoadError(f"加载配置文件失败 {config_path}: {e}")


def validate_file_path(file_path: str, must_exist: bool = False, 
                       allowed_extensions: Optional[List[str]] = None) -> bool:
    """
    验证文件路径是否合规。
    
    Args:
        file_path: 文件路径
        must_exist: 是否要求文件必须存在
        allowed_extensions: 允许的文件扩展名列表
        
    Returns:
        验证是否通过
        
    Raises:
        ValueError: 验证失败时抛出
    """
    if not file_path:
        raise ValueError("文件路径不能为空")
    
    if os.path.isabs(file_path):
        raise ValueError(f"禁止使用绝对路径: {file_path}")
    
    if must_exist and not os.path.exists(file_path):
        raise ValueError(f"文件不存在: {file_path}")
    
    if allowed_extensions:
        ext = os.path.splitext(file_path)[1].lower()
        if ext not in allowed_extensions:
            raise ValueError(f"不支持的文件格式 '{ext}'，允许格式: {allowed_extensions}")
    
    return True


def handle_exceptions(logger: Optional[logging.Logger] = None, 
                     default_return: Any = None) -> Callable[[F], F]:
    """
    异常处理装饰器，捕获并记录异常。
    
    Args:
        logger: 日志记录器，如果不提供则使用模块日志
        default_return: 发生异常时的默认返回值
        
    Returns:
        装饰器函数
    """
    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            log = logger or logging.getLogger(__name__)
            try:
                return func(*args, **kwargs)
            except MeterAnalysisError as e:
                log.error(f"[{func.__name__}] 业务异常: {e}")
                return default_return
            except Exception as e:
                log.error(f"[{func.__name__}] 未预期异常: {e}", exc_info=True)
                return default_return
        return wrapper
    return decorator


def format_timestamp(timestamp_str: str, 
                     input_formats: Optional[List[str]] = None) -> Optional[datetime]:
    """
    解析时间戳字符串为datetime对象。
    
    Args:
        timestamp_str: 时间戳字符串
        input_formats: 可选的输入格式列表
        
    Returns:
        datetime对象，解析失败返回None
    """
    if not timestamp_str or not isinstance(timestamp_str, str):
        return None
    
    formats = input_formats or [
        '%Y-%m-%d %H:%M:%S',
        '%Y/%m/%d %H:%M:%S',
        '%Y-%m-%dT%H:%M:%S',
        '%Y-%m-%d %H:%M',
        '%Y-%m-%d'
    ]
    
    timestamp_str = timestamp_str.strip()
    
    for fmt in formats:
        try:
            return datetime.strptime(timestamp_str, fmt)
        except ValueError:
            continue
    
    return None


def safe_float_convert(value: Any, default: float = 0.0) -> float:
    """
    安全地将值转换为浮点数。
    
    Args:
        value: 待转换的值
        default: 转换失败时的默认值
        
    Returns:
        转换后的浮点数
    """
    if value is None or value == '':
        return default
    
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def safe_int_convert(value: Any, default: int = 0) -> int:
    """
    安全地将值转换为整数。
    
    Args:
        value: 待转换的值
        default: 转换失败时的默认值
        
    Returns:
        转换后的整数
    """
    if value is None or value == '':
        return default
    
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return default


def calculate_statistics(values: List[float]) -> Dict[str, float]:
    """
    计算数值列表的统计指标。
    
    Args:
        values: 数值列表
        
    Returns:
        包含统计指标的字典
    """
    if not values:
        return {
            'count': 0,
            'sum': 0.0,
            'mean': 0.0,
            'min': 0.0,
            'max': 0.0,
            'std': 0.0
        }
    
    count = len(values)
    total = sum(values)
    mean = total / count
    min_val = min(values)
    max_val = max(values)
    
    if count > 1:
        variance = sum((x - mean) ** 2 for x in values) / count
        std = variance ** 0.5
    else:
        std = 0.0
    
    return {
        'count': count,
        'sum': round(total, 2),
        'mean': round(mean, 2),
        'min': round(min_val, 2),
        'max': round(max_val, 2),
        'std': round(std, 2)
    }


def is_night_time(hour: int, night_start: int = 23, night_end: int = 6) -> bool:
    """
    判断给定小时是否为夜间时段。
    
    Args:
        hour: 小时数 (0-23)
        night_start: 夜间开始时间
        night_end: 夜间结束时间
        
    Returns:
        是否为夜间时段
    """
    if night_start <= night_end:
        return night_start <= hour < night_end
    else:
        return hour >= night_start or hour < night_end


def is_peak_hour(hour: int, morning_start: int = 7, morning_end: int = 9,
                 evening_start: int = 18, evening_end: int = 22) -> bool:
    """
    判断给定小时是否为用电高峰时段。
    
    Args:
        hour: 小时数 (0-23)
        morning_start: 早高峰开始
        morning_end: 早高峰结束
        evening_start: 晚高峰开始
        evening_end: 晚高峰结束
        
    Returns:
        是否为高峰时段
    """
    return (morning_start <= hour < morning_end) or (evening_start <= hour < evening_end)
