"""Windows hardware diagnostics using psutil and PowerShell Get-CimInstance (no wmic)."""

from __future__ import annotations

import json
import logging
import platform
import subprocess
import psutil

logger = logging.getLogger("arbhi.tools.hardware")


def _run_powershell(script: str, timeout: int = 15) -> str:
    """Run a PowerShell command without shell=True."""
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        if res.returncode != 0 and res.stderr.strip():
            logger.debug("PowerShell stderr: %s", res.stderr.strip())
        return res.stdout.strip()
    except Exception as exc:
        logger.warning("PowerShell command failed: %s", exc)
        return ""


def get_cpu_info() -> dict:
    cpu_percent = psutil.cpu_percent(interval=0.5)
    freq = psutil.cpu_freq()
    return {
        "processor": platform.processor(),
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "current_load_percent": cpu_percent,
        "current_frequency": f"{freq.current:.0f} MHz" if freq else "N/A",
        "max_frequency": f"{freq.max:.0f} MHz" if freq else "N/A",
    }


def get_memory_info() -> dict:
    mem = psutil.virtual_memory()
    swap = psutil.swap_memory()
    return {
        "total_ram_gb": round(mem.total / (1024**3), 2),
        "used_ram_gb": round(mem.used / (1024**3), 2),
        "free_ram_gb": round(mem.available / (1024**3), 2),
        "ram_usage_percent": mem.percent,
        "swap_usage_percent": swap.percent,
    }


def get_disk_health() -> dict:
    partitions = []
    for p in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(p.mountpoint)
            partitions.append(
                {
                    "device": p.device,
                    "mountpoint": p.mountpoint,
                    "fstype": p.fstype,
                    "total_gb": round(usage.total / (1024**3), 2),
                    "free_gb": round(usage.free / (1024**3), 2),
                    "used_percent": usage.percent,
                }
            )
        except OSError:
            continue

    ps_script = (
        "Get-PhysicalDisk | ForEach-Object { "
        "$rel = $_ | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue; "
        "[PSCustomObject]@{ FriendlyName=$_.FriendlyName; HealthStatus=$_.HealthStatus; "
        "OperationalStatus=$_.OperationalStatus; Temperature=$rel.Temperature; Wear=$rel.Wear } "
        "} | ConvertTo-Json -Compress"
    )
    raw = _run_powershell(ps_script, timeout=15)
    physical_disks = []
    if raw:
        try:
            parsed = json.loads(raw)
            physical_disks = parsed if isinstance(parsed, list) else [parsed]
        except json.JSONDecodeError:
            pass

    return {"partitions": partitions, "physical_disks": physical_disks}


def get_battery_info() -> dict:
    battery = psutil.sensors_battery()
    if not battery:
        return {"status": "No battery detected (Desktop/AC powered)"}
    info = {
        "percent": battery.percent,
        "power_plugged": battery.power_plugged,
        "secs_left": battery.secsleft if battery.secsleft > 0 else "Charging/Unknown",
    }
    # Query battery full-charge vs design capacity via CIM
    ps_script = (
        "$b = Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue | Select-Object -First 1; "
        "$s = Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData -ErrorAction SilentlyContinue | Select-Object -First 1; "
        "if ($b -and $s -and $s.DesignedCapacity -gt 0) { "
        "[math]::Round(($b.FullChargedCapacity / $s.DesignedCapacity) * 100, 1) }"
    )
    wear_pct = _run_powershell(ps_script, timeout=10)
    if wear_pct:
        info["health_percent"] = wear_pct
    return info


def get_gpu_info() -> str:
    ps_script = (
        "Get-CimInstance Win32_VideoController | "
        "Select-Object Name, DriverVersion, Status | ConvertTo-Json -Compress"
    )
    raw = _run_powershell(ps_script, timeout=10)
    if not raw:
        return "Standard Display Adapter"
    try:
        parsed = json.loads(raw)
        items = parsed if isinstance(parsed, list) else [parsed]
        return "; ".join(
            f"{i.get('Name', 'GPU')} (Driver {i.get('DriverVersion', '?')}, {i.get('Status', '?')})"
            for i in items
        )
    except json.JSONDecodeError:
        return raw


def get_windows_updates() -> str:
    ps_script = (
        "Get-HotFix | Sort-Object InstalledOn -Descending -ErrorAction SilentlyContinue | "
        "Select-Object -First 5 HotFixID, Description, InstalledOn | Format-Table -HideTableHeaders | Out-String"
    )
    res = _run_powershell(ps_script, timeout=20)
    return res if res else "Could not fetch recent update logs."


def scan_hardware_health() -> str:
    """Scan host PC hardware: CPU, RAM, disk health, battery wear, GPU, and recent Windows updates."""
    cpu = get_cpu_info()
    mem = get_memory_info()
    disks = get_disk_health()
    battery = get_battery_info()
    gpu = get_gpu_info()
    updates = get_windows_updates()

    report = [
        "=== ARBHI HOST HARDWARE DIAGNOSTIC REPORT ===",
        f"OS: {platform.system()} {platform.release()} (Version: {platform.version()})",
        f"CPU: {cpu['processor']} ({cpu['physical_cores']}P/{cpu['logical_cores']}L) | Load: {cpu['current_load_percent']}% | Freq: {cpu['current_frequency']}",
        f"RAM: {mem['used_ram_gb']}/{mem['total_ram_gb']} GB ({mem['ram_usage_percent']}%) | Available: {mem['free_ram_gb']} GB",
    ]

    for d in disks["partitions"]:
        report.append(
            f"Volume {d['mountpoint']} ({d['fstype']}): {d['used_percent']}% used ({d['free_gb']} GB free of {d['total_gb']} GB)"
        )
    for pd in disks["physical_disks"]:
        report.append(
            f"Physical Disk '{pd.get('FriendlyName')}': Health={pd.get('HealthStatus')}, Temp={pd.get('Temperature')}C, Wear={pd.get('Wear')}%"
        )

    if "percent" in battery:
        health_str = f", Wear Health={battery['health_percent']}%" if "health_percent" in battery else ""
        report.append(
            f"Battery: {battery['percent']}% ({'Plugged In' if battery['power_plugged'] else 'On Battery'}{health_str})"
        )
    else:
        report.append(f"Battery: {battery['status']}")

    report.append(f"GPU: {gpu}")
    report.append(f"Recent Updates:\n{updates}")
    return "\n".join(report)
