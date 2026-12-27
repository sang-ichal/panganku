# Panduan Studi & Pengujian Aplikasi PANGANKU (Frontend & Backend)

Dokumen ini merangkum arsitektur aplikasi **PANGANKU** (sebelumnya *AGRONOVA V2*) serta menyediakan langkah-langkah pengujian **Backend** dan **Frontend** secara menyeluruh — mencakup pengujian otomatis, API, antarmuka pengguna (UI), alur *end-to-end* (E2E), otorisasi peran (`FARMER` vs `BUYER`), dan *negative testing*.

---

## 1. Ringkasan Arsitektur Aplikasi PANGANKU

PANGANKU adalah platform manajemen bisnis pertanian berbasis **Human-AI Collaboration** yang memisahkan *frontend* dan *backend* melalui REST API berautentikasi JWT:

| Komponen | Teknologi & Lokasi | Peran Utama |
|---|---|---|
| **Backend API** | FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, bcrypt, Alembic ([main.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/app/main.py)) | REST API (`/api/v1/*`), kalkulasi finansial deterministik, state machine PO, pelacakan pengiriman, ekspor CSV/XLSX/PDF, dan 24+ tools AI Agent. |
| **Database** | SQLite lokal (`agronova_dev.db`) / PostgreSQL 16 ([docker-compose.yml](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/docker-compose.yml)) | 23 tabel (users, farms, projects, schedules, monitoring, costs, POs, negotiations, agreements, harvest, deliveries, reports, notifications, agent logs, approvals, audit logs). |
| **AI Agent & HITL** | Dual-mode: Gemini API (jika `GEMINI_API_KEY` diisi) atau *Deterministic Local Orchestrator* ([orchestrator.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/app/agents/orchestrator.py), [approval.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/app/agents/approval.py)) | Analisis berbasis data DB nyata dengan gerbang persetujuan manusia (*Human-in-the-Loop*) yang ditegakkan di server sebelum aksi kritis dieksekusi. |
| **Frontend Web** | Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, TanStack Query, Zustand, Recharts, Zod ([package.json](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/frontend/package.json)) | 13 halaman (`/` landing, `/login`, `/register`, `/dashboard`, `/cultivation`, `/cultivation/[id]`, `/finances`, `/marketplace`, `/purchase-orders`, `/harvest`, `/reports`, `/ai-assistant`, `/notifications`, `/settings`). |

### Akun Demo Deterministik
| Peran | Email | Password | Akses Cepat |
|---|---|---|---|
| **Petani Demo** (`Budi Santoso`) | `demo.petani@agronova.id` | `DemoPetani2026!` | Tombol **Mulai Demo Petani** |
| **Pembeli Demo** (`PT Segar Nusantara`) | `demo.pembeli@agronova.id` | `DemoPembeli2026!` | Tombol **Mulai Demo Pembeli** |

---

## 2. Persiapan Lingkungan & Temuan Awal Workspace

> [!WARNING]
> **Temuan Penting pada Workspace Saat Ini:**
> 1. **`backend/.venv` tidak kompatibel dengan mesin saat ini**: Virtual environment bawaan mengarah ke path Python mesin lain (`C:\Users\Ronald\...\python.exe`), sehingga `pytest` di `.venv` gagal dijalankan sebelum `.venv` dibuat ulang dengan Python lokal (`Python 3.13.12`).
> 2. **Konfigurasi ESLint belum dibuat di `frontend/`**: Menjalankan `npm run lint` memunculkan prompt interaktif setup ESLint. Namun, pemeriksaan TypeScript (`npx tsc --noEmit`) **lolos tanpa error**.
> 3. **Belum ada test runner otomatis di `frontend/`** (seperti Vitest/Jest/Playwright); pengujian frontend saat ini berupa static check (`tsc`, `next build`) dan pengujian manual/E2E di browser.

### Langkah Persiapan (Windows PowerShell)

**1. Persiapan Backend**
```powershell
cd "d:\01--SANGICHAL\01 - Data Ichal\Data Alif\TechLit IPB\panganku\backend"

# Buat ulang virtual environment jika .venv bawaan error
Remove-Item -Recurse -Force .venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
# Pastikan file .env tersedia (salin dari .env.example jika belum ada)
uvicorn app.main:app --reload --port 8000
```
Verifikasi awal: buka `http://localhost:8000/docs` (Swagger UI) dan `http://localhost:8000/api/v1/health`.

**2. Persiapan Frontend**
```powershell
cd "d:\01--SANGICHAL\01 - Data Ichal\Data Alif\TechLit IPB\panganku\frontend"
npm install
# Pastikan .env.local berisi NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
npm run dev
```
Verifikasi awal: buka `http://localhost:3000`.

---

## 3. Langkah Pengujian Backend

### 3.1 Pengujian Otomatis (`pytest`)

Backend sudah memiliki **16 test case otomatis** pada [test_agronova.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/tests/test_agronova.py) yang menggunakan `TestClient` dan database terpisah (`test_agronova.db`).

```powershell
cd "d:\01--SANGICHAL\01 - Data Ichal\Data Alif\TechLit IPB\panganku\backend"
.\.venv\Scripts\python.exe -m pytest -v
```

**Cakupan 16 pengujian otomatis yang diverifikasi:**
1. `test_health_endpoint` — Status `healthy` & koneksi DB aktif.
2. `test_financial_calculation_accuracy` — Akurasi rumus BEP, biaya/kg, laba bersih, dan margin (16%).
3. `test_delivery_eta_is_utc_and_sqlite_timestamps_are_normalized` — Normalisasi timezone UTC pada ETA pengiriman.
4. `test_auth_protection` — Proteksi endpoint privat mengembalikan `401` tanpa token JWT.
5. `test_farmer_full_ai_agent_and_hitl_approval_flow` — Alur penuh AI chat (`PO-2026-004`) → verifikasi PO belum berubah sebelum disetujui → eksekusi via `/decide` → penolakan klik ganda (`409`) → verifikasi status `ACCEPTED`.
6. `test_role_authorization_blocks_buyer_from_creating_farm` — `BUYER` ditolak (`403`) membuat lahan.
7. `test_periodic_market_monitor_recalculates_project_and_notifies_farmer` — Sinkronisasi feed harga live & notifikasi hitung ulang laba.
8. `test_commodity_catalog_includes_common_rice_and_vegetables` — Katalog komoditas padi & sayuran Indonesia.
9. `test_live_market_feed_records_changes_only_when_price_changes` — Idempotensi pencatatan perubahan harga live.
10. `test_buyer_cannot_overwrite_delivery_gps` — `BUYER` ditolak (`403`) memperbarui GPS kurir.
11. `test_cultivation_schedule_requires_previous_stage_and_resets_later_stages` — Validasi urutan 8 tahap jadwal tanam (`409` jika melompat) dan reset tahap lanjutan saat dikembalikan ke `PENDING`.
12. `test_monitoring_resolution_is_sequential_and_recalculates_profit` — Dampak risiko ke penurunan estimasi laba & prosedur berurutan `CHECK` → `TREATMENT` → `RECHECK` yang memulihkan estimasi.
13. `test_buyer_cannot_accept_purchase_order_but_can_submit_date_counteroffer_and_export` — Isolasi peran `BUYER` (tidak boleh accept/reject PO sendiri, tidak boleh akses proyeksi keuangan petani `403`, boleh counteroffer + ekspor XLSX/PDF).
14. `test_ai_uses_explicit_commodity_project_instead_of_oldest_project` — AI memilih proyek yang sesuai dengan komoditas di prompt.
15. `test_general_agriculture_question_uses_market_weather_and_news_tools` — Pertanyaan umum memanggil `get_market_prices`, `get_weather_context`, dan `search_agriculture_news`.
16. `test_export_helpers_generate_xlsx_with_chart_and_pdf` — Validasi struktur ZIP/chart XLSX dan header `%PDF-1.4`.

---

### 3.2 Pengujian Manual / API (Swagger `/docs` atau PowerShell `Invoke-RestMethod`)

Lakukan pengujian API per modul untuk memverifikasi kontrak data, kode HTTP, dan *edge cases* yang belum ter-cover seluruhnya oleh unit test:

