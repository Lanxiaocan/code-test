import os
import re
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Union

INPUT_DIR = "./data/input/"
OUTPUT_DIR = "./data/output/"
CONFIG_DIR = "./config/"
LOGS_DIR = "./logs/"
SCHEMA_FILE = "./config/schema.json"
ENCODING = "UTF-8"
MAX_RETRY_COUNT = 3

class DataFusionError(Exception):
    pass

class SchemaValidationError(Exception):
    pass

class FileAccessError(Exception):
    pass

class FormatConversionError(Exception):
    pass

_logger: Optional[logging.Logger] = None

def setup_logger(name: str = "data_fusion") -> logging.Logger:
    global _logger
    if _logger is not None:
        return _logger
    
    if not os.path.exists(LOGS_DIR):
        os.makedirs(LOGS_DIR, exist_ok=True)
    
    log_filename = datetime.now().strftime("%Y%m%d_%H%M%S") + ".log"
    log_path = os.path.join(LOGS_DIR, log_filename)
    
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    
    file_handler = logging.FileHandler(log_path, encoding=ENCODING)
    file_handler.setLevel(logging.DEBUG)
    
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(module)s:%(lineno)d | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    _logger = logger
    return logger

def get_logger() -> logging.Logger:
    if _logger is None:
        return setup_logger()
    return _logger

def ensure_directory(path: str) -> bool:
    try:
        if not os.path.exists(path):
            os.makedirs(path, exist_ok=True)
            get_logger().info(f"目录已创建: {path}")
        return True
    except Exception as e:
        get_logger().error(f"创建目录失败: {path}, 错误: {e}")
        return False

def read_json_file(file_path: str, readonly: bool = False) -> Dict[str, Any]:
    logger = get_logger()
    
    if not os.path.exists(file_path):
        raise FileAccessError(f"文件不存在: {file_path}")
    
    if readonly:
        if not os.access(file_path, os.R_OK):
            raise FileAccessError(f"文件不可读: {file_path}")
    
    try:
        with open(file_path, "r", encoding=ENCODING) as f:
            data = json.load(f)
        logger.debug(f"成功读取JSON文件: {file_path}")
        return data
    except json.JSONDecodeError as e:
        raise FormatConversionError(f"JSON解析失败: {file_path}, 错误: {e}")
    except Exception as e:
        raise FileAccessError(f"读取文件失败: {file_path}, 错误: {e}")

def write_json_file(file_path: str, data: Union[Dict, List], indent: int = 2) -> bool:
    logger = get_logger()
    
    dir_path = os.path.dirname(file_path)
    if dir_path and not ensure_directory(dir_path):
        return False
    
    try:
        with open(file_path, "w", encoding=ENCODING) as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        logger.info(f"成功写入JSON文件: {file_path}")
        return True
    except Exception as e:
        logger.error(f"写入JSON文件失败: {file_path}, 错误: {e}")
        return False

def write_text_file(file_path: str, content: str) -> bool:
    logger = get_logger()
    
    dir_path = os.path.dirname(file_path)
    if dir_path and not ensure_directory(dir_path):
        return False
    
    try:
        with open(file_path, "w", encoding=ENCODING) as f:
            f.write(content)
        logger.info(f"成功写入文本文件: {file_path}")
        return True
    except Exception as e:
        logger.error(f"写入文本文件失败: {file_path}, 错误: {e}")
        return False

def validate_pattern(value: str, pattern: str) -> bool:
    try:
        return bool(re.match(pattern, str(value)))
    except Exception:
        return False

def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (ValueError, TypeError):
        return default

def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (ValueError, TypeError):
        return default

def format_datetime(dt: Optional[datetime] = None, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    if dt is None:
        dt = datetime.now()
    return dt.strftime(fmt)

def calculate_percentage(part: float, total: float) -> float:
    if total == 0:
        return 0.0
    return round((part / total) * 100, 2)

def merge_dicts(dict1: Dict, dict2: Dict) -> Dict:
    result = dict1.copy()
    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_dicts(result[key], value)
        else:
            result[key] = value
    return result

def get_file_extension(file_path: str) -> str:
    _, ext = os.path.splitext(file_path)
    return ext.lower().lstrip(".")

def is_valid_file_format(file_path: str, allowed_formats: List[str]) -> bool:
    ext = get_file_extension(file_path)
    return ext in allowed_formats
