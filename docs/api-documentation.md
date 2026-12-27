# Dokumentasi REST API — AGRONOVA V2

Base URL lokal: `http://localhost:8000/api/v1`
Dokumentasi interaktif otomatis (OpenAPI / Swagger): `http://localhost:8000/docs`

Autentikasi menggunakan header:
```http
Authorization: Bearer <JWT_TOKEN>
```

## 1. Auth & Demo Mode
| Method | Endpoint | Deskripsi |
|---|---|---|
| POST | `/auth/register` | Registrasi akun `FARMER` atau `BUYER` |
| POST | `/auth/login` | Login email & password |
| POST | `/auth/demo-login` | Login instan akun demo (`{"role": "FARMER" \| "BUYER"}`) |
| GET | `/auth/me` | Profil pengguna aktif |
| PATCH | `/auth/me` | Pembaruan profil pengguna |
| POST | `/demo/reset` | Reset dataset demo secara deterministik |

## 2. Dashboard & Lahan
| Method | Endpoint | Deskripsi |
|---|---|---|
| GET | `/dashboard/summary` | KPI agregat, tren finansial, cuaca, notifikasi, approval tertunda |
| GET | `/farms` | Daftar lahan milik petani aktif |
| POST | `/farms` | Tambah lahan baru |
| POST | `/farms/gps` | Simpan koordinat GPS lahan dan ambil cuaca BMKG terdekat |

## 3. Proyek Budidaya, Timeline & Monitoring
| Method | Endpoint | Deskripsi |
|---|---|---|
| GET | `/cultivation/projects` | Daftar proyek (filter `?status=`) |
| POST | `/cultivation/projects` | Buat proyek + generate 8 tahap jadwal tanam otomatis |
| GET | `/cultivation/projects/{id}` | Detail proyek, timeline, monitoring, estimasi panen, PO terkait |
| PATCH | `/cultivation/projects/{id}` | Ubah proyek atau tanggal tanam (rekalkulasi jadwal & panen) |
| PATCH | `/cultivation/schedules/{schedule_id}` | Perbarui status/tanggal tahap jadwal tanam |
| POST | `/cultivation/projects/{id}/monitoring` | Tambah laporan monitoring + deteksi risiko & penyesuaian estimasi |
| GET | `/cultivation/projects/{id}/weather` | Kondisi cuaca terbaru (adapter BMKG + badge sumber jujur) |

## 4. Keuangan & Simulator
| Method | Endpoint | Deskripsi |
|---|---|---|
| GET | `/finances/costs` | Daftar biaya operasional (filter `?project_id=&category=`) |
| POST | `/finances/costs` | Tambah catatan biaya operasional |
| DELETE | `/finances/costs/{id}` | Hapus catatan biaya |
| GET | `/finances/projection/{project_id}` | Kalkulasi deterministik pendapatan, laba, margin & BEP |
| POST | `/finances/simulate` | Simulasi skenario (ditandai `is_simulation: true`) |

## 5. Marketplace & Harga Pasar
| Method | Endpoint | Deskripsi |
|---|---|---|
| GET | `/market/prices` | Harga pasar beserta sumber, lokasi, timestamp & `data_type` |
| POST | `/market/monitor` | Sinkronkan feed harga live dan buat notifikasi perubahan signifikan |
| GET | `/market/offers` | Penawaran/permintaan pembelian terbuka (search, sort, filter) |

## 6. Purchase Order (PO) & Negosiasi
| Method | Endpoint | Deskripsi |
|---|---|---|
| GET | `/purchase-orders` | Daftar PO (filter `?status=`) |
| POST | `/purchase-orders` | Buat PO baru (khusus `BUYER`) |
| GET | `/purchase-orders/{id}` | Detail PO, item, riwayat negosiasi, kontrak & dampak finansial |
| POST | `/purchase-orders/{id}/negotiate` | Ajukan *counteroffer* (harga/jumlah/tanggal) |
| POST | `/purchase-orders/{id}/accept` | Terima PO (buat `transaction_agreements` + audit log) |
| POST | `/purchase-orders/{id}/reject` | Tolak PO dengan alasan |
| PATCH | `/purchase-orders/{id}/status` | Transisi status PO tervalidasi (mis. `IN_CULTIVATION`) |

## 7. Panen & Pengiriman
| Method | Endpoint | Deskripsi |
|---|---|---|
| GET | `/harvest/records` | Riwayat catatan panen |
| POST | `/harvest/records` | Catat hasil panen aktual & perbarui status proyek/PO |
| GET | `/harvest/deliveries` | Daftar pengiriman |
| POST | `/harvest/deliveries` | Siapkan pengiriman via GoSend / ekspedisi instan / kurir |
| POST | `/harvest/deliveries/{id}/tracking` | Perbarui posisi GPS (khusus petani pengirim/admin) |
| POST | `/harvest/deliveries/{id}/simulate-step` | Simulasikan checkpoint GPS ekspedisi (khusus petani pengirim/admin) |
| POST | `/harvest/deliveries/{id}/confirm` | Konfirmasi penerimaan oleh pembeli (PO → `COMPLETED`) |

## 8. Laporan & Notifikasi
| Method | Endpoint | Deskripsi |
|---|---|---|
| GET | `/reports/analytics` | Data grafik tren biaya, estimasi vs aktual, pemenuhan PO |
| POST | `/reports/generate` | Simpan snapshot laporan keuangan ke database |
| GET | `/reports/export/csv` | Unduh laporan CSV |
| GET | `/notifications` | Daftar notifikasi pengguna |
| PATCH | `/notifications/{id}/read` | Tandai notifikasi dibaca |
| POST | `/notifications/read-all` | Tandai semua dibaca |

## 9. AGRONOVA AI Agent & Human-in-the-Loop
| Method | Endpoint | Deskripsi |
|---|---|---|
| GET | `/agent/conversations` | Daftar riwayat percakapan |
| POST | `/agent/conversations` | Buat sesi baru dengan konteks proyek/PO |
| GET | `/agent/conversations/{id}` | Pesan, log eksekusi alat, dan request persetujuan |
| POST | `/agent/chat` | Kirim instruksi → jalankan orkestrasi multi-langkah & tool calling nyata |
| GET | `/agent/approvals` | Daftar *approval requests* (filter `?status=`) |
| POST | `/agent/approvals/{id}/decide` | Setujui / tolak aksi yang disiapkan AI (server-side enforcement) |
| GET | `/agent/tools` | Daftar 24 alat (*tool schema*) yang tersedia di backend |
| GET | `/health` | Status API, koneksi DB, dan mode mesin AI |
