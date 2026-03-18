import os
from typing import Any, Dict, List, Tuple
from collections import Counter
from datetime import datetime

from utils import (
    get_logger, safe_float, calculate_percentage, validate_pattern
)

class QualityAnalyzer:
    
    def __init__(self, schema: Dict[str, Any] = None):
        self.logger = get_logger()
        self.schema = schema or {}
    
    def analyze(self, fused_data: List[Dict], raw_data: Dict[str, List[Dict]]) -> Dict[str, Any]:
        self.logger.info("开始质量分析...")
        
        analysis_result = {
            "analysis_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "summary": {},
            "raw_data_quality": {},
            "fused_data_quality": {},
            "issues": [],
            "recommendations": []
        }
        
        analysis_result["raw_data_quality"] = self._analyze_raw_data(raw_data)
        
        analysis_result["fused_data_quality"] = self._analyze_fused_data(fused_data)
        
        analysis_result["issues"] = self._detect_issues(fused_data, raw_data)
        
        analysis_result["summary"] = self._calculate_summary(
            analysis_result["raw_data_quality"],
            analysis_result["fused_data_quality"],
            analysis_result["issues"]
        )
        
        analysis_result["recommendations"] = self._generate_recommendations(
            analysis_result["issues"]
        )
        
        self.logger.info("质量分析完成")
        return analysis_result
    
    def _analyze_raw_data(self, raw_data: Dict[str, List[Dict]]) -> Dict[str, Any]:
        quality = {}
        
        for file_path, records in raw_data.items():
            if not records:
                quality[file_path] = {
                    "record_count": 0,
                    "missing_rate": 0,
                    "duplicate_count": 0,
                    "format_errors": 0
                }
                continue
            
            missing_count = 0
            total_fields = 0
            
            for record in records:
                for key, value in record.items():
                    if not key.startswith("_"):
                        total_fields += 1
                        if value is None or (isinstance(value, str) and value.strip() == ""):
                            missing_count += 1
            
            missing_rate = calculate_percentage(missing_count, total_fields) if total_fields > 0 else 0
            
            duplicate_count = self._count_duplicates(records)
            
            format_errors = self._count_format_errors(records)
            
            quality[file_path] = {
                "record_count": len(records),
                "missing_rate": missing_rate,
                "missing_count": missing_count,
                "total_fields": total_fields,
                "duplicate_count": duplicate_count,
                "format_errors": format_errors
            }
        
        return quality
    
    def _analyze_fused_data(self, fused_data: List[Dict]) -> Dict[str, Any]:
        if not fused_data:
            return {
                "total_users": 0,
                "complete_profiles": 0,
                "incomplete_profiles": 0,
                "avg_sales_per_user": 0,
                "avg_logs_per_user": 0
            }
        
        complete_profiles = 0
        incomplete_profiles = 0
        total_sales = 0
        total_logs = 0
        
        for record in fused_data:
            user_info = record.get("user_info", {})
            has_name = user_info.get("name") is not None
            has_level = user_info.get("level") is not None
            
            if has_name and has_level:
                complete_profiles += 1
            else:
                incomplete_profiles += 1
            
            total_sales += record.get("sales_count", 0)
            total_logs += record.get("logs_count", 0)
        
        return {
            "total_users": len(fused_data),
            "complete_profiles": complete_profiles,
            "incomplete_profiles": incomplete_profiles,
            "profile_completeness": calculate_percentage(complete_profiles, len(fused_data)),
            "avg_sales_per_user": round(total_sales / len(fused_data), 2) if fused_data else 0,
            "avg_logs_per_user": round(total_logs / len(fused_data), 2) if fused_data else 0,
            "total_sales_records": total_sales,
            "total_log_records": total_logs
        }
    
    def _count_duplicates(self, records: List[Dict]) -> int:
        seen = set()
        duplicates = 0
        
        for record in records:
            key_parts = []
            for k, v in sorted(record.items()):
                if not k.startswith("_"):
                    key_parts.append(f"{k}={v}")
            
            key = "|".join(key_parts)
            
            if key in seen:
                duplicates += 1
            else:
                seen.add(key)
        
        return duplicates
    
    def _count_format_errors(self, records: List[Dict]) -> int:
        errors = 0
        
        for record in records:
            user_id = record.get("user_id")
            if user_id:
                if not validate_pattern(str(user_id), r"^U[0-9]{3}$"):
                    errors += 1
        
        return errors
    
    def _detect_issues(self, fused_data: List[Dict], raw_data: Dict[str, List[Dict]]) -> List[Dict]:
        issues = []
        
        for record in fused_data:
            user_id = record.get("user_id")
            
            if not record.get("user_info"):
                issues.append({
                    "type": "missing_user_info",
                    "severity": "medium",
                    "user_id": user_id,
                    "description": f"用户 {user_id} 缺少用户画像信息"
                })
            
            if record.get("sales_count", 0) == 0 and record.get("logs_count", 0) > 0:
                issues.append({
                    "type": "no_sales_with_activity",
                    "severity": "low",
                    "user_id": user_id,
                    "description": f"用户 {user_id} 有活动记录但无销售记录"
                })
            
            activity = record.get("activity_summary", {})
            if activity.get("fail_count", 0) > 0:
                issues.append({
                    "type": "login_failure",
                    "severity": "medium",
                    "user_id": user_id,
                    "description": f"用户 {user_id} 有 {activity['fail_count']} 次登录失败"
                })
        
        for file_path, records in raw_data.items():
            for record in records:
                user_id = record.get("user_id")
                if user_id and not validate_pattern(str(user_id), r"^U[0-9]{3}$"):
                    issues.append({
                        "type": "invalid_user_id_format",
                        "severity": "high",
                        "file": os.path.basename(file_path),
                        "user_id": user_id,
                        "description": f"用户ID格式错误: {user_id}"
                    })
        
        return issues
    
    def _calculate_summary(
        self, 
        raw_quality: Dict, 
        fused_quality: Dict, 
        issues: List[Dict]
    ) -> Dict[str, Any]:
        total_records = sum(
            v.get("record_count", 0) for v in raw_quality.values()
        )
        
        total_missing = sum(
            v.get("missing_count", 0) for v in raw_quality.values()
        )
        
        total_duplicates = sum(
            v.get("duplicate_count", 0) for v in raw_quality.values()
        )
        
        total_format_errors = sum(
            v.get("format_errors", 0) for v in raw_quality.values()
        )
        
        quality_score = self._calculate_quality_score(
            total_records,
            total_missing,
            total_duplicates,
            total_format_errors,
            len(issues)
        )
        
        issue_by_severity = Counter(i.get("severity", "unknown") for i in issues)
        
        return {
            "total_source_files": len(raw_quality),
            "total_raw_records": total_records,
            "total_fused_users": fused_quality.get("total_users", 0),
            "quality_score": quality_score,
            "missing_rate": calculate_percentage(total_missing, total_records * 5) if total_records > 0 else 0,
            "duplicate_count": total_duplicates,
            "format_error_count": total_format_errors,
            "issue_count": len(issues),
            "issues_by_severity": dict(issue_by_severity)
        }
    
    def _calculate_quality_score(
        self,
        total_records: int,
        missing_count: int,
        duplicate_count: int,
        format_errors: int,
        issue_count: int
    ) -> float:
        if total_records == 0:
            return 0.0
        
        base_score = 100.0
        
        missing_penalty = min(missing_count * 0.5, 20)
        
        duplicate_penalty = min(duplicate_count * 2, 15)
        
        format_penalty = min(format_errors * 3, 25)
        
        issue_penalty = min(issue_count * 1, 20)
        
        final_score = base_score - missing_penalty - duplicate_penalty - format_penalty - issue_penalty
        
        return round(max(0, final_score), 1)
    
    def _generate_recommendations(self, issues: List[Dict]) -> List[str]:
        recommendations = []
        
        issue_types = Counter(i.get("type") for i in issues)
        
        if issue_types.get("missing_user_info", 0) > 0:
            recommendations.append(
                f"建议补充 {issue_types['missing_user_info']} 个用户的画像信息"
            )
        
        if issue_types.get("invalid_user_id_format", 0) > 0:
            recommendations.append(
                "建议检查数据源中的用户ID格式，确保符合 UXXX 规范"
            )
        
        if issue_types.get("login_failure", 0) > 0:
            recommendations.append(
                "建议关注登录失败用户，可能存在账户安全问题"
            )
        
        if not recommendations:
            recommendations.append("数据质量良好，建议保持当前数据管理规范")
        
        return recommendations
