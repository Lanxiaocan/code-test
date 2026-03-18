import os
from typing import Any, Dict, List, Optional, Set
from collections import defaultdict

from utils import (
    get_logger, DataFusionError, SCHEMA_FILE, read_json_file,
    SchemaValidationError
)

class DataFusionEngine:
    
    def __init__(self):
        self.logger = get_logger()
        self.schema: Dict[str, Any] = {}
        self._load_schema()
    
    def _load_schema(self) -> None:
        try:
            self.schema = read_json_file(SCHEMA_FILE, readonly=True)
            self.logger.info(f"成功加载Schema配置: {SCHEMA_FILE}")
        except Exception as e:
            self.logger.error(f"加载Schema失败: {e}")
            self.schema = {}
    
    def fuse_data(self, data_by_type: Dict[str, List[Dict]]) -> List[Dict]:
        self.logger.info("开始数据融合...")
        
        sales_data = data_by_type.get("csv", [])
        users_data = data_by_type.get("json", [])
        logs_data = data_by_type.get("txt", [])
        
        user_map = self._build_user_map(users_data)
        sales_by_user = self._group_by_user(sales_data, "user_id")
        logs_by_user = self._group_by_user(logs_data, "user_id")
        
        all_user_ids = self._collect_all_user_ids(sales_data, users_data, logs_data)
        
        fused_records = []
        
        for user_id in all_user_ids:
            record = self._create_fused_record(
                user_id,
                user_map.get(user_id),
                sales_by_user.get(user_id, []),
                logs_by_user.get(user_id, [])
            )
            fused_records.append(record)
        
        self.logger.info(f"数据融合完成，共生成 {len(fused_records)} 条融合记录")
        return fused_records
    
    def _build_user_map(self, users_data: List[Dict]) -> Dict[str, Dict]:
        user_map = {}
        for user in users_data:
            user_id = user.get("user_id")
            if user_id:
                user_map[user_id] = {
                    "name": user.get("name"),
                    "level": user.get("level")
                }
        return user_map
    
    def _group_by_user(self, data: List[Dict], key_field: str) -> Dict[str, List[Dict]]:
        grouped = defaultdict(list)
        for item in data:
            key = item.get(key_field)
            if key:
                grouped[key].append(item)
        return dict(grouped)
    
    def _collect_all_user_ids(
        self, 
        sales_data: List[Dict], 
        users_data: List[Dict], 
        logs_data: List[Dict]
    ) -> Set[str]:
        user_ids = set()
        
        for item in sales_data:
            if item.get("user_id"):
                user_ids.add(item["user_id"])
        
        for item in users_data:
            if item.get("user_id"):
                user_ids.add(item["user_id"])
        
        for item in logs_data:
            if item.get("user_id"):
                user_ids.add(item["user_id"])
        
        return user_ids
    
    def _create_fused_record(
        self,
        user_id: str,
        user_info: Optional[Dict],
        sales: List[Dict],
        logs: List[Dict]
    ) -> Dict[str, Any]:
        record = {
            "user_id": user_id,
            "user_info": user_info or {},
            "sales_count": len(sales),
            "sales_records": sales,
            "total_amount": self._calculate_total_amount(sales),
            "logs_count": len(logs),
            "logs_records": logs,
            "activity_summary": self._summarize_activities(logs)
        }
        
        return record
    
    def _calculate_total_amount(self, sales: List[Dict]) -> float:
        total = 0.0
        for sale in sales:
            amount = sale.get("amount")
            if amount is not None:
                try:
                    total += float(amount)
                except (ValueError, TypeError):
                    pass
        return round(total, 2)
    
    def _summarize_activities(self, logs: List[Dict]) -> Dict[str, Any]:
        summary = {
            "login_count": 0,
            "purchase_count": 0,
            "view_count": 0,
            "fail_count": 0,
            "last_activity": None
        }
        
        last_datetime = None
        
        for log in logs:
            action = log.get("action", "").upper()
            status = log.get("status", "").upper()
            
            if action == "LOGIN":
                summary["login_count"] += 1
            elif action == "PURCHASE":
                summary["purchase_count"] += 1
            elif action == "VIEW":
                summary["view_count"] += 1
            
            if status == "FAIL":
                summary["fail_count"] += 1
            
            log_datetime = log.get("datetime")
            if log_datetime:
                if last_datetime is None or log_datetime > last_datetime:
                    last_datetime = log_datetime
        
        summary["last_activity"] = last_datetime
        
        return summary
    
    def validate_against_schema(self, record: Dict, field_name: str) -> List[str]:
        errors = []
        
        if field_name not in self.schema:
            return errors
        
        field_schema = self.schema[field_name]
        value = record.get(field_name)
        
        if field_schema.get("required") and value is None:
            errors.append(f"必填字段 {field_name} 缺失")
            return errors
        
        if value is None:
            return errors
        
        expected_type = field_schema.get("type")
        
        if expected_type == "string":
            if not isinstance(value, str):
                errors.append(f"字段 {field_name} 类型错误，期望 string")
            
            pattern = field_schema.get("pattern")
            if pattern:
                import re
                if not re.match(pattern, str(value)):
                    errors.append(f"字段 {field_name} 格式不匹配: {pattern}")
            
            enum_values = field_schema.get("enum")
            if enum_values and value not in enum_values:
                errors.append(f"字段 {field_name} 值 {value} 不在允许列表中: {enum_values}")
        
        elif expected_type == "float":
            try:
                float_val = float(value)
                min_val = field_schema.get("min")
                max_val = field_schema.get("max")
                
                if min_val is not None and float_val < min_val:
                    errors.append(f"字段 {field_name} 值 {float_val} 小于最小值 {min_val}")
                if max_val is not None and float_val > max_val:
                    errors.append(f"字段 {field_name} 值 {float_val} 大于最大值 {max_val}")
            except (ValueError, TypeError):
                errors.append(f"字段 {field_name} 无法转换为 float")
        
        return errors