#### A. Autentikasi, Profil & Reset Demo ([auth.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/app/api/v1/auth.py))
| ID | Endpoint | Skenario Uji | Ekspektasi |
|---|---|---|---|
| BE-AUTH-01 | `POST /demo/reset` | Reset data demo ke kondisi awal | `200 OK`, dataset demo di-seed ulang |
| BE-AUTH-02 | `POST /auth/register` | Daftar akun baru `FARMER` & `BUYER` | `201 Created`, mengembalikan `access_token` & profil |
| BE-AUTH-03 | `POST /auth/register` | Daftar dengan email duplikat | `409 Conflict` |
| BE-AUTH-04 | `POST /auth/login` | Login dengan password salah | `401 Unauthorized` |
| BE-AUTH-05 | `POST /auth/demo-login` | Login dengan `{"role":"FARMER"}` dan `{"role":"BUYER"}` | `200 OK`, JWT valid dengan `is_demo: true` |
| BE-AUTH-06 | `GET / PATCH /auth/me` | Ambil & ubah nama/telepon/kota | `200 OK`, perubahan tersimpan di DB |

#### B. Dashboard, Lahan & GPS ([dashboard.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/app/api/v1/dashboard.py))
| ID | Endpoint | Skenario Uji | Ekspektasi |
|---|---|---|---|
| BE-DASH-01 | `GET /dashboard/summary` | Panggil sebagai `FARMER` vs `BUYER` | Struktur KPI berbeda sesuai peran; cuaca memiliki label `data_type` |
| BE-DASH-02 | `POST /farms` | Tambah lahan baru sebagai `FARMER` vs `BUYER` | `201 Created` (Petani), `403 Forbidden` (Pembeli) |
| BE-DASH-03 | `POST /farms/gps` | Kirim koordinat valid (`-6.55, 106.72`) vs tidak valid (`lat: 120`) | `200 OK` (valid + cuaca diperbarui), `422 Unprocessable Entity` (invalid); `409` jika petani belum punya lahan |

#### C. Budidaya, Jadwal 8 Tahap & Monitoring ([cultivation.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/app/api/v1/cultivation.py))
| ID | Endpoint | Skenario Uji | Ekspektasi |
|---|---|---|---|
| BE-CULT-01 | `GET /cultivation/commodities` | Ambil katalog komoditas | `200 OK`, berisi padi & sayuran Indonesia |
| BE-CULT-02 | `POST /cultivation/projects` | Buat proyek baru dengan `planting_date` | `201 Created`, otomatis membuat 8 `planting_schedules` & `harvest_estimates` |
| BE-CULT-03 | `PATCH /cultivation/projects/{id}` | Ubah `planting_date` | `200 OK`, jadwal & `estimated_harvest_date` dihitung ulang |
| BE-CULT-04 | `PATCH /cultivation/schedules/{id}` | Coba selesaikan tahap 2 sebelum tahap 1 selesai | `409 Conflict` |
| BE-CULT-05 | `POST /cultivation/projects/{id}/monitoring` | Kirim kondisi `POTENTIAL_RISK` pada proyek yang punya PO aktif | `201 Created`, status proyek → `ISSUE_DETECTED`, estimasi panen & laba turun, notifikasi risiko & `approval_request` pembatalan PO dibuat |
| BE-CULT-06 | `POST /cultivation/monitoring/{id}/resolution` | Jalankan `CHECK` → `TREATMENT` → `RECHECK` (uji juga melompati urutan) | Melompat → `409`; selesai `RECHECK` → estimasi laba pulih & status proyek kembali normal |

#### D. Keuangan & Simulator ([finances.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/app/api/v1/finances.py))
| ID | Endpoint | Skenario Uji | Ekspektasi |
|---|---|---|---|
| BE-FIN-01 | `GET/POST/DELETE /finances/costs` | Tambah biaya lalu hapus sebagai `FARMER` | `201` & `200`, proyeksi & total biaya ikut berubah |
| BE-FIN-02 | `GET /finances/projection/{project_id}` | Akses oleh pemilik vs petani lain / pembeli | `200` (pemilik), `404`/`403` (bukan pemilik / pembeli) |
| BE-FIN-03 | `POST /finances/simulate` | Kirim skenario biaya, hasil panen, harga jual | `200 OK` dengan `is_simulation: true`; tidak mengubah data DB |

