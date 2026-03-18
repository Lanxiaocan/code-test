import sys
from datetime import datetime

from utils import (
    setup_logger, get_logger, ensure_directory, 
    INPUT_DIR, OUTPUT_DIR, CONFIG_DIR, LOGS_DIR,
    DataFusionError, FileAccessError
)
from data_reader import DataReader
from data_fusion import DataFusionEngine
from quality_analyzer import QualityAnalyzer
from report_generator import ReportGenerator

def main():
    logger = setup_logger()
    
    print("=" * 60)
    print("  多源异构数据融合与质量评估系统")
    print("=" * 60)
    print()
    
    start_time = datetime.now()
    logger.info("系统启动")
    
    try:
        print("[1/5] 检查目录结构...")
        _ensure_directories()
        
        print("[2/5] 读取多源数据...")
        reader = DataReader(INPUT_DIR)
        raw_data = reader.read_all_files()
        read_stats = reader.get_statistics()
        
        print(f"    - 读取文件数: {read_stats['total_files']}")
        print(f"    - 总记录数: {read_stats['total_records']}")
        for source_type, count in read_stats['by_type'].items():
            print(f"    - {source_type.upper()}: {count} 条")
        
        if not raw_data:
            logger.error("未读取到任何数据文件")
            print("错误: 未找到有效的输入数据文件")
            return 1
        
        print("[3/5] 执行数据融合...")
        fusion_engine = DataFusionEngine()
        data_by_type = {
            "csv": reader.get_data_by_type("csv"),
            "json": reader.get_data_by_type("json"),
            "txt": reader.get_data_by_type("txt")
        }
        fused_data = fusion_engine.fuse_data(data_by_type)
        print(f"    - 融合用户数: {len(fused_data)}")
        
        print("[4/5] 执行质量分析...")
        analyzer = QualityAnalyzer()
        analysis_result = analyzer.analyze(fused_data, raw_data)
        
        summary = analysis_result.get("summary", {})
        print(f"    - 质量评分: {summary.get('quality_score', 0)}/100")
        print(f"    - 问题数量: {summary.get('issue_count', 0)}")
        
        print("[5/5] 生成报告...")
        reporter = ReportGenerator(OUTPUT_DIR)
        reports = reporter.generate_reports(fused_data, analysis_result, read_stats)
        
        for report_type, path in reports.items():
            print(f"    - {report_type}: {path}")
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        print()
        print("=" * 60)
        print(f"  处理完成! 耗时: {duration:.2f} 秒")
        print("=" * 60)
        
        logger.info(f"处理完成，耗时: {duration:.2f} 秒")
        
        return 0
        
    except FileAccessError as e:
        logger.error(f"文件访问错误: {e}")
        print(f"错误: {e}")
        return 1
    except DataFusionError as e:
        logger.error(f"数据融合错误: {e}")
        print(f"错误: {e}")
        return 1
    except Exception as e:
        logger.exception(f"未知错误: {e}")
        print(f"系统错误: {e}")
        return 1

def _ensure_directories():
    for directory in [INPUT_DIR, OUTPUT_DIR, CONFIG_DIR, LOGS_DIR]:
        ensure_directory(directory)

if __name__ == "__main__":
    sys.exit(main())
