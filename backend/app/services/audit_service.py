from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models.entities import AuditLog, Notification


def log_audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    user_id: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def push_notification(
    db: Session,
    user_id: str,
    title: str,
    message: str,
    category: str = "SYSTEM",
    severity: str = "INFO",
    link_url: Optional[str] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        category=category,
        severity=severity,
        link_url=link_url,
    )
    db.add(notif)
    return notif
