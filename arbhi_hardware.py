import psutil
import platform
import subprocess
import os

def run_cmd(cmd: str) -> str:
    try:
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5)
        return res.stdout.strip()
    except Exception as e:
        return f"Error: {e}"

def get_cpu_info() -> dict:
    cpu_percent = psutil.cpu_percent(interval=1)
    cpu_count_phys = psutil.cpu_count(logical=False)
    cpu_count_log = psutil.cpu_count(logical=True)
    freq = psutil.cpu_freq()
    max_freq = f"{freq.max:.2f} MHz" if freq else "N/A"
    current_freq = f"{freq.current:.2f} MHz" if freq else "N/A"
    
    return {
        "processor": platform.processor(),
        "physical_cores": cpu_count_phys,
        "logical_cores": cpu_count_log,
        "current_load_percent": cpu_percent,
        "current_frequency": current_freq,
        "max_frequency": max_freq
    }

def get_memory_info() -> dict:
    mem = psutil.virtual_memory()
    swap = psutil.swap_memory()
    return {
        "total_ram_gb": round(mem.total / (1024**3), 2),
        "used_ram_gb": round(mem.used / (1024**3), 2),
        "free_ram_gb": round(mem.available / (1024**3), 2),
        "ram_usage_percent": mem.percent,
        "swap_usage_percent": swap.percent
    }

def get_disk_health() -> list:
    disks = []
    # Check SMART Status via WMIC
    smart_output = run_cmd("wmic diskdrive get Caption, Status")
    smart_lines = [line for line in smart_output.split("\n") if line.strip()]
    
    partitions = psutil.disk_partitions()
    for p in partitions:
        try:
            usage = psutil.disk_usage(p.mountpoint)
            disks.append({
                "device": p.device,
                "mountpoint": p.mountpoint,
                "fstype": p.fstype,
                "total_gb": round(usage.total / (1024**3), 2),
                "free_gb": round(usage.free / (1024**3), 2),
                "used_percent": usage.percent
            })
        except Exception:
            pass
            
    return {"partitions": disks, "smart_status": smart_lines}

def get_battery_info() -> dict:
    battery = psutil.sensors_battery()
    if battery:
        return {
            "percent": battery.percent,
            "power_plugged": battery.power_plugged,
            "secs_left": battery.secsleft if battery.secsleft > 0 else "Charging/Unknown"
        }
    return {"status": "No battery detected (Desktop/AC powered)"}

def get_gpu_info() -> str:
    gpu_output = run_cmd("wmic path win32_videocontroller get Name, DriverVersion, Status")
    return gpu_output if gpu_output else "Standard Display Adapter"

def get_windows_updates() -> str:
    cmd = 'powershell -Command "Get-HotFix | Select-Object -First 5 Description, HotFixID, InstalledOn | Format-Table -HideTableHeaders"'
    res = run_cmd(cmd)
    return res if res else "Could not fetch recent update logs."

def generate_hardware_diagnostic_report() -> str:
    """Collects all hardware data into a formatted report."""
    cpu = get_cpu_info()
    mem = get_memory_info()
    disks = get_disk_health()
    battery = get_battery_info()
    gpu = get_gpu_info()
    updates = get_windows_updates()
    
    report = []
    report.append("=== ARBHI HOST HARDWARE DIAGNOSTIC REPORT ===")
    report.append(f"OS: {platform.system()} {platform.release()} (Version: {platform.version()})")
    report.append(f"Machine Architecture: {platform.machine()}")
    
    report.append("\n[CPU DIAGNOSTICS]")
    report.append(f"Processor: {cpu['processor']}")
    report.append(f"Cores: {cpu['physical_cores']} Physical / {cpu['logical_cores']} Logical")
    report.append(f"Current Load: {cpu['current_load_percent']}%")
    report.append(f"Frequency: {cpu['current_frequency']} (Max: {cpu['max_frequency']})")
    
    report.append("\n[MEMORY (RAM) DIAGNOSTICS]")
    report.append(f"Total RAM: {mem['total_ram_gb']} GB")
    report.append(f"Used: {mem['used_ram_gb']} GB ({mem['ram_usage_percent']}%)")
    report.append(f"Available: {mem['free_ram_gb']} GB")
    
    report.append("\n[STORAGE & DISK SMART STATUS]")
    for d in disks["partitions"]:
        report.append(f"Drive {d['device']} ({d['mountpoint']}) - {d['used_percent']}% used ({d['free_gb']} GB free of {d['total_gb']} GB)")
    report.append("SMART Health Status:")
    for line in disks["smart_status"]:
        report.append(f"  - {line}")
        
    report.append("\n[BATTERY HEALTH]")
    if "percent" in battery:
        report.append(f"Charge: {battery['percent']}% ({'Plugged In' if battery['power_plugged'] else 'On Battery'})")
    else:
        report.append(battery["status"])
        
    report.append("\n[GRAPHICS / GPU]")
    report.append(gpu)
    
    report.append("\n[RECENT WINDOWS UPDATES]")
    report.append(updates)
    
    return "\n".join(report)

if __name__ == "__main__":
    print(generate_hardware_diagnostic_report())
