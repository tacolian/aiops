import psutil
import time

print("=" * 60)
print("psutil 系统监控测试")
print("=" * 60)

# ============================================================
# 1. CPU 监控
# ============================================================
print("\n【CPU 信息】")

# CPU 使用率（需要等待1秒采样）
cpu_percent = psutil.cpu_percent(interval=1)
print(f"  CPU 总使用率: {cpu_percent}%")

# 每个核心的使用率
cpu_per_core = psutil.cpu_percent(percpu=True, interval=0)
print(f"  每个核心使用率: {cpu_per_core}")

# CPU 核心数
cpu_count = psutil.cpu_count()
print(f"  CPU 核心数: {cpu_count}")

# CPU 逻辑核心数（含超线程）
cpu_count_logical = psutil.cpu_count(logical=True)
print(f"  CPU 逻辑核心数: {cpu_count_logical}")

# CPU 频率
cpu_freq = psutil.cpu_freq()
if cpu_freq:
    print(f"  CPU 频率: 当前={cpu_freq.current:.0f}MHz, 最小={cpu_freq.min:.0f}MHz, 最大={cpu_freq.max:.0f}MHz")

# ============================================================
# 2. 内存监控
# ============================================================
print("\n【内存信息】")

mem = psutil.virtual_memory()
print(f"  总内存: {mem.total / (1024**3):.2f} GB")
print(f"  已使用: {mem.used / (1024**3):.2f} GB")
print(f"  可用内存: {mem.available / (1024**3):.2f} GB")
print(f"  内存使用率: {mem.percent}%")
print(f"  空闲内存: {mem.free / (1024**3):.2f} GB")

# 交换内存（虚拟内存）
swap = psutil.swap_memory()
print(f"\n  交换内存:")
print(f"    总交换内存: {swap.total / (1024**3):.2f} GB")
print(f"    已使用: {swap.used / (1024**3):.2f} GB")
print(f"    交换内存使用率: {swap.percent}%")

# ============================================================
# 3. 磁盘监控
# ============================================================
print("\n【磁盘信息】")

# 所有磁盘分区
partitions = psutil.disk_partitions()
for partition in partitions:
    try:
        usage = psutil.disk_usage(partition.mountpoint)
        print(f"\n  分区: {partition.device}")
        print(f"    挂载点: {partition.mountpoint}")
        print(f"    文件系统: {partition.fstype}")
        print(f"    总容量: {usage.total / (1024**3):.2f} GB")
        print(f"    已使用: {usage.used / (1024**3):.2f} GB")
        print(f"    剩余空间: {usage.free / (1024**3):.2f} GB")
        print(f"    使用率: {usage.percent}%")
    except PermissionError:
        # 某些分区可能没有权限访问
        continue

# 磁盘 IO 统计
disk_io = psutil.disk_io_counters()
if disk_io:
    print(f"\n  磁盘 IO 统计:")
    print(f"    读取次数: {disk_io.read_count}")
    print(f"    写入次数: {disk_io.write_count}")
    print(f"    读取字节: {disk_io.read_bytes / (1024**2):.2f} MB")
    print(f"    写入字节: {disk_io.write_bytes / (1024**2):.2f} MB")

# ============================================================
# 4. 网络监控
# ============================================================
print("\n【网络信息】")

# 网络 IO 统计
net_io = psutil.net_io_counters()
print(f"  发送字节: {net_io.bytes_sent / (1024**2):.2f} MB")
print(f"  接收字节: {net_io.bytes_recv / (1024**2):.2f} MB")
print(f"  发送包数: {net_io.packets_sent}")
print(f"  接收包数: {net_io.packets_recv}")
print(f"  接收错误: {net_io.errin}")
print(f"  发送错误: {net_io.errout}")

# 每个网卡的统计
print(f"\n  各网卡统计:")
net_io_per_iface = psutil.net_io_counters(pernic=True)
for iface, stats in net_io_per_iface.items():
    print(f"    {iface}: 收 {stats.bytes_recv / (1024**2):.2f}MB, 发 {stats.bytes_sent / (1024**2):.2f}MB")

# ============================================================
# 5. 进程监控
# ============================================================
print("\n【进程信息】")

# 进程数量
process_count = len(psutil.pids())
print(f"  当前进程数: {process_count}")

# 获取前5个CPU占用最高的进程
print(f"\n  CPU 占用最高的5个进程:")
processes = []
for pid in psutil.pids()[:50]:  # 只检查前50个进程，避免太慢
    try:
        p = psutil.Process(pid)
        processes.append((p.name(), p.cpu_percent(interval=0.1), p.memory_percent()))
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        continue

# 按CPU使用率排序
top_processes = sorted(processes, key=lambda x: x[1], reverse=True)[:5]
for name, cpu, mem in top_processes:
    print(f"    {name}: CPU={cpu:.1f}%, 内存={mem:.1f}%")

# ============================================================
# 6. 系统启动时间和用户
# ============================================================
print("\n【系统信息】")

# 系统启动时间
boot_time = psutil.boot_time()
boot_time_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(boot_time))
print(f"  系统启动时间: {boot_time_str}")

# 运行时间
uptime = time.time() - boot_time
uptime_hours = uptime / 3600
print(f"  系统运行时间: {uptime_hours:.2f} 小时")

# 当前登录用户
users = psutil.users()
print(f"\n  当前登录用户:")
for user in users:
    print(f"    {user.name} 从 {user.host} 登录")

print("\n" + "=" * 60)
print("测试完成！")
print("=" * 60)
