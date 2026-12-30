from sqlalchemy import Column, Integer, String
from sqlalchemy import Boolean, UniqueConstraint
from sqlalchemy import JSON

from backend.database import Base

from sqlalchemy import (
    Column,
    Integer,
    String,
    Date,
    Numeric,
    ForeignKey,
    DateTime,
    func
)

from backend.database import Base

class User(Base):

    __tablename__ = "users"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    email = Column(
        String(255),
        unique=True,
        nullable=False
    )

    password_hash = Column(
        String(255),
        nullable=False
    )

    role = Column(
        String(30),
        nullable=False
    )

class Campaign(Base):

    __tablename__ = "campaigns"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    event_type = Column(
        String(100),
        nullable=False
    )

    program = Column(
        String(150),
        nullable=False
    )

    event_title = Column(
        String(255),
        nullable=False
    )

    event_date = Column(
        Date,
        nullable=False
    )

    event_time = Column(
        String(50),
        nullable=False
    )

    audience = Column(
        String(255),
        nullable=False
    )

    registration_goal = Column(
        Integer,
        nullable=False
    )

    paid_budget = Column(
        Numeric(12, 2),
        nullable=False
    )

    status = Column(
        String(30),
        nullable=False,
        default="DRAFT"
    )

    created_by = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )

    created_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )

    launched_by = Column(
    Integer,
    ForeignKey("users.id"),
    nullable=True
    )

    launched_at = Column(
        DateTime,
        nullable=True
    )

class Recommendation(Base):

    __tablename__ = "recommendations"

    __table_args__ = (
        UniqueConstraint(
            "campaign_id",
            "channel",
            name="uq_campaign_channel"
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    campaign_id = Column(
        Integer,
        ForeignKey("campaigns.id"),
        nullable=False,
        index=True
    )

    channel = Column(
        String(100),
        nullable=False
    )

    budget = Column(
        Numeric(12, 2),
        nullable=False
    )

    cost_per_registration = Column(
        Numeric(10, 2),
        nullable=False
    )

    estimated_registrations = Column(
        Integer,
        nullable=False
    )

    audience = Column(
        String(500),
        nullable=False
    )

    reason = Column(
        String(1000),
        nullable=False
    )

    selected = Column(
        Boolean,
        default=True,
        nullable=False
    )

class Asset(Base):

    __tablename__ = "assets"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    campaign_id = Column(
        Integer,
        ForeignKey("campaigns.id"),
        nullable=False,
        index=True
    )

    asset_type = Column(
        String(50),
        nullable=False
    )

    channel = Column(
        String(100),
        nullable=True
    )

    content = Column(
        JSON,
        nullable=False
    )

    status = Column(
        String(30),
        default="DRAFT",
        nullable=False
    )

    created_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )

    approved_by = Column(
    Integer,
    ForeignKey("users.id"),
    nullable=True
    )

    approved_at = Column(
        DateTime,
        nullable=True
    )

class PolicyCheck(Base):

    __tablename__ = "policy_checks"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    asset_id = Column(
        Integer,
        ForeignKey("assets.id"),
        nullable=False,
        index=True
    )

    passed = Column(
        Boolean,
        nullable=False
    )

    errors = Column(
        JSON,
        nullable=False
    )

    checked_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )

class AuditLog(Base):

    __tablename__ = "audit_logs"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )

    campaign_id = Column(
        Integer,
        ForeignKey("campaigns.id"),
        nullable=False,
        index=True
    )

    action = Column(
        String(100),
        nullable=False
    )

    details = Column(
        JSON,
        nullable=False,
        default=dict
    )

    created_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )