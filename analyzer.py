"""
分析模块 - 负责统计分析、指标计算、异常检测算法。

本模块遵循强约束规范：
- 所有类名使用 PascalCase
- 所有函数使用 snake_case
- 从 ./config/rules.json 读取检测规则（只读）
"""

import os
import logging
from typing import Any, Dict, List, Optional, Tuple
from collections import defaultdict

from utils import (
    MeterAnalysisError,
    load_json_config,
    calculate_statistics,
    is_night_time,
    is_peak_hour,
    CONFIG_DIR
)


class AnalysisError(MeterAnalysisError):
    """分析异常。"""
    pass


class Analyzer:
    """
    电表数据分析器类，负责统计计算和异常检测。
    
    Attributes:
        logger: 日志记录器实例
        rules: 检测规则配置
        analysis_results: 分析结果
    """
    
    RULES_FILE = 'rules.json'
    
    def __init__(self, custom_rules: Optional[Dict[str, Any]] = None,
                 logger: Optional[logging.Logger] = None):
        """
        初始化分析器。
        
        Args:
            custom_rules: 可选的自定义规则配置
            logger: 可选的日志记录器实例
        """
        self.logger = logger or logging.getLogger(__name__)
        self.rules = self._load_rules()
        
        if custom_rules:
            self.rules.update(custom_rules)
        
        self.analysis_results: Dict[str, Any] = {}
        self.anomalies: List[Dict[str, Any]] = []
    
    def _load_rules(self) -> Dict[str, Any]:
        """
        从配置文件加载检测规则（只读）。
        
        Returns:
            规则配置字典
            
        Raises:
            AnalysisError: 加载失败时抛出
        """
        rules_path = os.path.join(CONFIG_DIR, self.RULES_FILE)
        
        try:
            rules = load_json_config(rules_path, readonly=True)
            self.logger.info(f"成功加载检测规则 [只读]: {rules_path}")
            return rules
        except Exception as e:
            raise AnalysisError(f"加载检测规则失败: {e}")
    
    def analyze(self, data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        执行完整的数据分析流程。
        
        Args:
            data: 清洗后的数据记录列表
            
        Returns:
            分析结果字典
        """
        self.logger.info(f"开始分析 {len(data)} 条数据记录...")
        
        if not data:
            self.logger.warning("输入数据为空")
            return {}
        
        self.analysis_results = {
            'overall_statistics': self._calculate_overall_statistics(data),
            'household_statistics': self._calculate_household_statistics(data),
            'time_period_analysis': self._analyze_time_periods(data),
            'anomaly_detection': self._detect_anomalies(data)
        }
        
        self.logger.info("数据分析完成")
        return self.analysis_results
    
    def _calculate_overall_statistics(self, data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        计算整体统计指标。
        
        Args:
            data: 数据记录列表
            
        Returns:
            整体统计指标字典
        """
        voltage_values = [r['voltage'] for r in data]
        current_values = [r['current'] for r in data]
        power_values = [r['active_power'] for r in data]
        pf_values = [r['power_factor'] for r in data]
        
        total_energy = sum(power_values) / 1000
        
        return {
            'total_records': len(data),
            'total_households': len(set(r['household_id'] for r in data)),
            'voltage': calculate_statistics(voltage_values),
            'current': calculate_statistics(current_values),
            'active_power': calculate_statistics(power_values),
            'power_factor': calculate_statistics(pf_values),
            'total_energy_kwh': round(total_energy, 2),
            'avg_power_per_record': round(sum(power_values) / len(data), 2) if data else 0
        }
    
    def _calculate_household_statistics(self, data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        按住户计算统计指标。
        
        Args:
            data: 数据记录列表
            
        Returns:
            住户统计指标字典
        """
        household_data = defaultdict(list)
        for record in data:
            household_data[record['household_id']].append(record)
        
        household_stats = {}
        for household_id, records in household_data.items():
            voltage_values = [r['voltage'] for r in records]
            current_values = [r['current'] for r in records]
            power_values = [r['active_power'] for r in records]
            pf_values = [r['power_factor'] for r in records]
            
            peak_records = [r for r in records if r.get('is_peak', False)]
            night_records = [r for r in records if r.get('is_night', False)]
            
            household_stats[household_id] = {
                'record_count': len(records),
                'voltage': calculate_statistics(voltage_values),
                'current': calculate_statistics(current_values),
                'active_power': calculate_statistics(power_values),
                'power_factor': calculate_statistics(pf_values),
                'total_energy_kwh': round(sum(power_values) / 1000, 2),
                'peak_hours_records': len(peak_records),
                'night_hours_records': len(night_records),
                'peak_hours_energy': round(sum(r['active_power'] for r in peak_records) / 1000, 2),
                'night_hours_energy': round(sum(r['active_power'] for r in night_records) / 1000, 2)
            }
        
        return household_stats
    
    def _analyze_time_periods(self, data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        分析不同时段的用电情况。
        
        Args:
            data: 数据记录列表
            
        Returns:
            时段分析结果字典
        """
        hourly_data = defaultdict(list)
        for record in data:
            hourly_data[record['hour']].append(record)
        
        hourly_analysis = {}
        for hour, records in hourly_data.items():
            power_values = [r['active_power'] for r in records]
            hourly_analysis[hour] = {
                'record_count': len(records),
                'avg_power': round(sum(power_values) / len(records), 2),
                'max_power': round(max(power_values), 2),
                'total_energy': round(sum(power_values) / 1000, 2)
            }
        
        peak_hours = self.rules.get('peak_hours', {})
        morning_start = peak_hours.get('morning_start', 7)
        morning_end = peak_hours.get('morning_end', 9)
        evening_start = peak_hours.get('evening_start', 18)
        evening_end = peak_hours.get('evening_end', 22)
        
        peak_records = [
            r for r in data 
            if is_peak_hour(r['hour'], morning_start, morning_end, 
                          evening_start, evening_end)
        ]
        valley_records = [
            r for r in data 
            if 10 <= r['hour'] < 17
        ]
        night_records = [r for r in data if r.get('is_night', False)]
        
        return {
            'hourly_distribution': hourly_analysis,
            'peak_hours': {
                'record_count': len(peak_records),
                'avg_power': round(
                    sum(r['active_power'] for r in peak_records) / len(peak_records), 2
                ) if peak_records else 0,
                'total_energy': round(
                    sum(r['active_power'] for r in peak_records) / 1000, 2
                )
            },
            'valley_hours': {
                'record_count': len(valley_records),
                'avg_power': round(
                    sum(r['active_power'] for r in valley_records) / len(valley_records), 2
                ) if valley_records else 0,
                'total_energy': round(
                    sum(r['active_power'] for r in valley_records) / 1000, 2
                )
            },
            'night_hours': {
                'record_count': len(night_records),
                'avg_power': round(
                    sum(r['active_power'] for r in night_records) / len(night_records), 2
                ) if night_records else 0,
                'total_energy': round(
                    sum(r['active_power'] for r in night_records) / 1000, 2
                )
            }
        }
    
    def _detect_anomalies(self, data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        检测用电异常模式。
        
        Args:
            data: 数据记录列表
            
        Returns:
            异常检测结果字典
        """
        self.anomalies = []
        
        high_power_threshold = self.rules.get('high_power_threshold', 5000.0)
        voltage_fluctuation_limit = self.rules.get('voltage_fluctuation_limit', 10.0)
        anomaly_score_threshold = self.rules.get('anomaly_score_threshold', 0.75)
        night_config = self.rules.get('night_hours', {})
        night_start = night_config.get('start', 23)
        night_end = night_config.get('end', 6)
        
        household_data = defaultdict(list)
        for record in data:
            household_data[record['household_id']].append(record)
        
        for household_id, records in household_data.items():
            records_sorted = sorted(records, key=lambda x: x['timestamp'])
            
            for i, record in enumerate(records_sorted):
                anomaly_score = 0.0
                anomaly_reasons = []
                
                if record['active_power'] > high_power_threshold:
                    anomaly_score += 0.3
                    anomaly_reasons.append(f"高功率用电: {record['active_power']}W")
                
                if is_night_time(record['hour'], night_start, night_end):
                    if record['active_power'] > 3000:
                        anomaly_score += 0.4
                        anomaly_reasons.append(f"夜间大功率: {record['active_power']}W")
                
                if i > 0:
                    prev_record = records_sorted[i - 1]
                    voltage_change = abs(record['voltage'] - prev_record['voltage'])
                    if voltage_change > voltage_fluctuation_limit:
                        anomaly_score += 0.2
                        anomaly_reasons.append(f"电压波动: {voltage_change:.2f}V")
                    
                    power_change = abs(record['active_power'] - prev_record['active_power'])
                    if prev_record['active_power'] > 0:
                        power_change_ratio = power_change / prev_record['active_power']
                        if power_change_ratio > 2.0:
                            anomaly_score += 0.2
                            anomaly_reasons.append(f"功率突变: {power_change_ratio:.2f}倍")
                
                if record['power_factor'] < 0.85:
                    anomaly_score += 0.1
                    anomaly_reasons.append(f"功率因数偏低: {record['power_factor']}")
                
                if anomaly_score >= anomaly_score_threshold:
                    self.anomalies.append({
                        'household_id': household_id,
                        'timestamp': record['timestamp_str'],
                        'anomaly_score': round(anomaly_score, 2),
                        'reasons': anomaly_reasons,
                        'record': {
                            'voltage': record['voltage'],
                            'current': record['current'],
                            'active_power': record['active_power'],
                            'power_factor': record['power_factor']
                        }
                    })
        
        self.anomalies.sort(key=lambda x: x['anomaly_score'], reverse=True)
        
        return {
            'total_anomalies': len(self.anomalies),
            'anomaly_records': self.anomalies[:50],
            'anomaly_by_household': self._summarize_anomalies_by_household()
        }
    
    def _summarize_anomalies_by_household(self) -> Dict[str, Any]:
        """
        按住户汇总异常信息。
        
        Returns:
            住户异常汇总字典
        """
        household_anomalies = defaultdict(list)
        for anomaly in self.anomalies:
            household_anomalies[anomaly['household_id']].append(anomaly)
        
        summary = {}
        for household_id, anomalies in household_anomalies.items():
            summary[household_id] = {
                'anomaly_count': len(anomalies),
                'max_score': max(a['anomaly_score'] for a in anomalies),
                'avg_score': round(
                    sum(a['anomaly_score'] for a in anomalies) / len(anomalies), 2
                )
            }
        
        return summary
    
    def get_analysis_results(self) -> Dict[str, Any]:
        """
        获取分析结果。
        
        Returns:
            分析结果字典
        """
        return self.analysis_results.copy()
    
    def get_anomalies(self) -> List[Dict[str, Any]]:
        """
        获取所有异常记录。
        
        Returns:
            异常记录列表
        """
        return self.anomalies.copy()
    
    def get_top_anomalies(self, n: int = 10) -> List[Dict[str, Any]]:
        """
        获取评分最高的N个异常。
        
        Args:
            n: 返回数量
            
        Returns:
            前N个异常记录
        """
        return self.anomalies[:n]
