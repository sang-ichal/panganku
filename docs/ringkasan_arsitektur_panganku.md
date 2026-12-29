# Ringkasan Arsitektur Sistem — PANGANKU

> **Growing with Data, Harvesting with Certainty.**
> Platform manajemen bisnis pertanian terintegrasi berbasis **Human-AI Collaboration** (*Web, iOS PWA, dan Android APK*) dengan orkestrasi AI Agent & gerbang persetujuan manusia (*Human-in-the-Loop*).

---

## 1. Gambaran Umum & Topologi Deployment

PANGANKU menggunakan arsitektur **Decoupled Client-Server** antara klien multi-platform (`frontend/`) dan REST API server (`backend/`), sehingga satu backend yang sama melayani **Web Browser**, **PWA iPhone (iOS Safari)**, dan **Android APK (Capacitor)** secara serentak.

```mermaid
flowchart TB
    subgraph Clients["Klien Multi-Platform (Next.js 14 Static Export)"]
        WEB["Web App & iOS PWA\n(https://panganku.educato.id)\nHostinger Web Hosting Premium"]
        APK["Android APK (Capacitor)\n(id.educato.panganku)\nWebView HTTPS + GPS"]
    end

    subgraph DNS["DNS & Routing (Hostinger)"]
        D1["panganku.educato.id → Hostinger Static (.htaccess)"]
        D2["api-panganku.educato.id → CNAME → Render"]
    end

    subgraph Backend["Backend API (Render — Docker / FastAPI)"]
        API["REST API v1\n(JWT HS256 + RBAC)"]
        SVC["Domain Services\n(Budidaya, Keuangan, PO, Panen, Ekspor)"]
        AGENT["PANGANKU AI Orchestrator\n(26 Real Backend Tools)"]
        HITL["Human-in-the-Loop Gate\n(Approval & Post-Execution Verifier)"]
    end

    subgraph Data["Database & Integrasi Eksternal"]
        DB["Supabase PostgreSQL\n(23 Tabel Relasional, IPv4 Pooler)"]
        GEMINI["Google Gemini API\n(gemini-2.0-flash / Fallback Lokal)"]
        BMKG["BMKG API Publik\n(Cuaca Real-Time ADM4 + GPS)"]
        NEWS["Google News RSS & Feed Harga Pasar"]
    end

    WEB --> D2 --> API
    APK --> D2
    API --> SVC --> DB
    API --> AGENT --> SVC
    AGENT --> HITL --> DB
    AGENT <--> GEMINI
    SVC <--> BMKG
    SVC <--> NEWS
```

---

## 2. Stack Teknologi per Lapisan

| Lapisan | Teknologi Utama | Peran & Hosting |
|---|---|---|
| **Web & iOS PWA** | Next.js 14 (`output: "export"`), React 18, TypeScript, Tailwind CSS 3, Recharts, TanStack Query, Zustand, React Hook Form + Zod | Di-host di **Hostinger Web Hosting Premium** (`https://panganku.educato.id`) lengkap dengan `manifest.webmanifest`, `sw.js`, ikon PNG iOS, safe-area notch/home-indicator, dan `.htaccess`. |
| **Mobile Android** | Capacitor (`@capacitor/core`, `@capacitor/android`) | Membungkus hasil static build `out/` menjadi APK (`id.educato.panganku`) dengan skema HTTPS dan izin GPS native. |
| **Backend API** | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PyJWT, bcrypt, httpx | Di-host via **Docker** di **Render** pada subdomain **`https://api-panganku.educato.id/api/v1`** (Swagger di `/docs`). |
| **Database** | PostgreSQL 16 (**Supabase** via Session Pooler IPv4; SQLite fallback untuk lokal/pytest) | Menyimpan **23 tabel ternormalisasi** (UUID primary key & timestamp UTC). |
| **AI & Integrasi** | Gemini 2.0 Flash (opsional) + *Deterministic Local Orchestrator*, BMKG Public API, Google News RSS, OpenStreetMap + Google Maps | Analisis bisnis berbasis angka aktual dari database (bukan halusinasi) + sumber cuaca & berita eksternal. |

