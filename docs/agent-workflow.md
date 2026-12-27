# Alur Kerja Agen AI — AGRONOVA AI

AGRONOVA AI bukan sekadar *chatbot* berbasis teks. Agen dirancang sebagai **Business Intelligence & Execution Agent** dengan eksekusi alat nyata (*tool calling*), dekomposisi tugas multi-langkah, dan gerbang persetujuan manusia (*Human-in-the-Loop*) yang ditegakkan di backend.

## 1. Pola Orkestrasi 12 Tahap

```mermaid
flowchart TD
    S1["1. User Request\n(Bahasa Indonesia)"] --> S2["2. Intent Classification\n(PO / Finance / Monitoring / Schedule / Comparison)"]
    S2 --> S3["3. Context Retrieval\n(User, Proyek Aktif, PO Aktif)"]
    S3 --> S4["4. Task Decomposition\n(Rencana Sub-Tugas)"]
    S4 --> S5["5. Tool Selection\n(Gemini Function Calling / Rule-Based)"]
    S5 --> S6["6. Real Tool Execution\n(Kueri & Layanan Backend Nyata)"]
    S6 --> S7["7. Result Validation\n(Cek Null, Margin, Risiko)"]
    S7 --> S8["8. Decision Preparation\n(Analisis Terstruktur + Rekomendasi)"]
    S8 --> S9{"Aksi Bisnis Kritis?"}
    S9 -->|Tidak — Analisis| S12["12. Final Response\n+ Execution Logs"]
    S9 -->|Ya — PO/Delivery/Terms| S10["9. Human Approval Gate\n(approval_requests: PENDING)"]
    S10 -->|Disetujui| S11["10. Approved Action Execution\n(Transaksi DB + Audit Log)"]
    S11 --> S11B["11. Post-Execution Verification"]
    S11B --> S12
    S10 -->|Ditolak| S12B["Aksi Dibatalkan — Data Tetap Aman"]
```

## 2. Daftar 24 Backend Tools Terdaftar

| Domain | Tool Name | Jenis | Memerlukan Approval? |
|---|---|---|---|
| Finansial | `get_operational_costs` | Read | Tidak |
| Finansial | `calculate_revenue` | Compute | Tidak |
| Finansial | `calculate_net_profit` | Compute | Tidak |
| Finansial | `calculate_break_even_price` | Compute | Tidak |
| Finansial | `generate_financial_projection` | Compute | Tidak |
| Budidaya | `get_cultivation_project` | Read | Tidak |
| Budidaya | `get_monitoring_history` | Read | Tidak |
| Budidaya | `create_monitoring_record` | Write | Tidak (catatan observasi) |
| Budidaya | `estimate_harvest_period` | Compute | Tidak |
| Budidaya | `update_harvest_estimate` | Write | Tidak (update proyeksi) |
| Pasar | `get_market_prices` | Read | Tidak |
| Pasar | `compare_market_prices` | Compute | Tidak |
| Pasar | `get_available_buyer_offers` | Read | Tidak |
| PO | `get_purchase_orders` | Read | Tidak |
| PO | `prepare_counteroffer` | Critical Write | **Ya** |
| PO | `accept_purchase_order` | Critical Write | **Ya** |
| PO | `reject_purchase_order` | Critical Write | **Ya** |
| PO | `update_purchase_order_terms` | Critical Write | **Ya** |
| Panen/Kirim | `get_harvest_records` | Read | Tidak |
| Panen/Kirim | `create_harvest_record` | Critical Write | **Ya** |
| Panen/Kirim | `prepare_delivery` | Critical Write | **Ya** |
| Panen/Kirim | `confirm_delivery` | Critical Write | **Ya** |
| Laporan | `generate_project_report` | Write | Tidak |
| Laporan | `generate_financial_report` | Write | Tidak |

## 3. Dual-Mode Engine (Transparan & Andal)

- **`gemini`**: Aktif otomatis bila `GEMINI_API_KEY` diset. Menggunakan Gemini API *native function calling* untuk memilih dan merangkai tool backend secara dinamis.
- **`deterministic_local`**: Aktif bila `GEMINI_API_KEY` kosong (mis. pengujian lokal/offline tanpa kunci API). Menjalankan **tool Python nyata yang sama persis** terhadap basis data dengan alur multi-langkah terstruktur. Antarmuka selalu menampilkan badge mode mesin secara jujur.

## 4. Jaminan Keamanan Human-in-the-Loop

1. `approval_requests` menyimpan *exact payload* yang akan dijalankan.
2. Endpoint `POST /api/v1/agent/approvals/{id}/decide` memverifikasi:
   - Status masih `PENDING` (mencegah *duplicate execution* / klik ganda).
   - Pengguna terautentikasi memiliki hak akses (`role` & kepemilikan entitas).
   - Verifikasi pasca-eksekusi membaca ulang state DB dan menyimpannya pada `verification_result`.
