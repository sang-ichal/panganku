# PANGANKU — Platform Bisnis Pertanian

> **Growing with Data, Harvesting with Certainty.**
> Platform manajemen bisnis pertanian terintegrasi berbasis **Human-AI Collaboration** untuk Tech League GDG on Campus IPB University 2026 (*Agentic Era: Human-AI Collaboration in the Digital Economy*).

---

## Fitur Utama (Key Features)

1. **Dashboard Bisnis Global** — KPI dari database, grafik biaya dan pendapatan, cuaca, notifikasi, dan peringatan persetujuan AI.
2. **Manajemen Budidaya & Timeline 8 Tahap** — Multi-komoditas padi dan sayuran umum Indonesia, tahapan berurutan, serta prosedur pengecekan, pengobatan, dan pengecekan ulang untuk risiko tanaman.
3. **Keuangan Deterministik & Simulator Skenario** — Input biaya operasional per kategori, grafik proporsi biaya, kalkulasi harga pokok/kg & *break-even price*, serta simulator skenario interaktif berlabel *Simulasi — Belum Disimpan*.
4. **Marketplace & Harga Pasar** — Listing terbuka untuk semua penjual, referensi harga bersumber, pemantauan feed live, dan notifikasi perubahan risiko/harga dengan hitung ulang laba.
5. **Purchase Order & Negosiasi** — Status PO divalidasi di server, pembeli dapat bernegosiasi tanpa menerima/menolak PO sendiri, dan target tanggal kirim tersimpan di riwayat counteroffer.
6. **Panen & Pengiriman** — Pencatatan panen, GPS, koordinat asal/tujuan, estimasi jarak dan waktu tiba, checkpoint, serta tautan rute berkendara.
7. **PANGANKU AI Agent** — Analisis deterministik berbasis data proyek/komoditas yang sesuai, dengan Gemini opsional dan persetujuan manusia untuk keputusan kritis.
8. **Laporan & Analitik** — Tampilan laporan berbeda untuk petani dan pembeli, tabel dan grafik, serta ekspor CSV, XLSX, dan PDF.
9. **Mode Demo Deterministik** — Tombol **Mulai Demo Petani** dan **Mulai Demo Pembeli** tanpa registrasi, lengkap dengan fitur reset data demo satu klik.

---

## Tech Stack

- **Frontend (`frontend/`)**: Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS 3, Recharts, TanStack Query, Zustand, React Hook Form, Zod, Lucide Icons, Sonner.
- **Backend (`backend/`)**: Python 3.12+, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, PyJWT, bcrypt, httpx, pytest.
- **Database**: PostgreSQL 16 / Supabase PostgreSQL (dengan fallback SQLite otomatis untuk pengujian lokal cepat).
- **AI Agent**: Dual-mode orchestrator (`GEMINI_API_KEY` opsional → Gemini REST; jika kosong → *Deterministic Multi-Step Local Orchestrator* menggunakan 24 tool Python nyata yang sama persis).

---

## Prasyarat Sistem (System Prerequisites)

- **Node.js** 18+ (disarankan 20 LTS) & `npm`
- **Python** 3.12+ & `pip`
- *(Opsional)* **Docker & Docker Compose** untuk menjalankan PostgreSQL + Backend + Frontend sekaligus

---

## Variabel Lingkungan (Environment Variables)

### Backend (`backend/.env`)
Salin dari [`backend/.env.example`](backend/.env.example):
- `DATABASE_URL` — Default `sqlite:///./agronova_dev.db`, produksi `postgresql+psycopg://...` (Supabase PostgreSQL).
- `JWT_SECRET_KEY` — Kunci rahasia tanda tangan JWT HS256.
- `CORS_ORIGINS` — Asal URL frontend yang diizinkan (default `http://localhost:3000`).
- `GEMINI_API_KEY` — *(Opsional)* Jika diisi, PANGANKU AI mengaktifkan sintesis Gemini API.
- `BMKG_API_BASE_URL` — *(Opsional)* Ganti endpoint prakiraan BMKG publik; secara default sistem mencoba API publik BMKG dan memakai fallback berlabel bila gagal.
- `MARKET_PRICE_API_URL` — *(Opsional)* GET endpoint JSON harga live; tanpa URL, pemantauan berjalan dalam status belum dikonfigurasi dan data harga contoh tetap diberi label.
- `SEED_DEMO_ON_STARTUP` — `true` agar akun dan skenario demo tersedia otomatis.

### Frontend (`frontend/.env.local`)
Salin dari [`frontend/.env.example`](frontend/.env.example):
- `NEXT_PUBLIC_API_URL` — URL API backend (default `http://localhost:8000/api/v1`).

