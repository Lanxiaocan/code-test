"""
报告生成模块 - 负责JSON结果生成、Markdown报告生成、文件写入。

本模块遵循强约束规范：
- 输出JSON到 ./output/analysis/ 目录
- 输出Markdown到 ./output/report/ 目录
- 所有类名使用 PascalCase
- 所有函数使用 snake_case
"""

import os
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from utils import (
    ReportGenerationError,
    ensure_directory_exists,
    validate_file_path,
    OUTPUT_ANALYSIS_DIR,
    OUTPUT_REPORT_DIR,
    DEFAULT_ENCODING
)


class DateTimeEncoder(json.JSONEncoder):
    """自定义JSON编码器，处理datetime对象序列化。"""
    def default(self, obj: Any) -> Any:
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)


class ReportGenerator:
    """
    报告生成器类，负责生成JSON结构化结果和Markdown可读性报告。
    
    Attributes:
        logger: 日志记录器实例
        generation_stats: 生成统计信息
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        初始化报告生成器。
        
        Args:
            logger: 可选的日志记录器实例
        """
        self.logger = logger or logging.getLogger(__name__)
        self.generation_stats = {
            'files_generated': [],
            'errors': []
        }
    
    def generate_json_report(self, data: Dict[str, Any], 
                            filename: str) -> str:
        """
        生成JSON格式报告。
        
        Args:
            data: 报告数据字典
            filename: 输出文件名
            
        Returns:
            生成的文件路径
            
        Raises:
            ReportGenerationError: 生成失败时抛出
        """
        if not filename.endswith('.json'):
            filename += '.json'
        
        file_path = os.path.join(OUTPUT_ANALYSIS_DIR, filename)
        
        try:
            ensure_directory_exists(OUTPUT_ANALYSIS_DIR)
            
            report_data = {
                'generated_at': datetime.now().isoformat(),
                'data': data
            }
            
            with open(file_path, 'w', encoding=DEFAULT_ENCODING) as f:
                json.dump(report_data, f, ensure_ascii=False, indent=2, cls=DateTimeEncoder)
            
            self.generation_stats['files_generated'].append(file_path)
            self.logger.info(f"JSON报告已生成: {file_path}")
            return file_path
            
        except Exception as e:
            error_msg = f"生成JSON报告失败: {e}"
            self.generation_stats['errors'].append(error_msg)
            raise ReportGenerationError(error_msg)
    
    def generate_markdown_report(self, title: str, content: str,
                                 filename: str) -> str:
        """
        生成Markdown格式报告。
        
        Args:
            title: 报告标题
            content: 报告内容
            filename: 输出文件名
            
        Returns:
            生成的文件路径
            
        Raises:
            ReportGenerationError: 生成失败时抛出
        """
        if not filename.endswith('.md'):
            filename += '.md'
        
        file_path = os.path.join(OUTPUT_REPORT_DIR, filename)
        
        try:
            ensure_directory_exists(OUTPUT_REPORT_DIR)
            
            md_content = self._build_markdown_document(title, content)
            
            with open(file_path, 'w', encoding=DEFAULT_ENCODING) as f:
                f.write(md_content)
            
            self.generation_stats['files_generated'].append(file_path)
            self.logger.info(f"Markdown报告已生成: {file_path}")
            return file_path
            
        except Exception as e:
            error_msg = f"生成Markdown报告失败: {e}"
            self.generation_stats['errors'].append(error_msg)
            raise ReportGenerationError(error_msg)
    
    def _build_markdown_document(self, title: str, content: str) -> str:
        """
        构建完整的Markdown文档。
        
        Args:
            title: 文档标题
            content: 文档内容
            
        Returns:
            完整的Markdown文档字符串
        """
        header = f"""# {title}

> 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

"""
        footer = """

---

*本报告由智能电表能耗数据分析系统自动生成*
"""
        return header + content + footer
    
    def generate_full_analysis_report(self, 
                                      cleaned_data: List[Dict[str, Any]],
                                      validation_results: Dict[str, Any],
                                      analysis_results: Dict[str, Any],
                                      load_stats: Dict[str, Any],
                                      clean_stats: Dict[str, Any]) -> Dict[str, str]:
        """
        生成完整的分析报告套件。
        
        Args:
            cleaned_data: 清洗后的数据
            validation_results: 校验结果
            analysis_results: 分析结果
            load_stats: 加载统计
            clean_stats: 清洗统计
            
        Returns:
            生成的文件路径字典
        """
        self.logger.info("开始生成完整分析报告套件...")
        
        generated_files = {}
        
        try:
            cleaned_data_path = self.generate_json_report(
                {'records': cleaned_data},
                'cleaned_data.json'
            )
            generated_files['cleaned_data'] = cleaned_data_path
            
            statistics_data = {
                'overall': analysis_results.get('overall_statistics', {}),
                'by_household': analysis_results.get('household_statistics', {}),
                'by_time_period': analysis_results.get('time_period_analysis', {})
            }
            statistics_path = self.generate_json_report(
                statistics_data,
                'statistics.json'
            )
            generated_files['statistics'] = statistics_path
            
            anomalies_data = analysis_results.get('anomaly_detection', {})
            anomalies_path = self.generate_json_report(
                anomalies_data,
                'anomalies.json'
            )
            generated_files['anomalies'] = anomalies_path
            
            md_content = self._build_analysis_markdown_content(
                cleaned_data,
                validation_results,
                analysis_results,
                load_stats,
                clean_stats
            )
            
            today = datetime.now().strftime('%Y%m%d')
            md_path = self.generate_markdown_report(
                '智能电表能耗数据分析报告',
                md_content,
                f'analysis_report_{today}.md'
            )
            generated_files['markdown_report'] = md_path
            
            self.logger.info("完整分析报告套件生成完成")
            return generated_files
            
        except Exception as e:
            self.logger.error(f"生成报告套件失败: {e}")
            raise ReportGenerationError(f"生成报告套件失败: {e}")
    
    def _build_analysis_markdown_content(self,
                                         cleaned_data: List[Dict[str, Any]],
                                         validation_results: Dict[str, Any],
                                         analysis_results: Dict[str, Any],
                                         load_stats: Dict[str, Any],
                                         clean_stats: Dict[str, Any]) -> str:
        """
        构建分析报告的Markdown内容。
        
        Args:
            cleaned_data: 清洗后的数据
            validation_results: 校验结果
            analysis_results: 分析结果
            load_stats: 加载统计
            clean_stats: 清洗统计
            
        Returns:
            Markdown内容字符串
        """
        sections = []
        
        sections.append(self._build_summary_section(
            load_stats, clean_stats, validation_results
        ))
        
        sections.append(self._build_statistics_section(analysis_results))
        
        sections.append(self._build_validation_section(validation_results))
        
        sections.append(self._build_anomaly_section(analysis_results))
        
        sections.append(self._build_household_section(analysis_results))
        
        return '\n\n'.join(sections)
    
    def _build_summary_section(self, load_stats: Dict[str, Any],
                               clean_stats: Dict[str, Any],
                               validation_results: Dict[str, Any]) -> str:
        """
        构建摘要部分。
        """
        val_stats = validation_results.get('validation_stats', {})
        
        return f"""## 1. 数据概览

### 1.1 数据加载统计
| 指标 | 数值 |
|------|------|
| 总行数 | {load_stats.get('total_rows', 0)} |
| 有效行数 | {load_stats.get('valid_rows', 0)} |
| 无效行数 | {load_stats.get('invalid_rows', 0)} |

### 1.2 数据清洗统计
| 指标 | 数值 |
|------|------|
| 输入记录数 | {clean_stats.get('input_records', 0)} |
| 输出记录数 | {clean_stats.get('output_records', 0)} |
| 移除记录数 | {clean_stats.get('removed_records', 0)} |

### 1.3 数据校验统计
| 指标 | 数值 |
|------|------|
| 校验记录总数 | {val_stats.get('total_checked', 0)} |
| 有效记录 | {val_stats.get('valid_count', 0)} |
| 警告记录 | {val_stats.get('warning_count', 0)} |
| 无效记录 | {val_stats.get('invalid_count', 0)} |
"""
    
    def _build_statistics_section(self, analysis_results: Dict[str, Any]) -> str:
        """
        构建统计分析部分。
        """
        overall = analysis_results.get('overall_statistics', {})
        voltage_stats = overall.get('voltage', {})
        current_stats = overall.get('current', {})
        power_stats = overall.get('active_power', {})
        
        return f"""## 2. 整体统计分析

### 2.1 基本统计
| 指标 | 数值 |
|------|------|
| 总记录数 | {overall.get('total_records', 0)} |
| 住户数量 | {overall.get('total_households', 0)} |
| 总用电量 (kWh) | {overall.get('total_energy_kwh', 0)} |
| 平均功率 (W) | {overall.get('avg_power_per_record', 0)} |

### 2.2 电压统计 (V)
| 指标 | 数值 |
|------|------|
| 平均值 | {voltage_stats.get('mean', 0)} |
| 最小值 | {voltage_stats.get('min', 0)} |
| 最大值 | {voltage_stats.get('max', 0)} |
| 标准差 | {voltage_stats.get('std', 0)} |

### 2.3 电流统计 (A)
| 指标 | 数值 |
|------|------|
| 平均值 | {current_stats.get('mean', 0)} |
| 最小值 | {current_stats.get('min', 0)} |
| 最大值 | {current_stats.get('max', 0)} |
| 标准差 | {current_stats.get('std', 0)} |

### 2.4 有功功率统计 (W)
| 指标 | 数值 |
|------|------|
| 平均值 | {power_stats.get('mean', 0)} |
| 最小值 | {power_stats.get('min', 0)} |
| 最大值 | {power_stats.get('max', 0)} |
| 标准差 | {power_stats.get('std', 0)} |
"""
    
    def _build_validation_section(self, validation_results: Dict[str, Any]) -> str:
        """
        构建校验结果部分。
        """
        val_stats = validation_results.get('validation_stats', {})
        anomaly_types = val_stats.get('anomaly_types', {})
        
        anomaly_rows = []
        for anomaly_type, count in sorted(anomaly_types.items(), 
                                          key=lambda x: x[1], reverse=True)[:10]:
            anomaly_rows.append(f"| {anomaly_type} | {count} |")
        
        anomaly_table = '\n'.join(anomaly_rows) if anomaly_rows else "| 无 | - |"
        
        return f"""## 3. 数据校验结果

### 3.1 校验汇总
| 状态 | 数量 | 占比 |
|------|------|------|
| 有效 | {val_stats.get('valid_count', 0)} | {self._calc_percentage(val_stats.get('valid_count', 0), val_stats.get('total_checked', 0))}% |
| 警告 | {val_stats.get('warning_count', 0)} | {self._calc_percentage(val_stats.get('warning_count', 0), val_stats.get('total_checked', 0))}% |
| 无效 | {val_stats.get('invalid_count', 0)} | {self._calc_percentage(val_stats.get('invalid_count', 0), val_stats.get('total_checked', 0))}% |

### 3.2 异常类型分布 (Top 10)
| 异常类型 | 数量 |
|----------|------|
{anomaly_table}
"""
    
    def _build_anomaly_section(self, analysis_results: Dict[str, Any]) -> str:
        """
        构建异常检测部分。
        """
        anomaly_detection = analysis_results.get('anomaly_detection', {})
        total_anomalies = anomaly_detection.get('total_anomalies', 0)
        anomaly_records = anomaly_detection.get('anomaly_records', [])[:10]
        
        anomaly_rows = []
        for anomaly in anomaly_records:
            reasons = ', '.join(anomaly.get('reasons', []))
            anomaly_rows.append(
                f"| {anomaly.get('household_id', 'N/A')} | "
                f"{anomaly.get('timestamp', 'N/A')} | "
                f"{anomaly.get('anomaly_score', 0)} | "
                f"{reasons[:50]}... |"
            )
        
        anomaly_table = '\n'.join(anomaly_rows) if anomaly_rows else "| 无 | - | - | - |"
        
        return f"""## 4. 异常检测结果

### 4.1 异常汇总
| 指标 | 数值 |
|------|------|
| 异常记录总数 | {total_anomalies} |

### 4.2 高风险异常记录 (Top 10)
| 住户ID | 时间戳 | 异常评分 | 原因 |
|--------|--------|----------|------|
{anomaly_table}
"""
    
    def _build_household_section(self, analysis_results: Dict[str, Any]) -> str:
        """
        构建住户分析部分。
        """
        household_stats = analysis_results.get('household_statistics', {})
        
        household_rows = []
        for household_id, stats in sorted(household_stats.items())[:10]:
            household_rows.append(
                f"| {household_id} | "
                f"{stats.get('record_count', 0)} | "
                f"{stats.get('total_energy_kwh', 0)} | "
                f"{stats.get('active_power', {}).get('mean', 0)} | "
                f"{stats.get('peak_hours_records', 0)} | "
                f"{stats.get('night_hours_records', 0)} |"
            )
        
        household_table = '\n'.join(household_rows) if household_rows else "| 无 | - | - | - | - | - |"
        
        return f"""## 5. 住户用电分析

### 5.1 住户统计概览 (前10户)
| 住户ID | 记录数 | 总用电(kWh) | 平均功率(W) | 高峰记录 | 夜间记录 |
|--------|--------|-------------|-------------|----------|----------|
{household_table}
"""
    
    def _calc_percentage(self, part: int, total: int) -> float:
        """
        计算百分比。
        
        Args:
            part: 部分值
            total: 总值
            
        Returns:
            百分比数值
        """
        if total == 0:
            return 0.0
        return round(part / total * 100, 2)
    
    def get_generation_statistics(self) -> Dict[str, Any]:
        """
        获取报告生成统计信息。
        
        Returns:
            生成统计信息字典
        """
        return self.generation_stats.copy()
