"""
main.py
Titik masuk utama program simulasi Sistem Operasi berbasis data nyata laptop.
Setiap eksekusi tersimpan otomatis ke subfolder ber-timestamp di output/
sehingga hasil lama tidak pernah tertimpa.

Penggunaan CLI:
  python main.py                                    -> menu interaktif (0-7)
  python main.py --auto                             -> laporan lengkap otomatis (Q=3, F=3)
  python main.py --auto --quantum 4 --frames 4      -> kustomisasi parameter langsung
  python main.py --auto --open                      -> otomatis buka folder hasil setelah selesai
  python main.py --auto --no-plot                   -> lewati pembuatan grafik PNG
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List

try:
    import psutil  # noqa: F401
    import matplotlib  # noqa: F401
except ImportError as exc:
    print(f"Library belum terpasang: {exc}")
    print("Jalankan perintah berikut di terminal terlebih dahulu:")
    print("  pip install -r requirements.txt")
    sys.exit(1)

from bankers_algorithm import run_bankers_algorithm
from cpu_scheduling import run_cpu_scheduling
from disk_scheduling import run_disk_scheduling
from page_replacement import run_page_replacement
from utils import (
    OUTPUT_DIR,
    collect_real_banker_data,
    collect_real_cpu_processes,
    collect_real_disk_requests,
    collect_real_page_references,
    configure_console_utf8,
    create_run_dir,
    format_snapshot_comparison,
    format_table,
    get_system_info,
    list_saved_snapshots,
    open_path_in_os,
    print_header,
    save_snapshot,
)


def display_system_info() -> Dict[str, object]:
    info = get_system_info()
    print_header("TELEMETRI & SPESIFIKASI NYATA LAPTOP")
    freq_str = f"{info['cpu_percent']}% (Freq: {info['cpu_freq_mhz']} MHz)" if info["cpu_freq_mhz"] else f"{info['cpu_percent']}%"
    rows = [
        ["Waktu Pengambilan", info["timestamp"]],
        ["Hostname", info["hostname"]],
        ["Sistem Operasi", info["os"]],
        ["Arsitektur", info["architecture"]],
        ["Versi Python", info["python_version"]],
        ["Prosesor (CPU)", f"{info['cpu_brand']} ({info['cpu_physical_cores']} Core / {info['cpu_logical_cores']} Thread)"],
        ["Utilisasi CPU Saat Ini", freq_str],
        ["RAM Fisik", f"{info['ram_used_gb']} / {info['ram_total_gb']} GB ({info['ram_percent']}%) | Sisa: {info['ram_available_gb']} GB"],
        ["Virtual Memory / Swap", f"{info['swap_used_gb']} / {info['swap_total_gb']} GB ({info['swap_percent']}%)"],
        ["Page Size OS", f"{info['page_size_bytes']} byte"],
        [f"Storage ({info['drive']})", f"{info['disk_used_gb']} / {info['disk_total_gb']} GB ({info['disk_percent']}%) | Sisa: {info['disk_free_gb']} GB"],
    ]
    if info["disk_read_count"] is not None:
        rows.append([
            "Disk I/O Kumulatif",
            f"Read: {info['disk_read_count']} ({info['disk_read_gb']} GB) | Write: {info['disk_write_count']} ({info['disk_write_gb']} GB)",
        ])

    tbl = format_table(["Parameter", "Nilai Real-Time"], rows)
    print(tbl)
    return {"info": info, "report_text": "=== TELEMETRI SISTEM LAPTOP ===\n" + tbl}


def _prompt_int(prompt: str, default: int, min_val: int = 1, max_val: int = 20) -> int:
    try:
        raw = input(f"{prompt} [default {default}]: ").strip()
    except EOFError:
        return default
    if not raw:
        return default
    try:
        val = int(raw)
        if min_val <= val <= max_val:
            return val
    except ValueError:
        pass
    print(f"Input tidak valid ({min_val}-{max_val}), menggunakan default = {default}.")
    return default


def run_full_report(
    quantum: int = 3,
    frames: int = 3,
    save_plot: bool = True,
    open_after: bool = False,
) -> Path:
    run_dir = create_run_dir("full")
    sys_res = display_system_info()
    sys_info = dict(sys_res["info"])
    logs: List[str] = [str(sys_res["report_text"])]

    procs, cpu_meta = collect_real_cpu_processes(limit=5)
    cpu_res = run_cpu_scheduling(procs, cpu_meta, quantum=quantum, save_plot=save_plot, output_dir=run_dir)
    logs.append(str(cpu_res["report_text"]))

    refs, legend, pr_meta = collect_real_page_references(target_length=15, sample_ticks=10, interval_sec=0.25)
    pr_res = run_page_replacement(refs, legend, pr_meta, frame_count=frames, save_plot=save_plot, output_dir=run_dir)
    logs.append(str(pr_res["report_text"]))

    banker_data = collect_real_banker_data(limit=5)
    bank_res = run_bankers_algorithm(banker_data, interactive_request=False)
    logs.append(str(bank_res["report_text"]))

    disk_data = collect_real_disk_requests(count=8, disk_size=200)
    disk_res = run_disk_scheduling(disk_data, save_plot=save_plot, output_dir=run_dir)
    logs.append(str(disk_res["report_text"]))

    summary = {"ram_used": f"{sys_info['ram_used_gb']}/{sys_info['ram_total_gb']} GB ({sys_info['ram_percent']}%)"}
    summary.update(dict(cpu_res["summary"]))
    summary.update(dict(pr_res["summary"]))
    summary.update(dict(bank_res["summary"]))
    summary.update(dict(disk_res["summary"]))

    meta = {
        "mode": "full",
        "params": f"Q={quantum}, F={frames}",
        "hostname": sys_info["hostname"],
        "os": sys_info["os"],
        "summary": summary,
    }
    log_path = save_snapshot(run_dir, "\n\n".join(logs), meta)

    print_header("SELESAI - SNAPSHOT BARU TERSIMPAN (TIDAK MENIMPA DATA LAMA)")
    print(f"Folder snapshot   : {run_dir}")
    print(f"Log hasil lengkap : {log_path}")
    if save_plot:
        print("Grafik tersimpan  : cpu_scheduling.png, page_replacement.png, disk_scheduling.png")

    if open_after:
        opened = open_path_in_os(run_dir)
        if opened:
            print("Folder hasil dibuka otomatis di file explorer.")
    return run_dir


def run_single_cpu(quantum: int = 3, save_plot: bool = True) -> Path:
    run_dir = create_run_dir("cpu")
    procs, cpu_meta = collect_real_cpu_processes(limit=5)
    res = run_cpu_scheduling(procs, cpu_meta, quantum=quantum, save_plot=save_plot, output_dir=run_dir)
    log_path = save_snapshot(run_dir, str(res["report_text"]), {
        "mode": "cpu",
        "params": f"Q={quantum}",
        "summary": dict(res["summary"]),
    })
    print(f"\n[Snapshot tersimpan] {log_path}")
    return run_dir


def run_single_page(frames: int = 3, save_plot: bool = True) -> Path:
    run_dir = create_run_dir("page")
    refs, legend, pr_meta = collect_real_page_references(target_length=15, sample_ticks=10, interval_sec=0.25)
    res = run_page_replacement(refs, legend, pr_meta, frame_count=frames, save_plot=save_plot, output_dir=run_dir)
    log_path = save_snapshot(run_dir, str(res["report_text"]), {
        "mode": "page",
        "params": f"F={frames}",
        "summary": dict(res["summary"]),
    })
    print(f"\n[Snapshot tersimpan] {log_path}")
    return run_dir


def run_single_banker(interactive_request: bool = True) -> Path:
    run_dir = create_run_dir("banker")
    data = collect_real_banker_data(limit=5)
    res = run_bankers_algorithm(data, interactive_request=interactive_request)
    log_path = save_snapshot(run_dir, str(res["report_text"]), {
        "mode": "banker",
        "params": "RAM/Thr/Hdl",
        "summary": dict(res["summary"]),
    })
    print(f"\n[Snapshot tersimpan] {log_path}")
    return run_dir


def run_single_disk(save_plot: bool = True) -> Path:
    run_dir = create_run_dir("disk")
    data = collect_real_disk_requests(count=8, disk_size=200)
    res = run_disk_scheduling(data, save_plot=save_plot, output_dir=run_dir)
    log_path = save_snapshot(run_dir, str(res["report_text"]), {
        "mode": "disk",
        "params": "8 berkas",
        "summary": dict(res["summary"]),
    })
    print(f"\n[Snapshot tersimpan] {log_path}")
    return run_dir


def view_saved_snapshots() -> None:
    """Menu untuk menampilkan snapshot lama, membandingkan 2 snapshot, atau membuka folder."""
    while True:
        snaps = list_saved_snapshots()
        print_header("DAFTAR SNAPSHOT TERSIMPAN (TERBARU -> TERLAMA)")
        if not snaps:
            print(f"Belum ada snapshot tersimpan di: {OUTPUT_DIR}")
            print("Jalankan Menu 1-5 terlebih dahulu untuk membuat snapshot.")
            return

        rows = []
        for idx, s in enumerate(snaps, start=1):
            charts = s.get("charts") or []
            rows.append([
                idx,
                s.get("timestamp", "-"),
                s.get("mode", "-"),
                s.get("params", "-"),
                f"{len(charts)} PNG",
                s.get("run_folder", "-"),
            ])
        print(format_table(["No", "Waktu", "Mode", "Param", "Grafik", "Folder"], rows))
        print("Perintah: ketik nomor [1-N] untuk baca laporan | 'c' bandingkan 2 snapshot | 'o' buka folder output | 'b' kembali")

        try:
            cmd = input("Pilihan: ").strip().lower()
        except EOFError:
            return

        if cmd in ("", "b"):
            return
        if cmd == "o":
            if open_path_in_os(OUTPUT_DIR):
                print(f"Folder dibuka: {OUTPUT_DIR}")
            else:
                print(f"Silakan buka manual folder: {OUTPUT_DIR}")
            continue
        if cmd == "c":
            if len(snaps) < 2:
                print("Butuh minimal 2 snapshot tersimpan untuk dibandingkan.")
                continue
            try:
                idx_a = int(input(f"Nomor Snapshot A [1-{len(snaps)}]: ").strip()) - 1
                idx_b = int(input(f"Nomor Snapshot B [1-{len(snaps)}]: ").strip()) - 1
                if not (0 <= idx_a < len(snaps) and 0 <= idx_b < len(snaps)):
                    raise ValueError("Nomor di luar jangkauan.")
                print("\n" + format_snapshot_comparison(snaps[idx_a], snaps[idx_b]))
            except (ValueError, EOFError) as err:
                print(f"Input perbandingan tidak valid: {err}")
            continue

        try:
            pick = int(cmd) - 1
            if not (0 <= pick < len(snaps)):
                raise ValueError
        except ValueError:
            print("Perintah tidak dikenali.")
            continue

        chosen = snaps[pick]
        log_path = Path(str(chosen["log_path"]))
        folder_path = Path(str(chosen["path"]))
        if log_path.exists():
            print_header(f"ISI SNAPSHOT: {chosen.get('run_folder', log_path.name)}")
            print(log_path.read_text(encoding="utf-8", errors="replace"))
        else:
            print(f"File log tidak ditemukan: {log_path}")

        try:
            ask_open = input("\nBuka folder snapshot ini untuk melihat grafik? (y/n): ").strip().lower()
        except EOFError:
            ask_open = "n"
        if ask_open == "y":
            if open_path_in_os(folder_path):
                print(f"Folder dibuka: {folder_path}")
            else:
                print(f"Silakan buka manual folder: {folder_path}")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Simulasi Sistem Operasi - Data Real Laptop")
    parser.add_argument("--auto", action="store_true", help="Jalankan Mode Laporan Lengkap tanpa menu interaktif")
    parser.add_argument("--quantum", type=int, default=3, help="Time Quantum Round Robin (1-10, default: 3)")
    parser.add_argument("--frames", type=int, default=3, help="Jumlah Frame Memori (2-8, default: 3)")
    parser.add_argument("--no-plot", action="store_true", help="Lewati pembuatan file grafik PNG")
    parser.add_argument("--open", dest="open_after", action="store_true", help="Buka folder snapshot otomatis setelah selesai")
    return parser.parse_args()


def _prompt_open_folder(run_dir: Path) -> None:
    try:
        ans = input("\nBuka folder snapshot sekarang? (y/n): ").strip().lower()
    except EOFError:
        return
    if ans == "y":
        if not open_path_in_os(run_dir):
            print(f"Silakan buka manual folder: {run_dir}")


def main() -> None:
    configure_console_utf8()
    args = _parse_args()

    if args.auto:
        q = max(1, min(10, args.quantum))
        f = max(2, min(8, args.frames))
        if q != args.quantum:
            print(f"Catatan: --quantum disesuaikan ke rentang aman {q} (1-10).")
        if f != args.frames:
            print(f"Catatan: --frames disesuaikan ke rentang aman {f} (2-8).")
        run_full_report(quantum=q, frames=f, save_plot=not args.no_plot, open_after=args.open_after)
        return

    while True:
        print_header("SIMULASI SISTEM OPERASI - DATA REAL LAPTOP (FINAL)")
        print("1. Mode Laporan Lengkap (Semua Modul + Grafik 200 DPI + Snapshot Baru)")
        print("2. Simulasi CPU Scheduling (Proses Aktif Laptop)")
        print("3. Simulasi Page Replacement (Aktivitas Page Fault Laptop)")
        print("4. Simulasi Banker's Algorithm (Snapshot RAM, Thread, Handle)")
        print("5. Simulasi Disk Scheduling (Metadata Berkas Nyata Laptop)")
        print("6. Tampilkan Telemetri & Spesifikasi Sistem Laptop")
        print("7. Lihat / Bandingkan Snapshot Tersimpan")
        print("0. Keluar")

        try:
            choice = input("Pilih menu [0-7]: ").strip()
        except EOFError:
            print("\nInput berakhir, keluar dari program.")
            break

        try:
            if choice == "1":
                q = _prompt_int("Time Quantum Round Robin (1-10)", default=3, min_val=1, max_val=10)
                f = _prompt_int("Jumlah Frame Memori (2-8)", default=3, min_val=2, max_val=8)
                run_dir = run_full_report(quantum=q, frames=f, save_plot=not args.no_plot, open_after=args.open_after)
                if not args.open_after:
                    _prompt_open_folder(run_dir)
            elif choice == "2":
                q = _prompt_int("Time Quantum Round Robin (1-10)", default=3, min_val=1, max_val=10)
                run_dir = run_single_cpu(quantum=q, save_plot=not args.no_plot)
                if not args.no_plot:
                    _prompt_open_folder(run_dir)
            elif choice == "3":
                f = _prompt_int("Jumlah Frame Memori (2-8)", default=3, min_val=2, max_val=8)
                run_dir = run_single_page(frames=f, save_plot=not args.no_plot)
                if not args.no_plot:
                    _prompt_open_folder(run_dir)
            elif choice == "4":
                run_single_banker(interactive_request=True)
            elif choice == "5":
                run_dir = run_single_disk(save_plot=not args.no_plot)
                if not args.no_plot:
                    _prompt_open_folder(run_dir)
            elif choice == "6":
                display_system_info()
            elif choice == "7":
                view_saved_snapshots()
            elif choice == "0":
                print("Terima kasih!.")
                break
            else:
                print("Pilihan tidak dikenali, masukkan angka 0-7.")
        except Exception as err:
            print(f"\n[PERINGATAN] Terjadi kendala saat menjalankan menu: {err}")
            print("Program tetap berjalan. Silakan coba menu lain atau periksa izin sistem.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nProgram dihentikan oleh pengguna. Sampai jumpa!")
