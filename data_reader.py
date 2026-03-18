import os
import csv
import json
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime

from utils import (
    get_logger, read_json_file, FileAccessError, FormatConversionError,
    INPUT_DIR, ENCODING, is_valid_file_format
)

ALLOWED_FORMATS = ["csv", "json", "txt"]

class DataReader:
    
    def __init__(self, input_dir: str = INPUT_DIR):
        self.input_dir = input_dir
        self.logger = get_logger()
        self._loaded_files: Dict[str, List[Dict]] = {}
    
    def read_all_files(self) -> Dict[str, List[Dict]]:
        self.logger.info(f"开始扫描输入目录: {self.input_dir}")
        
        if not os.path.exists(self.input_dir):
            raise FileAccessError(f"输入目录不存在: {self.input_dir}")
        
        files = self._scan_directory()
        
        for file_info in files:
            file_path = file_info["path"]
            file_format = file_info["format"]
            
            try:
                data = self._read_file(file_path, file_format)
                self._loaded_files[file_path] = data
                self.logger.info(f"成功读取文件: {file_path}, 记录数: {len(data)}")
            except Exception as e:
                self.logger.error(f"读取文件失败: {file_path}, 错误: {e}")
        
        return self._loaded_files
    
    def _scan_directory(self) -> List[Dict[str, str]]:
        files = []
        
        for filename in os.listdir(self.input_dir):
            file_path = os.path.join(self.input_dir, filename)
            
            if os.path.isfile(file_path):
                if is_valid_file_format(file_path, ALLOWED_FORMATS):
                    ext = os.path.splitext(filename)[1].lower().lstrip(".")
                    files.append({
                        "path": file_path,
                        "filename": filename,
                        "format": ext
                    })
                else:
                    self.logger.warning(f"跳过不支持的文件格式: {filename}")
        
        return files
    
    def _read_file(self, file_path: str, file_format: str) -> List[Dict]:
        if file_format == "csv":
            return self._read_csv(file_path)
        elif file_format == "json":
            return self._read_json(file_path)
        elif file_format == "txt":
            return self._read_txt(file_path)
        else:
            raise FormatConversionError(f"不支持的文件格式: {file_format}")
    
    def _read_csv(self, file_path: str) -> List[Dict]:
        data = []
        
        try:
            with open(file_path, "r", encoding=ENCODING, newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    cleaned_row = self._clean_row(row)
                    cleaned_row["_source_file"] = os.path.basename(file_path)
                    cleaned_row["_source_type"] = "csv"
                    data.append(cleaned_row)
        except Exception as e:
            raise FormatConversionError(f"CSV读取失败: {file_path}, 错误: {e}")
        
        return data
    
    def _read_json(self, file_path: str) -> List[Dict]:
        try:
            with open(file_path, "r", encoding=ENCODING) as f:
                raw_data = json.load(f)
            
            if isinstance(raw_data, list):
                data = raw_data
            elif isinstance(raw_data, dict):
                data = [raw_data]
            else:
                raise FormatConversionError(f"JSON格式不支持: {type(raw_data)}")
            
            for item in data:
                item["_source_file"] = os.path.basename(file_path)
                item["_source_type"] = "json"
            
            return data
        except json.JSONDecodeError as e:
            raise FormatConversionError(f"JSON解析失败: {file_path}, 错误: {e}")
        except Exception as e:
            raise FormatConversionError(f"JSON读取失败: {file_path}, 错误: {e}")
    
    def _read_txt(self, file_path: str) -> List[Dict]:
        data = []
        
        try:
            with open(file_path, "r", encoding=ENCODING) as f:
                lines = f.readlines()
            
            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if not line:
                    continue
                
                parsed = self._parse_log_line(line)
                if parsed:
                    parsed["_source_file"] = os.path.basename(file_path)
                    parsed["_source_type"] = "txt"
                    parsed["_line_number"] = line_num
                    data.append(parsed)
        except Exception as e:
            raise FormatConversionError(f"TXT读取失败: {file_path}, 错误: {e}")
        
        return data
    
    def _parse_log_line(self, line: str) -> Optional[Dict]:
        parts = line.split("|")
        
        if len(parts) >= 4:
            try:
                datetime_str = parts[0].strip()
                user_id = parts[1].strip()
                action = parts[2].strip()
                status = parts[3].strip()
                
                dt = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M:%S")
                
                return {
                    "datetime": datetime_str,
                    "date": dt.strftime("%Y-%m-%d"),
                    "time": dt.strftime("%H:%M:%S"),
                    "user_id": user_id,
                    "action": action,
                    "status": status
                }
            except ValueError:
                self.logger.warning(f"日志行解析失败: {line}")
                return None
        else:
            self.logger.warning(f"日志行格式不正确: {line}")
            return None
    
    def _clean_row(self, row: Dict) -> Dict:
        cleaned = {}
        for key, value in row.items():
            if value is None:
                cleaned[key] = None
            elif isinstance(value, str):
                cleaned[key] = value.strip() if value.strip() else None
            else:
                cleaned[key] = value
        return cleaned
    
    def get_data_by_type(self, source_type: str) -> List[Dict]:
        result = []
        for file_path, data in self._loaded_files.items():
            if data and data[0].get("_source_type") == source_type:
                result.extend(data)
        return result
    
    def get_all_data(self) -> List[Dict]:
        all_data = []
        for data in self._loaded_files.values():
            all_data.extend(data)
        return all_data
    
    def get_statistics(self) -> Dict[str, Any]:
        stats = {
            "total_files": len(self._loaded_files),
            "total_records": sum(len(d) for d in self._loaded_files.values()),
            "by_type": {},
            "by_file": {}
        }
        
        for file_path, data in self._loaded_files.items():
            filename = os.path.basename(file_path)
            stats["by_file"][filename] = len(data)
            
            if data:
                source_type = data[0].get("_source_type", "unknown")
                if source_type not in stats["by_type"]:
                    stats["by_type"][source_type] = 0
                stats["by_type"][source_type] += len(data)
        
        return stats
