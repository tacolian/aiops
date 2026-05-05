"""智能运维监控 MCP Server

本地机房监控 MCP Server，基于 psutil 直接采集服务器系统指标：
- CPU 使用率（真实系统数据）
- 内存使用率（真实系统数据）
- 磁盘使用率（真实系统数据）
- 网络流量（真实系统数据）
- 进程信息查询

用于支持运维 Agent 的故障排查场景。
"""

import logging
import functools
import json
import os
import time
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from fastmcp import FastMCP

# 系统监控库
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("Monitor_MCP_Server")

mcp = FastMCP("Monitor")


# ============================================================
# 系统指标采集函数（使用 psutil）
# ============================================================

def check_psutil():
    """检查 psutil 是否可用"""
    if not PSUTIL_AVAILABLE:
        raise ImportError("psutil 未安装，请运行: pip install psutil")


def get_cpu_metrics(duration: float = 0.5) -> Dict[str, Any]:
    """获取 CPU 指标"""
    check_psutil()
    
    # CPU 使用率（需要采样时间）
    cpu_percent = psutil.cpu_percent(interval=duration)
    
    # 每个核心的使用率
    cpu_per_core = psutil.cpu_percent(interval=0, percpu=True)
    
    # CPU 核心数
    cpu_count = psutil.cpu_count()
    cpu_count_logical = psutil.cpu_count(logical=True)
    
    # CPU 频率
    cpu_freq = psutil.cpu_freq()
    
    return {
        "cpu_percent": round(cpu_percent, 2),
        "cpu_count": cpu_count,
        "cpu_count_logical": cpu_count_logical,
        "cpu_per_core": [round(x, 2) for x in cpu_per_core],
        "cpu_freq_mhz": round(cpu_freq.current, 2) if cpu_freq else None
    }


def get_memory_metrics() -> Dict[str, Any]:
    """获取内存指标"""
    check_psutil()
    
    mem = psutil.virtual_memory()
    
    return {
        "total_gb": round(mem.total / (1024**3), 2),
        "available_gb": round(mem.available / (1024**3), 2),
        "used_gb": round(mem.used / (1024**3), 2),
        "free_gb": round(mem.free / (1024**3), 2),
        "percent": mem.percent
    }


def get_disk_metrics(path: str = None) -> Dict[str, Any]:
    """获取磁盘指标"""
    check_psutil()
    
    # 自动选择根目录
    if path is None:
        path = "C:\\" if os.name == 'nt' else "/"
    
    disk = psutil.disk_usage(path)
    
    return {
        "total_gb": round(disk.total / (1024**3), 2),
        "used_gb": round(disk.used / (1024**3), 2),
        "free_gb": round(disk.free / (1024**3), 2),
        "percent": disk.percent,
        "path": path
    }


def get_network_metrics() -> Dict[str, Any]:
    """获取网络指标"""
    check_psutil()
    
    net_io = psutil.net_io_counters()
    
    return {
        "bytes_sent_mb": round(net_io.bytes_sent / (1024**2), 2),
        "bytes_recv_mb": round(net_io.bytes_recv / (1024**2), 2),
        "packets_sent": net_io.packets_sent,
        "packets_recv": net_io.packets_recv,
        "err_in": net_io.errin,
        "err_out": net_io.errout
    }


def get_process_count() -> int:
    """获取进程数量"""
    check_psutil()
    return len(psutil.pids())


