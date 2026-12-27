"""Domain constants, Indonesian commodities, and labels for AGRONOVA V2."""

ROLE_FARMER = "FARMER"
ROLE_BUYER = "BUYER"
ROLE_ADMIN = "ADMIN"

CULTIVATION_STAGES = [
    ("Perencanaan", 7),
    ("Persiapan Lahan", 14),
    ("Penanaman", 7),
    ("Vegetatif", 28),
    ("Pembungaan", 21),
    ("Pembuahan", 21),
    ("Panen", 14),
    ("Pengiriman", 3),
]

INDONESIAN_COMMODITIES = [
    {"name": "Cabai Merah Keriting", "category": "Hortikultura", "default_variety": "Lado F1", "default_price": 26500, "duration_days": 85},
    {"name": "Cabai Rawit Merah", "category": "Hortikultura", "default_variety": "Ori 212", "default_price": 38000, "duration_days": 90},
    {"name": "Cabai Merah Besar", "category": "Hortikultura", "default_variety": "Gada F1", "default_price": 24000, "duration_days": 85},
    {"name": "Padi (Beras IR64)", "category": "Pangan Pokok", "default_variety": "IR64", "default_price": 13500, "duration_days": 115},
    {"name": "Padi (Ciherang)", "category": "Pangan Pokok", "default_variety": "Ciherang", "default_price": 14200, "duration_days": 120},
    {"name": "Padi (Inpari 32)", "category": "Pangan Pokok", "default_variety": "Inpari 32", "default_price": 14000, "duration_days": 115},
    {"name": "Padi (Mekongga)", "category": "Pangan Pokok", "default_variety": "Mekongga", "default_price": 13800, "duration_days": 116},
    {"name": "Kangkung", "category": "Sayuran Daun", "default_variety": "Darat Unggul", "default_price": 8500, "duration_days": 28},
    {"name": "Wortel", "category": "Sayuran Umbi", "default_variety": "Brastagi", "default_price": 14000, "duration_days": 95},
    {"name": "Bayam Hijau", "category": "Sayuran Daun", "default_variety": "Maestro", "default_price": 9000, "duration_days": 25},
    {"name": "Pakcoy", "category": "Sayuran Daun", "default_variety": "Nauli F1", "default_price": 12000, "duration_days": 35},
    {"name": "Selada", "category": "Sayuran Daun", "default_variety": "Grand Rapids", "default_price": 16000, "duration_days": 45},
    {"name": "Tomat", "category": "Hortikultura", "default_variety": "Servo F1", "default_price": 12500, "duration_days": 70},
    {"name": "Bawang Merah", "category": "Bumbu & Umbi", "default_variety": "Bima Brebes", "default_price": 32000, "duration_days": 65},
    {"name": "Bawang Putih", "category": "Bumbu & Umbi", "default_variety": "Lumbu Hijau", "default_price": 36000, "duration_days": 110},
    {"name": "Kentang", "category": "Sayuran Umbi", "default_variety": "Granola", "default_price": 16500, "duration_days": 100},
    {"name": "Sawi Hijau (Caisim)", "category": "Sayuran Daun", "default_variety": "Shinta", "default_price": 9500, "duration_days": 30},
    {"name": "Terong Ungu", "category": "Hortikultura", "default_variety": "Yuvita F1", "default_price": 11000, "duration_days": 65},
    {"name": "Mentimun", "category": "Hortikultura", "default_variety": "Bandana F1", "default_price": 9000, "duration_days": 45},
    {"name": "Kacang Panjang", "category": "Sayuran Polong", "default_variety": "Kanton Tavi", "default_price": 12000, "duration_days": 55},
    {"name": "Buncis", "category": "Sayuran Polong", "default_variety": "Maxipro", "default_price": 15000, "duration_days": 55},
    {"name": "Kubis (Kol)", "category": "Sayuran Daun", "default_variety": "Green Coronet", "default_price": 10500, "duration_days": 85},
    {"name": "Brokoli", "category": "Sayuran Bunga", "default_variety": "Green Magic", "default_price": 22000, "duration_days": 75},
    {"name": "Kembang Kol", "category": "Sayuran Bunga", "default_variety": "Snow White", "default_price": 18000, "duration_days": 70},
    {"name": "Labu Siam", "category": "Sayuran Buah", "default_variety": "Lokal", "default_price": 8000, "duration_days": 90},
    {"name": "Pare", "category": "Sayuran Buah", "default_variety": "Large Green", "default_price": 12000, "duration_days": 55},
    {"name": "Oyong (Gambas)", "category": "Sayuran Buah", "default_variety": "Anggun", "default_price": 10000, "duration_days": 50},
    {"name": "Daun Bawang", "category": "Sayuran Daun", "default_variety": "Lokal", "default_price": 18000, "duration_days": 70},
    {"name": "Seledri", "category": "Sayuran Daun", "default_variety": "Amigo", "default_price": 25000, "duration_days": 90},
    {"name": "Ubi Jalar", "category": "Sayuran Umbi", "default_variety": "Beta-1", "default_price": 9000, "duration_days": 110},
    {"name": "Jagung Manis", "category": "Pangan Pokok", "default_variety": "Bonanza F1", "default_price": 9500, "duration_days": 75},
]

