from datetime import datetime, timezone
import uuid


def gen_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def format_rupiah(value: float) -> str:
    amount = round(float(value or 0))
    return f"Rp{amount:,.0f}".replace(",", ".")