def get_top_processes(limit: int = 5) -> List[Dict]:
    """获取 CPU 占用最高的进程"""
    check_psutil()
    
    processes = []
    for pid in psutil.pids():
        try:
            p = psutil.Process(pid)
            processes.append({
                "pid": pid,
                "name": p.name(),
                "cpu_percent": p.cpu_percent(interval=0.1),
                "memory_percent": round(p.memory_percent(), 2),
                "status": p.status()
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    
    # 按 CPU 使用率排序
    processes.sort(key=lambda x: x["cpu_percent"], reverse=True)
    return processes[:limit]


# ============================================================
# 历史数据存储
# ============================================================

class MetricsHistory:
    """指标历史存储（内存中）"""
    
    def __init__(self, max_points: int = 1440):
        self.max_points = max_points
        self.cpu_history: List[Dict] = []
        self.memory_history: List[Dict] = []
        self.disk_history: List[Dict] = []
    
    def _add_point(self, history: List[Dict], value: float):
        """添加数据点"""
        history.append({
            "timestamp": datetime.now().strftime("%H:%M"),
            "value": value,
            "raw_timestamp": int(time.time())
        })
        if len(history) > self.max_points:
            history.pop(0)
    
    def add_cpu(self, value: float):
        self._add_point(self.cpu_history, value)
    
    def add_memory(self, value: float):
        self._add_point(self.memory_history, value)
    
    def add_disk(self, value: float):
        self._add_point(self.disk_history, value)
    
    def get_history(self, history: List[Dict], minutes: int = 60) -> List[Dict]:
        """获取最近 N 分钟的历史数据"""
        return history[-minutes:] if minutes <= len(history) else history


# 全局历史存储
metrics_history = MetricsHistory()


# ============================================================
# 装饰器和辅助函数
# ============================================================

def log_tool_call(func):
    """装饰器：记录工具调用的日志"""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        method_name = func.__name__
        logger.info(f"=" * 80)
        logger.info(f"调用方法: {method_name}")

        if kwargs:
            try:
                params_str = json.dumps(kwargs, ensure_ascii=False, indent=2)
            except (TypeError, ValueError):
                params_str = str(kwargs)
            logger.info(f"参数信息:\n{params_str}")
        else:
            logger.info("参数信息: 无")

        try:
            result = func(*args, **kwargs)
            logger.info(f"返回状态: SUCCESS")
            
            if isinstance(result, dict):
                summary = {k: v if not isinstance(v, (list, dict)) else f"<{type(v).__name__} with {len(v)} items>"
                          for k, v in list(result.items())[:5]}
                logger.info(f"返回结果摘要: {json.dumps(summary, ensure_ascii=False)}")
            
            logger.info(f"=" * 80)
            return result

        except Exception as e:
            logger.error(f"返回状态: ERROR")
            logger.error(f"错误信息: {str(e)}")
            logger.error(f"=" * 80)
            raise

    return wrapper


def parse_interval_to_minutes(interval: str) -> int:
    """解析时间间隔为分钟数"""
    if interval.endswith('m'):
        return int(interval[:-1])
    elif interval.endswith('h'):
        return int(interval[:-1]) * 60
    else:
        return 60


# ============================================================
# 监控数据查询工具
# ============================================================

@mcp.tool()
@log_tool_call
def query_cpu_metrics(
    service_name: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    interval: str = "1m"
) -> Dict[str, Any]:
    """查询本地服务器的 CPU 使用率监控数据（真实系统数据）
    
    Args:
        service_name: 服务名称（可选，用于标识）
        start_time: 开始时间（可选，格式：YYYY-MM-DD HH:MM:SS）
        end_time: 结束时间（可选）
        interval: 数据聚合间隔（可选，默认1m）
    
    Returns:
        Dict: CPU 监控数据
            - service_name: 服务名称
            - metric_name: 指标名称
            - current_value: 当前 CPU 使用率
            - data_points: 历史数据点列表
            - statistics: 统计信息（avg/max/min/p95）
            - alert_info: 告警信息
            - source: 数据来源（local_system）
    """
    try:
        # 获取当前真实 CPU 指标
        cpu_data = get_cpu_metrics(duration=0.5)
        current_cpu = cpu_data["cpu_percent"]
        
        # 保存到历史
        metrics_history.add_cpu(current_cpu)
        
        # 获取历史数据（默认最近60分钟）
        minutes = parse_interval_to_minutes(interval)
        data_points = metrics_history.get_history(metrics_history.cpu_history, minutes)
        
        # 如果没有历史数据，使用当前值
        if not data_points:
            data_points = [{
                "timestamp": datetime.now().strftime("%H:%M"),
                "value": current_cpu,
                "raw_timestamp": int(time.time())
            }]
        
        # 计算统计信息
        values = [d["value"] for d in data_points]
        avg_value = round(sum(values) / len(values), 2)
        max_value = max(values)
        min_value = min(values)
        
        # 计算 P95
        sorted_values = sorted(values)
        p95_index = int(len(sorted_values) * 0.95)
        p95_value = round(sorted_values[p95_index] if p95_index < len(sorted_values) else sorted_values[-1], 2)
        
        # 检测 CPU 突增（超过 80%）
        spike_detected = max_value > 80.0
        
        return {
            "service_name": service_name or "local-server",
            "metric_name": "cpu_usage_percent",
            "interval": interval,
            "current_value": current_cpu,
            "data_points": data_points,
            "statistics": {
                "avg": avg_value,
                "max": max_value,
                "min": min_value,
                "p95": p95_value,
                "spike_detected": spike_detected
            },
            "alert_info": {
                "triggered": spike_detected,
                "threshold": 80.0,
                "message": "CPU 使用率超过 80% 阈值" if spike_detected else "CPU 使用率正常"
            },
            "source": "local_system",
            "cpu_details": {
                "core_count": cpu_data["cpu_count"],
                "logical_count": cpu_data["cpu_count_logical"],
                "freq_mhz": cpu_data["cpu_freq_mhz"],
                "per_core": cpu_data["cpu_per_core"]
            }
        }
        
    except ImportError as e:
        return {
            "success": False,
            "error": str(e),
            "message": "请先安装 psutil: pip install psutil"
        }
    except Exception as e:
        logger.error(f"获取 CPU 指标失败: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "获取 CPU 指标失败"
        }


@mcp.tool()
@log_tool_call
def query_memory_metrics(
    service_name: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    interval: str = "1m"
) -> Dict[str, Any]:
    """查询本地服务器的内存使用率监控数据（真实系统数据）
    
    Args:
        service_name: 服务名称（可选）
        start_time: 开始时间（可选）
        end_time: 结束时间（可选）
        interval: 数据聚合间隔（可选，默认1m）
    
    Returns:
        Dict: 内存监控数据
            - current_value: 当前内存使用率
            - data_points: 历史数据点列表
            - statistics: 统计信息
            - alert_info: 告警信息
            - memory_details: 内存详细信息
    """
    try:
        # 获取当前真实内存指标
        mem_data = get_memory_metrics()
        current_memory = mem_data["percent"]
        
        # 保存到历史
        metrics_history.add_memory(current_memory)
        
        # 获取历史数据
        minutes = parse_interval_to_minutes(interval)
        data_points = metrics_history.get_history(metrics_history.memory_history, minutes)
        
        if not data_points:
            data_points = [{
                "timestamp": datetime.now().strftime("%H:%M"),
                "value": current_memory,
                "raw_timestamp": int(time.time())
            }]
        
        # 计算统计信息
        values = [d["value"] for d in data_points]
        avg_value = round(sum(values) / len(values), 2)
        max_value = max(values)
        min_value = min(values)
        
        # 计算 P95
        sorted_values = sorted(values)
        p95_index = int(len(sorted_values) * 0.95)
        p95_value = round(sorted_values[p95_index] if p95_index < len(sorted_values) else sorted_values[-1], 2)
        
        # 检测内存压力（超过 70%）
        memory_pressure = max_value > 70.0
        
        return {
            "service_name": service_name or "local-server",
            "metric_name": "memory_usage_percent",
            "interval": interval,
            "current_value": current_memory,
            "data_points": data_points,
            "statistics": {
                "avg": avg_value,
                "max": max_value,
                "min": min_value,
                "p95": p95_value,
                "memory_pressure": memory_pressure
            },
            "alert_info": {
                "triggered": memory_pressure,
                "threshold": 70.0,
                "message": "内存使用率超过 70% 阈值，存在内存压力" if memory_pressure else "内存使用率正常"
            },
            "source": "local_system",
            "memory_details": {
                "total_gb": mem_data["total_gb"],
                "used_gb": mem_data["used_gb"],
                "available_gb": mem_data["available_gb"],
                "free_gb": mem_data["free_gb"]
            }
        }
        
    except ImportError as e:
        return {
            "success": False,
            "error": str(e),
            "message": "请先安装 psutil: pip install psutil"
        }
    except Exception as e:
        logger.error(f"获取内存指标失败: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "获取内存指标失败"
        }


@mcp.tool()
@log_tool_call
def query_disk_metrics(
    service_name: Optional[str] = None,
    path: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    interval: str = "5m"
) -> Dict[str, Any]:
    """查询本地服务器的磁盘使用率监控数据（真实系统数据）
    
    Args:
        service_name: 服务名称（可选）
        path: 磁盘路径（可选，默认自动选择系统盘）
        start_time: 开始时间（可选）
        end_time: 结束时间（可选）
        interval: 数据聚合间隔（可选，默认5m）
    
    Returns:
        Dict: 磁盘监控数据
    """
    try:
        # 获取当前真实磁盘指标
        disk_data = get_disk_metrics(path)
        current_disk = disk_data["percent"]
        
        # 保存到历史
        metrics_history.add_disk(current_disk)
        
        # 获取历史数据
        minutes = parse_interval_to_minutes(interval)
        data_points = metrics_history.get_history(metrics_history.disk_history, minutes)
        
        if not data_points:
            data_points = [{
                "timestamp": datetime.now().strftime("%H:%M"),
                "value": current_disk,
                "raw_timestamp": int(time.time())
            }]
        
        # 计算统计信息
        values = [d["value"] for d in data_points]
        avg_value = round(sum(values) / len(values), 2)
        max_value = max(values)
        min_value = min(values)
        
        # 检测磁盘告警（超过 85%）
        disk_alert = max_value > 85.0
        
        return {
            "service_name": service_name or "local-server",
            "metric_name": "disk_usage_percent",
            "interval": interval,
            "current_value": current_disk,
            "data_points": data_points,
            "statistics": {
                "avg": avg_value,
                "max": max_value,
                "min": min_value
            },
            "alert_info": {
                "triggered": disk_alert,
                "threshold": 85.0,
                "message": "磁盘使用率超过 85% 阈值，请及时清理" if disk_alert else "磁盘使用率正常"
            },
            "source": "local_system",
            "disk_details": {
                "total_gb": disk_data["total_gb"],
                "used_gb": disk_data["used_gb"],
                "free_gb": disk_data["free_gb"],
                "path": disk_data["path"]
            }
        }
        
    except ImportError as e:
        return {
            "success": False,
            "error": str(e),
            "message": "请先安装 psutil: pip install psutil"
        }
    except Exception as e:
        logger.error(f"获取磁盘指标失败: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "获取磁盘指标失败"
        }


@mcp.tool()
@log_tool_call
def query_network_metrics(
    service_name: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    interval: str = "1m"
) -> Dict[str, Any]:
    """查询本地服务器的网络流量监控数据（真实系统数据）
    
    Args:
        service_name: 服务名称（可选）
        start_time: 开始时间（可选）
        end_time: 结束时间（可选）
        interval: 数据聚合间隔（可选，默认1m）
    
    Returns:
        Dict: 网络监控数据
    """
    try:
        # 获取网络指标
        net_data = get_network_metrics()
        
        return {
            "service_name": service_name or "local-server",
            "metric_name": "network_io",
            "interval": interval,
            "source": "local_system",
            "network_details": {
                "bytes_sent_mb": net_data["bytes_sent_mb"],
                "bytes_recv_mb": net_data["bytes_recv_mb"],
                "packets_sent": net_data["packets_sent"],
                "packets_recv": net_data["packets_recv"],
                "errors_in": net_data["err_in"],
                "errors_out": net_data["err_out"]
            },
            "note": "网络数据为累计值，非实时速率"
        }
        
    except ImportError as e:
        return {
            "success": False,
            "error": str(e),
            "message": "请先安装 psutil: pip install psutil"
        }
    except Exception as e:
        logger.error(f"获取网络指标失败: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "获取网络指标失败"
        }


@mcp.tool()
@log_tool_call
def get_system_overview() -> Dict[str, Any]:
    """获取本地服务器系统概览信息（真实系统数据）
    
    Returns:
        Dict: 系统概览
            - hostname: 主机名
            - timestamp: 时间戳
            - overview: 核心指标概览
            - details: 详细信息
            - status: 健康状态
    """
    try:
        check_psutil()
        
        # 获取各项指标
        cpu = get_cpu_metrics(duration=0.3)
        memory = get_memory_metrics()
        disk = get_disk_metrics()
        network = get_network_metrics()
        
        # 判断系统健康状态
        status = "healthy"
        alerts = []
        
        if cpu["cpu_percent"] > 80:
            status = "warning"
            alerts.append("CPU 使用率过高")
        if memory["percent"] > 70:
            status = "warning"
            alerts.append("内存使用率过高")
        if disk["percent"] > 85:
            status = "critical"
            alerts.append("磁盘空间不足")
        
        return {
            "hostname": os.uname().nodename if hasattr(os, 'uname') else "unknown",
            "source": "local_system",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "status": status,
            "alerts": alerts,
            "overview": {
                "cpu_percent": cpu["cpu_percent"],
                "memory_percent": memory["percent"],
                "disk_percent": disk["percent"],
                "process_count": get_process_count()
            },
            "details": {
                "cpu": {
                    "count": cpu["cpu_count"],
                    "logical_count": cpu["cpu_count_logical"],
                    "freq_mhz": cpu["cpu_freq_mhz"],
                    "per_core": cpu["cpu_per_core"]
                },
                "memory": {
                    "total_gb": memory["total_gb"],
                    "used_gb": memory["used_gb"],
                    "available_gb": memory["available_gb"]
                },
                "disk": {
                    "total_gb": disk["total_gb"],
                    "used_gb": disk["used_gb"],
                    "free_gb": disk["free_gb"],
                    "path": disk["path"]
                },
                "network": {
                    "bytes_sent_mb": network["bytes_sent_mb"],
                    "bytes_recv_mb": network["bytes_recv_mb"]
                }
            }
        }
        
    except ImportError as e:
        return {
            "success": False,
            "error": str(e),
            "message": "请先安装 psutil: pip install psutil"
        }
    except Exception as e:
        logger.error(f"获取系统概览失败: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "获取系统概览失败"
        }


@mcp.tool()
@log_tool_call
def get_process_info(limit: int = 10) -> Dict[str, Any]:
    """获取系统进程信息
    
    Args:
        limit: 返回进程数量（默认10个）
    
    Returns:
        Dict: 进程信息
    """
    try:
        check_psutil()
        
        top_processes = get_top_processes(limit)
        
        return {
            "total_processes": get_process_count(),
            "top_processes": top_processes,
            "source": "local_system"
        }
        
    except ImportError as e:
        return {
            "success": False,
            "error": str(e),
            "message": "请先安装 psutil: pip install psutil"
        }
    except Exception as e:
        logger.error(f"获取进程信息失败: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "获取进程信息失败"
        }


if __name__ == "__main__":
    # 使用 streamable-http 模式，运行在 8004 端口
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8004, path="/mcp")