COST_CATEGORIES = {
    "SEEDS": "Benih & Bibit",
    "FERTILIZERS": "Pupuk & Nutrisi",
    "LABOR": "Tenaga Kerja",
    "IRRIGATION": "Irigasi & Air",
    "LAND_PREP": "Pengolahan Lahan",
    "PESTICIDES": "Pestisida & Pengendalian Hama",
    "TRANSPORTATION": "Transportasi & Logistik",
    "OTHER": "Biaya Lainnya",
}

PROJECT_STATUS_LABELS = {
    "PLANNING": "Perencanaan",
    "LAND_PREP": "Persiapan Lahan",
    "PLANTING": "Penanaman",
    "VEGETATIVE": "Vegetatif",
    "FLOWERING": "Pembungaan",
    "FRUITING": "Pembuahan",
    "NEAR_HARVEST": "Menjelang Panen",
    "HARVESTED": "Sudah Panen",
    "COMPLETED": "Selesai",
    "ISSUE_DETECTED": "Perlu Perhatian",
}

PO_STATUS_LABELS = {
    "OFFERED": "Ditawarkan",
    "NEGOTIATING": "Negosiasi",
    "ACCEPTED": "Disepakati",
    "IN_CULTIVATION": "Dalam Budidaya",
    "READY_FOR_HARVEST": "Siap Panen",
    "IN_DELIVERY": "Dalam Pengiriman",
    "COMPLETED": "Selesai",
    "REJECTED": "Ditolak",
    "CANCELLED": "Dibatalkan",
}

PO_ALLOWED_TRANSITIONS = {
    "OFFERED": {"NEGOTIATING", "ACCEPTED", "REJECTED", "CANCELLED"},
    "NEGOTIATING": {"NEGOTIATING", "ACCEPTED", "REJECTED", "CANCELLED"},
    "ACCEPTED": {"IN_CULTIVATION", "READY_FOR_HARVEST", "CANCELLED"},
    "IN_CULTIVATION": {"READY_FOR_HARVEST", "IN_DELIVERY", "CANCELLED"},
    "READY_FOR_HARVEST": {"IN_DELIVERY", "COMPLETED", "CANCELLED"},
    "IN_DELIVERY": {"COMPLETED"},
    "COMPLETED": set(),
    "REJECTED": set(),
    "CANCELLED": set(),
}

DEMO_FARMER_EMAIL = "demo.petani@agronova.id"
DEMO_FARMER_PASSWORD = "DemoPetani2026!"
DEMO_BUYER_EMAIL = "demo.pembeli@agronova.id"
DEMO_BUYER_PASSWORD = "DemoPembeli2026!"
