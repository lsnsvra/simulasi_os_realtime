# Simulasi Sistem Operasi - Data Real Laptop (Versi Final)

Program simulasi 4 modul utama Sistem Operasi berbasis data nyata (*live telemetry*) dari laptop menggunakan Python dan `psutil`.

## Struktur File (8 File)
- `main.py` — Titik masuk program (menu interaktif `0-7` & mode CLI otomatis).
- `utils.py` — Pengumpulan telemetri laptop, penyimpanan snapshot ber-timestamp, pembacaan/perbandingan snapshot, dan utilitas tabel ASCII.
- `cpu_scheduling.py` — Simulasi FCFS, SJF (Non-Preemptive), Priority (Non-Preemptive), dan Round Robin.
- `page_replacement.py` — Simulasi FIFO, Optimal, dan LRU berbasis aktivitas *delta page fault*.
- `bankers_algorithm.py` — Safety Algorithm & simulasi *Resource Request* berulang berbasis RAM, Thread, dan Handle.
- `disk_scheduling.py` — Simulasi FCFS, SSTF, SCAN, dan C-SCAN berbasis metadata berkas nyata (`SHA-256(st_ino:size)`).
- `requirements.txt` — Daftar dependensi (`psutil`, `matplotlib`).
- `README.md` — Panduan cepat penggunaan dan presentasi.

## Instalasi (Sekali Saja)
```bash
pip install -r requirements.txt
```

## Cara Menjalankan
1. **Menu Interaktif (disarankan saat presentasi):**
   ```bash
   python main.py
   ```
   - Menu `1`: Mode Laporan Lengkap (semua modul + 3 grafik 200 DPI + `laporan_data_laptop.txt`).
   - Menu `2–5`: Jalankan satu modul saja (Menu `4` bisa uji *Resource Request* berulang).
   - Menu `6`: Tampilkan spesifikasi & telemetri laptop saat ini.
   - Menu `7`: Lihat snapshot lama, **bandingkan 2 snapshot**, atau buka folder `output/`.
2. **Mode Otomatis (tanpa input):**
   ```bash
   python main.py --auto
   python main.py --auto --quantum 4 --frames 4 --open
   ```

## Catatan Penting untuk Presentasi
- Setiap eksekusi otomatis tersimpan ke **subfolder ber-timestamp** di dalam `output/` (contoh: `output/run_20261219_083012_full/`), sehingga **tidak pernah menimpa hasil laporan sebelumnya**.
- Pemindaian berkas `disk_scheduling.py` **tidak menyentuh** folder pribadi (`Documents`/`Desktop`/`Downloads`). Berkas diambil dari folder proyek ini terlebih dahulu (minimal 8 file sudah tersedia di paket ini), dengan *fallback* aman ke folder *standard library* Python jika diperlukan.
- Tekan `Ctrl+C` kapan saja untuk berhenti dengan rapi.
