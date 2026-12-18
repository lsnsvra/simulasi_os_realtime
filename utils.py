"""
utils.py
Utilitas umum, pemformatan tabel aman-terminal, penyimpanan snapshot ber-timestamp,
fitur lihat/bandingkan snapshot lama, dan pengumpulan data nyata (live telemetry)
dari laptop menggunakan psutil dan pustaka bawaan Python.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import math
import mmap
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import psutil

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "output", "AppData"}


def configure_console_utf8() -> None:
    """Mengatur stdout/stderr ke UTF-8 agar aman di terminal Windows (cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def ensure_output_dir() -> Path:
    """Membuat folder induk output jika belum tersedia."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR


def create_run_dir(tag: str = "full") -> Path:
    """
    Membuat subfolder unik ber-timestamp agar hasil setiap eksekusi
    tidak pernah menimpa snapshot sebelumnya.
    """
    base_out = ensure_output_dir()
    safe_tag = re.sub(r"[^a-zA-Z0-9_-]", "", tag) or "run"
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = base_out / f"run_{ts}_{safe_tag}"
    counter = 1
    while run_dir.exists():
        run_dir = base_out / f"run_{ts}_{safe_tag}_{counter:02d}"
        counter += 1
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def open_path_in_os(target: Path) -> bool:
    """Membuka file atau folder dengan aplikasi bawaan OS secara aman."""
    try:
        resolved = target.resolve()
        if not resolved.exists():
            return False
        if platform.system() == "Windows":
            os.startfile(str(resolved))  # type: ignore[attr-defined]
            return True
        if platform.system() == "Darwin":
            subprocess.Popen(["open", str(resolved)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        subprocess.Popen(["xdg-open", str(resolved)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except (OSError, AttributeError, subprocess.SubprocessError):
        return False


def truncate_text(text: str, max_len: int = 36) -> str:
    """Memendekkan teks panjang agar tabel ASCII tetap rapi di layar proyektor."""
    clean = str(text).replace("\r", " ").replace("\n", " ")
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 3] + "..."


def print_header(title: str, width: int = 78) -> None:
    line = "=" * width
    print(f"\n{line}")
    print(title.center(width))
    print(line)


def format_table(headers: List[str], rows: List[List[object]]) -> str:
    """Membuat tabel ASCII rapi yang aman di semua terminal Windows/Linux."""
    clean_headers = [str(h).replace("\r", " ").replace("\n", " ") for h in headers]
    str_rows = [[str(cell).replace("\r", " ").replace("\n", " ") for cell in row] for row in rows]
    widths = [len(h) for h in clean_headers]
    for row in str_rows:
        for idx, cell in enumerate(row):
            if idx < len(widths):
                widths[idx] = max(widths[idx], len(cell))

    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    header_line = "| " + " | ".join(clean_headers[i].ljust(widths[i]) for i in range(len(clean_headers))) + " |"
    lines = [sep, header_line, sep]
    for row in str_rows:
        padded = [row[i] if i < len(row) else "" for i in range(len(clean_headers))]
        lines.append("| " + " | ".join(padded[i].ljust(widths[i]) for i in range(len(clean_headers))) + " |")
    lines.append(sep)
    return "\n".join(lines)


def get_system_drive() -> str:
    """Mengembalikan partisi utama OS (contoh: C:\\ pada Windows, / pada Linux)."""
    if platform.system() == "Windows":
        return os.environ.get("SystemDrive", "C:") + "\\"
    return "/"


def _get_readable_os() -> str:
    """
    Menampilkan nama OS yang akurat. Pada Windows 11, platform.release() sering
    mengembalikan '10', sehingga nomor build (>= 22000) dipakai untuk mendeteksi Windows 11.
    """
    sys_name = platform.system()
    ver = platform.version()
    if sys_name == "Windows":
        build_num = 0
        display_ver = ""
        edition = ""
        if hasattr(sys, "getwindowsversion"):
            try:
                build_num = int(sys.getwindowsversion().build)  # type: ignore[attr-defined]
            except (AttributeError, ValueError, TypeError):
                build_num = 0
        if build_num == 0:
            parts = ver.split(".")
            if len(parts) >= 3 and parts[2].isdigit():
                build_num = int(parts[2])
        try:
            import winreg
            key_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
                try:
                    display_ver = str(winreg.QueryValueEx(key, "DisplayVersion")[0]).strip()
                except OSError:
                    display_ver = ""
                try:
                    edition = str(winreg.QueryValueEx(key, "ProductName")[0]).strip()
                except OSError:
                    edition = ""
        except (ImportError, OSError):
            pass

        os_label = "Windows 11" if build_num >= 22000 else f"Windows {platform.release()}"
        if edition:
            ed_clean = edition.replace("Windows 10", os_label) if build_num >= 22000 else edition
            os_label = ed_clean
        extra = f" {display_ver}" if display_ver else ""
        return f"{os_label}{extra} (Build {ver})"

    return f"{sys_name} {platform.release()} (Build/Ver: {ver})"


def _get_cpu_brand() -> str:
    """Mengambil nama model CPU yang mudah dibaca (termasuk dari registry Windows)."""
    if platform.system() == "Windows":
        try:
            import winreg
            key_path = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
                brand, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                if brand:
                    return str(brand).strip()
        except (ImportError, OSError):
            pass
    elif platform.system() == "Linux":
        try:
            with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if "model name" in line:
                        return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or "Unknown CPU"


def get_system_info() -> Dict[str, object]:
    """Mengambil snapshot spesifikasi perangkat keras dan utilisasi sistem saat ini."""
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    drive = get_system_drive()
    disk = psutil.disk_usage(drive)
    try:
        io_counters = psutil.disk_io_counters()
    except (OSError, RuntimeError):
        io_counters = None
    try:
        cpu_freq = psutil.cpu_freq()
    except (OSError, NotImplementedError, RuntimeError):
        cpu_freq = None
    cpu_percent = psutil.cpu_percent(interval=0.4)

    return {
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "hostname": platform.node(),
        "os": _get_readable_os(),
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "cpu_brand": _get_cpu_brand(),
        "cpu_physical_cores": psutil.cpu_count(logical=False) or 1,
        "cpu_logical_cores": psutil.cpu_count(logical=True) or 1,
        "cpu_freq_mhz": round(cpu_freq.current, 1) if cpu_freq and cpu_freq.current else None,
        "cpu_percent": cpu_percent,
        "ram_total_gb": round(vm.total / (1024 ** 3), 2),
        "ram_used_gb": round(vm.used / (1024 ** 3), 2),
        "ram_available_gb": round(vm.available / (1024 ** 3), 2),
        "ram_available_bytes": int(vm.available),
        "ram_percent": vm.percent,
        "swap_total_gb": round(sw.total / (1024 ** 3), 2),
        "swap_used_gb": round(sw.used / (1024 ** 3), 2),
        "swap_percent": sw.percent,
        "page_size_bytes": getattr(mmap, "PAGESIZE", 4096),
        "drive": drive,
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
        "disk_used_gb": round(disk.used / (1024 ** 3), 2),
        "disk_free_gb": round(disk.free / (1024 ** 3), 2),
        "disk_percent": disk.percent,
        "disk_read_count": io_counters.read_count if io_counters else None,
        "disk_write_count": io_counters.write_count if io_counters else None,
        "disk_read_gb": round(io_counters.read_bytes / (1024 ** 3), 2) if io_counters else None,
        "disk_write_gb": round(io_counters.write_bytes / (1024 ** 3), 2) if io_counters else None,
    }


def _safe_format_start_time(ts: float) -> str:
    """Memformat timestamp create_time dengan aman agar tidak crash di Windows CRT."""
    if ts <= 86400:
        return "System"
    try:
        return datetime.datetime.fromtimestamp(ts).strftime("%H:%M:%S")
    except (OSError, OverflowError, ValueError):
        return "N/A"


def map_nice_to_priority(nice_val: int) -> Tuple[int, str]:
    """
    Memetakan nilai prioritas OS (Windows priority class / Linux nice) ke skala 1-5.
    Angka lebih kecil = prioritas lebih tinggi.
    """
    if platform.system() == "Windows":
        mapping: Dict[int, Tuple[int, str]] = {}
        if hasattr(psutil, "REALTIME_PRIORITY_CLASS"):
            mapping[int(psutil.REALTIME_PRIORITY_CLASS)] = (1, "Realtime")
        if hasattr(psutil, "HIGH_PRIORITY_CLASS"):
            mapping[int(psutil.HIGH_PRIORITY_CLASS)] = (1, "High")
        if hasattr(psutil, "ABOVE_NORMAL_PRIORITY_CLASS"):
            mapping[int(psutil.ABOVE_NORMAL_PRIORITY_CLASS)] = (2, "AboveNormal")
        if hasattr(psutil, "NORMAL_PRIORITY_CLASS"):
            mapping[int(psutil.NORMAL_PRIORITY_CLASS)] = (3, "Normal")
        if hasattr(psutil, "BELOW_NORMAL_PRIORITY_CLASS"):
            mapping[int(psutil.BELOW_NORMAL_PRIORITY_CLASS)] = (4, "BelowNormal")
        if hasattr(psutil, "IDLE_PRIORITY_CLASS"):
            mapping[int(psutil.IDLE_PRIORITY_CLASS)] = (5, "Idle")
        return mapping.get(nice_val, (3, "Normal"))

    if nice_val <= -10:
        return (1, f"Nice({nice_val})")
    if nice_val < 0:
        return (2, f"Nice({nice_val})")
    if nice_val == 0:
        return (3, "Nice(0)")
    if nice_val <= 10:
        return (4, f"Nice({nice_val})")
    return (5, f"Nice({nice_val})")


def _get_process_handles(proc: psutil.Process) -> int:
    """Mengambil jumlah handle (Windows) atau file descriptor (Linux)."""
    if hasattr(proc, "num_handles"):
        return int(proc.num_handles())
    if hasattr(proc, "num_fds"):
        return int(proc.num_fds())
    return 0


def collect_active_processes(limit: int = 5) -> List[Dict[str, object]]:
    """
    Mengambil Top-N proses nyata yang sedang aktif di laptop (dideduplikasi per nama
    aplikasi agar daftar tidak didominasi satu browser dengan banyak proses tab).
    """
    excluded_names = {"system idle process", "system", "registry", "memory compression"}
    by_name: Dict[str, Dict[str, object]] = {}

    attrs = ["pid", "name", "cpu_times", "create_time", "nice", "memory_info", "num_threads", "status"]
    for proc in psutil.process_iter(attrs):
        try:
            info = proc.info
            pid = int(info.get("pid") or 0)
            name = (info.get("name") or "").strip()
            if pid <= 4 or not name or name.lower() in excluded_names:
                continue

            ct = info.get("cpu_times")
            cpu_total = float((ct.user + ct.system) if ct else 0.0)
            if cpu_total <= 0.01:
                continue

            mem = info.get("memory_info")
            if not mem:
                continue
            rss_bytes = int(getattr(mem, "rss", 0) or 0)
            if rss_bytes <= 0:
                continue

            raw_peak = getattr(mem, "peak_wset", None)
            has_real_peak = raw_peak is not None and int(raw_peak) > 0
            peak_bytes = int(raw_peak) if has_real_peak else rss_bytes

            raw_pf = getattr(mem, "num_page_faults", None)
            page_faults = int(raw_pf) if raw_pf is not None else 0

            nice_val = info.get("nice")
            prio_num, prio_label = map_nice_to_priority(int(nice_val) if nice_val is not None else 0)

            handles = 0
            try:
                handles = _get_process_handles(proc)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError):
                handles = 0

            raw_create = info.get("create_time")
            create_ts = float(raw_create) if raw_create is not None else 0.0

            record = {
                "pid": pid,
                "name": name,
                "status": info.get("status") or "running",
                "cpu_time_sec": cpu_total,
                "create_time": create_ts,
                "priority_num": prio_num,
                "priority_label": prio_label,
                "rss_mb": rss_bytes / (1024 ** 2),
                "peak_wset_mb": max(rss_bytes, peak_bytes) / (1024 ** 2),
                "has_real_peak_wset": has_real_peak,
                "num_threads": int(info.get("num_threads") or 1),
                "num_handles": max(0, handles),
                "num_page_faults": max(0, page_faults),
            }

            key = name.lower()
            if key not in by_name or record["cpu_time_sec"] > by_name[key]["cpu_time_sec"]:
                by_name[key] = record
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, KeyError, TypeError, ValueError, OSError):
            continue

    sorted_procs = sorted(by_name.values(), key=lambda item: float(item["cpu_time_sec"]), reverse=True)
    return sorted_procs[: max(1, limit)]


def collect_real_cpu_processes(limit: int = 5) -> Tuple[List[Dict[str, object]], Dict[str, object]]:
    """
    Mengubah Top-N proses nyata laptop menjadi format siap simulasi CPU Scheduling.
    - Arrival Time (AT): urutan waktu mulai (create_time) relatif, dinormalisasi ke 0..N-1.
    - Burst Time (BT): normalisasi linear CPU time (user + system) ke skala 2..12 unit.
    - Priority: dipetakan langsung dari Windows Priority Class / Linux nice.
    """
    raw = collect_active_processes(limit=limit)
    if not raw:
        raise RuntimeError("Tidak berhasil membaca proses aktif. Pastikan psutil terpasang dan memiliki izin.")

    by_arrival = sorted(raw, key=lambda x: (float(x["create_time"]), int(x["pid"])))
    cpu_times = [float(p["cpu_time_sec"]) for p in raw]
    min_cpu, max_cpu = min(cpu_times), max(cpu_times)

    processes: List[Dict[str, object]] = []
    for idx, p in enumerate(by_arrival):
        if math.isclose(max_cpu, min_cpu):
            bt = 5
        else:
            bt = 2 + round(((float(p["cpu_time_sec"]) - min_cpu) / (max_cpu - min_cpu)) * 10)
        processes.append({
            "id": f"P{idx + 1}",
            "pid": int(p["pid"]),
            "name": str(p["name"]),
            "cpu_time_sec": round(float(p["cpu_time_sec"]), 2),
            "start_time_str": _safe_format_start_time(float(p["create_time"])),
            "arrival": idx,
            "burst": int(max(1, bt)),
            "priority": int(p["priority_num"]),
            "priority_label": str(p["priority_label"]),
        })

    meta = {
        "min_cpu_sec": round(min_cpu, 2),
        "max_cpu_sec": round(max_cpu, 2),
        "source_note": (
            "AT diurutkan dari create_time asli proses (0..N-1). "
            "BT adalah normalisasi linear CPU time (user+system) ke skala 2..12 unit. "
            "Priority dipetakan dari Priority Class OS asli (angka kecil = lebih tinggi)."
        ),
    }
    return processes, meta


def collect_real_page_references(
    target_length: int = 15,
    sample_ticks: int = 10,
    interval_sec: float = 0.25,
) -> Tuple[List[int], List[Dict[str, object]], Dict[str, object]]:
    """
    Mengambil jejak referensi halaman (reference string) nyata dari aktivitas
    delta page fault (Windows num_page_faults) pada proses aktif laptop.
    Mengutamakan proses faulting yang bervariasi agar simulasi mencerminkan beban nyata.
    Jika kejadian delta selama sampling kurang dari target_length, sisanya diisi
    secara transparan dari peringkat total working-set / page fault kumulatif.
    """
    def snapshot_pf() -> Dict[int, Tuple[str, int, float]]:
        snap: Dict[int, Tuple[str, int, float]] = {}
        for proc in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                pid = int(proc.info.get("pid") or 0)
                name = (proc.info.get("name") or "").strip()
                mem = proc.info.get("memory_info")
                if pid <= 4 or not name or not mem:
                    continue
                raw_pf = getattr(mem, "num_page_faults", None)
                pf = int(raw_pf) if raw_pf is not None else 0
                rss_mb = float(getattr(mem, "rss", 0) or 0) / (1024 ** 2)
                if rss_mb > 0:
                    snap[pid] = (name, max(0, pf), rss_mb)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, TypeError, ValueError, OSError):
                continue
        return snap

    prev = snapshot_pf()
    has_win_pf = any(pf > 0 for _, pf, _ in prev.values())

    pid_events: List[int] = []
    pid_info: Dict[int, Dict[str, object]] = {}
    live_events_count = 0

    if has_win_pf:
        print(f"Mengambil sampel aktivitas page fault nyata laptop ({sample_ticks}x @ {interval_sec:.2f}s)...")
        for _ in range(sample_ticks):
            time.sleep(interval_sec)
            curr = snapshot_pf()
            deltas: List[Tuple[int, int, str, float]] = []
            for pid, (name, pf_now, rss_mb) in curr.items():
                if pid in prev:
                    delta = pf_now - prev[pid][1]
                    if delta > 0:
                        deltas.append((delta, pid, name, rss_mb))
            deltas.sort(reverse=True)

            # Tahap 1: utamakan PID faulting yang belum muncul di 2 kejadian terakhir
            fresh_first = [d for d in deltas if d[1] not in pid_events[-2:]]
            remaining_d = [d for d in deltas if d[1] in pid_events[-2:]]
            ordered_candidates = fresh_first + remaining_d

            picked_this_tick = 0
            for delta, pid, name, rss_mb in ordered_candidates:
                if len(pid_events) >= 2 and pid_events[-1] == pid and pid_events[-2] == pid:
                    continue
                if picked_this_tick >= 3:
                    break
                pid_events.append(pid)
                picked_this_tick += 1
                live_events_count += 1
                entry = pid_info.setdefault(
                    pid, {"pid": pid, "name": name, "delta_pf": 0, "total_pf": 0, "rss_mb": rss_mb}
                )
                entry["delta_pf"] = int(entry["delta_pf"]) + delta
                entry["total_pf"] = curr[pid][1]
                entry["rss_mb"] = rss_mb
                if len(pid_events) >= target_length:
                    break
            prev = curr
            if len(pid_events) >= target_length:
                break

    fallback_count = 0
    if len(pid_events) < target_length:
        ranked = sorted(prev.items(), key=lambda kv: (kv[1][1], kv[1][2]), reverse=True)[:6]
        idx = 0
        while len(pid_events) < target_length and ranked:
            pid, (name, total_pf, rss_mb) = ranked[idx % len(ranked)]
            pid_events.append(pid)
            fallback_count += 1
            entry = pid_info.setdefault(
                pid, {"pid": pid, "name": name, "delta_pf": 0, "total_pf": total_pf, "rss_mb": rss_mb}
            )
            entry["total_pf"] = total_pf
            entry["rss_mb"] = rss_mb
            step = 1 if idx % 3 != 1 else 2
            idx += step

    pid_to_page: Dict[int, int] = {}
    legend: List[Dict[str, object]] = []
    ref_string: List[int] = []
    for pid in pid_events:
        if pid not in pid_to_page:
            page_id = len(pid_to_page)
            pid_to_page[pid] = page_id
            info = pid_info[pid]
            legend.append({
                "page_id": page_id,
                "pid": pid,
                "name": info["name"],
                "delta_pf": info["delta_pf"],
                "total_pf": info["total_pf"],
                "rss_mb": round(float(info["rss_mb"]), 1),
            })
        ref_string.append(pid_to_page[pid])

    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    meta = {
        "page_size_bytes": getattr(mmap, "PAGESIZE", 4096),
        "live_delta_events": live_events_count,
        "fallback_events": fallback_count,
        "ram_total_gb": round(vm.total / (1024 ** 3), 2),
        "ram_used_gb": round(vm.used / (1024 ** 3), 2),
        "ram_available_gb": round(vm.available / (1024 ** 3), 2),
        "swap_total_gb": round(sw.total / (1024 ** 3), 2),
        "swap_used_gb": round(sw.used / (1024 ** 3), 2),
        "has_windows_pf": has_win_pf,
        "source_note": (
            "Windows user-mode membatasi akses langsung ke page table kernel, "
            "sehingga reference string disusun dari jejak delta num_page_faults nyata "
            "per proses (dan dilengkapi ranking working-set/total page fault jika laptop idle)."
        ),
    }
    return ref_string, legend, meta


def collect_real_banker_data(limit: int = 5) -> Dict[str, object]:
    """
    Menyusun matriks Allocation, Max, dan Available Banker's Algorithm dari 3 sumber daya nyata:
    - A: Blok RAM fisik (1 unit = 256 MB). Max diambil dari peak_wset nyata di Windows.
    - B: Pool Thread proses (1 unit = 10 thread). Max diestimasi +25% margin puncak.
    - C: Pool OS Handle/FD (1 unit = 200 handles). Max diestimasi +20% margin puncak.
    """
    raw = collect_active_processes(limit=limit)
    if not raw:
        raise RuntimeError("Tidak ada proses aktif yang dapat dibaca untuk Banker's Algorithm.")

    vm = psutil.virtual_memory()
    cpu_pct = psutil.cpu_percent(interval=0.3)

    ram_unit_mb = 256.0
    thread_unit = 10.0
    handle_unit = 200.0

    labels: List[str] = []
    allocation: List[List[int]] = []
    max_demand: List[List[int]] = []
    raw_details: List[Dict[str, object]] = []
    has_real_peak = False

    for idx, p in enumerate(raw):
        alloc_ram = max(1, round(float(p["rss_mb"]) / ram_unit_mb))
        if p["has_real_peak_wset"]:
            has_real_peak = True
            max_ram = max(alloc_ram, math.ceil(float(p["peak_wset_mb"]) / ram_unit_mb))
        else:
            max_ram = alloc_ram + max(1, math.ceil(alloc_ram * 0.25))

        alloc_thr = max(1, math.ceil(int(p["num_threads"]) / thread_unit))
        max_thr = alloc_thr + max(1, math.ceil(alloc_thr * 0.25))

        handles = int(p["num_handles"])
        alloc_hdl = max(1, math.ceil(max(handles, 1) / handle_unit))
        max_hdl = alloc_hdl + max(1, math.ceil(alloc_hdl * 0.20))

        labels.append(f"P{idx} ({truncate_text(str(p['name']), 14)}, {p['pid']})")
        allocation.append([alloc_ram, alloc_thr, alloc_hdl])
        max_demand.append([max_ram, max_thr, max_hdl])
        raw_details.append({
            "proc_id": f"P{idx}",
            "pid": int(p["pid"]),
            "name": str(p["name"]),
            "rss_mb": round(float(p["rss_mb"]), 1),
            "peak_wset_mb": round(float(p["peak_wset_mb"]), 1),
            "num_threads": int(p["num_threads"]),
            "num_handles": handles,
        })

    sum_thr = sum(row[1] for row in allocation)
    sum_hdl = sum(row[2] for row in allocation)

    avail_ram = max(0, int(vm.available // (ram_unit_mb * 1024 * 1024)))
    avail_thr = max(1, round(sum_thr * max(10.0, 100.0 - cpu_pct) / 100.0))
    avail_hdl = max(1, round(sum_hdl * max(15.0, 100.0 - vm.percent) / 100.0))

    return {
        "labels": labels,
        "resource_names": ["A=RAM(256MB)", "B=Thread(x10)", "C=Handle(x200)"],
        "allocation": allocation,
        "max_demand": max_demand,
        "available": [avail_ram, avail_thr, avail_hdl],
        "raw_details": raw_details,
        "meta": {
            "ram_available_gb": round(vm.available / (1024 ** 3), 2),
            "ram_percent": vm.percent,
            "cpu_percent": cpu_pct,
            "has_real_peak_wset": has_real_peak,
            "source_note": (
                "A (RAM) berasal dari RSS & peak_wset nyata Windows (1 unit = 256 MB) dan Available "
                "dari RAM bebas aktual. B (Thread) & C (Handle) berasal dari metrik proses aktual "
                "dengan estimasi Max (+25% / +20%) serta Available proporsional headroom sistem."
            ),
        },
    }


def _scan_files_for_disk(max_files: int = 80) -> Tuple[List[Path], bool]:
    """
    Mencari berkas nyata dengan aman untuk proyektor presentasi:
    1. Folder proyek ini (BASE_DIR), lalu Path.cwd() jika berbeda.
    2. Jika berkas < max_files, fallback aman ke standard library Python
       (BUKAN Documents/Desktop/Downloads) agar tidak menampilkan berkas pribadi.
    """
    roots: List[Tuple[Path, bool]] = [(BASE_DIR, False)]
    cwd_path = Path.cwd().resolve()
    if cwd_path != BASE_DIR:
        roots.append((cwd_path, False))

    stdlib_dir = Path(os.__file__).resolve().parent if hasattr(os, "__file__") else None
    if stdlib_dir and stdlib_dir.exists():
        roots.append((stdlib_dir, True))

    collected: List[Path] = []
    seen_paths = set()
    used_stdlib_fallback = False

    for root, is_fallback in roots:
        if not root.exists():
            continue
        if is_fallback and len(collected) >= 8:
            break
        try:
            for dirpath, dirnames, filenames in os.walk(root):
                try:
                    rel_depth = len(Path(dirpath).resolve().relative_to(root.resolve()).parts)
                except ValueError:
                    dirnames[:] = []
                    continue
                max_depth = 0 if is_fallback else 2
                if rel_depth >= max_depth:
                    dirnames[:] = []
                else:
                    dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))

                for fname in sorted(filenames):
                    if fname.startswith("."):
                        continue
                    if is_fallback and not fname.endswith(".py"):
                        continue
                    fpath = Path(dirpath) / fname
                    try:
                        resolved = fpath.resolve()
                        if resolved in seen_paths or fpath.is_symlink():
                            continue
                        st = fpath.stat()
                        if st.st_size > 0:
                            collected.append(resolved)
                            seen_paths.add(resolved)
                            if is_fallback:
                                used_stdlib_fallback = True
                    except OSError:
                        continue
                    if len(collected) >= max_files:
                        return collected, used_stdlib_fallback
        except OSError:
            continue
    return collected, used_stdlib_fallback


def collect_real_disk_requests(count: int = 8, disk_size: int = 200) -> Dict[str, object]:
    """
    Membangun antrean permintaan track logis (0..disk_size-1) dari metadata nyata
    berkas di laptop menggunakan SHA-256(st_ino:st_size) mod disk_size.
    Posisi awal disk head diturunkan dari persentase pemakaian partisi utama OS.
    """
    drive = get_system_drive()
    usage = psutil.disk_usage(drive)
    try:
        io_counters = psutil.disk_io_counters()
    except (OSError, RuntimeError):
        io_counters = None
    head = max(1, min(disk_size - 2, round((usage.used / usage.total) * (disk_size - 1))))

    candidates, used_fallback = _scan_files_for_disk(max_files=80)
    used_tracks = {head}
    requests: List[int] = []
    file_details: List[Dict[str, object]] = []

    for fpath in candidates:
        try:
            st = fpath.stat()
            ino = int(st.st_ino)
            raw_key = f"{ino}:{st.st_size}".encode("utf-8")
            digest = hashlib.sha256(raw_key).digest()
            track = int.from_bytes(digest[:4], "big") % disk_size
            if track in used_tracks:
                continue
            used_tracks.add(track)
            requests.append(track)
            file_details.append({
                "file_name": fpath.name,
                "folder": fpath.parent.name,
                "size_kb": round(st.st_size / 1024, 1),
                "st_ino": ino,
                "track": track,
            })
            if len(requests) >= count:
                break
        except OSError:
            continue

    if not requests:
        raise RuntimeError("Tidak ditemukan berkas yang dapat dibaca untuk membangun antrean disk.")

    fallback_note = (
        " (sebagian dilengkapi dari folder library Python yang aman untuk proyektor)"
        if used_fallback else ""
    )
    return {
        "drive": drive,
        "disk_size": disk_size,
        "initial_head": head,
        "direction": "high",
        "requests": requests,
        "file_details": file_details,
        "meta": {
            "disk_total_gb": round(usage.total / (1024 ** 3), 2),
            "disk_used_gb": round(usage.used / (1024 ** 3), 2),
            "disk_free_gb": round(usage.free / (1024 ** 3), 2),
            "disk_percent": usage.percent,
            "read_count": io_counters.read_count if io_counters else None,
            "write_count": io_counters.write_count if io_counters else None,
            "read_gb": round(io_counters.read_bytes / (1024 ** 3), 2) if io_counters else None,
            "write_gb": round(io_counters.write_bytes / (1024 ** 3), 2) if io_counters else None,
            "source_note": (
                "Karena laptop modern menggunakan NVMe SSD (tanpa piringan/head mekanis), "
                f"track 0-{disk_size - 1} merupakan abstraksi logis dari NTFS MFT File Index / inode "
                f"via SHA-256(st_ino:size_bytes) mod {disk_size} berkas nyata di laptop{fallback_note}, "
                f"dan head awal berasal dari rasio kapasitas terpakai partisi {drive}."
            ),
        },
    }


def save_snapshot(
    run_dir: Path,
    report_text: str,
    metadata: Dict[str, object],
    filename: str = "laporan_data_laptop.txt",
) -> Path:
    """Menyimpan log laporan lengkap dan metadata snapshot.json ke dalam run_dir."""
    run_dir.mkdir(parents=True, exist_ok=True)
    log_path = run_dir / filename
    log_path.write_text(report_text, encoding="utf-8")

    png_files = sorted(p.name for p in run_dir.glob("*.png"))
    payload = dict(metadata)
    payload.setdefault("timestamp", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    payload["run_folder"] = run_dir.name
    payload["log_file"] = filename
    payload["charts"] = png_files

    meta_path = run_dir / "snapshot.json"
    meta_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return log_path


def list_saved_snapshots() -> List[Dict[str, object]]:
    """Memindai semua snapshot tersimpan di output/ (terbaru di paling atas)."""
    if not OUTPUT_DIR.exists():
        return []

    snapshots: List[Dict[str, object]] = []
    # Subfolder snapshot ber-timestamp
    for entry in sorted(OUTPUT_DIR.iterdir(), key=lambda p: p.name, reverse=True):
        if not entry.is_dir():
            continue
        meta_file = entry / "snapshot.json"
        log_file = entry / "laporan_data_laptop.txt"
        if meta_file.exists():
            try:
                data = json.loads(meta_file.read_text(encoding="utf-8"))
                data["path"] = entry
                data["log_path"] = entry / str(data.get("log_file", "laporan_data_laptop.txt"))
                snapshots.append(data)
                continue
            except (OSError, json.JSONDecodeError):
                pass
        if log_file.exists():
            mtime = datetime.datetime.fromtimestamp(log_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            snapshots.append({
                "timestamp": mtime,
                "mode": "legacy-folder",
                "run_folder": entry.name,
                "params": "-",
                "charts": sorted(p.name for p in entry.glob("*.png")),
                "summary": {},
                "path": entry,
                "log_path": log_file,
            })

    # Dukung file laporan lama langsung di root output/ (sebelum sistem subfolder)
    legacy_log = OUTPUT_DIR / "laporan_data_laptop.txt"
    if legacy_log.exists():
        mtime = datetime.datetime.fromtimestamp(legacy_log.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        snapshots.append({
            "timestamp": mtime,
            "mode": "legacy-root",
            "run_folder": "output/ (lama)",
            "params": "-",
            "charts": sorted(p.name for p in OUTPUT_DIR.glob("*.png")),
            "summary": {},
            "path": OUTPUT_DIR,
            "log_path": legacy_log,
        })

    return snapshots


def format_snapshot_comparison(snap_a: Dict[str, object], snap_b: Dict[str, object]) -> str:
    """Membuat tabel perbandingan metrik utama antara dua snapshot tersimpan."""
    sum_a = dict(snap_a.get("summary") or {})
    sum_b = dict(snap_b.get("summary") or {})

    rows = [
        ["Timestamp", snap_a.get("timestamp", "-"), snap_b.get("timestamp", "-")],
        ["Mode / Parameter", f"{snap_a.get('mode', '-')} ({snap_a.get('params', '-')})", f"{snap_b.get('mode', '-')} ({snap_b.get('params', '-')})"],
        ["RAM Terpakai", sum_a.get("ram_used", "-"), sum_b.get("ram_used", "-")],
        ["CPU Terbaik (Avg WT)", sum_a.get("cpu_best_wt", "-"), sum_b.get("cpu_best_wt", "-")],
        ["CPU Terbaik (Avg RT)", sum_a.get("cpu_best_rt", "-"), sum_b.get("cpu_best_rt", "-")],
        ["Page Fault (FIFO/OPT/LRU)", sum_a.get("page_faults", "-"), sum_b.get("page_faults", "-")],
        ["Banker's State", sum_a.get("banker_status", "-"), sum_b.get("banker_status", "-")],
        ["Disk Seek Terbaik", sum_a.get("disk_best", "-"), sum_b.get("disk_best", "-")],
    ]
    return format_table(["Metrik", f"Snapshot A ({snap_a.get('run_folder', '-')})", f"Snapshot B ({snap_b.get('run_folder', '-')})"], rows)