---

## Memulai (Getting Started)

### Opsi 1 — Menjalankan Lokal (Terpisah)

**1. Backend (FastAPI)**
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # macOS/Linux: cp .env.example .env
uvicorn app.main:app --reload --port 8000
```
Dokumentasi OpenAPI: `http://localhost:8000/docs`

**2. Frontend (Next.js)**
```bash
cd frontend
npm install
copy .env.example .env.local   # macOS/Linux: cp .env.example .env.local
npm run dev
```
Aplikasi web: `http://localhost:3000`

### Opsi 2 — Docker Compose (PostgreSQL + Backend + Frontend)
```bash
docker compose up --build
```

### Menjalankan Pengujian Otomatis Backend
```bash
cd backend
pytest -v
```

---

## Contoh Penggunaan (Usage Example)

```bash
# Login instan akun Petani Demo
curl -X POST http://localhost:8000/api/v1/auth/demo-login \
  -H "Content-Type: application/json" \
  -d '{"role":"FARMER"}'

# Analisis PO-2026-004 dengan PANGANKU AI (ganti <TOKEN>)
curl -X POST http://localhost:8000/api/v1/agent/chat \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"message":"Apakah harga PO-2026-004 menguntungkan dan sebaiknya saya terima?"}'
```

---

## Kredensial Demo (Demo Credentials)

| Peran | Email | Password | Akses Cepat |
|---|---|---|---|
| **Petani Demo** (`Budi Santoso`) | `demo.petani@agronova.id` | `DemoPetani2026!` | Klik **Mulai Demo Petani** |
| **Pembeli Demo** (`PT Segar Nusantara`) | `demo.pembeli@agronova.id` | `DemoPembeli2026!` | Klik **Mulai Demo Pembeli** |

Reset dataset demo kapan saja melalui **Pengaturan → Reset Data Demo** atau `POST /api/v1/demo/reset`.

---

## Struktur Repositori

- [`frontend/`](frontend/) — Aplikasi web Next.js App Router + TypeScript + Tailwind CSS
- [`backend/`](backend/) — API FastAPI + 23 model SQLAlchemy + 24 tools AI Agent + tes pytest
- [`docs/architecture.md`](docs/architecture.md) — Arsitektur & alur bisnis inti
- [`docs/database-erd.md`](docs/database-erd.md) — Diagram ERD 23 tabel
- [`docs/api-documentation.md`](docs/api-documentation.md) — Daftar lengkap REST API
- [`docs/agent-workflow.md`](docs/agent-workflow.md) — Orkestrasi AI Agent & *Human-in-the-Loop*
- [`docs/demo-scenario.md`](docs/demo-scenario.md) — Panduan demo 15 langkah untuk juri

---

## Keterbatasan & Transparansi Data

- **Data Contoh / Sintetis**: Seluruh akun demo, biaya, PO, monitoring, dan harga pasar default ditandai secara transparan (`SAMPLE` / `HISTORICAL` / *Mode Demo*); prakiraan BMKG dicoba dari API publik dengan fallback contoh. Sistem bukan diagnosis penyakit resmi.
- **Kredensial Eksternal Opsional**: `GEMINI_API_KEY`, `BMKG_API_BASE_URL`, dan `MARKET_PRICE_API_URL` bersifat opsional. Pemantauan harga hanya memakai data live jika feed eksternal dikonfigurasi.
- **Feed Harga Live**: Endpoint `MARKET_PRICE_API_URL` harus mengembalikan JSON array atau objek `{"data": [...]}`. Setiap item memuat `commodity`, `location`, dan `price_per_kg`; `variety` dan `source` opsional. Perubahan minimal 5% memunculkan notifikasi dan penilaian ulang PO. Pemantauan dipanggil berkala saat pengguna login.
- **GPS & Rute**: Pelacakan lokasi lahan harus diaktifkan petani melalui browser dan memerlukan izin lokasi serta data lahan tersimpan. Pembaruan posisi pengiriman hanya dapat dikirim petani pengirim/admin. Estimasi jarak dan waktu tiba dihitung lokal sebagai perkiraan, bukan navigasi jalan real-time; tautan rute membuka Google Maps setelah dipilih pengguna.

---

## Lisensi & Ucapan Terima Kasih

Dilisensikan di bawah [MIT License](LICENSE). Dikembangkan untuk **Tech League — Software Development Competition** oleh Google Developer Group on Campus IPB University (2026). Seluruh data demonstrasi menggunakan data sintetis.
