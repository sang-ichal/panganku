# Arsitektur Sistem — AGRONOVA V2

> **Growing with Data, Harvesting with Certainty.**
> Platform Manajemen Bisnis Pertanian & Pasar Berbasis Agen AI (*Human-AI Collaboration*)

## 1. Gambaran Umum

AGRONOVA V2 menggunakan arsitektur **monorepo terpisah** antara `frontend/` (Next.js App Router + TypeScript) dan `backend/` (FastAPI + SQLAlchemy + PostgreSQL). Seluruh logika bisnis, kalkulasi finansial deterministik, validasi status *Purchase Order* (PO), eksekusi alat (*tool calling*) Agen AI, dan otorisasi *Human-in-the-Loop* dijalankan di server (*backend*).

```mermaid
flowchart LR
    subgraph Client["Frontend (Next.js + React + TS)"]
        UI["UI Premium Agritech\n(Tailwind + Recharts)"]
        TQ["TanStack Query\n+ Zustand"]
        AA["Workspace AGRONOVA AI\n(Activity & Approval UI)"]
    end

    subgraph Server["Backend (FastAPI + Python 3.12)"]
        API["REST API v1\n(JWT + RBAC)"]
        SVC["Business Services\n(Finance, Cultivation, PO, Harvest)"]
        ORCH["AI Agent Orchestrator\n(Gemini Function Calling / Local Engine)"]
        TOOLS["24 Backend Tools\n(Schema-Validated)"]
        GATE["Approval Gate\n(Human-in-the-Loop Auth)"]
        ADP["Integration Adapters\n(Weather BMKG / Market Price)"]
    end

    subgraph Data["Database & Storage"]
        DB["PostgreSQL / Supabase\n(SQLite fallback dev)"]
        EXT["Gemini API\n& Public Data Sources"]
    end

    UI --> TQ --> API
    AA --> API
    API --> SVC --> DB
    API --> ORCH
    ORCH --> TOOLS --> SVC
    ORCH --> GATE --> DB
    ORCH <--> EXT
    SVC --> ADP --> EXT
```

## 2. Alur Bisnis Inti AGRONOVA (Selaras Flowchart Tim)

```mermaid
flowchart TD
    A["Registrasi / Mulai Demo"] --> B["Input Proyek Budidaya\n& Biaya Operasional"]
    B --> C["Kalkulasi Estimasi Biaya/kg,\nHarga Jual Pasar & Keuntungan"]
    C --> D["Pengecekan Berkala\nKondisi Tanaman"]
    D -->|Berjalan Lancar| E["Menerima Purchase Order (PO)\ndari Pembeli di Marketplace"]
    D -->|Ada Hambatan/Perubahan| F["Penyesuaian Ulang Estimasi Panen,\nHarga Jual & Keuntungan"]
    F --> E
    E --> G["Atur Jadwal Tanam &\nMuncul Perkiraan Panen"]
    G --> H["Analisis AI + Deteksi Harga Pasar\n& Konfirmasi Deal / Counteroffer"]
    H -->|Tidak Deal / Ditolak| I["PO Ditolak — Kembali ke Marketplace"]
    H -->|Deal + Approval Manusia| J["Lanjut Budidaya &\nPantau Kondisi Cuaca"]
    J --> K["Catat Panen Aktual &\nKirim via Ekspedisi Instan / Kurir"]
    K --> L["Pembeli Konfirmasi Penerimaan\n& Laporan Finansial Final"]
```

## 3. Pemisahan Tanggung Jawab

| Lapisan | Tanggung Jawab Utama |
|---|---|
| `frontend/` | Antarmuka pengguna Bahasa Indonesia, validasi form (Zod + RHF), visualisasi grafik (Recharts), visualisasi eksekusi alat AI, kartu persetujuan (*approval*), state manajemen (TanStack Query + Zustand). |
| `backend/app/api/v1/` | Routing HTTP REST, validasi skema Pydantic, autentikasi JWT, *role-based access control* (`FARMER`, `BUYER`, `ADMIN`). |
| `backend/app/services/` | Logika bisnis murni: kalkulasi finansial deterministik, mesin transisi status PO, manajemen jadwal tanam, monitoring, panen, pengiriman, laporan, dan reset demo. |
| `backend/app/agents/` | Orkestrator multi-langkah AI Agent, 24 alat (*tool calling*) nyata, manajemen memori percakapan, gerbang persetujuan *human-in-the-loop*, dan pencatatan audit. |
| `backend/app/integrations/` | Pola *adapter* untuk cuaca (BMKG) dan harga pasar (PIHPS/Bapanas) dengan label sumber jujur (`LIVE`, `HISTORICAL`, atau `SAMPLE`). |
| `backend/app/models/` | 23 tabel relasional ternormalisasi dengan primary key UUID, *foreign key*, indeks, dan *ownership constraints*. |

## 4. Keamanan & Otorisasi

1. **Password Hashing**: `bcrypt` dengan *salt* unik per pengguna.
2. **JWT Authentication**: Token bertanda tangan HS256 dengan waktu kedaluwarsa terkonfigurasi.
3. **Server-Side Ownership**: Setiap kueri proyek, biaya, monitoring, PO, panen, pengiriman, dan *approval* memverifikasi kepemilikan di backend.
4. **Human-in-the-Loop Enforcement**: Agen AI **tidak pernah** mengeksekusi aksi bisnis kritis secara mandiri. Semua aksi kritis disimpan sebagai `approval_requests` dengan status `PENDING`, divalidasi ulang terhadap role, kepemilikan, dan pencegahan duplikasi eksekusi saat pengguna menekan **Setujui**.
5. **Audit Trail**: Seluruh perubahan penting dan keputusan persetujuan dicatat di `audit_logs`.
