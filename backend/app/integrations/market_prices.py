import math
import xml.etree.ElementTree as ET
from urllib.parse import quote_plus
from typing import Any
import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import MarketPriceRecord
from app.utils.formatters import utc_now

settings = get_settings()


class MarketFeedError(ValueError):
    """Raised when the configured market feed is unavailable or malformed."""


def refresh_live_market_prices(db: Session) -> list[dict[str, Any]]:
    """Import changed live prices from a configured JSON feed.

    The feed must return a JSON array (or an object with a ``data`` array) of
    records containing ``commodity``, ``location``, and ``price_per_kg``.
    """
    endpoint = settings.MARKET_PRICE_API_URL.strip()
    if not endpoint:
        return []

    try:
        with httpx.Client(timeout=8.0, headers={"User-Agent": "PANGANKU-V2/1.0"}) as client:
            response = client.get(endpoint)
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise MarketFeedError(f"Gagal mengambil data dari feed harga pasar: {exc}") from exc

    entries = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(entries, list):
        raise MarketFeedError("Format feed harga pasar harus berupa array atau objek dengan properti 'data'.")

    changes: list[dict[str, Any]] = []
    for index, item in enumerate(entries):
        if not isinstance(item, dict):
            raise MarketFeedError(f"Baris harga pasar ke-{index + 1} bukan objek JSON.")
        try:
            commodity = str(item["commodity"]).strip()
            location = str(item["location"]).strip()
            price = float(item["price_per_kg"])
        except (KeyError, TypeError, ValueError) as exc:
            raise MarketFeedError(
                f"Baris harga pasar ke-{index + 1} wajib memuat commodity, location, dan price_per_kg yang valid."
            ) from exc
        if not commodity or not location or not math.isfinite(price) or price <= 0:
            raise MarketFeedError(f"Baris harga pasar ke-{index + 1} memiliki komoditas, lokasi, atau harga tidak valid.")

        previous = (
            db.query(MarketPriceRecord)
            .filter(
                MarketPriceRecord.commodity == commodity,
                MarketPriceRecord.location == location,
                MarketPriceRecord.data_type == "LIVE",
            )
            .order_by(MarketPriceRecord.recorded_at.desc())
            .first()
        )
        if previous and float(previous.price_per_kg) == price:
            continue

        old_price = float(previous.price_per_kg) if previous else None
        change_pct = round((price - old_price) / old_price * 100, 2) if old_price else None
        record = MarketPriceRecord(
            commodity=commodity,
            variety=str(item["variety"]).strip() if item.get("variety") else None,
            location=location,
            price_per_kg=price,
            unit="kg",
            trend_pct=change_pct or 0.0,
            source=str(item.get("source") or "Feed Harga Pasar Eksternal")[:160],
            data_type="LIVE",
            recorded_at=utc_now(),
        )
        db.add(record)
        db.flush()
        changes.append(
            {
                "record_id": record.id,
                "commodity": commodity,
                "location": location,
                "old_price_per_kg": old_price,
                "new_price_per_kg": price,
                "change_pct": change_pct,
                "source": record.source,
            }
        )
    return changes


def get_market_price_summary(
    db: Session,
    commodity: str | None = None,
    location: str | None = None,
) -> list[dict[str, Any]]:
    query = db.query(MarketPriceRecord)
    if commodity:
        query = query.filter(MarketPriceRecord.commodity.ilike(f"%{commodity}%"))
    if location:
        query = query.filter(MarketPriceRecord.location.ilike(f"%{location}%"))

    rows = query.order_by(MarketPriceRecord.recorded_at.desc()).limit(30).all()
    return [
        {
            "id": r.id,
            "commodity": r.commodity,
            "variety": r.variety,
            "location": r.location,
            "price_per_kg": r.price_per_kg,
            "unit": r.unit,
            "trend_pct": r.trend_pct,
            "source": r.source,
            "data_type": r.data_type,
            "recorded_at": r.recorded_at.isoformat() if r.recorded_at else utc_now().isoformat(),
        }
        for r in rows
    ]


def search_agriculture_news(query: str, limit: int = 3) -> dict[str, Any]:
    """Fetch recent Indonesian agriculture and commodity news via Google News RSS."""
    q = f"{query.strip()} pertanian harga pangan Indonesia" if query.strip() else "harga pangan pertanian Indonesia"
    url = f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=id&gl=ID&ceid=ID:id"
    try:
        with httpx.Client(timeout=5.0, headers={"User-Agent": "PANGANKU-V2/1.0"}) as client:
            response = client.get(url)
            response.raise_for_status()
            root = ET.fromstring(response.text)

        articles = []
        for item in root.findall(".//item")[: max(1, limit)]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            published = (item.findtext("pubDate") or "").strip()
            source_node = item.find("source")
            source = (source_node.text or "").strip() if source_node is not None else "Google News Indonesia"
            if " - " in title:
                title, title_source = title.rsplit(" - ", 1)
                title = title.strip()
                source = title_source.strip() or source
            if title and link:
                articles.append(
                    {
                        "title": title,
                        "link": link,
                        "published": published,
                        "source": source,
                    }
                )
        return {
            "query": q,
            "count": len(articles),
            "articles": articles,
            "source": "Google News RSS Indonesia",
            "data_type": "LIVE",
        }
    except Exception as exc:
        return {
            "query": q,
            "count": 0,
            "articles": [],
            "source": "Google News RSS Indonesia",
            "data_type": "UNAVAILABLE",
            "error": "Pencarian berita eksternal dibatasi penyedia layanan saat ini.",
        }


def get_market_integration_status() -> dict[str, Any]:
    return {
        "weather_adapter": "LIVE" if settings.BMKG_API_BASE_URL.strip() else "LIVE_PUBLIC_DEFAULT",
        "market_price_adapter": "LIVE" if settings.MARKET_PRICE_API_URL.strip() else "SAMPLE_FALLBACK",
        "ai_engine_mode": settings.ai_engine_mode,
        "gemini_model": settings.GEMINI_MODEL if settings.ai_engine_mode == "gemini" else None,
    }
