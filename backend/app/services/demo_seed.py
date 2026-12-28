"""Deterministic demo dataset seeding & reset for competition judges."""
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.core.constants import (
    DEMO_BUYER_EMAIL,
    DEMO_BUYER_PASSWORD,
    DEMO_FARMER_EMAIL,
    DEMO_FARMER_PASSWORD,
    ROLE_BUYER,
    ROLE_FARMER,
)
from app.core.security import hash_password
from app.models.entities import (
    AgentConversation,
    ApprovalRequest,
    AuditLog,
    BuyerProfile,
    CropMonitoringRecord,
    CultivationProject,
    DeliveryRecord,
    Farm,
    FarmerProfile,
    FinancialReport,
    HarvestRecord,
    MarketPriceRecord,
    Negotiation,
    Notification,
    OperationalCost,
    PurchaseOrder,
    PurchaseOrderItem,
    TransactionAgreement,
    User,
)
from app.services.cultivation_service import generate_planting_schedules, record_harvest_estimate
from app.utils.formatters import utc_now


def seed_market_prices(db: Session, reset_sample: bool = False) -> None:
    if reset_sample:
        db.query(MarketPriceRecord).filter(MarketPriceRecord.data_type.in_(["SAMPLE", "HISTORICAL"])).delete()
        db.flush()
    elif db.query(MarketPriceRecord).count() > 0:
        return

    now = utc_now()
    entries = [
        ("Cabai Merah Keriting", "Lado F1", "Pasar Induk Kramat Jati, Jakarta", 26500, 4.2, "SAMPLE"),
        ("Cabai Merah Keriting", "Lado F1", "Pasar Bogor Tengah, Jawa Barat", 25800, 2.8, "SAMPLE"),
        ("Cabai Rawit Merah", "Ori 212", "Pasar Induk Kramat Jati, Jakarta", 38000, 6.1, "SAMPLE"),
        ("Cabai Merah Besar", "Gada F1", "Pasar Induk Kramat Jati, Jakarta", 24000, -1.8, "SAMPLE"),
        ("Padi (Beras IR64)", "IR64", "Pasar Induk Beras Cipinang, Jakarta", 13500, 1.9, "SAMPLE"),
        ("Padi (Ciherang)", "Ciherang", "Karawang, Jawa Barat", 14200, 2.4, "SAMPLE"),
        ("Kangkung", "Darat Unggul", "Pasar Bogor Tengah, Jawa Barat", 8500, 0.8, "SAMPLE"),
        ("Wortel", "Brastagi", "Pasar Induk Caringin, Bandung", 14000, 3.1, "SAMPLE"),
        ("Bayam Hijau", "Maestro", "Pasar Induk Kramat Jati, Jakarta", 9000, 1.2, "SAMPLE"),
        ("Tomat", "Servo F1", "Pasar Induk Kramat Jati, Jakarta", 12500, -2.1, "SAMPLE"),
        ("Bawang Merah", "Bima Brebes", "Pasar Induk Kramat Jati, Jakarta", 32000, 5.4, "SAMPLE"),
        ("Kentang", "Granola", "Pasar Induk Caringin, Bandung", 16500, 1.7, "SAMPLE"),
        ("Sawi Hijau (Caisim)", "Shinta", "Pasar Bogor Tengah, Jawa Barat", 9500, 0.5, "SAMPLE"),
        ("Terong Ungu", "Yuvita F1", "Pasar Induk Kramat Jati, Jakarta", 11000, 2.0, "SAMPLE"),
        ("Kacang Panjang", "Kanton Tavi", "Pasar Bogor Tengah, Jawa Barat", 12000, 1.1, "SAMPLE"),
        ("Jagung Manis", "Bonanza F1", "Pasar Induk Caringin, Bandung", 9500, 1.5, "SAMPLE"),
    ]
    for commodity, variety, location, price, trend, dtype in entries:
        db.add(
            MarketPriceRecord(
                commodity=commodity,
                variety=variety,
                location=location,
                price_per_kg=price,
                trend_pct=trend,
                source="Referensi Pasar Demo PANGANKU (Data Contoh)",
                data_type=dtype,
                recorded_at=now,
            )
        )

    # Historical 6-week series for Cabai Merah Keriting (for trend charts)
    hist_prices = [23200, 23800, 24400, 24100, 25300, 26500]
    for weeks_ago, price in zip([6, 5, 4, 3, 2, 1], hist_prices):
        db.add(
            MarketPriceRecord(
                commodity="Cabai Merah Keriting",
                variety="Lado F1",
                location="Pasar Induk Kramat Jati, Jakarta",
                price_per_kg=price,
                trend_pct=2.1,
                source="Histori Simulasi Pasar PANGANKU (Data Contoh)",
                data_type="HISTORICAL",
                recorded_at=now - timedelta(weeks=weeks_ago),
            )
        )
    db.flush()