#### E. Marketplace, Harga Pasar & Purchase Order ([market.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/app/api/v1/market.py))
| ID | Endpoint | Skenario Uji | Ekspektasi |
|---|---|---|---|
| BE-MKT-01 | `GET /market/prices` & `GET /market/offers` | Filter `?commodity=`, `?search=`, `?sort=highest_price` | `200 OK`, hasil terfilter & terurut benar |
| BE-MKT-02 | `POST /market/monitor` | Jalankan tanpa `MARKET_PRICE_API_URL` | `200 OK` dengan `status: "not_configured"` |
| BE-MKT-03 | `POST /market/seller-offer` | Petani pasang penawaran terbuka | `201 Created`, `po_number` berawalan `MKT-`, `farmer_id: null` |
| BE-MKT-04 | `POST /purchase-orders` | Pembeli buat PO baru; Petani coba panggil | `201` (Pembeli), `403` (Petani) |
| BE-MKT-05 | `POST /purchase-orders/{id}/negotiate` | Kirim *counteroffer* harga, jumlah, & tanggal kirim | `200 OK`, status PO → `NEGOTIATING`, riwayat tersimpan |
| BE-MKT-06 | `POST /purchase-orders/{id}/accept` & `/reject` | Pembeli coba accept/reject PO miliknya vs Petani | `403` (Pembeli), `200` (Petani + `agreement_hash` terbentuk) |
| BE-MKT-07 | `PATCH /purchase-orders/{id}/status` | Transisi status ilegal (mis. `OFFERED` → `COMPLETED`) | `400 Bad Request` |

#### F. Panen, Pengiriman, Laporan & Notifikasi ([harvest.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/app/api/v1/harvest.py))
| ID | Endpoint | Skenario Uji | Ekspektasi |
|---|---|---|---|
| BE-HARV-01 | `POST /harvest/records` | Petani catat panen aktual tertaut PO | `201 Created`, status proyek → `HARVESTED`, status PO → `READY_FOR_HARVEST` |
| BE-HARV-02 | `POST /harvest/deliveries` | Petani buat pengiriman untuk PO `ACCEPTED`/`READY_FOR_HARVEST` | `201 Created`, status PO → `IN_DELIVERY`, jarak & ETA terhitung |
| BE-HARV-03 | `POST /harvest/deliveries/{id}/tracking` & `/simulate-step` | Update GPS sebagai Petani pengirim vs Pembeli; uji status mundur | `200` (Petani), `403` (Pembeli), `409` (status mundur atau sudah `CONFIRMED`) |
| BE-HARV-04 | `POST /harvest/deliveries/{id}/confirm` | Konfirmasi penerimaan oleh Pembeli; ulangi klik ke-2 | `200` → status delivery `CONFIRMED`, PO & proyek `COMPLETED`; klik ke-2 → `409` |
| BE-REP-01 | `GET /reports/analytics` & `POST /reports/generate` | Bandingkan output peran `FARMER` vs `BUYER` | `BUYER` hanya menerima `buyer_orders` & `buyer_deliveries` (biaya petani kosong) |
| BE-REP-02 | `GET /reports/export/{csv\|xlsx\|pdf}` | Unduh ketiga format untuk kedua peran | `200 OK`, header `Content-Type` & `Content-Disposition` valid |
| BE-NOTIF-01 | `GET /notifications`, `PATCH /{id}/read`, `POST /read-all` | Baca satu & baca semua notifikasi | `200 OK`, flag `is_read` berubah `true` |

#### G. AI Agent & Human-in-the-Loop ([agent.py](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/backend/app/api/v1/agent.py))
| ID | Endpoint | Skenario Uji | Ekspektasi |
|---|---|---|---|
| BE-AI-01 | `GET /agent/tools` | Cek daftar tool & mode mesin | `200 OK`, menampilkan 24+ tools & `engine_mode` (`gemini` / `deterministic_local`) |
| BE-AI-02 | `POST /agent/chat` | Prompt analisis PO (`PO-2026-004`), prompt proyek spesifik, & prompt umum pertanian | `200 OK`, `execution_logs` tercatat dengan input/output JSON nyata; aksi kritis membuat `approval_request` status `PENDING` |
| BE-AI-03 | `POST /agent/approvals/{id}/decide` | Uji `APPROVE`, `REJECT`, eksekusi ganda, dan akses oleh user lain | `APPROVE` → `EXECUTED` + `verification_result.verified: true`; `REJECT` → data tak berubah; ganda → `409`; user lain → `403` |

