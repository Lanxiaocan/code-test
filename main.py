"""
智能电表能耗数据分析系统 - 主程序入口

本程序是智能电表能耗数据分析系统的入口模块，负责：
- 配置加载与初始化
- 模块调度与流程控制
- 全局异常捕获与处理
- 日志系统管理

遵循强约束规范：
- 仅使用相对路径
- 输入从 ./data/raw/ 读取
- 输出到 ./output/analysis/ 和 ./output/report/
- 日志写入 ./logs/ 目录
"""

import os
import sys
import argparse
from datetime import datetime
from typing import Any, Dict, List, Optional

from utils import (
    setup_logger,
    get_log_file_path,
    ensure_directory_exists,
    validate_file_path,
    MeterAnalysisError,
    handle_exceptions,
    DATA_RAW_DIR
)

from data_loader import DataLoader, DataLoadError
from data_cleaner import DataCleaner, DataCleanError
from data_validator import DataValidator, ValidationError
from analyzer import Analyzer, AnalysisError
from report_generator import ReportGenerator, ReportGenerationError


class MeterAnalysisSystem:
    """
    智能电表能耗数据分析系统主类。
    
    负责协调各个模块完成完整的数据分析流程。
    
    Attributes:
        logger: 系统日志记录器
        data_loader: 数据加载器实例
        data_cleaner: 数据清洗器实例
        data_validator: 数据校验器实例
        analyzer: 数据分析器实例
        report_generator: 报告生成器实例
    """
    
    def __init__(self):
        """初始化分析系统。"""
        self._setup_directories()
        
        log_file = get_log_file_path()
        self.logger = setup_logger('MeterAnalysis', log_file)
        
        self.logger.info("=" * 60)
        self.logger.info("智能电表能耗数据分析系统启动")
        self.logger.info(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self.logger.info("=" * 60)
        
        self.data_loader = DataLoader(logger=self.logger)
        self.data_cleaner = DataCleaner(logger=self.logger)
        self.data_validator = DataValidator(logger=self.logger)
        self.analyzer = Analyzer(logger=self.logger)
        self.report_generator = ReportGenerator(logger=self.logger)
        
        self._execution_stats = {
            'start_time': datetime.now(),
            'end_time': None,
            'status': 'initialized',
            'errors': []
        }
    
    def _setup_directories(self) -> None:
        """设置必要的目录结构。"""
        directories = [
            DATA_RAW_DIR,
            './config',
            './output/analysis',
            './output/report',
            './logs'
        ]
        for directory in directories:
            ensure_directory_exists(directory)
    
    def run(self, filename: str) -> Dict[str, Any]:
        """
        执行完整的数据分析流程。
        
        Args:
            filename: 输入CSV文件名（不含路径）
            
        Returns:
            执行结果字典
            
        Raises:
            MeterAnalysisError: 执行过程中发生错误时抛出
        """
        self.logger.info(f"开始处理文件: {filename}")
        self._execution_stats['status'] = 'running'
        
        try:
            raw_data = self._load_data(filename)
            
            cleaned_data = self._clean_data(raw_data)
            
            validation_results = self._validate_data(cleaned_data)
            
            analysis_results = self._analyze_data(cleaned_data)
            
            generated_files = self._generate_reports(
                cleaned_data,
                validation_results,
                analysis_results
            )
            
            self._execution_stats['status'] = 'completed'
            self._execution_stats['end_time'] = datetime.now()
            
            result = {
                'status': 'success',
                'input_file': filename,
                'generated_files': generated_files,
                'execution_time': self._get_execution_time(),
                'summary': self._generate_summary(
                    raw_data, cleaned_data, validation_results, analysis_results
                )
            }
            
            self.logger.info("=" * 60)
            self.logger.info("数据分析流程完成")
            self.logger.info(f"执行时间: {result['execution_time']:.2f}秒")
            self.logger.info("=" * 60)
            
            return result
            
        except MeterAnalysisError as e:
            self._execution_stats['status'] = 'failed'
            self._execution_stats['errors'].append(str(e))
            self.logger.error(f"业务异常: {e}")
            raise
        except Exception as e:
            self._execution_stats['status'] = 'failed'
            self._execution_stats['errors'].append(str(e))
            self.logger.error(f"未预期异常: {e}", exc_info=True)
            raise MeterAnalysisError(f"系统执行失败: {e}")
    
    def _load_data(self, filename: str) -> List[Dict[str, Any]]:
        """
        执行数据加载步骤。
        
        Args:
            filename: 输入文件名
            
        Returns:
            原始数据列表
        """
        self.logger.info("-" * 40)
        self.logger.info("步骤 1/5: 数据加载")
        self.logger.info("-" * 40)
        
        try:
            data = self.data_loader.load_csv_data(filename)
            load_stats = self.data_loader.get_load_statistics()
            
            self.logger.info(f"成功加载 {len(data)} 条记录")
            return data
            
        except DataLoadError as e:
            self.logger.error(f"数据加载失败: {e}")
            raise
    
    def _clean_data(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        执行数据清洗步骤。
        
        Args:
            data: 原始数据列表
            
        Returns:
            清洗后的数据列表
        """
        self.logger.info("-" * 40)
        self.logger.info("步骤 2/5: 数据清洗")
        self.logger.info("-" * 40)
        
        try:
            cleaned_data = self.data_cleaner.clean_data(data)
            clean_stats = self.data_cleaner.get_cleaning_statistics()
            
            self.logger.info(f"清洗完成: {len(cleaned_data)} 条有效记录")
            
            if clean_stats['removed_records'] > 0:
                self.logger.warning(f"移除了 {clean_stats['removed_records']} 条异常记录")
                for reason, count in clean_stats['removal_reasons'].items():
                    self.logger.warning(f"  - {reason}: {count}")
            
            return cleaned_data
            
        except DataCleanError as e:
            self.logger.error(f"数据清洗失败: {e}")
            raise
    
    def _validate_data(self, data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        执行数据校验步骤。
        
        Args:
            data: 清洗后的数据列表
            
        Returns:
            校验结果字典
        """
        self.logger.info("-" * 40)
        self.logger.info("步骤 3/5: 数据校验")
        self.logger.info("-" * 40)
        
        try:
            validation_results = self.data_validator.validate_batch(data)
            val_stats = self.data_validator.get_validation_statistics()
            
            self.logger.info(f"校验完成: {val_stats['total_checked']} 条记录")
            self.logger.info(f"  - 有效: {val_stats['valid_count']}")
            self.logger.info(f"  - 警告: {val_stats['warning_count']}")
            self.logger.info(f"  - 无效: {val_stats['invalid_count']}")
            
            return {
                'validation_results': validation_results,
                'validation_stats': val_stats
            }
            
        except ValidationError as e:
            self.logger.error(f"数据校验失败: {e}")
            raise
    
    def _analyze_data(self, data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        执行数据分析步骤。
        
        Args:
            data: 清洗后的数据列表
            
        Returns:
            分析结果字典
        """
        self.logger.info("-" * 40)
        self.logger.info("步骤 4/5: 数据分析")
        self.logger.info("-" * 40)
        
        try:
            analysis_results = self.analyzer.analyze(data)
            
            overall_stats = analysis_results.get('overall_statistics', {})
            anomaly_detection = analysis_results.get('anomaly_detection', {})
            
            self.logger.info(f"分析完成:")
            self.logger.info(f"  - 总记录数: {overall_stats.get('total_records', 0)}")
            self.logger.info(f"  - 住户数量: {overall_stats.get('total_households', 0)}")
            self.logger.info(f"  - 总用电量: {overall_stats.get('total_energy_kwh', 0)} kWh")
            self.logger.info(f"  - 异常记录: {anomaly_detection.get('total_anomalies', 0)}")
            
            return analysis_results
            
        except AnalysisError as e:
            self.logger.error(f"数据分析失败: {e}")
            raise
    
    def _generate_reports(self,
                         cleaned_data: List[Dict[str, Any]],
                         validation_results: Dict[str, Any],
                         analysis_results: Dict[str, Any]) -> Dict[str, str]:
        """
        执行报告生成步骤。
        
        Args:
            cleaned_data: 清洗后的数据
            validation_results: 校验结果
            analysis_results: 分析结果
            
        Returns:
            生成的文件路径字典
        """
        self.logger.info("-" * 40)
        self.logger.info("步骤 5/5: 报告生成")
        self.logger.info("-" * 40)
        
        try:
            load_stats = self.data_loader.get_load_statistics()
            clean_stats = self.data_cleaner.get_cleaning_statistics()
            
            generated_files = self.report_generator.generate_full_analysis_report(
                cleaned_data,
                validation_results,
                analysis_results,
                load_stats,
                clean_stats
            )
            
            self.logger.info("报告生成完成:")
            for file_type, file_path in generated_files.items():
                self.logger.info(f"  - {file_type}: {file_path}")
            
            return generated_files
            
        except ReportGenerationError as e:
            self.logger.error(f"报告生成失败: {e}")
            raise
    
    def _get_execution_time(self) -> float:
        """
        获取执行耗时。
        
        Returns:
            执行耗时（秒）
        """
        if self._execution_stats['end_time']:
            delta = self._execution_stats['end_time'] - self._execution_stats['start_time']
            return delta.total_seconds()
        return 0.0
    
    def _generate_summary(self,
                         raw_data: List[Dict[str, Any]],
                         cleaned_data: List[Dict[str, Any]],
                         validation_results: Dict[str, Any],
                         analysis_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        生成执行摘要。
        
        Returns:
            摘要信息字典
        """
        overall = analysis_results.get('overall_statistics', {})
        val_stats = validation_results.get('validation_stats', {})
        anomaly_detection = analysis_results.get('anomaly_detection', {})
        
        return {
            'raw_records': len(raw_data),
            'cleaned_records': len(cleaned_data),
            'valid_records': val_stats.get('valid_count', 0),
            'warning_records': val_stats.get('warning_count', 0),
            'invalid_records': val_stats.get('invalid_count', 0),
            'total_households': overall.get('total_households', 0),
            'total_energy_kwh': overall.get('total_energy_kwh', 0),
            'total_anomalies': anomaly_detection.get('total_anomalies', 0)
        }
    
    def get_execution_stats(self) -> Dict[str, Any]:
        """
        获取执行统计信息。
        
        Returns:
            执行统计字典
        """
        return self._execution_stats.copy()


def parse_arguments() -> argparse.Namespace:
    """
    解析命令行参数。
    
    Returns:
        解析后的参数命名空间
    """
    parser = argparse.ArgumentParser(
        description='智能电表能耗数据分析系统',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python main.py                    # 使用默认文件 meter_data_YYYYMMDD.csv
  python main.py -f data.csv        # 指定输入文件
  python main.py --file data.csv    # 指定输入文件
        """
    )
    
    default_file = f"meter_data_{datetime.now().strftime('%Y%m%d')}.csv"
    
    parser.add_argument(
        '-f', '--file',
        type=str,
        default='meter_data_20240318.csv',
        help=f'输入CSV文件名 (默认: meter_data_20240318.csv)'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='启用详细输出模式'
    )
    
    return parser.parse_args()


def main() -> int:
    """
    主函数，程序入口。
    
    Returns:
        退出码 (0=成功, 1=失败)
    """
    args = parse_arguments()
    
    print("=" * 60)
    print("智能电表能耗数据分析系统")
    print("=" * 60)
    print()
    
    system = MeterAnalysisSystem()
    
    try:
        result = system.run(args.file)
        
        print()
        print("-" * 60)
        print("执行成功!")
        print("-" * 60)
        print(f"输入文件: {result['input_file']}")
        print(f"执行时间: {result['execution_time']:.2f}秒")
        print()
        print("生成文件:")
        for file_type, file_path in result['generated_files'].items():
            print(f"  - {file_type}: {file_path}")
        print()
        print("数据摘要:")
        summary = result['summary']
        print(f"  - 原始记录: {summary['raw_records']}")
        print(f"  - 清洗后记录: {summary['cleaned_records']}")
        print(f"  - 有效记录: {summary['valid_records']}")
        print(f"  - 警告记录: {summary['warning_records']}")
        print(f"  - 无效记录: {summary['invalid_records']}")
        print(f"  - 住户数量: {summary['total_households']}")
        print(f"  - 总用电量: {summary['total_energy_kwh']} kWh")
        print(f"  - 异常记录: {summary['total_anomalies']}")
        print()
        
        return 0
        
    except MeterAnalysisError as e:
        print()
        print("-" * 60)
        print("执行失败!")
        print("-" * 60)
        print(f"错误: {e}")
        print()
        return 1
        
    except KeyboardInterrupt:
        print()
        print("-" * 60)
        print("用户中断执行")
        print("-" * 60)
        return 130
        
    except Exception as e:
        print()
        print("-" * 60)
        print("系统错误!")
        print("-" * 60)
        print(f"未预期错误: {e}")
        print()
        return 1


if __name__ == '__main__':
    sys.exit(main())
