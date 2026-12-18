"""
page_replacement.py
Simulasi algoritma Page Replacement (FIFO, Optimal, LRU) menggunakan
jejak referensi aktivitas page fault nyata dari laptop.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from utils import ensure_output_dir, format_table, print_header, truncate_text


def _build_result(name: str, refs: List[int], faults: int, hits: int, steps: List[List[object]]) -> Dict[str, object]:
    total = len(refs)
    return {
        "name": name,
        "faults": faults,
        "hits": hits,
        "hit_ratio": (hits / total * 100.0) if total else 0.0,
        "fault_ratio": (faults / total * 100.0) if total else 0.0,
        "steps": steps,
    }


def simulate_fifo(refs: List[int], frame_count: int) -> Dict[str, object]:
    if frame_count <= 0:
        raise ValueError("Jumlah frame harus lebih besar dari 0.")
    frames: deque = deque()
    faults = hits = 0
    steps = []
    for i, page in enumerate(refs, start=1):
        if page in frames:
            hits += 1
            status = "Hit"
        else:
            faults += 1
            status = "Fault"
            if len(frames) < frame_count:
                frames.append(page)
            else:
                frames.popleft()
                frames.append(page)
        steps.append([i, page, str(list(frames)), status])
    return _build_result("FIFO", refs, faults, hits, steps)


def simulate_optimal(refs: List[int], frame_count: int) -> Dict[str, object]:
    if frame_count <= 0:
        raise ValueError("Jumlah frame harus lebih besar dari 0.")
    frames: List[int] = []
    faults = hits = 0
    steps = []
    for i, page in enumerate(refs):
        if page in frames:
            hits += 1
            status = "Hit"
        else:
            faults += 1
            status = "Fault"
            if len(frames) < frame_count:
                frames.append(page)
            else:
                future = refs[i + 1:]
                victim_idx = 0
                farthest = -1
                for idx, loaded in enumerate(frames):
                    if loaded not in future:
                        victim_idx = idx
                        break
                    dist = future.index(loaded)
                    if dist > farthest:
                        farthest = dist
                        victim_idx = idx
                frames[victim_idx] = page
        steps.append([i + 1, page, str(list(frames)), status])
    return _build_result("Optimal", refs, faults, hits, steps)


def simulate_lru(refs: List[int], frame_count: int) -> Dict[str, object]:
    if frame_count <= 0:
        raise ValueError("Jumlah frame harus lebih besar dari 0.")
    frames: List[int] = []
    last_used: Dict[int, int] = {}
    faults = hits = 0
    steps = []
    for i, page in enumerate(refs):
        if page in frames:
            hits += 1
            status = "Hit"
        else:
            faults += 1
            status = "Fault"
            if len(frames) < frame_count:
                frames.append(page)
            else:
                victim = min(frames, key=lambda pg: last_used[pg])
                frames[frames.index(victim)] = page
        last_used[page] = i
        steps.append([i + 1, page, str(list(frames)), status])
    return _build_result("LRU", refs, faults, hits, steps)


def plot_page_replacement(
    results: List[Dict[str, object]],
    frame_count: int,
    ref_len: int,
    output_dir: Optional[Path] = None,
) -> str:
    target_dir = Path(output_dir) if output_dir else ensure_output_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "page_replacement.png"

    names = [str(r["name"]) for r in results]
    faults = [int(r["faults"]) for r in results]
    hits = [int(r["hits"]) for r in results]
    x = list(range(len(names)))
    width = 0.36

    fig, ax = plt.subplots(figsize=(9, 5))
    bars_f = ax.bar([i - width / 2 for i in x], faults, width, label="Page Fault", color="#EF4444")
    bars_h = ax.bar([i + width / 2 for i in x], hits, width, label="Page Hit", color="#10B981")

    for b in bars_f:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.15, str(int(b.get_height())), ha="center", fontweight="bold")
    for b in bars_h:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.15, str(int(b.get_height())), ha="center", fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=10, fontweight="bold")
    ax.set_ylabel("Jumlah Kejadian")
    ax.set_ylim(0, max(faults + hits, default=1) + 2.5)
    ax.set_title(f"Perbandingan Page Fault vs Page Hit ({frame_count} Frame, {ref_len} Referensi Real Laptop)", fontsize=11, fontweight="bold")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)

    plt.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    return str(out_path)


def run_page_replacement(
    refs: List[int],
    legend: List[Dict[str, object]],
    meta: Dict[str, object],
    frame_count: int = 3,
    save_plot: bool = True,
    output_dir: Optional[Path] = None,
) -> Dict[str, object]:
    if frame_count <= 0:
        raise ValueError("Jumlah frame harus lebih besar dari 0.")

    lines: List[str] = []
    print_header("MODUL 2: SIMULASI PAGE REPLACEMENT (AKTIVITAS MEMORI NYATA LAPTOP)")
    lines.append("=== MODUL 2: PAGE REPLACEMENT (AKTIVITAS MEMORI NYATA LAPTOP) ===")

    info_text = (
        f"RAM Nyata: {meta['ram_used_gb']} / {meta['ram_total_gb']} GB "
        f"(Tersedia: {meta['ram_available_gb']} GB) | Swap/Pagefile: {meta['swap_used_gb']} / {meta['swap_total_gb']} GB | "
        f"Page Size: {meta['page_size_bytes']} byte\n"
        f"Sumber Reference String: {meta['live_delta_events']} event delta page fault live + "
        f"{meta['fallback_events']} entri pelengkap snapshot working-set."
    )
    print(info_text)
    lines.append(info_text)

    tbl_leg = format_table(
        ["Page ID", "PID", "Nama Proses", "Delta PF", "Total PF", "RSS (MB)"],
        [[e["page_id"], e["pid"], truncate_text(str(e["name"]), 24), e["delta_pf"], e["total_pf"], e["rss_mb"]] for e in legend],
    )
    print("\nPemetaan Page ID ke Proses Nyata Laptop:")
    print(tbl_leg)
    print(f"Reference String ({len(refs)}): {refs}")
    print(f"Jumlah Frame: {frame_count}")
    print(f"Catatan sumber data: {meta['source_note']}")

    lines.append("\nPemetaan Page ID:\n" + tbl_leg)
    lines.append(f"Reference String ({len(refs)}): {refs} | Frame: {frame_count}")
    lines.append(f"Catatan sumber data: {meta['source_note']}")

    results = [
        simulate_fifo(refs, frame_count),
        simulate_optimal(refs, frame_count),
        simulate_lru(refs, frame_count),
    ]

    summary_rows = []
    for res in results:
        print(f"\n--- {res['name']} ---")
        tbl_steps = format_table(["Step", "Page", "Isi Frame", "Status"], res["steps"])
        print(tbl_steps)
        summary_rows.append([
            res["name"],
            res["faults"],
            res["hits"],
            f"{res['hit_ratio']:.2f}%",
            f"{res['fault_ratio']:.2f}%",
        ])
        lines.append(f"\n--- {res['name']} ---\n" + tbl_steps)

    tbl_sum = format_table(["Algoritma", "Page Fault", "Page Hit", "Hit Ratio", "Fault Ratio"], summary_rows)
    print("\nRingkasan Perbandingan Page Replacement:")
    print(tbl_sum)
    lines.append("\nRingkasan Perbandingan Page Replacement:\n" + tbl_sum)

    plot_path: Optional[str] = None
    if save_plot:
        plot_path = plot_page_replacement(results, frame_count, len(refs), output_dir=output_dir)
        msg = f"[Grafik tersimpan] {plot_path}"
        print(msg)
        lines.append(msg)

    fault_str = " / ".join(str(r["faults"]) for r in results)
    return {
        "results": results,
        "plot_path": plot_path,
        "summary": {"page_faults": fault_str},
        "report_text": "\n".join(lines),
    }
