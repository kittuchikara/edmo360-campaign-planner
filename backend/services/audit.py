from typing import Any
from sqlalchemy.orm import Session
from backend.models import AuditLog


def log_action(
    db: Session,
    user_id: int,
    campaign_id: int,
    action: str,
    details: dict[str, Any] | None = None
):
    audit = AuditLog(
        user_id=user_id,
        campaign_id=campaign_id,
        action=action,
        details=details or {}
    )

    db.add(audit)

    return audit