---

## 3. Arsitektur Modul Fungsional

### A. Frontend (`frontend/src/`)
- **Autentikasi & Sesi**: `/login`, `/register`, dan mode demo instan (*Petani Demo* & *Pembeli Demo*) menggunakan Zustand (`auth-store.ts`) + token JWT.
- **Navigasi Berbasis Peran (`app-shell.tsx`)**:
  - **Petani (`FARMER`)**: 10 menu (Dashboard, Budidaya, Keuangan, Marketplace, Purchase Order, Panen & Kirim, Laporan, Asisten AI, Notifikasi, Pengaturan).
  - **Pembeli (`BUYER`)**: 8 menu (tanpa *Budidaya* dan *Keuangan* internal petani).
- **Antarmuka Inti**:
  - **Dashboard** (`/dashboard`) — 6 KPI real-time, grafik biaya vs pendapatan, cuaca BMKG + tombol pelacakan GPS lahan.
  - **Budidaya** (`/cultivation` & `/cultivation/detail?id=...`) — Multi-komoditas Indonesia (31 komoditas), timeline 8 tahap berurutan, monitoring kondisi tanaman, serta prosedur penanganan risiko bertahap (`CHECK` → `TREATMENT` → `RECHECK`).
  - **Keuangan** (`/finances`) — Pencatatan biaya per kategori, grafik proporsi, kalkulasi HPP/BEP/laba bersih, dan **Simulator Skenario** (*Simulasi — Belum Disimpan*).
  - **Marketplace & PO** (`/marketplace`, `/purchase-orders`) — Ticker harga pasar berlabel sumber, pencarian/filter penawaran, negosiasi *counteroffer*, kontrak transaksi, dan gerbang HITL.
  - **Panen & Pengiriman** (`/harvest`) — Pencatatan panen aktual, peta OpenStreetMap, live GPS tracking kurir, estimasi jarak & ETA, tautan rute Google Maps, dan konfirmasi penerimaan pembeli.
  - **Laporan & Analitik** (`/reports`) — Grafik & tabel terpisah sesuai peran (`FARMER` vs `BUYER`) serta ekspor **CSV, XLSX (dengan grafik), dan PDF**.
  - **PANGANKU AI** (`/ai-assistant`) — Ruang percakapan terikat konteks proyek/PO, panel **Aktivitas Eksekusi Agen** (menampilkan tool JSON asli + durasi ms), dan **Kartu Persetujuan Manusia**.

### B. Backend (`backend/app/`)
| Direktori | Tanggung Jawab |
|---|---|
| `api/v1/` | 7 router REST: `auth`, `dashboard`, `cultivation`, `finances`, `market`, `harvest`, `agent` + `/health`. |
| `services/` | Logika bisnis deterministik: `finance_service` (BEP/laba), `cultivation_service` (8 tahap & estimasi panen), `po_service` (state machine PO & agreement hash), `market_monitor` (alert perubahan harga ≥ 5%), `report_export` (generator XLSX/PDF), `audit_service`, `demo_seed`. |
| `agents/` | `orchestrator.py` (klasifikasi intent & alur multi-langkah), `tools.py` (26 backend tools), `approval.py` (server-side HITL gate & post-execution verification), `memory.py`, `prompts.py`. |
| `integrations/` | `weather.py` (BMKG ADM4 + Haversine GPS matching) & `market_prices.py` (live feed JSON + Google News RSS). |
| `models/` & `schemas/` | 23 model ORM SQLAlchemy (`entities.py`) & validasi request/response Pydantic v2 (`schemas.py`). |

---

## 4. Arsitektur PANGANKU AI & Human-in-the-Loop (HITL)