---

## 4. Langkah Pengujian Frontend

### 4.1 Pengujian Statis & Build
Jalankan dari direktori `frontend/`:
```powershell
cd "d:\01--SANGICHAL\01 - Data Ichal\Data Alif\TechLit IPB\panganku\frontend"

# 1. Validasi tipe TypeScript (sudah terverifikasi lolos)
npx tsc --noEmit

# 2. Validasi production build Next.js (bundling, SSR/CSR boundary, import error)
npm run build
```

### 4.2 Pengujian UI, Alur E2E & Role-Based Access (Browser)

> [!TIP]
> Sebelum memulai sesi E2E penuh, lakukan **Reset Data Demo** melalui halaman **Pengaturan** (`/settings`) atau `POST /api/v1/demo/reset` agar semua angka (seperti `PO-2026-004` dan *Blok Melati*) berada pada kondisi awal yang konsisten.

#### Skenario 1 — Landing Page, Auth & Proteksi Rute
1. Buka `http://localhost:3000` (dalam keadaan belum login):
   - Verifikasi hero section, kartu pratinjau `PO-2026-004`, 5 langkah alur kerja, dan tombol **Mulai Demo Petani** / **Mulai Demo Pembeli** tampil rapi.
2. Coba akses langsung `/dashboard` tanpa login:
   - Pastikan otomatis diarahkan (*redirect*) ke `/login`.
