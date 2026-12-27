# Skenario Demo Juri — AGRONOVA V2

Skenario ini dirancang **deterministik** agar dewan juri dapat mencoba alur lengkap dalam 3–5 menit tanpa perlu mendaftar akun baru.

## Kredensial Demo

| Peran | Email | Password | Tombol Cepat |
|---|---|---|---|
| **Petani Demo** | `demo.petani@agronova.id` | `DemoPetani2026!` | **Mulai Demo Petani** |
| **Pembeli Demo** | `demo.pembeli@agronova.id` | `DemoPembeli2026!` | **Mulai Demo Pembeli** |

> Reset dataset demo kapan saja melalui **Pengaturan → Reset Data Demo** atau `POST /api/v1/demo/reset`.

## Alur Demonstrasi 15 Langkah (Sesuai Kriteria Kompetisi)

1. Buka halaman utama atau `/login`, klik **Mulai Demo Petani**.
2. Amati **Dashboard Global** — KPI nyata dari proyek *Cabai Merah Keriting — Blok Melati*.
3. Buka **Keuangan** (`/finances`), tinjau rincian biaya operasional (benih, pupuk, tenaga kerja, irigasi, dll.) dan proyeksi laba bersih serta *break-even price*.
4. Coba **Simulator Skenario** — geser harga jual atau hasil panen dan lihat label *Simulasi — Belum Disimpan*.
5. Buka **Purchase Order** (`/purchase-orders`), periksa **`PO-2026-004`** dari *PT Segar Nusantara Distribution* (500 kg Cabai Merah Keriting @ Rp25.000/kg).
6. Klik **Analisis dengan AI** (atau buka **Asisten AI** `/ai-assistant`) lalu kirim prompt: *"Apakah harga PO-2026-004 ini menguntungkan dan haruskah saya menerimanya?"*
7. Amati **Panel Aktivitas Agen**: pemanggilan tool nyata (`get_purchase_orders`, `get_cultivation_project`, `get_operational_costs`, `get_market_prices`, `calculate_net_profit`, `calculate_break_even_price`, `compare_market_prices`) dengan input/output JSON asli dan durasi ms.
8. Tinjau **Kartu Persetujuan (*Approval Request*)** untuk menerima PO (atau coba ketik permintaan *counteroffer* / tolak).
9. Klik **Setujui** — backend memvalidasi otorisasi, mengubah status PO menjadi `ACCEPTED`, membuat kontrak `transaction_agreements`, mencatat `audit_logs`, dan menampilkan **Verifikasi Pasca-Eksekusi**.
10. Buka **Budidaya → Blok Melati** (`/cultivation/[id]`), atur atau perbarui **Jadwal Tanam** untuk melihat pembaruan otomatis perkiraan tanggal panen.
11. Catat laporan **Monitoring Tanaman** baru dengan kondisi *Potensi Risiko* (mis. indikasi bercak daun) dan amati notifikasi serta pembaruan estimasi panen.
12. Buka **Panen & Pengiriman** (`/harvest`), catat hasil panen aktual dan siapkan pengiriman (mis. *GoSend / Ekspedisi Instan Agro*).
13. Masuk sebagai **Pembeli Demo** (keluar atau klik tombol ganti akun demo di **Pengaturan** / `/login`).
14. Buka **Panen & Pengiriman** (atau **Purchase Order**), klik **Konfirmasi Penerimaan** → PO otomatis berubah menjadi `COMPLETED`.
15. Kembali ke akun Petani → buka **Laporan** (`/reports`) dan ekspor laporan CSV final!