```mermaid
flowchart LR
    U["1. Permintaan Pengguna\n(Chat / Tombol Tanya AI)"] --> I["2. Intent & Context\n(Proyek / Komoditas / PO)"]
    I --> T["3. Eksekusi Backend Tools\n(Biaya, BEP, Pasar, Cuaca, Berita)"]
    T --> S["4. Sintesis Analisis\n(Gemini 2.0 Flash / Lokal Deterministik)"]
    S --> G{"Aksi Bisnis Kritis?\n(Terima/Tolak/Nego/Batal PO)"}
    G -->|Tidak| R["Jawaban + Kartu Metrik\n+ Log Eksekusi JSON"]
    G -->|Ya| P["Simpan approval_requests\n(Status: PENDING)"]
    P --> H{"Keputusan Manusia\n(Setujui / Tolak)"}
    H -->|Tolak| C["Dibatalkan — Data Aman\n(Audit Log Tercatat)"]
    H -->|Setujui| E["Validasi Role & Anti-Duplikat\n→ Eksekusi Transaksi DB\n→ Verifikasi Pasca-Eksekusi"]
```

- **Dual-Mode Engine**: Jika `GEMINI_API_KEY` aktif, Gemini menyusun narasi ramah petani berdasarkan output tool nyata (tanpa mengubah angka kalkulasi); jika kosong/offline, sistem otomatis berjalan pada *Deterministic Local Orchestrator* menggunakan 26 tool Python yang sama persis.
- **Penegakan Server-Side**: Aksi kritis tidak pernah dieksekusi otomatis oleh AI. Endpoint `POST /api/v1/agent/approvals/{id}/decide` memverifikasi kepemilikan pengguna, mencegah eksekusi ganda (`409 Conflict`), mencatat `audit_logs`, dan mengembalikan `verification_result`.

---

## 5. Struktur Database (23 Tabel Relasional)

| Kelompok Domain | Tabel |
|---|---|
| **Pengguna & Lahan (4)** | `users`, `farmer_profiles`, `buyer_profiles`, `farms` |
| **Budidaya & Monitoring (4)** | `cultivation_projects`, `planting_schedules`, `crop_monitoring_records`, `harvest_estimates` |
| **Keuangan & Laporan (2)** | `operational_costs`, `financial_reports` |
| **Pasar & Purchase Order (5)** | `market_price_records`, `purchase_orders`, `purchase_order_items`, `negotiations`, `transaction_agreements` |
| **Panen & Logistik (2)** | `harvest_records`, `delivery_records` |
| **AI Agent, Notifikasi & Audit (6)** | `agent_conversations`, `agent_messages`, `agent_execution_logs`, `approval_requests`, `notifications`, `audit_logs` |

---

## 6. Prinsip Keamanan & Reliabilitas

1. **Autentikasi & Otorisasi**: Hashing password `bcrypt`, JWT HS256, dan *Role-Based Access Control* (`FARMER` tidak bisa konfirmasi penerimaan pembeli; `BUYER` tidak bisa mengakses biaya operasional/lahan petani, memperbarui GPS kurir, atau menyetujui PO sendiri).
2. **Integritas Alur Bisnis**: Validasi urutan 8 tahap budidaya, validasi urutan penanganan risiko (`CHECK` → `TREATMENT` → `RECHECK`), validasi transisi status PO, dan perlindungan anti-duplikasi approval (`409`).
3. **Transparansi Data**: Setiap sumber cuaca, harga pasar, dan simulasi keuangan diberi label jujur (`LIVE`, `HISTORICAL`, `SAMPLE`, atau *Simulasi — Belum Disimpan*).
4. **Pengujian Otomatis**: 16 *automated backend tests* (`pytest`) memverifikasi autentikasi, RBAC, kalkulasi finansial, HITL, monitoring risiko, integrasi pasar, dan ekspor XLSX/PDF.
