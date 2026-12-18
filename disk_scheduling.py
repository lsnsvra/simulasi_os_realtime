"""
disk_scheduling.py
Simulasi algoritma Disk Scheduling (FCFS, SSTF, SCAN, C-SCAN) berbasis
metadata nyata berkas di laptop (SHA-256 dari NTFS MFT File Index & ukuran berkas).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from utils import ensure_output_dir, format_table, print_header, truncate_text


def _total_seek(path: List[int]) -> int:
    return sum(abs(path[i + 1] - path[i]) for i in range(len(path) - 1))


def simulate_fcfs(requests: List[int], head: int) -> Dict[str, object]:
    path = [head] + list(requests)
    return {"name": "FCFS", "path": path, "total_movement": _total_seek(path)}


def simulate_sstf(requests: List[int], head: int) -> Dict[str, object]:
    pending = list(requests)
    cur = head
    path = [cur]
    while pending:
        nearest = min(pending, key=lambda trk: abs(trk - cur))
        pending.remove(nearest)
        path.append(nearest)
        cur = nearest
    return {"name": "SSTF", "path": path, "total_movement": _total_seek(path)}


def simulate_scan(requests: List[int], head: int, disk_size: int = 200, direction: str = "high") -> Dict[str, object]:
    max_track = disk_size - 1
    left = sorted([r for r in requests if r < head])
    right = sorted([r for r in requests if r >= head])
    path = [head]
    if direction == "high":
        path.extend(right)
        if path[-1] != max_track:
            path.append(max_track)
        path.extend(reversed(left))
    else:
        path.extend(reversed(left))
        if path[-1] != 0:
            path.append(0)
        path.extend(right)
    return {"name": "SCAN", "path": path, "total_movement": _total_seek(path)}


def simulate_cscan(requests: List[int], head: int, disk_size: int = 200, direction: str = "high") -> Dict[str, object]:
    max_track = disk_size - 1
    left = sorted([r for r in requests if r < head])
    right = sorted([r for r in requests if r >= head])
    path = [head]
    if direction == "high":
        path.extend(right)
        if path[-1] != max_track:
            path.append(max_track)
        if left:
            path.append(0)
            path.extend(left)
    else:
        path.extend(reversed(left))
        if path[-1] != 0:
            path.append(0)
        if right:
            path.append(max_track)
            path.extend(reversed(right))
    return {"name": "C-SCAN", "path": path, "total_movement": _total_seek(path)}


def plot_disk_trajectories(
    results: List[Dict[str, object]],
    disk_size: int,
    output_dir: Optional[Path] = None,
) -> str:
    target_dir = Path(output_dir) if output_dir else ensure_output_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "disk_scheduling.png"

    colors = ["#2563EB", "#10B981", "#F59E0B", "#EF4444"]
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
    axes_flat = axes.flatten()

    for ax, res, col in zip(axes_flat, results, colors):
        path = list(res["path"])
        steps = list(range(len(path)))
        ax.plot(path, steps, marker="o", color=col, linewidth=2, markersize=6)
        for trk, stp in zip(path, steps):
            # Geser label ke kiri jika mendekati batas kanan agar angka '199' tidak terpotong
            if trk >= disk_size - 22:
                offset, align = (-6, -2), "right"
            else:
                offset, align = (5, -2), "left"
            ax.annotate(str(trk), (trk, stp), textcoords="offset points", xytext=offset, ha=align, fontsize=8)
        ax.set_xlim(-10, disk_size + 12)
        ax.invert_yaxis()
        ax.set_title(f"{res['name']} (Total: {res['total_movement']} silinder)", fontsize=10, fontweight="bold")
        ax.set_xlabel(f"Posisi Track Logis (0 - {disk_size - 1})")
        ax.set_ylabel("Langkah Akses")
        ax.grid(True, linestyle="--", alpha=0.4)

    fig.suptitle("Lintasan Pergerakan Disk Head (Metadata Berkas Nyata Laptop)", fontsize=12, fontweight="bold")
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    return str(out_path)


def run_disk_scheduling(
    data: Dict[str, object],
    save_plot: bool = True,
    output_dir: Optional[Path] = None,
) -> Dict[str, object]:
    lines: List[str] = []
    print_header("MODUL 4: SIMULASI DISK SCHEDULING (METADATA BERKAS NYATA LAPTOP)")
    lines.append("=== MODUL 4: DISK SCHEDULING (METADATA BERKAS NYATA LAPTOP) ===")

    meta = dict(data["meta"])
    drive = str(data["drive"])
    head = int(data["initial_head"])
    disk_size = int(data["disk_size"])
    direction = str(data["direction"])
    requests = list(data["requests"])

    disk_info = (
        f"Partisi {drive}: {meta['disk_used_gb']} / {meta['disk_total_gb']} GB ({meta['disk_percent']}%) | "
        f"Tersisa: {meta['disk_free_gb']} GB"
    )
    if meta["read_count"] is not None:
        disk_info += (
            f" | I/O Read: {meta['read_count']} ({meta['read_gb']} GB), "
            f"Write: {meta['write_count']} ({meta['write_gb']} GB)"
        )
    print(disk_info)
    print(f"Posisi Head Awal (rasio {drive}): {head} | Arah Awal: Menuju {disk_size - 1}")
    print(f"Catatan sumber data: {meta['source_note']}")
    lines.append(disk_info)
    lines.append(f"Head Awal: {head} | Antrean Track: {requests}")
    lines.append(f"Catatan sumber data: {meta['source_note']}")

    file_tbl = format_table(
        ["No", "Nama Berkas", "Folder", "KB", "MFT/Inode", "Track"],
        [
            [i + 1, truncate_text(str(d["file_name"]), 32), truncate_text(str(d["folder"]), 20), d["size_kb"], d["st_ino"], d["track"]]
            for i, d in enumerate(data["file_details"])
        ],
    )
    print("\nPemetaan Antrean Track ke Berkas Nyata:")
    print(file_tbl)
    lines.append("\nPemetaan Berkas:\n" + file_tbl)

    results = [
        simulate_fcfs(requests, head),
        simulate_sstf(requests, head),
        simulate_scan(requests, head, disk_size=disk_size, direction=direction),
        simulate_cscan(requests, head, disk_size=disk_size, direction=direction),
    ]

    fcfs_total = int(results[0]["total_movement"])
    sum_rows = []
    for res in results:
        total = int(res["total_movement"])
        path_str = " -> ".join(str(x) for x in res["path"])
        saving = ((fcfs_total - total) / fcfs_total * 100.0) if fcfs_total > 0 else 0.0
        sum_rows.append([res["name"], path_str, f"{total} silinder", f"{saving:+.2f}%"])

    sum_tbl = format_table(["Algoritma", "Lintasan Pergerakan Head", "Total Seek", "vs FCFS"], sum_rows)
    print("\nHasil Perbandingan Disk Scheduling:")
    print(sum_tbl)
    lines.append("\nHasil Perbandingan Disk Scheduling:\n" + sum_tbl)

    best = min(results, key=lambda r: int(r["total_movement"]))
    insight = f"Pergerakan paling singkat: {best['name']} ({best['total_movement']} silinder)"
    print(insight)
    lines.append(insight)

    plot_path: Optional[str] = None
    if save_plot:
        plot_path = plot_disk_trajectories(results, disk_size, output_dir=output_dir)
        msg = f"[Grafik tersimpan] {plot_path}"
        print(msg)
        lines.append(msg)

    return {
        "results": results,
        "plot_path": plot_path,
        "summary": {"disk_best": f"{best['name']} ({best['total_movement']} sil.)"},
        "report_text": "\n".join(lines),
    }
