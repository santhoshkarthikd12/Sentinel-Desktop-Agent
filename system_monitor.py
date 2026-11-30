import asyncio
import datetime
import logging
import subprocess
import time
from dataclasses import dataclass, field

import psutil

import config

logger = logging.getLogger("sentinel.system_monitor")


@dataclass
class SystemStats:
    cpu_percent: float = 0.0
    cpu_per_core: list[float] = field(default_factory=list)
    ram_percent: float = 0.0
    ram_used_gb: float = 0.0
    ram_total_gb: float = 0.0
    gpu_percent: float = 0.0
    gpu_mem_percent: float = 0.0
    gpu_temp: float = 0.0
    battery_percent: float = -1.0
    battery_charging: bool = False
    internet: bool = False
    net_sent_mb: float = 0.0
    net_recv_mb: float = 0.0
    storage_percent: float = 0.0
    storage_used_gb: float = 0.0
    storage_total_gb: float = 0.0
    uptime_hours: float = 0.0
    processes_count: int = 0
    current_time: str = ""
    current_date: str = ""


class SystemMonitor:
    def __init__(self):
        self._stats = SystemStats()
        self._last_net = psutil.net_io_counters()
        self._last_net_time = time.time()
        self._running = False
        self._has_nvidia_smi = self._check_nvidia_smi()

    @property
    def stats(self) -> SystemStats:
        return self._stats

    @staticmethod
    def _check_nvidia_smi() -> bool:
        try:
            result = subprocess.run(
                ["nvidia-smi", "--help"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            return False

    async def start(self):
        self._running = True
        while self._running:
            self._poll()
            await asyncio.sleep(config.MONITOR_REFRESH_MS / 1000.0)

    def stop(self):
        self._running = False

    def _poll(self):
        now = datetime.datetime.now()
        self._stats.current_time = now.strftime("%H:%M:%S")
        self._stats.current_date = now.strftime("%Y-%m-%d")

        self._stats.cpu_percent = psutil.cpu_percent(interval=None)
        self._stats.cpu_per_core = psutil.cpu_percent(interval=None, percpu=True)

        mem = psutil.virtual_memory()
        self._stats.ram_percent = mem.percent
        self._stats.ram_used_gb = mem.used / (1024 ** 3)
        self._stats.ram_total_gb = mem.total / (1024 ** 3)

        disk = psutil.disk_usage("/")
        self._stats.storage_percent = disk.percent
        self._stats.storage_used_gb = disk.used / (1024 ** 3)
        self._stats.storage_total_gb = disk.total / (1024 ** 3)

        self._stats.uptime_hours = (time.time() - psutil.boot_time()) / 3600
        self._stats.processes_count = len(psutil.pids())

        bat = psutil.sensors_battery()
        if bat:
            self._stats.battery_percent = bat.percent
            self._stats.battery_charging = bat.power_plugged
        else:
            self._stats.battery_percent = -1
            self._stats.battery_charging = False

        self._stats.internet = self._check_network_interface()

        net = psutil.net_io_counters()
        dt = time.time() - self._last_net_time
        if dt > 0:
            self._stats.net_sent_mb = (net.bytes_sent - self._last_net.bytes_sent) / (1024 * 1024 * dt)
            self._stats.net_recv_mb = (net.bytes_recv - self._last_net.bytes_recv) / (1024 * 1024 * dt)
        self._last_net = net
        self._last_net_time = time.time()

        self._poll_gpu()

    def _poll_gpu(self):
        if not self._has_nvidia_smi:
            return
        try:
            result = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if result.returncode == 0:
                parts = result.stdout.strip().split(",")
                if len(parts) >= 4:
                    self._stats.gpu_percent = float(parts[0].strip())
                    mem_used = float(parts[1].strip())
                    mem_total = float(parts[2].strip())
                    self._stats.gpu_mem_percent = (mem_used / mem_total * 100) if mem_total > 0 else 0
                    self._stats.gpu_temp = float(parts[3].strip())
        except Exception:
            self._stats.gpu_percent = 0.0
            self._stats.gpu_mem_percent = 0.0
            self._stats.gpu_temp = 0.0

    @staticmethod
    def _check_network_interface() -> bool:
        try:
            stats = psutil.net_if_stats()
            return any(
                st.isup and "loopback" not in name.lower()
                for name, st in stats.items()
            )
        except Exception:
            return False