3. Buka `/register` ([register/page.tsx](file:///d:/01--SANGICHAL/01%20-%20Data%20Ichal/Data%20Alif/TechLit%20IPB/panganku/frontend/src/app/(auth)/register/page.tsx)):
   - Submit kosong / password < 6 karakter / format email salah → pesan validasi Zod muncul.
   - Ganti dropdown peran `FARMER` ↔ `BUYER` → field dinamis berubah (*Nama Kelompok Tani* ↔ *Nama Usaha / Perusahaan*).
   - Daftarkan akun baru → toast sukses & masuk `/dashboard`.
4. Logout dari sidebar kiri bawah → login kembali di `/login` menggunakan akun demo atau tombol **Mulai Demo Petani**.

#### Skenario 2 — Dashboard Petani & Integrasi GPS/Cuaca (`/dashboard`)
1. Pastikan 6 kartu KPI tampil dan tidak menampilkan `NaN`/`undefined`.
2. Cek grafik biaya vs pendapatan (Recharts) merender responsif saat ukuran jendela diubah.
3. Cek widget cuaca BMKG memiliki badge sumber data (`Data Contoh` / `Live`).
4. Klik tombol pelacakan GPS:
   - Jika izin lokasi **diizinkan**: koordinat terkirim ke `/farms/gps` dan muncul toast sukses.
   - Jika izin lokasi **ditolak**: muncul toast error yang jelas tanpa aplikasi *crash*.
5. Cek sidebar menampilkan 10 menu untuk `FARMER` (termasuk *Budidaya* dan *Keuangan*).

#### Skenario 3 — Manajemen Budidaya, Timeline 8 Tahap & Penanganan Risiko (`/cultivation` & `/cultivation/[id]`)
1. Filter proyek (*Semua*, *Aktif*, *Perencanaan*, *Menjelang Panen*, *Perlu Perhatian*, *Selesai*).
2. Klik **Proyek Baru** → isi form → submit → pastikan proyek baru muncul di grid dan klik **Detail**.
3. Di halaman detail (`/cultivation/[id]`):
   - Ubah **Tanggal Tanam** lalu klik **Perbarui Jadwal** → pastikan tanggal estimasi panen berubah.
   - Pada **Timeline 8 Tahap**, coba klik tahap ke-2 sebelum tahap ke-1 selesai → pastikan backend menolak dan UI menampilkan pesan error (tidak melompati urutan).
   - Mulai tahap 1 (`IN_PROGRESS`) lalu selesaikan (`COMPLETED`) → pastikan persentase progres proyek meningkat.
4. Klik **Catat Monitoring** → pilih kondisi **Potensi Risiko** (`POTENTIAL_RISK`), isi keterangan hama/penyakit & dampak hasil (mis. `-20%`) → simpan:
   - Verifikasi banner/badge risiko aktif, penurunan estimasi hasil & laba bersih, serta notifikasi baru muncul di ikon lonceng (badge merah).
   - Jalankan prosedur penanganan secara berurutan: **Pengecekan (`CHECK`)** → **Pengobatan (`TREATMENT`)** → **Pengecekan Ulang (`RECHECK`)** → pastikan estimasi hasil & laba bersih kembali pulih.

#### Skenario 4 — Keuangan & Simulator Skenario (`/finances`)
1. Pilih proyek pada dropdown → tinjau tab **Proyeksi & Rincian** (Total Biaya, BEP, Pendapatan Kotor, Laba Bersih, dan Pie Chart proporsi biaya).
2. Klik **Tambah Biaya** → masukkan nominal & kategori → pastikan tabel di tab **Biaya Operasional**, total biaya, dan angka BEP langsung berubah; uji tombol **Hapus** biaya.
3. Buka tab **Simulator Skenario** → geser slider biaya/panen/harga jual:
   - Pastikan label **Simulasi — Belum Disimpan** tampil jelas.
   - Muat ulang halaman → pastikan nilai proyeksi asli di DB tidak ikut berubah.

#### Skenario 5 — Marketplace & Purchase Order + HITL (`/marketplace` & `/purchase-orders`)
1. Di `/marketplace`:
   - Cek ticker referensi harga pasar dan badge sumber (`Sumber Demo`).
   - Uji pencarian teks, filter komoditas, dan pengurutan (*Terbaru*, *Harga Tertinggi*, *Volume Terbesar*).
   - Uji tombol **Pasang Penawaran Terbuka** (sebagai Petani) → listing baru muncul di daftar.
2. Di `/purchase-orders`:
   - Uji seluruh tab filter status (*Semua*, *Ditawarkan*, *Negosiasi*, dst.).
   - Klik **Rincian & Riwayat** pada `PO-2026-004` untuk mengecek dampak finansial & riwayat negosiasi.
   - Uji **Penawaran Balik (Counteroffer)** (harga, kuantitas, tanggal target kirim) → status berubah ke `NEGOTIATING`.
   - Uji tombol aksi kritis (Terima / Tolak / Batalkan) → pastikan muncul modal gerbang **Human-in-the-Loop** (pilihan setujui langsung atau simpan ke antrean Asisten AI).

#### Skenario 6 — PANGANKU AI Agent & Persetujuan Manusia (`/ai-assistant`)
1. Dari PO (`PO-2026-004`), klik **Tanya AI** → pastikan query parameter `po_id` & `prompt` otomatis terkirim di `/ai-assistant`.
2. Verifikasi:
   - Badge jumlah tools (`24 Tools Aktif`) dan badge mode mesin (*Gemini API* atau *Orkestrator Deterministik Lokal*) muncul.
   - Panel **Aktivitas Agen / Execution Logs** menampilkan daftar tool nyata yang dipanggil, durasi (ms), serta dapat diperluas (*expand*) untuk melihat input/output JSON.
   - Muncul **Kartu Persetujuan (`PENDING`)** di panel persetujuan.
3. **Verifikasi Keamanan HITL**: Sebelum klik *Setujui*, buka tab lain `/purchase-orders` dan pastikan status `PO-2026-004` masih `OFFERED`/`NEGOTIATING` (belum berubah).
4. Kembali ke `/ai-assistant`, isi catatan keputusan lalu klik **Setujui**:
   - Status kartu berubah menjadi `EXECUTED` dengan ringkasan **Verifikasi Pasca-Eksekusi**.
   - Tombol Setujui/Tolak tidak bisa diklik ulang.
5. Coba prompt pertanyaan umum (mis. *"Berapa tren harga cabai merah hari ini dan faktor yang memengaruhinya?"*) → pastikan jawaban menyertakan format tebal/tautan berita yang dapat diklik.

#### Skenario 7 — Panen, Live Tracking Pengiriman & Alur Lintas Peran (`/harvest`)
1. Sebagai **Petani**:
   - Klik **Catat Panen Aktual** untuk proyek aktif → simpan → verifikasi riwayat panen muncul.
   - Klik **Siapkan Pengiriman** untuk PO berstatus `ACCEPTED`/`READY_FOR_HARVEST` → verifikasi kode resi, jarak estimasi, ETA, dan peta OpenStreetMap tampil.
   - Klik tombol **Simulasi Checkpoint GPS** berkali-kali hingga mencapai tujuan → verifikasi progress bar & timeline checkpoint bertambah; cek tautan **Buka Rute di Google Maps** mengarah ke koordinat yang benar.
2. Beralih ke akun **Pembeli Demo** (melalui **Pengaturan → Akun Pembeli**):
   - Verifikasi sidebar Pembeli **hanya** menampilkan 8 menu (tanpa *Budidaya* dan *Keuangan*).
   - Di `/purchase-orders`, verifikasi Pembeli **tidak** memiliki tombol untuk menyetujui/menolak PO sendiri, namun dapat membuat permintaan PO baru di `/marketplace` dan mengajukan *counteroffer*.
   - Di `/harvest`, verifikasi Pembeli **tidak** melihat tombol *Catat Panen*, *Siapkan Pengiriman*, atau *Update GPS*, tetapi melihat tombol **Konfirmasi Penerimaan**.
   - Klik **Konfirmasi Penerimaan** → toast sukses, status pengiriman → `CONFIRMED`, status PO → `COMPLETED`.

#### Skenario 8 — Laporan, Ekspor, Notifikasi & Pengaturan (`/reports`, `/notifications`, `/settings`)
1. Di `/reports`:
   - Uji sebagai **Pembeli**: grafik menampilkan *Nilai PO per Transaksi* & *Status Pengiriman*, tabel menampilkan *Riwayat Pembelian*, tanpa data biaya internal petani.
   - Uji sebagai **Petani**: filter per proyek, klik **Simpan Snapshot Laporan**, lalu uji tombol unduh **XLSX**, **PDF**, dan **CSV** (pastikan file terunduh & dapat dibuka).
2. Di `/notifications`:
   - Cek jumlah badge unread di header/sidebar sinkron dengan daftar notifikasi.
   - Klik **Tandai Dibaca** pada satu item, lalu **Tandai Semua Dibaca** → badge merah hilang.
3. Di `/settings`:
   - Ubah nama/telepon → klik **Simpan Perubahan** → refresh halaman dan pastikan profil tetap tersimpan.
   - Cek kartu **Status Integrasi** menunjukkan `Online` dan `Database: Terhubung`.
   - Uji **Reset Data Demo** → pastikan dialog konfirmasi muncul dan data kembali ke kondisi awal.

#### Skenario 9 — Responsivitas & Error Handling UI
1. **Responsive Mobile (DevTools ~375px–430px)**:
   - Sidebar desktop tersembunyi dan digantikan *Mobile Bottom Navigation* (5 ikon).
   - Tabel laporan/biaya dapat di-scroll horizontal tanpa merusak layout halaman.
2. **Backend Offline Handling**:
   - Matikan sementara `uvicorn` lalu lakukan aksi di frontend → pastikan muncul pesan error ramah (*"Tidak dapat terhubung ke server backend PANGANKU..."*) tanpa layar putih (*unhandled crash*).

---

## 5. Checklist Ringkas Sebelum Rilis / Demo

- [ ] `backend/.venv` dibuat ulang dengan Python lokal & `pytest -v` lulus **16/16 test**.
- [ ] `npx tsc --noEmit` dan `npm run build` di `frontend/` lulus tanpa error.
- [ ] Alur penuh Petani → AI HITL → Panen → Kirim → Pembeli Konfirmasi → Ekspor Laporan (CSV/XLSX/PDF) berjalan mulus.
- [ ] Isolasi peran (`BUYER` tidak dapat mengakses data biaya/lahan/GPS petani atau menyetujui PO sendiri) terverifikasi.
- [ ] `POST /api/v1/demo/reset` mengembalikan `PO-2026-004` dan seluruh dataset demo ke kondisi bersih.
