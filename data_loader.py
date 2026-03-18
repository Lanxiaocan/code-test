"""
数据加载模块 - 负责CSV数据读取、格式校验、字段解析和编码处理。

本模块遵循强约束规范：
- 仅支持从 ./data/raw/ 目录读取 .csv 文件
- 禁止使用绝对路径
- 所有类名使用 PascalCase
- 所有函数使用 snake_case
"""

import os
import csv
import logging
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime

from utils import (
    DataLoadError,
    validate_file_path,
    format_timestamp,
    safe_float_convert,
    DATA_RAW_DIR,
    DEFAULT_ENCODING
)


class DataLoader:
    """
    电表数据加载器类，负责从CSV文件加载和解析电表数据。
    
    Attributes:
        logger: 日志记录器实例
        required_fields: CSV文件必须包含的字段列表
        field_types: 字段类型映射
    """
    
    REQUIRED_FIELDS = [
        'household_id',
        'timestamp',
        'voltage',
        'current',
        'active_power',
        'reactive_power',
        'power_factor'
    ]
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        初始化数据加载器。
        
        Args:
            logger: 可选的日志记录器实例
        """
        self.logger = logger or logging.getLogger(__name__)
        self._loaded_data: List[Dict[str, Any]] = []
        self._load_stats = {
            'total_rows': 0,
            'valid_rows': 0,
            'invalid_rows': 0,
            'errors': []
        }
    
    def load_csv_data(self, filename: str) -> List[Dict[str, Any]]:
        """
        从CSV文件加载电表数据。
        
        Args:
            filename: CSV文件名（不含路径）
            
        Returns:
            解析后的数据记录列表
            
        Raises:
            DataLoadError: 数据加载失败时抛出
        """
        file_path = os.path.join(DATA_RAW_DIR, filename)
        
        try:
            validate_file_path(
                file_path, 
                must_exist=True, 
                allowed_extensions=['.csv']
            )
        except ValueError as e:
            raise DataLoadError(f"文件路径验证失败: {e}")
        
        self.logger.info(f"开始加载数据文件: {file_path}")
        
        try:
            with open(file_path, 'r', encoding=DEFAULT_ENCODING, newline='') as f:
                reader = csv.DictReader(f)
                
                self._validate_headers(reader.fieldnames)
                
                self._loaded_data = []
                self._load_stats = {
                    'total_rows': 0,
                    'valid_rows': 0,
                    'invalid_rows': 0,
                    'errors': []
                }
                
                for row_num, row in enumerate(reader, start=2):
                    self._load_stats['total_rows'] += 1
                    
                    parsed_record = self._parse_row(row, row_num)
                    if parsed_record:
                        self._loaded_data.append(parsed_record)
                        self._load_stats['valid_rows'] += 1
                    else:
                        self._load_stats['invalid_rows'] += 1
                
                self.logger.info(
                    f"数据加载完成: 总行数={self._load_stats['total_rows']}, "
                    f"有效行数={self._load_stats['valid_rows']}, "
                    f"无效行数={self._load_stats['invalid_rows']}"
                )
                
                return self._loaded_data
                
        except FileNotFoundError:
            raise DataLoadError(f"文件未找到: {file_path}")
        except PermissionError:
            raise DataLoadError(f"无权限读取文件: {file_path}")
        except Exception as e:
            raise DataLoadError(f"读取CSV文件失败: {e}")
    
    def _validate_headers(self, fieldnames: Optional[List[str]]) -> None:
        """
        验证CSV文件表头是否包含所有必需字段。
        
        Args:
            fieldnames: CSV文件的字段名列表
            
        Raises:
            DataLoadError: 缺少必需字段时抛出
        """
        if not fieldnames:
            raise DataLoadError("CSV文件缺少表头")
        
        missing_fields = [
            field for field in self.REQUIRED_FIELDS 
            if field not in fieldnames
        ]
        
        if missing_fields:
            raise DataLoadError(
                f"CSV文件缺少必需字段: {', '.join(missing_fields)}"
            )
        
        self.logger.debug(f"表头验证通过，字段: {fieldnames}")
    
    def _parse_row(self, row: Dict[str, str], row_num: int) -> Optional[Dict[str, Any]]:
        """
        解析单行CSV数据。
        
        Args:
            row: CSV行数据字典
            row_num: 行号（用于错误报告）
            
        Returns:
            解析后的记录字典，解析失败返回None
        """
        try:
            household_id = row.get('household_id', '').strip()
            if not household_id:
                self._record_error(row_num, "住户ID为空")
                return None
            
            timestamp_str = row.get('timestamp', '').strip()
            timestamp = format_timestamp(timestamp_str)
            if not timestamp:
                self._record_error(row_num, f"时间格式无效: {timestamp_str}")
                return None
            
            voltage = safe_float_convert(row.get('voltage'))
            current = safe_float_convert(row.get('current'))
            active_power = safe_float_convert(row.get('active_power'))
            reactive_power = safe_float_convert(row.get('reactive_power'))
            power_factor = safe_float_convert(row.get('power_factor'))
            
            return {
                'household_id': household_id,
                'timestamp': timestamp,
                'timestamp_str': timestamp_str,
                'voltage': voltage,
                'current': current,
                'active_power': active_power,
                'reactive_power': reactive_power,
                'power_factor': power_factor,
                'hour': timestamp.hour,
                'date': timestamp.strftime('%Y-%m-%d'),
                'raw_data': row
            }
            
        except Exception as e:
            self._record_error(row_num, f"解析异常: {e}")
            return None
    
    def _record_error(self, row_num: int, message: str) -> None:
        """
        记录加载错误信息。
        
        Args:
            row_num: 出错行号
            message: 错误信息
        """
        error_msg = f"第{row_num}行: {message}"
        self._load_stats['errors'].append(error_msg)
        self.logger.warning(error_msg)
    
    def get_load_statistics(self) -> Dict[str, Any]:
        """
        获取数据加载统计信息。
        
        Returns:
            加载统计信息字典
        """
        return self._load_stats.copy()
    
    def get_household_ids(self) -> List[str]:
        """
        获取所有住户ID列表。
        
        Returns:
            住户ID列表（去重）
        """
        if not self._loaded_data:
            return []
        return list(set(record['household_id'] for record in self._loaded_data))
    
    def get_data_by_household(self, household_id: str) -> List[Dict[str, Any]]:
        """
        获取指定住户的所有数据记录。
        
        Args:
            household_id: 住户ID
            
        Returns:
            该住户的数据记录列表
        """
        return [
            record for record in self._loaded_data
            if record['household_id'] == household_id
        ]
    
    def get_data_by_date_range(self, start_date: str, 
                               end_date: str) -> List[Dict[str, Any]]:
        """
        获取指定日期范围内的数据记录。
        
        Args:
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
            
        Returns:
            日期范围内的数据记录列表
        """
        return [
            record for record in self._loaded_data
            if start_date <= record['date'] <= end_date
        ]
