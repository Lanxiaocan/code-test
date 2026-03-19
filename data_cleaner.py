"""
数据清洗模块 - 负责数据清洗、空值处理、异常值过滤和时间格式统一。

本模块遵循强约束规范：
- 所有类名使用 PascalCase
- 所有函数使用 snake_case
- 常量使用全大写
"""

import logging
from typing import Any, Dict, List, Optional, Callable
from datetime import datetime

from utils import (
    MeterAnalysisError,
    safe_float_convert,
    calculate_statistics
)


class DataCleanError(MeterAnalysisError):
    """数据清洗异常。"""
    pass


class DataCleaner:
    """
    电表数据清洗器类，负责清洗和预处理电表数据。
    
    Attributes:
        logger: 日志记录器实例
        cleaning_rules: 清洗规则配置
        cleaning_stats: 清洗统计信息
    """
    
    DEFAULT_RULES = {
        'remove_negative_values': True,
        'remove_zero_voltage': True,
        'remove_zero_current_with_power': True,
        'remove_extreme_outliers': True,
        'outlier_std_threshold': 3.0
    }
    
    def __init__(self, rules: Optional[Dict[str, Any]] = None, 
                 logger: Optional[logging.Logger] = None):
        """
        初始化数据清洗器。
        
        Args:
            rules: 可选的清洗规则配置
            logger: 可选的日志记录器实例
        """
        self.logger = logger or logging.getLogger(__name__)
        self.cleaning_rules = {**self.DEFAULT_RULES, **(rules or {})}
        self.cleaning_stats = {
            'input_records': 0,
            'output_records': 0,
            'removed_records': 0,
            'removal_reasons': {}
        }
        self._cleaned_data: List[Dict[str, Any]] = []
    
    def clean_data(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        执行数据清洗流程。
        
        Args:
            data: 原始数据记录列表
            
        Returns:
            清洗后的数据记录列表
        """
        self.logger.info("开始数据清洗...")
        
        self.cleaning_stats = {
            'input_records': len(data),
            'output_records': 0,
            'removed_records': 0,
            'removal_reasons': {}
        }
        
        if not data:
            self.logger.warning("输入数据为空")
            return []
        
        cleaned_records = []
        
        for record in data:
            cleaned_record = self._clean_record(record)
            if cleaned_record:
                cleaned_records.append(cleaned_record)
        
        if self.cleaning_rules.get('remove_extreme_outliers'):
            cleaned_records = self._remove_outliers(cleaned_records)
        
        self._cleaned_data = cleaned_records
        self.cleaning_stats['output_records'] = len(cleaned_records)
        self.cleaning_stats['removed_records'] = (
            self.cleaning_stats['input_records'] - len(cleaned_records)
        )
        
        self.logger.info(
            f"数据清洗完成: 输入={self.cleaning_stats['input_records']}, "
            f"输出={self.cleaning_stats['output_records']}, "
            f"移除={self.cleaning_stats['removed_records']}"
        )
        
        return cleaned_records
    
    def _clean_record(self, record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        清洗单条数据记录。
        
        Args:
            record: 原始数据记录
            
        Returns:
            清洗后的记录，如不符合要求返回None
        """
        household_id = record.get('household_id')
        if not household_id or not isinstance(household_id, str):
            self._record_removal('invalid_household_id')
            return None
        
        timestamp = record.get('timestamp')
        if not isinstance(timestamp, datetime):
            self._record_removal('invalid_timestamp')
            return None
        
        voltage = record.get('voltage', 0)
        current = record.get('current', 0)
        active_power = record.get('active_power', 0)
        reactive_power = record.get('reactive_power', 0)
        power_factor = record.get('power_factor', 0)
        
        if self.cleaning_rules.get('remove_negative_values'):
            if voltage < 0 or current < 0 or active_power < 0:
                self._record_removal('negative_values')
                return None
        
        if self.cleaning_rules.get('remove_zero_voltage'):
            if voltage == 0:
                self._record_removal('zero_voltage')
                return None
        
        if self.cleaning_rules.get('remove_zero_current_with_power'):
            if current == 0 and active_power > 0:
                self._record_removal('zero_current_with_power')
                return None
        
        if power_factor < 0 or power_factor > 1:
            self._record_removal('invalid_power_factor')
            return None
        
        calculated_power = voltage * current * power_factor
        if active_power > 0:
            power_diff_ratio = abs(calculated_power - active_power) / active_power
            if power_diff_ratio > 0.5:
                self._record_removal('power_mismatch')
                return None
        
        return {
            'household_id': household_id,
            'timestamp': timestamp,
            'timestamp_str': record.get('timestamp_str', ''),
            'voltage': round(voltage, 2),
            'current': round(current, 2),
            'active_power': round(active_power, 2),
            'reactive_power': round(reactive_power, 2),
            'power_factor': round(power_factor, 2),
            'hour': timestamp.hour,
            'date': timestamp.strftime('%Y-%m-%d'),
            'is_night': timestamp.hour >= 23 or timestamp.hour < 6,
            'is_peak': (7 <= timestamp.hour < 9) or (18 <= timestamp.hour < 22)
        }
    
    def _remove_outliers(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        使用统计方法移除极端异常值。
        
        Args:
            data: 数据记录列表
            
        Returns:
            移除异常值后的数据列表
        """
        if len(data) < 10:
            return data
        
        voltage_values = [r['voltage'] for r in data]
        current_values = [r['current'] for r in data]
        
        voltage_stats = calculate_statistics(voltage_values)
        current_stats = calculate_statistics(current_values)
        
        threshold = self.cleaning_rules.get('outlier_std_threshold', 3.0)
        
        voltage_mean = voltage_stats['mean']
        voltage_std = voltage_stats['std']
        current_mean = current_stats['mean']
        current_std = current_stats['std']
        
        cleaned_data = []
        for record in data:
            voltage = record['voltage']
            current = record['current']
            
            is_voltage_outlier = (
                voltage_std > 0 and 
                abs(voltage - voltage_mean) > threshold * voltage_std
            )
            is_current_outlier = (
                current_std > 0 and 
                abs(current - current_mean) > threshold * current_std
            )
            
            if is_voltage_outlier or is_current_outlier:
                self._record_removal('statistical_outlier')
                continue
            
            cleaned_data.append(record)
        
        return cleaned_data
    
    def _record_removal(self, reason: str) -> None:
        """
        记录数据移除原因。
        
        Args:
            reason: 移除原因代码
        """
        if reason not in self.cleaning_stats['removal_reasons']:
            self.cleaning_stats['removal_reasons'][reason] = 0
        self.cleaning_stats['removal_reasons'][reason] += 1
    
    def get_cleaning_statistics(self) -> Dict[str, Any]:
        """
        获取数据清洗统计信息。
        
        Returns:
            清洗统计信息字典
        """
        return self.cleaning_stats.copy()
    
    def get_data_by_household(self, household_id: str) -> List[Dict[str, Any]]:
        """
        获取指定住户的清洗后数据。
        
        Args:
            household_id: 住户ID
            
        Returns:
            该住户的清洗后数据列表
        """
        return [
            record for record in self._cleaned_data
            if record['household_id'] == household_id
        ]
    
    def get_data_by_time_period(self, start_hour: int, 
                                end_hour: int) -> List[Dict[str, Any]]:
        """
        获取指定时间段的数据。
        
        Args:
            start_hour: 开始小时
            end_hour: 结束小时
            
        Returns:
            该时间段的数据列表
        """
        return [
            record for record in self._cleaned_data
            if start_hour <= record['hour'] < end_hour
        ]
