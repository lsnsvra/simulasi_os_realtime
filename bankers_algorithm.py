"""
bankers_algorithm.py
Simulasi Banker's Algorithm (Safety Check & Resource Request Check berulang)
berbasis snapshot alokasi sumber daya nyata (RAM, Thread, Handle/FD) laptop.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from utils import format_table, print_header, truncate_text


def calculate_need(allocation: List[List[int]], max_demand: List[List[int]]) -> List[List[int]]:
    n_proc = len(allocation)
    if n_proc == 0:
        return []
    n_res = len(allocation[0])
    return [[max_demand[i][j] - allocation[i][j] for j in range(n_res)] for i in range(n_proc)]


def is_safe_state(
    allocation: List[List[int]],
    max_demand: List[List[int]],
    available: List[int],
    labels: Optional[List[str]] = None,
) -> Tuple[bool, List[str], List[str]]:
    n_proc = len(allocation)
    if n_proc == 0:
        return True, [], ["Tidak ada proses untuk diperiksa."]
    n_res = len(available)
    need = calculate_need(allocation, max_demand)
    work = list(available)
    finish = [False] * n_proc
    seq: List[str] = []
    trace: List[str] = [f"Inisialisasi Work = {work}"]

    proc_names = labels if labels else [f"P{i}" for i in range(n_proc)]

    cursor = 0
    while len(seq) < n_proc:
        progressed = False
        for offset in range(n_proc):
            i = (cursor + offset) % n_proc
            if not finish[i] and all(need[i][j] <= work[j] for j in range(n_res)):
                before = list(work)
                for j in range(n_res):
                    work[j] += allocation[i][j]
                finish[i] = True
                short_lbl = proc_names[i].split(" ")[0]
                seq.append(short_lbl)
                trace.append(
                    f"{short_lbl} dieksekusi: Need {need[i]} <= Work {before} -> Work baru = {work}"
                )
                cursor = (i + 1) % n_proc
                progressed = True
                break
        if not progressed:
            stuck = [proc_names[i].split(" ")[0] for i in range(n_proc) if not finish[i]]
            trace.append(f"Tidak ada proses yang dapat memenuhi Need <= Work {work}. Proses tertahan: {stuck}")
            return False, seq, trace

    return True, seq, trace


def check_resource_request(
    proc_idx: int,
    request: List[int],
    allocation: List[List[int]],
    max_demand: List[List[int]],
    available: List[int],
    labels: List[str],
) -> Tuple[bool, str, List[str]]:
    n_res = len(available)
    need = calculate_need(allocation, max_demand)
    if proc_idx < 0 or proc_idx >= len(allocation):
        return False, "Indeks proses tidak valid.", []
    if len(request) != n_res:
        return False, f"Jumlah nilai request harus {n_res} angka.", []
    if any(r < 0 for r in request):
        return False, "Nilai request tidak boleh negatif.", []
    if any(request[j] > need[proc_idx][j] for j in range(n_res)):
        return False, f"DITOLAK: Request {request} melebihi Need {need[proc_idx]}.", []
    if any(request[j] > available[j] for j in range(n_res)):
        return False, f"TUNDA: Request {request} melebihi Available {available}.", []

    sim_alloc = [list(row) for row in allocation]
    sim_avail = list(available)
    for j in range(n_res):
        sim_alloc[proc_idx][j] += request[j]
        sim_avail[j] -= request[j]

    safe, seq, trace = is_safe_state(sim_alloc, max_demand, sim_avail, labels)
    if safe:
        return True, f"DISETUJUI (SAFE STATE). Safe Sequence: < {', '.join(seq)} >", trace
    return False, "DITOLAK: Mengabulkan request membawa sistem ke UNSAFE STATE.", trace


def run_bankers_algorithm(data: Dict[str, object], interactive_request: bool = False) -> Dict[str, object]:
    lines: List[str] = []
    print_header("MODUL 3: BANKER'S ALGORITHM (RESOURCE SNAPSHOT NYATA LAPTOP)")
    lines.append("=== MODUL 3: BANKER'S ALGORITHM (RESOURCE SNAPSHOT NYATA LAPTOP) ===")

    labels = list(data["labels"])
    res_names = list(data["resource_names"])
    allocation = [list(r) for r in data["allocation"]]
    max_demand = [list(r) for r in data["max_demand"]]
    available = list(data["available"])
    need = calculate_need(allocation, max_demand)
    meta = dict(data["meta"])

    raw_tbl = format_table(
        ["ID", "PID", "Nama Proses", "RSS(MB)", "Peak(MB)", "Threads", "Handles"],
        [
            [d["proc_id"], d["pid"], truncate_text(str(d["name"]), 24), d["rss_mb"], d["peak_wset_mb"], d["num_threads"], d["num_handles"]]
            for d in data["raw_details"]
        ],
    )
    print("Metrik Mentah Proses Aktif Laptop:")
    print(raw_tbl)
    sys_line = f"RAM Sistem: {meta['ram_available_gb']} GB bebas ({meta['ram_percent']}% terpakai) | CPU: {meta['cpu_percent']}%"
    res_line = f"Keterangan Resource: {', '.join(res_names)}"
    print(sys_line)
    print(res_line)
    print(f"Catatan sumber data: {meta['source_note']}")

    lines.append("Metrik Mentah:\n" + raw_tbl)
    lines.append(sys_line)
    lines.append(res_line)
    lines.append(f"Catatan sumber data: {meta['source_note']}")

    mat_headers = ["Proses", "Alloc (A,B,C)", "Max (A,B,C)", "Need (Max-Alloc)"]
    mat_rows = [[labels[i], allocation[i], max_demand[i], need[i]] for i in range(len(labels))]
    mat_tbl = format_table(mat_headers, mat_rows)
    print("\nMatriks Banker's Algorithm:")
    print(mat_tbl)
    print(f"Vektor Available Awal (A, B, C): {available}")
    lines.append("\nMatriks Banker's Algorithm:\n" + mat_tbl)
    lines.append(f"Available Awal (A, B, C): {available}")

    safe, seq, trace = is_safe_state(allocation, max_demand, available, labels)
    print("\nPenelusuran Safety Algorithm:")
    for step in trace:
        print(f"  - {step}")
        lines.append(f"  - {step}")

    if safe:
        status_msg = f"Status Sistem: SAFE STATE | Safe Sequence: < {', '.join(seq)} >"
        short_status = f"SAFE <{','.join(seq)}>"
    else:
        status_msg = "Status Sistem: UNSAFE STATE (berisiko deadlock jika permintaan maksimum datang bersamaan)"
        short_status = "UNSAFE"
    print(f"\n{status_msg}")
    lines.append(f"\n{status_msg}")

    if interactive_request and labels:
        while True:
            try:
                ans = input("\nUji simulasi Resource Request tambahan? (y/n): ").strip().lower()
            except EOFError:
                break
            if ans != "y":
                break
            try:
                raw_idx = input(f"Pilih indeks proses (0 s.d. {len(labels) - 1}, atau 'b' batal): ").strip().lower()
                if raw_idx == "b":
                    continue
                idx = int(raw_idx)
                raw_req = input("Masukkan 3 angka request dipisah spasi (A B C): ").strip()
                req = [int(x) for x in raw_req.split()]
                if len(req) != len(available):
                    raise ValueError(f"Jumlah angka request harus {len(available)}.")
                _, req_msg, req_trace = check_resource_request(idx, req, allocation, max_demand, available, labels)
                print(f"Hasil uji P{idx} request {req}: {req_msg}")
                lines.append(f"\n[Uji Request] P{idx} meminta {req} -> {req_msg}")
                for step in req_trace:
                    print(f"  - {step}")
                    lines.append(f"  - {step}")
            except (ValueError, EOFError) as err:
                print(f"Input request tidak valid: {err}")

    return {
        "is_safe": safe,
        "safe_sequence": seq,
        "summary": {"banker_status": short_status},
        "report_text": "\n".join(lines),
    }
