"""
cpu_scheduling.py
Simulasi 4 algoritma CPU Scheduling (FCFS, SJF Non-Preemptive, Priority Non-Preemptive,
dan Round Robin) menggunakan proses nyata yang diambil langsung dari laptop.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from utils import ensure_output_dir, format_table, print_header, truncate_text


def _compute_metrics(
    processes: List[Dict[str, object]],
    completion: Dict[str, int],
    first_start: Dict[str, int],
) -> Tuple[List[Dict[str, object]], float, float, float]:
    rows = []
    for p in processes:
        pid_lbl = str(p["id"])
        at = int(p["arrival"])
        bt = int(p["burst"])
        ct = completion[pid_lbl]
        tat = ct - at
        wt = tat - bt
        rt = first_start[pid_lbl] - at
        rows.append({
            "id": pid_lbl,
            "pid": p["pid"],
            "name": p["name"],
            "arrival": at,
            "burst": bt,
            "priority": p["priority"],
            "completion": ct,
            "tat": tat,
            "wt": wt,
            "rt": rt,
        })
    n = len(rows)
    avg_wt = sum(r["wt"] for r in rows) / n
    avg_tat = sum(r["tat"] for r in rows) / n
    avg_rt = sum(r["rt"] for r in rows) / n
    return rows, avg_wt, avg_tat, avg_rt


def simulate_fcfs(processes: List[Dict[str, object]]) -> Dict[str, object]:
    if not processes:
        raise ValueError("Daftar proses tidak boleh kosong.")
    ordered = sorted(processes, key=lambda x: (int(x["arrival"]), str(x["id"])))
    t = 0
    gantt: List[Tuple[str, int, int]] = []
    completion: Dict[str, int] = {}
    first_start: Dict[str, int] = {}

    for p in ordered:
        pid_lbl = str(p["id"])
        at = int(p["arrival"])
        bt = int(p["burst"])
        if t < at:
            gantt.append(("IDLE", t, at))
            t = at
        first_start[pid_lbl] = t
        gantt.append((pid_lbl, t, t + bt))
        t += bt
        completion[pid_lbl] = t

    rows, avg_wt, avg_tat, avg_rt = _compute_metrics(ordered, completion, first_start)
    return {"name": "FCFS", "gantt": gantt, "rows": rows, "avg_wt": avg_wt, "avg_tat": avg_tat, "avg_rt": avg_rt}


def simulate_sjf_np(processes: List[Dict[str, object]]) -> Dict[str, object]:
    if not processes:
        raise ValueError("Daftar proses tidak boleh kosong.")
    remaining = [dict(p) for p in processes]
    t = 0
    gantt: List[Tuple[str, int, int]] = []
    completion: Dict[str, int] = {}
    first_start: Dict[str, int] = {}

    while remaining:
        ready = [p for p in remaining if int(p["arrival"]) <= t]
        if not ready:
            next_at = min(int(p["arrival"]) for p in remaining)
            gantt.append(("IDLE", t, next_at))
            t = next_at
            ready = [p for p in remaining if int(p["arrival"]) <= t]

        chosen = min(ready, key=lambda x: (int(x["burst"]), int(x["arrival"]), str(x["id"])))
        remaining.remove(chosen)
        pid_lbl = str(chosen["id"])
        bt = int(chosen["burst"])
        first_start[pid_lbl] = t
        gantt.append((pid_lbl, t, t + bt))
        t += bt
        completion[pid_lbl] = t

    rows, avg_wt, avg_tat, avg_rt = _compute_metrics(processes, completion, first_start)
    return {
        "name": "SJF (Non-Preemptive)",
        "gantt": gantt,
        "rows": rows,
        "avg_wt": avg_wt,
        "avg_tat": avg_tat,
        "avg_rt": avg_rt,
    }


def simulate_priority_np(processes: List[Dict[str, object]]) -> Dict[str, object]:
    if not processes:
        raise ValueError("Daftar proses tidak boleh kosong.")
    remaining = [dict(p) for p in processes]
    t = 0
    gantt: List[Tuple[str, int, int]] = []
    completion: Dict[str, int] = {}
    first_start: Dict[str, int] = {}

    while remaining:
        ready = [p for p in remaining if int(p["arrival"]) <= t]
        if not ready:
            next_at = min(int(p["arrival"]) for p in remaining)
            gantt.append(("IDLE", t, next_at))
            t = next_at
            ready = [p for p in remaining if int(p["arrival"]) <= t]

        chosen = min(ready, key=lambda x: (int(x["priority"]), int(x["arrival"]), str(x["id"])))
        remaining.remove(chosen)
        pid_lbl = str(chosen["id"])
        bt = int(chosen["burst"])
        first_start[pid_lbl] = t
        gantt.append((pid_lbl, t, t + bt))
        t += bt
        completion[pid_lbl] = t

    rows, avg_wt, avg_tat, avg_rt = _compute_metrics(processes, completion, first_start)
    return {
        "name": "Priority (Non-Preemptive)",
        "gantt": gantt,
        "rows": rows,
        "avg_wt": avg_wt,
        "avg_tat": avg_tat,
        "avg_rt": avg_rt,
    }


def simulate_round_robin(processes: List[Dict[str, object]], quantum: int = 3) -> Dict[str, object]:
    if not processes:
        raise ValueError("Daftar proses tidak boleh kosong.")
    if quantum <= 0:
        raise ValueError("Time quantum harus lebih besar dari 0.")

    ordered = sorted(processes, key=lambda x: (int(x["arrival"]), str(x["id"])))
    rem_bt = {str(p["id"]): int(p["burst"]) for p in ordered}
    queue: deque = deque()
    arrived = set()
    t = 0
    gantt: List[Tuple[str, int, int]] = []
    completion: Dict[str, int] = {}
    first_start: Dict[str, int] = {}

    while len(completion) < len(ordered):
        for p in ordered:
            pid_lbl = str(p["id"])
            if pid_lbl not in arrived and int(p["arrival"]) <= t:
                queue.append(p)
                arrived.add(pid_lbl)

        if not queue:
            future = [int(p["arrival"]) for p in ordered if str(p["id"]) not in arrived]
            next_at = min(future)
            gantt.append(("IDLE", t, next_at))
            t = next_at
            continue

        cur = queue.popleft()
        pid_lbl = str(cur["id"])
        if pid_lbl not in first_start:
            first_start[pid_lbl] = t

        run = min(quantum, rem_bt[pid_lbl])
        gantt.append((pid_lbl, t, t + run))
        t += run
        rem_bt[pid_lbl] -= run

        for p in ordered:
            new_lbl = str(p["id"])
            if new_lbl not in arrived and int(p["arrival"]) <= t:
                queue.append(p)
                arrived.add(new_lbl)

        if rem_bt[pid_lbl] > 0:
            queue.append(cur)
        else:
            completion[pid_lbl] = t

    rows, avg_wt, avg_tat, avg_rt = _compute_metrics(ordered, completion, first_start)
    return {
        "name": f"Round Robin (Q = {quantum})",
        "gantt": gantt,
        "rows": rows,
        "avg_wt": avg_wt,
        "avg_tat": avg_tat,
        "avg_rt": avg_rt,
    }


def _format_gantt_text(gantt: List[Tuple[str, int, int]]) -> str:
    return " -> ".join(f"{lbl}({start}-{end})" for lbl, start, end in gantt)


def plot_gantt_charts(
    results: List[Dict[str, object]],
    processes: List[Dict[str, object]],
    output_dir: Optional[Path] = None,
) -> str:
    target_dir = Path(output_dir) if output_dir else ensure_output_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "cpu_scheduling.png"

    palette = ["#2563EB", "#10B981", "#F59E0B", "#EF4444", "#8B5CF6", "#06B6D4", "#EC4899"]
    color_map = {str(p["id"]): palette[i % len(palette)] for i, p in enumerate(processes)}
    color_map["IDLE"] = "#9CA3AF"

    fig, axes = plt.subplots(len(results), 1, figsize=(11, 2.3 * len(results) + 1.3), sharex=True)
    if len(results) == 1:
        axes = [axes]

    legend_handles = []
    for p in processes:
        lbl = f"{p['id']}: {truncate_text(str(p['name']), 22)} (PID {p['pid']})"
        patch = plt.Rectangle((0, 0), 1, 1, color=color_map[str(p["id"])], label=lbl)
        legend_handles.append(patch)

    for ax, res in zip(axes, results):
        for lbl, start, end in res["gantt"]:
            dur = end - start
            ax.barh(0, dur, left=start, height=0.55, color=color_map.get(lbl, "#6B7280"), edgecolor="white", linewidth=1.2)
            if dur >= 1:
                ax.text(start + dur / 2, 0, lbl, ha="center", va="center", color="white", fontsize=9, fontweight="bold")
        ax.set_yticks([])
        ax.set_title(
            f"{res['name']}  |  Avg WT: {res['avg_wt']:.2f}  |  Avg TAT: {res['avg_tat']:.2f}  |  Avg RT: {res['avg_rt']:.2f}",
            loc="left",
            fontsize=10,
            fontweight="bold",
        )
        ax.grid(axis="x", linestyle="--", alpha=0.4)
        ax.set_ylim(-0.55, 0.55)

    axes[-1].set_xlabel("Waktu Relatif (Unit Ternormalisasi dari CPU Time Nyata)")
    fig.suptitle("Perbandingan Gantt Chart CPU Scheduling (Data Proses Nyata Laptop)", fontsize=12, fontweight="bold", y=0.985)
    fig.legend(handles=legend_handles, loc="lower center", ncol=min(3, len(processes)), fontsize=8.5, frameon=False)
    plt.tight_layout(rect=[0, 0.09, 1, 0.96])
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    return str(out_path)


def run_cpu_scheduling(
    processes: List[Dict[str, object]],
    meta: Dict[str, object],
    quantum: int = 3,
    save_plot: bool = True,
    output_dir: Optional[Path] = None,
) -> Dict[str, object]:
    lines: List[str] = []
    print_header("MODUL 1: SIMULASI CPU SCHEDULING (DATA PROSES NYATA LAPTOP)")
    lines.append("=== MODUL 1: CPU SCHEDULING (DATA PROSES NYATA LAPTOP) ===")

    input_headers = ["ID", "PID", "Nama Proses", "Mulai", "CPU(s)", "AT", "BT", "Prio", "Kelas OS"]
    input_rows = [
        [
            p["id"], p["pid"], truncate_text(str(p["name"]), 24), p["start_time_str"], p["cpu_time_sec"],
            p["arrival"], p["burst"], p["priority"], p["priority_label"],
        ]
        for p in processes
    ]
    tbl_in = format_table(input_headers, input_rows)
    print(tbl_in)
    lines.append(tbl_in)
    note = f"Catatan sumber data: {meta['source_note']}"
    print(note)
    lines.append(note)

    results = [
        simulate_fcfs(processes),
        simulate_sjf_np(processes),
        simulate_priority_np(processes),
        simulate_round_robin(processes, quantum=quantum),
    ]

    summary_rows = []
    for res in results:
        print(f"\n--- {res['name']} ---")
        print(f"Gantt Chart: {_format_gantt_text(res['gantt'])}")
        detail_headers = ["ID", "Nama Proses", "AT", "BT", "CT", "TAT", "WT", "RT"]
        detail_rows = [
            [r["id"], truncate_text(str(r["name"]), 24), r["arrival"], r["burst"], r["completion"], r["tat"], r["wt"], r["rt"]]
            for r in res["rows"]
        ]
        tbl_det = format_table(detail_headers, detail_rows)
        print(tbl_det)
        print(f"Avg WT: {res['avg_wt']:.2f} | Avg TAT: {res['avg_tat']:.2f} | Avg RT: {res['avg_rt']:.2f}")

        lines.append(f"\n--- {res['name']} ---")
        lines.append(f"Gantt Chart: {_format_gantt_text(res['gantt'])}")
        lines.append(tbl_det)
        lines.append(f"Avg WT: {res['avg_wt']:.2f} | Avg TAT: {res['avg_tat']:.2f} | Avg RT: {res['avg_rt']:.2f}")
        summary_rows.append([res["name"], f"{res['avg_wt']:.2f}", f"{res['avg_tat']:.2f}", f"{res['avg_rt']:.2f}"])

    tbl_sum = format_table(["Algoritma", "Avg WT", "Avg TAT", "Avg RT"], summary_rows)
    print("\nRingkasan Perbandingan CPU Scheduling:")
    print(tbl_sum)
    lines.append("\nRingkasan Perbandingan CPU Scheduling:\n" + tbl_sum)

    best_wt = min(results, key=lambda r: float(r["avg_wt"]))
    best_rt = min(results, key=lambda r: float(r["avg_rt"]))
    insight = f"Avg WT terendah: {best_wt['name']} ({best_wt['avg_wt']:.2f}) | Avg RT tercepat: {best_rt['name']} ({best_rt['avg_rt']:.2f})"
    print(insight)
    lines.append(insight)

    plot_path: Optional[str] = None
    if save_plot:
        plot_path = plot_gantt_charts(results, processes, output_dir=output_dir)
        msg = f"[Grafik tersimpan] {plot_path}"
        print(msg)
        lines.append(msg)

    return {
        "results": results,
        "plot_path": plot_path,
        "summary": {
            "cpu_best_wt": f"{best_wt['name']} ({best_wt['avg_wt']:.2f})",
            "cpu_best_rt": f"{best_rt['name']} ({best_rt['avg_rt']:.2f})",
        },
        "report_text": "\n".join(lines),
    }