def seed_demo_data(db: Session, force_reset: bool = False) -> dict:
    """Create or deterministically reset the isolated competition demo dataset."""
    # Safely migrate legacy demo branding in existing databases without duplicating PO numbers
    if not force_reset:
        legacy_farmer = db.query(User).filter(User.email == "demo.petani@agronova.id").first()
        if legacy_farmer and not db.query(User).filter(User.email == DEMO_FARMER_EMAIL).first():
            legacy_farmer.email = DEMO_FARMER_EMAIL
        legacy_buyer = db.query(User).filter(User.email == "demo.pembeli@agronova.id").first()
        if legacy_buyer and not db.query(User).filter(User.email == DEMO_BUYER_EMAIL).first():
            legacy_buyer.email = DEMO_BUYER_EMAIL
        for record in db.query(MarketPriceRecord).filter(MarketPriceRecord.source.ilike("%agronova%")).all():
            record.source = record.source.replace("AGRONOVA", "PANGANKU").replace("Agronova", "PANGANKU")
        for notif in db.query(Notification).filter(Notification.message.ilike("%agronova%")).all():
            notif.message = notif.message.replace("AGRONOVA", "PANGANKU").replace("Agronova", "PANGANKU")
        db.flush()

    existing_farmer = db.query(User).filter(User.email == DEMO_FARMER_EMAIL).first()
    existing_buyer = db.query(User).filter(User.email == DEMO_BUYER_EMAIL).first()

    if existing_farmer and existing_buyer and not force_reset:
        seed_market_prices(db, reset_sample=False)
        db.commit()
        return {"status": "already_seeded", "farmer_email": DEMO_FARMER_EMAIL, "buyer_email": DEMO_BUYER_EMAIL}

    if force_reset:
        demo_users = db.query(User).filter(User.is_demo.is_(True)).all()
        demo_ids = [u.id for u in demo_users]
        if demo_ids:
            db.query(AuditLog).filter(AuditLog.user_id.in_(demo_ids)).delete(synchronize_session=False)
            db.query(ApprovalRequest).filter(ApprovalRequest.user_id.in_(demo_ids)).delete(synchronize_session=False)
            db.query(AgentConversation).filter(AgentConversation.user_id.in_(demo_ids)).delete(synchronize_session=False)
            db.query(Notification).filter(Notification.user_id.in_(demo_ids)).delete(synchronize_session=False)
            db.query(FinancialReport).filter(FinancialReport.farmer_id.in_(demo_ids)).delete(synchronize_session=False)
            db.query(DeliveryRecord).filter(
                (DeliveryRecord.farmer_id.in_(demo_ids)) | (DeliveryRecord.buyer_id.in_(demo_ids))
            ).delete(synchronize_session=False)
            db.query(HarvestRecord).filter(HarvestRecord.farmer_id.in_(demo_ids)).delete(synchronize_session=False)
            db.query(TransactionAgreement).filter(
                (TransactionAgreement.farmer_id.in_(demo_ids)) | (TransactionAgreement.buyer_id.in_(demo_ids))
            ).delete(synchronize_session=False)
        db.query(PurchaseOrder).filter(PurchaseOrder.is_demo.is_(True)).delete(synchronize_session=False)
        db.query(CultivationProject).filter(CultivationProject.is_demo.is_(True)).delete(synchronize_session=False)
        db.query(Farm).filter(Farm.is_demo.is_(True)).delete(synchronize_session=False)
        if demo_ids:
            db.query(User).filter(User.id.in_(demo_ids)).delete(synchronize_session=False)
        db.flush()

    seed_market_prices(db, reset_sample=force_reset)

    farmer = User(
        email=DEMO_FARMER_EMAIL,
        password_hash=hash_password(DEMO_FARMER_PASSWORD),
        full_name="Budi Santoso",
        role=ROLE_FARMER,
        phone="0812-8890-1201",
        is_demo=True,
    )
    buyer = User(
        email=DEMO_BUYER_EMAIL,
        password_hash=hash_password(DEMO_BUYER_PASSWORD),
        full_name="Rina Wijaya",
        role=ROLE_BUYER,
        phone="0813-7745-8820",
        is_demo=True,
    )
    db.add_all([farmer, buyer])
    db.flush()

    db.add(
        FarmerProfile(
            user_id=farmer.id,
            farm_group_name="Kelompok Tani Harapan Subur",
            province="Jawa Barat",
            city="Bogor",
            district="Dramaga",
            experience_years=7,
            bio="Petani hortikultura fokus komoditas cabai merah keriting dan cabai rawit berkualitas pasar modern.",
        )
    )
    db.add(
        BuyerProfile(
            user_id=buyer.id,
            company_name="PT Segar Nusantara Distribution",
            business_type="Distributor Sayur & Pasar Modern",
            province="DKI Jakarta",
            city="Jakarta Timur",
            address="Kompleks Pasar Induk Kramat Jati Blok C No. 14",
            verified_status=True,
        )
    )

    farm_a = Farm(
        farmer_id=farmer.id,
        name="Lahan Dramaga Blok A",
        location_label="Dramaga, Kab. Bogor, Jawa Barat",
        province="Jawa Barat",
        city="Bogor",
        area_hectares=0.80,
        soil_type="Latosol Subur",
        irrigation_type="Irigasi Tetes & Mulsa Plastik",
        latitude=-6.5579,
        longitude=106.7263,
        is_demo=True,
    )
    farm_b = Farm(
        farmer_id=farmer.id,
        name="Lahan Ciampea Blok B",
        location_label="Ciampea, Kab. Bogor, Jawa Barat",
        province="Jawa Barat",
        city="Bogor",
        area_hectares=0.45,
        soil_type="Andosol Gembur",
        irrigation_type="Irigasi Sprinkler",
        latitude=-6.5521,
        longitude=106.6974,
        is_demo=True,
    )
    db.add_all([farm_a, farm_b])
    db.flush()

    today = date.today()

    # Project 1 — Flagship demo project: 500 kg yield, Rp10.500.000 cost => Rp21.000/kg BEP
    # At PO-2026-004 Rp25.000/kg => Revenue Rp12.500.000, Profit Rp2.000.000 (16% margin)
    project_melati = CultivationProject(
        farmer_id=farmer.id,
        farm_id=farm_a.id,
        name="Cabai Merah Keriting — Blok Melati",
        commodity="Cabai Merah Keriting",
        variety="Lado F1",
        area_hectares=0.80,
        planting_date=today - timedelta(days=45),
        estimated_yield_kg=500.0,
        target_price_per_kg=25000.0,
        status="FLOWERING",
        progress_percent=58,
        notes="Proyek utama musim tanam berjalan untuk memenuhi kontrak distributor Jakarta Timur.",
        is_demo=True,
    )
    # Project 2 — Active rawit project
    project_kenanga = CultivationProject(
        farmer_id=farmer.id,
        farm_id=farm_b.id,
        name="Cabai Rawit Merah — Blok Kenanga",
        commodity="Cabai Rawit Merah",
        variety="Ori 212",
        area_hectares=0.45,
        planting_date=today - timedelta(days=62),
        estimated_yield_kg=350.0,
        target_price_per_kg=35000.0,
        status="NEAR_HARVEST",
        progress_percent=82,
        notes="Menjelang panen perdana, kebutuhan pengemasan keranjang berventilasi.",
        is_demo=True,
    )
    # Project 3 — Completed historical project
    project_archive = CultivationProject(
        farmer_id=farmer.id,
        farm_id=farm_a.id,
        name="Cabai Merah Besar — Musim Lalu",
        commodity="Cabai Merah Besar",
        variety="Gada F1",
        area_hectares=0.50,
        planting_date=today - timedelta(days=180),
        estimated_harvest_date=today - timedelta(days=90),
        actual_harvest_date=today - timedelta(days=86),
        estimated_yield_kg=450.0,
        actual_yield_kg=480.0,
        target_price_per_kg=24500.0,
        status="COMPLETED",
        progress_percent=100,
        notes="Panen melebihi target awal sebesar 30 kg dengan tingkat sortasi rendah.",
        is_demo=True,
    )
    db.add_all([project_melati, project_kenanga, project_archive])
    db.flush()

    generate_planting_schedules(db, project_melati, project_melati.planting_date)
    generate_planting_schedules(db, project_kenanga, project_kenanga.planting_date)
    generate_planting_schedules(db, project_archive, project_archive.planting_date)
    project_archive.status = "COMPLETED"
    project_archive.progress_percent = 100
    project_kenanga.status = "NEAR_HARVEST"
    project_kenanga.progress_percent = 82
    project_melati.status = "FLOWERING"
    project_melati.progress_percent = 58

    # Operational costs for Blok Melati (TOTAL = Rp10.500.000 => Rp21.000/kg for 500 kg)
    melati_costs = [
        ("SEEDS", "Bibit Cabai Merah Keriting Lado F1 (2.500 batang)", 1350000, today - timedelta(days=48)),
        ("LAND_PREP", "Pengolahan lahan, kapur dolomit & mulsa plastik", 1900000, today - timedelta(days=52)),
        ("FERTILIZERS", "Pupuk dasar NPK & pupuk susulan hayati", 2450000, today - timedelta(days=34)),
        ("LABOR", "Tenaga kerja tanam, pemasangan ajir & perawatan", 2600000, today - timedelta(days=20)),
        ("IRRIGATION", "Irigasi tetes, pompa & listrik pertanian", 850000, today - timedelta(days=15)),
        ("PESTICIDES", "Perawatan pencegahan hama ramah lingkungan", 750000, today - timedelta(days=10)),
        ("TRANSPORTATION", "Estimasi logistik panen & pengemasan awal", 600000, today - timedelta(days=4)),
    ]
    for cat, desc, amt, exp_date in melati_costs:
        db.add(
            OperationalCost(
                project_id=project_melati.id,
                farmer_id=farmer.id,
                category=cat,
                description=desc,
                amount=amt,
                expense_date=exp_date,
                notes="Catatan biaya operasional terverifikasi (data demo).",
            )
        )

    # Operational costs for Blok Kenanga (TOTAL = Rp8.400.000 => Rp24.000/kg for 350 kg)
    kenanga_costs = [
        ("SEEDS", "Bibit Cabai Rawit Ori 212", 1100000, today - timedelta(days=64)),
        ("LAND_PREP", "Persiapan bedengan Blok Kenanga", 1450000, today - timedelta(days=66)),
        ("FERTILIZERS", "Pupuk organik & NPK fase generatif", 2250000, today - timedelta(days=40)),
        ("LABOR", "Tenaga kerja tanam & pemeliharaan", 2400000, today - timedelta(days=22)),
        ("IRRIGATION", "Pengairan sprinkler rutin", 650000, today - timedelta(days=14)),
        ("TRANSPORTATION", "Persiapan keranjang & pengantaran", 550000, today - timedelta(days=5)),
    ]
    for cat, desc, amt, exp_date in kenanga_costs:
        db.add(
            OperationalCost(
                project_id=project_kenanga.id,
                farmer_id=farmer.id,
                category=cat,
                description=desc,
                amount=amt,
                expense_date=exp_date,
            )
        )

    # Historical costs for Musim Lalu (TOTAL = Rp8.800.000)
    archive_costs = [
        ("SEEDS", "Bibit Cabai Merah Besar Gada F1", 1200000, today - timedelta(days=182)),
        ("FERTILIZERS", "Paket pupuk lengkap musim lalu", 2600000, today - timedelta(days=145)),
        ("LABOR", "Tenaga kerja tanam hingga panen", 3200000, today - timedelta(days=110)),
        ("IRRIGATION", "Biaya irigasi & perawatan", 950000, today - timedelta(days=100)),
        ("TRANSPORTATION", "Pengiriman ke pasar induk", 850000, today - timedelta(days=86)),
    ]
    for cat, desc, amt, exp_date in archive_costs:
        db.add(
            OperationalCost(
                project_id=project_archive.id,
                farmer_id=farmer.id,
                category=cat,
                description=desc,
                amount=amt,
                expense_date=exp_date,
            )
        )

    # Crop monitoring records
    db.add_all(
        [
            CropMonitoringRecord(
                project_id=project_melati.id,
                farmer_id=farmer.id,
                recorded_date=today - timedelta(days=18),
                growth_stage="Vegetatif",
                plant_condition="NORMAL",
                weather_condition="Cerah Berawan",
                temperature_c=28.4,
                humidity_pct=70,
                notes="Tinggi tanaman seragam 42–48 cm, batang kokoh dan daun hijau segar.",
                recommended_action="Lanjutkan pemupukan susulan NPK sesuai jadwal.",
                yield_impact_pct=0.0,
            ),
            CropMonitoringRecord(
                project_id=project_melati.id,
                farmer_id=farmer.id,
                recorded_date=today - timedelta(days=3),
                growth_stage="Pembungaan",
                plant_condition="NEEDS_ATTENTION",
                weather_condition="Hujan Ringan Sore",
                temperature_c=26.9,
                humidity_pct=82,
                pest_or_disease="Kelembapan tinggi & gejala ringan kutu daun pada 4% tanaman",
                notes="Perlu pemantauan ekstra di sisi barat lahan karena drainase agak melambat.",
                recommended_action="Bersihkan saluran air dan cek kembali kondisi daun dalam 3 hari.",
                yield_impact_pct=-3.0,
            ),
            CropMonitoringRecord(
                project_id=project_kenanga.id,
                farmer_id=farmer.id,
                recorded_date=today - timedelta(days=2),
                growth_stage="Pembuahan",
                plant_condition="NORMAL",
                weather_condition="Cerah",
                temperature_c=29.1,
                humidity_pct=68,
                notes="Buah mulai memerah merata sekitar 35%, siap petik tahap pertama minggu depan.",
                recommended_action="Siapkan keranjang panen dan jadwal pengiriman ke pembeli.",
                yield_impact_pct=0.0,
            ),
        ]
    )

    db.flush()
    record_harvest_estimate(
        db,
        project_melati,
        estimated_yield_kg=500.0,
        estimated_date=project_melati.estimated_harvest_date,
        confidence_level="TINGGI",
        recommended_price_per_kg=25000.0,
        reason="Estimasi awal musim tanam berdasarkan populasi 2.500 batang.",
        created_by="SYSTEM",
    )

    # Purchase Orders
    po_flagship = PurchaseOrder(
        po_number="PO-2026-004",
        buyer_id=buyer.id,
        farmer_id=farmer.id,
        project_id=project_melati.id,
        commodity="Cabai Merah Keriting",
        variety="Lado F1",
        quantity_kg=500.0,
        offered_price_per_kg=25000.0,
        total_value=12500000.0,
        quality_spec="Grade A segar, panjang 12–15 cm, warna merah merata, sortasi maksimal 3%",
        delivery_location="Pasar Induk Kramat Jati Blok C, Jakarta Timur",
        delivery_method="GoSend Box / Ekspedisi Instan Agro",
        expected_delivery_date=today + timedelta(days=34),
        offer_expires_at=today + timedelta(days=7),
        status="OFFERED",
        is_demo=True,
        notes="Kebutuhan pasokan rutin awal bulan. Terbuka untuk analisis harga dan negosiasi jadwal.",
    )
    po_negotiating = PurchaseOrder(
        po_number="PO-2026-003",
        buyer_id=buyer.id,
        farmer_id=farmer.id,
        project_id=project_melati.id,
        commodity="Cabai Merah Keriting",
        variety="Lado F1",
        quantity_kg=300.0,
        offered_price_per_kg=24200.0,
        agreed_price_per_kg=25500.0,
        total_value=7650000.0,
        quality_spec="Grade A/B campuran pasar tradisional",
        delivery_location="Pasar Bogor Tengah, Jawa Barat",
        delivery_method="Kurir Pikap Lokal",
        expected_delivery_date=today + timedelta(days=40),
        offer_expires_at=today + timedelta(days=10),
        status="NEGOTIATING",
        is_demo=True,
        notes="Petani mengajukan harga Rp25.500/kg agar sejalan dengan harga pasar Bogor.",
    )
    po_rawit = PurchaseOrder(
        po_number="PO-2026-002",
        buyer_id=buyer.id,
        farmer_id=farmer.id,
        project_id=project_kenanga.id,
        commodity="Cabai Rawit Merah",
        variety="Ori 212",
        quantity_kg=300.0,
        offered_price_per_kg=34500.0,
        agreed_price_per_kg=35000.0,
        total_value=10500000.0,
        quality_spec="Pedas segar Grade A, bebas tangkai busuk",
        delivery_location="Gudang Segar Nusantara, Depok",
        delivery_method="GoSend / Ekspedisi Instan Agro",
        expected_delivery_date=today + timedelta(days=9),
        status="READY_FOR_HARVEST",
        is_demo=True,
        notes="Proyek Blok Kenanga siap panen tahap pertama.",
    )
    po_done = PurchaseOrder(
        po_number="PO-2026-001",
        buyer_id=buyer.id,
        farmer_id=farmer.id,
        project_id=project_archive.id,
        commodity="Cabai Merah Besar",
        variety="Gada F1",
        quantity_kg=450.0,
        offered_price_per_kg=24500.0,
        agreed_price_per_kg=24500.0,
        total_value=11025000.0,
        quality_spec="Grade A restoran & katering",
        delivery_location="Gudang Segar Nusantara, Jakarta Timur",
        delivery_method="Ekspedisi Instan Berpendingin",
        expected_delivery_date=today - timedelta(days=84),
        status="COMPLETED",
        is_demo=True,
        notes="Pengiriman selesai tepat waktu dan diterima dalam kondisi baik.",
    )
    db.add_all([po_flagship, po_negotiating, po_rawit, po_done])
    db.flush()

    for po in [po_flagship, po_negotiating, po_rawit, po_done]:
        price = po.agreed_price_per_kg or po.offered_price_per_kg
        db.add(
            PurchaseOrderItem(
                purchase_order_id=po.id,
                commodity=po.commodity,
                variety=po.variety,
                grade="Grade A",
                quantity_kg=po.quantity_kg,
                unit_price=price,
                subtotal=round(price * po.quantity_kg, 2),
            )
        )

    db.add(
        Negotiation(
            purchase_order_id=po_negotiating.id,
            sender_id=buyer.id,
            sender_role=ROLE_BUYER,
            proposed_price_per_kg=24200.0,
            proposed_quantity_kg=300.0,
            proposed_delivery_date=po_negotiating.expected_delivery_date,
            message="Mohon pertimbangkan penawaran awal Rp24.200/kg untuk pengiriman ke Pasar Bogor.",
            status="PENDING",
        )
    )
    db.add(
        Negotiation(
            purchase_order_id=po_negotiating.id,
            sender_id=farmer.id,
            sender_role=ROLE_FARMER,
            proposed_price_per_kg=25500.0,
            proposed_quantity_kg=300.0,
            proposed_delivery_date=po_negotiating.expected_delivery_date,
            message="Kami ajukan harga Rp25.500/kg melihat tren kenaikan pasar Bogor dan mutu Grade A.",
            status="COUNTERED",
        )
    )

    db.add(
        TransactionAgreement(
            purchase_order_id=po_done.id,
            farmer_id=farmer.id,
            buyer_id=buyer.id,
            agreed_price_per_kg=24500.0,
            agreed_quantity_kg=450.0,
            total_amount=11025000.0,
            quality_terms=po_done.quality_spec,
            delivery_terms=f"{po_done.delivery_method} ke {po_done.delivery_location}",
            agreement_hash="PGK-2026-DEMO01DONE",
        )
    )

    harvest_done = HarvestRecord(
        project_id=project_archive.id,
        purchase_order_id=po_done.id,
        farmer_id=farmer.id,
        harvest_date=today - timedelta(days=86),
        actual_quantity_kg=480.0,
        quality_grade="Grade A",
        rejected_quantity_kg=12.0,
        notes="Hasil panen melebihi target awal 30 kg.",
    )
    db.add(harvest_done)
    db.flush()

    db.add(
        DeliveryRecord(
            harvest_record_id=harvest_done.id,
            purchase_order_id=po_done.id,
            farmer_id=farmer.id,
            buyer_id=buyer.id,
            courier_provider="Ekspedisi Instan AgroBox",
            tracking_code="PGK-20260918-01",
            dispatch_date=today - timedelta(days=85),
            estimated_arrival=today - timedelta(days=84),
            actual_arrival=today - timedelta(days=84),
            status="CONFIRMED",
            farmer_notes="Dikemas dalam 16 keranjang ventilasi.",
            buyer_confirmation_notes="Barang diterima lengkap, warna segar sesuai spesifikasi.",
            confirmed_at=utc_now() - timedelta(days=84),
        )
    )

    db.add(
        FinancialReport(
            farmer_id=farmer.id,
            project_id=project_archive.id,
            report_type="FINAL_HARVEST",
            period_label="Musim Tanam Lalu 2026",
            total_costs=8800000.0,
            gross_revenue=11760000.0,
            net_profit=2960000.0,
            profit_margin_pct=25.17,
            break_even_price=18333.33,
            harvest_quantity_kg=480.0,
            summary_json={"commodity": "Cabai Merah Besar", "po_number": "PO-2026-001"},
        )
    )

    db.add_all(
        [
            Notification(
                user_id=farmer.id,
                title="Penawaran Baru: PO-2026-004 (500 kg)",
                message="PT Segar Nusantara menawarkan Rp25.000/kg untuk Cabai Merah Keriting. Analisis keuntungan dengan PANGANKU AI sebelum menyetujui.",
                category="PURCHASE_ORDER",
                severity="INFO",
                link_url="/purchase-orders",
            ),
            Notification(
                user_id=farmer.id,
                title="Perhatian Monitoring: Blok Melati",
                message="Kelembapan tercatat 82% saat hujan sore. Periksa drainase bedengan untuk menjaga estimasi panen.",
                category="MONITORING",
                severity="WARNING",
                link_url=f"/cultivation/{project_melati.id}",
            ),
            Notification(
                user_id=buyer.id,
                title="PO-2026-002 Siap Panen",
                message="Cabai Rawit Merah di Lahan Ciampea Blok Kenanga memasuki tahap siap panen.",
                category="HARVEST",
                severity="SUCCESS",
                link_url="/harvest",
            ),
        ]
    )

    db.commit()
    return {
        "status": "reset" if force_reset else "seeded",
        "farmer_email": DEMO_FARMER_EMAIL,
        "buyer_email": DEMO_BUYER_EMAIL,
        "flagship_po": "PO-2026-004",
        "flagship_project": project_melati.name,
    }
