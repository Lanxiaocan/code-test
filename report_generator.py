import os
from typing import Any, Dict, List
from datetime import datetime

from utils import (
    get_logger, write_json_file, write_text_file, OUTPUT_DIR, format_datetime
)

class ReportGenerator:
    
    def __init__(self, output_dir: str = OUTPUT_DIR):
        self.output_dir = output_dir
        self.logger = get_logger()
    
    def generate_reports(
        self, 
        fused_data: List[Dict], 
        analysis_result: Dict[str, Any],
        read_stats: Dict[str, Any]
    ) -> Dict[str, str]:
        self.logger.info("开始生成报告...")
        
        reports = {}
        
        json_path = os.path.join(self.output_dir, "quality_report.json")
        json_report = self._create_json_report(fused_data, analysis_result, read_stats)
        if write_json_file(json_path, json_report):
            reports["json"] = json_path
        
        md_path = os.path.join(self.output_dir, "analysis_report.md")
        md_content = self._create_markdown_report(fused_data, analysis_result, read_stats)
        if write_text_file(md_path, md_content):
            reports["markdown"] = md_path
        
        self.logger.info(f"报告生成完成，共 {len(reports)} 个文件")
        return reports
    
    def _create_json_report(
        self, 
        fused_data: List[Dict], 
        analysis_result: Dict[str, Any],
        read_stats: Dict[str, Any]
    ) -> Dict[str, Any]:
        return {
            "metadata": {
                "generated_at": format_datetime(),
                "version": "1.0.0",
                "system": "多源异构数据融合与质量评估系统"
            },
            "read_statistics": read_stats,
            "fusion_result": {
                "total_users": len(fused_data),
                "users": fused_data[:10],
                "truncated": len(fused_data) > 10,
                "total_count": len(fused_data)
            },
            "quality_analysis": analysis_result
        }
    
    def _create_markdown_report(
        self, 
        fused_data: List[Dict], 
        analysis_result: Dict[str, Any],
        read_stats: Dict[str, Any]
    ) -> str:
        lines = []
        
        lines.append("# 数据质量分析报告")
        lines.append("")
        lines.append(f"**生成时间**: {format_datetime()}")
        lines.append("")
        
        lines.append("## 1. 概览")
        lines.append("")
        summary = analysis_result.get("summary", {})
        lines.append(f"- **数据源文件数**: {summary.get('total_source_files', 0)}")
        lines.append(f"- **原始记录总数**: {summary.get('total_raw_records', 0)}")
        lines.append(f"- **融合用户数**: {summary.get('total_fused_users', 0)}")
        lines.append(f"- **质量评分**: {summary.get('quality_score', 0)}/100")
        lines.append("")
        
        lines.append("## 2. 数据读取统计")
        lines.append("")
        lines.append("| 文件名 | 记录数 |")
        lines.append("|--------|--------|")
        for filename, count in read_stats.get("by_file", {}).items():
            lines.append(f"| {filename} | {count} |")
        lines.append("")
        
        lines.append("### 按数据类型统计")
        lines.append("")
        for source_type, count in read_stats.get("by_type", {}).items():
            lines.append(f"- **{source_type.upper()}**: {count} 条记录")
        lines.append("")
        
        lines.append("## 3. 融合数据质量")
        lines.append("")
        fused_quality = analysis_result.get("fused_data_quality", {})
        lines.append(f"- **总用户数**: {fused_quality.get('total_users', 0)}")
        lines.append(f"- **完整画像数**: {fused_quality.get('complete_profiles', 0)}")
        lines.append(f"- **不完整画像数**: {fused_quality.get('incomplete_profiles', 0)}")
        lines.append(f"- **画像完整率**: {fused_quality.get('profile_completeness', 0)}%")
        lines.append(f"- **人均销售记录**: {fused_quality.get('avg_sales_per_user', 0)}")
        lines.append(f"- **人均日志记录**: {fused_quality.get('avg_logs_per_user', 0)}")
        lines.append("")
        
        lines.append("## 4. 原始数据质量")
        lines.append("")
        raw_quality = analysis_result.get("raw_data_quality", {})
        lines.append("| 文件 | 记录数 | 缺失率 | 重复数 | 格式错误 |")
        lines.append("|------|--------|--------|--------|----------|")
        for file_path, quality in raw_quality.items():
            filename = os.path.basename(file_path)
            lines.append(
                f"| {filename} | {quality.get('record_count', 0)} | "
                f"{quality.get('missing_rate', 0)}% | "
                f"{quality.get('duplicate_count', 0)} | "
                f"{quality.get('format_errors', 0)} |"
            )
        lines.append("")
        
        lines.append("## 5. 问题列表")
        lines.append("")
        issues = analysis_result.get("issues", [])
        if issues:
            lines.append("| 类型 | 严重程度 | 描述 |")
            lines.append("|------|----------|------|")
            for issue in issues[:20]:
                lines.append(
                    f"| {issue.get('type', 'unknown')} | "
                    f"{issue.get('severity', 'unknown')} | "
                    f"{issue.get('description', '')} |"
                )
            if len(issues) > 20:
                lines.append(f"\n*注：仅显示前20条，共 {len(issues)} 条问题*")
        else:
            lines.append("*未发现问题*")
        lines.append("")
        
        lines.append("## 6. 改进建议")
        lines.append("")
        recommendations = analysis_result.get("recommendations", [])
        for i, rec in enumerate(recommendations, 1):
            lines.append(f"{i}. {rec}")
        lines.append("")
        
        lines.append("---")
        lines.append("")
        lines.append("*本报告由多源异构数据融合与质量评估系统自动生成*")
        
        return "\n".join(lines)
    
    def generate_user_detail_report(self, fused_data: List[Dict]) -> str:
        detail_path = os.path.join(self.output_dir, "user_details.json")
        
        write_json_file(detail_path, fused_data)
        
        return detail_path
