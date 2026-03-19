"""
数据校验模块 - 负责合规性校验、阈值检查、异常标记。

本模块遵循强约束规范：
- 所有类名使用 PascalCase
- 所有函数使用 snake_case
- 从 ./config/thresholds.json 读取阈值配置（只读）
"""

import os
import logging
from typing import Any, Dict, List, Optional, Tuple
from enum import Enum

from utils import (
    ValidationError,
    load_json_config,
    CONFIG_DIR,
    is_night_time
)


class ValidationStatus(Enum):
    """校验状态枚举。"""
    VALID = "valid"
    WARNING = "warning"
    INVALID = "invalid"


class DataValidator:
    """
    电表数据校验器类，负责根据阈值配置校验数据合规性。
    
    Attributes:
        logger: 日志记录器实例
        thresholds: 阈值配置字典
        validation_results: 校验结果列表
    """
    
    THRESHOLDS_FILE = 'thresholds.json'
    
    def __init__(self, custom_thresholds: Optional[Dict[str, Any]] = None,
                 logger: Optional[logging.Logger] = None):
        """
        初始化数据校验器。
        
        Args:
            custom_thresholds: 可选的自定义阈值配置
            logger: 可选的日志记录器实例
        """
        self.logger = logger or logging.getLogger(__name__)
        self.thresholds = self._load_thresholds()
        
        if custom_thresholds:
            self.thresholds.update(custom_thresholds)
        
        self.validation_results: List[Dict[str, Any]] = []
        self.validation_stats = {
            'total_checked': 0,
            'valid_count': 0,
            'warning_count': 0,
            'invalid_count': 0,
            'anomaly_types': {}
        }
    
    def _load_thresholds(self) -> Dict[str, Any]:
        """
        从配置文件加载阈值配置（只读）。
        
        Returns:
            阈值配置字典
            
        Raises:
            ValidationError: 加载失败时抛出
        """
        config_path = os.path.join(CONFIG_DIR, self.THRESHOLDS_FILE)
        
        try:
            thresholds = load_json_config(config_path, readonly=True)
            self.logger.info(f"成功加载阈值配置 [只读]: {config_path}")
            return thresholds
        except Exception as e:
            raise ValidationError(f"加载阈值配置失败: {e}")
    
    def validate_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        校验单条数据记录的合规性。
        
        Args:
            record: 数据记录字典
            
        Returns:
            包含校验结果的字典
        """
        self.validation_stats['total_checked'] += 1
        
        household_id = record.get('household_id', 'unknown')
        timestamp_str = record.get('timestamp_str', 'unknown')
        
        violations = []
        warnings = []
        
        voltage = record.get('voltage', 0)
        voltage_check = self._check_voltage(voltage)
        if voltage_check == ValidationStatus.INVALID:
            violations.append(f"电压超限: {voltage}V")
        elif voltage_check == ValidationStatus.WARNING:
            warnings.append(f"电压接近阈值: {voltage}V")
        
        current = record.get('current', 0)
        current_check = self._check_current(current)
        if current_check == ValidationStatus.INVALID:
            violations.append(f"电流超限: {current}A")
        
        power_factor = record.get('power_factor', 0)
        pf_check = self._check_power_factor(power_factor)
        if pf_check == ValidationStatus.INVALID:
            violations.append(f"功率因数异常: {power_factor}")
        elif pf_check == ValidationStatus.WARNING:
            warnings.append(f"功率因数偏低: {power_factor}")
        
        active_power = record.get('active_power', 0)
        power_check = self._check_active_power(active_power)
        if power_check == ValidationStatus.INVALID:
            violations.append(f"有功功率超限: {active_power}W")
        
        reactive_power = record.get('reactive_power', 0)
        reactive_check = self._check_reactive_power(reactive_power)
        if reactive_check == ValidationStatus.INVALID:
            violations.append(f"无功功率超限: {reactive_power}var")
        
        is_night = record.get('is_night', False)
        if is_night and active_power > 3000:
            warnings.append(f"夜间大功率用电: {active_power}W")
            self._record_anomaly_type('night_high_power')
        
        if len(violations) > 0:
            status = ValidationStatus.INVALID
            self.validation_stats['invalid_count'] += 1
        elif len(warnings) > 0:
            status = ValidationStatus.WARNING
            self.validation_stats['warning_count'] += 1
        else:
            status = ValidationStatus.VALID
            self.validation_stats['valid_count'] += 1
        
        result = {
            'household_id': household_id,
            'timestamp': timestamp_str,
            'status': status.value,
            'violations': violations,
            'warnings': warnings,
            'is_valid': status != ValidationStatus.INVALID,
            'record': record
        }
        
        self.validation_results.append(result)
        
        for v in violations:
            self._record_anomaly_type(f"violation_{v.split(':')[0]}")
        
        return result
    
    def validate_batch(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        批量校验数据记录。
        
        Args:
            records: 数据记录列表
            
        Returns:
            校验结果列表
        """
        self.logger.info(f"开始批量校验 {len(records)} 条记录...")
        
        self.validation_results = []
        self.validation_stats = {
            'total_checked': 0,
            'valid_count': 0,
            'warning_count': 0,
            'invalid_count': 0,
            'anomaly_types': {}
        }
        
        results = []
        for record in records:
            result = self.validate_record(record)
            results.append(result)
        
        self.logger.info(
            f"校验完成: 总计={self.validation_stats['total_checked']}, "
            f"有效={self.validation_stats['valid_count']}, "
            f"警告={self.validation_stats['warning_count']}, "
            f"无效={self.validation_stats['invalid_count']}"
        )
        
        return results
    
    def _check_voltage(self, voltage: float) -> ValidationStatus:
        """
        校验电压值。
        
        Args:
            voltage: 电压值
            
        Returns:
            校验状态
        """
        voltage_config = self.thresholds.get('voltage', {})
        min_v = voltage_config.get('min', 198.0)
        max_v = voltage_config.get('max', 242.0)
        
        if voltage < min_v or voltage > max_v:
            return ValidationStatus.INVALID
        
        warning_range = (max_v - min_v) * 0.05
        if voltage < min_v + warning_range or voltage > max_v - warning_range:
            return ValidationStatus.WARNING
        
        return ValidationStatus.VALID
    
    def _check_current(self, current: float) -> ValidationStatus:
        """
        校验电流值。
        
        Args:
            current: 电流值
            
        Returns:
            校验状态
        """
        current_config = self.thresholds.get('current', {})
        min_c = current_config.get('min', 0.0)
        max_c = current_config.get('max', 60.0)
        
        if current < min_c or current > max_c:
            return ValidationStatus.INVALID
        
        return ValidationStatus.VALID
    
    def _check_power_factor(self, power_factor: float) -> ValidationStatus:
        """
        校验功率因数。
        
        Args:
            power_factor: 功率因数值
            
        Returns:
            校验状态
        """
        pf_config = self.thresholds.get('power_factor', {})
        min_pf = pf_config.get('min', 0.8)
        max_pf = pf_config.get('max', 1.0)
        
        if power_factor < min_pf or power_factor > max_pf:
            return ValidationStatus.INVALID
        
        if power_factor < min_pf + 0.05:
            return ValidationStatus.WARNING
        
        return ValidationStatus.VALID
    
    def _check_active_power(self, power: float) -> ValidationStatus:
        """
        校验有功功率。
        
        Args:
            power: 有功功率值
            
        Returns:
            校验状态
        """
        power_config = self.thresholds.get('active_power', {})
        max_p = power_config.get('max', 13200.0)
        
        if power < 0 or power > max_p:
            return ValidationStatus.INVALID
        
        return ValidationStatus.VALID
    
    def _check_reactive_power(self, power: float) -> ValidationStatus:
        """
        校验无功功率。
        
        Args:
            power: 无功功率值
            
        Returns:
            校验状态
        """
        power_config = self.thresholds.get('reactive_power', {})
        max_p = power_config.get('max', 5000.0)
        
        if power < 0 or power > max_p:
            return ValidationStatus.INVALID
        
        return ValidationStatus.VALID
    
    def _record_anomaly_type(self, anomaly_type: str) -> None:
        """
        记录异常类型统计。
        
        Args:
            anomaly_type: 异常类型
        """
        if anomaly_type not in self.validation_stats['anomaly_types']:
            self.validation_stats['anomaly_types'][anomaly_type] = 0
        self.validation_stats['anomaly_types'][anomaly_type] += 1
    
    def get_validation_statistics(self) -> Dict[str, Any]:
        """
        获取校验统计信息。
        
        Returns:
            校验统计信息字典
        """
        return self.validation_stats.copy()
    
    def get_invalid_records(self) -> List[Dict[str, Any]]:
        """
        获取所有无效记录。
        
        Returns:
            无效记录列表
        """
        return [
            result for result in self.validation_results
            if result['status'] == ValidationStatus.INVALID.value
        ]
    
    def get_warning_records(self) -> List[Dict[str, Any]]:
        """
        获取所有警告记录。
        
        Returns:
            警告记录列表
        """
        return [
            result for result in self.validation_results
            if result['status'] == ValidationStatus.WARNING.value
        ]
    
    def get_household_validation_summary(self, household_id: str) -> Dict[str, Any]:
        """
        获取指定住户的校验汇总信息。
        
        Args:
            household_id: 住户ID
            
        Returns:
            校验汇总信息字典
        """
        household_results = [
            r for r in self.validation_results
            if r['household_id'] == household_id
        ]
        
        if not household_results:
            return {
                'household_id': household_id,
                'total_records': 0,
                'valid_count': 0,
                'warning_count': 0,
                'invalid_count': 0
            }
        
        valid_count = sum(1 for r in household_results if r['is_valid'])
        warning_count = sum(1 for r in household_results if r['warnings'])
        invalid_count = len(household_results) - valid_count
        
        return {
            'household_id': household_id,
            'total_records': len(household_results),
            'valid_count': valid_count,
            'warning_count': warning_count,
            'invalid_count': invalid_count,
            'valid_rate': round(valid_count / len(household_results) * 100, 2)
        }
