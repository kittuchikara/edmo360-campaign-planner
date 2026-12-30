from pydantic import BaseModel, EmailStr, ConfigDict, Field

from datetime import date, datetime
from decimal import Decimal
from typing import Any



class LoginRequest(BaseModel):

    email: EmailStr
    password: str


class TokenResponse(BaseModel):

    access_token: str
    token_type: str
    email: EmailStr
    role: str

class CampaignCreate(BaseModel):

    event_type: str = Field(
        min_length=1,
        max_length=100
    )

    program: str = Field(
        min_length=1,
        max_length=150
    )

    event_title: str = Field(
        min_length=1,
        max_length=255
    )

    event_date: date

    event_time: str = Field(
        min_length=1,
        max_length=50
    )

    audience: str = Field(
        min_length=1,
        max_length=255
    )

    registration_goal: int = Field(gt=0)

    paid_budget: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2
    )


class CampaignResponse(CampaignCreate):

    id: int

    status: str

    created_by: int

    created_at: datetime

    launched_by: int | None = None
    launched_at: datetime | None = None

    model_config = ConfigDict(
        from_attributes=True
    )

class RecommendationResponse(BaseModel):

    id: int

    campaign_id: int

    channel: str

    budget: Decimal

    cost_per_registration: Decimal

    estimated_registrations: int

    audience: str

    reason: str

    selected: bool

    model_config = ConfigDict(
        from_attributes=True
    )


class RecommendationUpdate(BaseModel):

    budget: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    selected: bool | None = None


class PlanResponse(BaseModel):

    campaign_id: int

    status: str

    total_budget: Decimal

    selected_budget: Decimal

    registration_goal: int

    estimated_registrations: int

    goal_percentage: float

    recommendations: list[RecommendationResponse]

class AssetResponse(BaseModel):

    id: int

    campaign_id: int

    asset_type: str

    channel: str | None

    content: dict[str, Any]

    status: str

    created_at: datetime

    approved_by: int | None = None

    approved_at: datetime | None = None

    model_config = ConfigDict(
        from_attributes=True
    )

class AssetGenerationResponse(BaseModel):

    campaign_id: int

    total_assets: int

    generator: str

    assets: list[AssetResponse]

class AssetUpdate(BaseModel):

    content: dict[str, Any]


class PolicyCheckResponse(BaseModel):

    id: int

    asset_id: int

    passed: bool

    errors: list[str]

    checked_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class CampaignValidationResponse(BaseModel):

    campaign_id: int

    total_assets: int

    passed_assets: int

    failed_assets: int

    eligible_for_approval: bool

    results: list[PolicyCheckResponse]

class CampaignLaunchRequest(BaseModel):
    confirm: bool


class CampaignLaunchResponse(BaseModel):
    campaign_id: int
    status: str
    simulated: bool
    channels: list[str]
    launched_by: int
    launched_at: datetime

class AuditLogResponse(BaseModel):
    id: int
    user_id: int
    campaign_id: int
    action: str
    details: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )