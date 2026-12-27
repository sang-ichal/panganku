# Database ERD — AGRONOVA V2

Basis data relasional PostgreSQL (kompatibel penuh dengan Supabase PostgreSQL dan SQLite untuk pengembangan lokal cepat) terdiri dari **23 tabel ternormalisasi** menggunakan UUID string primary key dan timestamp UTC.

```mermaid
erDiagram
    users ||--o| farmer_profiles : has
    users ||--o| buyer_profiles : has
    users ||--o{ farms : owns
    farms ||--o{ cultivation_projects : hosts
    cultivation_projects ||--o{ operational_costs : incurs
    cultivation_projects ||--o{ crop_monitoring_records : tracks
    cultivation_projects ||--o{ planting_schedules : schedules
    cultivation_projects ||--o{ harvest_estimates : estimates
    cultivation_projects ||--o{ harvest_records : yields
    cultivation_projects ||--o{ purchase_orders : fulfills
    purchase_orders ||--o{ purchase_order_items : contains
    purchase_orders ||--o{ negotiations : negotiates
    purchase_orders ||--o| transaction_agreements : seals
    purchase_orders ||--o{ harvest_records : links
    purchase_orders ||--o{ delivery_records : ships
    harvest_records ||--o{ delivery_records : dispatches
    users ||--o{ financial_reports : generates
    users ||--o{ notifications : receives
    users ||--o{ agent_conversations : starts
    agent_conversations ||--o{ agent_messages : contains
    agent_conversations ||--o{ agent_execution_logs : logs
    agent_conversations ||--o{ approval_requests : creates
    users ||--o{ audit_logs : performs
```

## Ringkasan 23 Tabel

| # | Nama Tabel | Fungsi Utama |
|---|---|---|
| 1 | `users` | Akun pengguna (`FARMER`, `BUYER`, `ADMIN`) & flag `is_demo` |
| 2 | `farmer_profiles` | Profil petani/kelompok tani dan wilayah lahan |
| 3 | `buyer_profiles` | Profil pembeli/distributor dan status verifikasi |
| 4 | `farms` | Data lahan pertanian (luas ha, jenis tanah, irigasi) |
| 5 | `cultivation_projects` | Proyek budidaya cabai (tanggal tanam, target panen, status) |
| 6 | `operational_costs` | Catatan pengeluaran per kategori (`SEEDS`, `FERTILIZERS`, dll.) |
| 7 | `crop_monitoring_records` | Log pengecekan berkala kondisi tanaman, cuaca & hama |
| 8 | `planting_schedules` | 8 tahapan jadwal tanam & progres aktual |
| 9 | `harvest_estimates` | Riwayat estimasi hasil panen & harga rekomendasi |
| 10 | `market_price_records` | Harga pasar dengan sumber, lokasi, timestamp & `data_type` |
| 11 | `purchase_orders` | Pesanan pembelian (PO) dengan mesin status tervalidasi |
| 12 | `purchase_order_items` | Rincian item komoditas & grade dalam PO |
| 13 | `negotiations` | Riwayat negosiasi harga/jumlah/tanggal antar pihak |
| 14 | `transaction_agreements` | Kontrak kesepakatan final beserta hash verifikasi |
| 15 | `harvest_records` | Catatan realisasi panen aktual, grade, dan sortasi |
| 16 | `delivery_records` | Pengiriman ke pembeli (GoSend / ekspedisi instan / kurir) |
| 17 | `financial_reports` | Snapshot laporan keuangan proyek/periode |
| 18 | `notifications` | Notifikasi pengguna (info, sukses, peringatan, risiko) |
| 19 | `agent_conversations` | Sesi percakapan AGRONOVA AI terikat konteks proyek/PO |
| 20 | `agent_messages` | Pesan pengguna, jawaban AI, dan JSON kartu analisis terstruktur |
| 21 | `agent_execution_logs` | Log eksekusi alat AI nyata (input, output, durasi, status) |
| 22 | `approval_requests` | Antrean *Human-in-the-Loop* dengan verifikasi pasca-eksekusi |
| 23 | `audit_logs` | Jejak audit seluruh operasi bisnis penting |
