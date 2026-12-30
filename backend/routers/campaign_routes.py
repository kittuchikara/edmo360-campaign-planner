from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.database import get_db

from backend.models import (
    Campaign,
    User,
    Asset,
    PolicyCheck,
    Recommendation,
    AuditLog
)

from backend.schemas import (
    CampaignCreate,
    CampaignResponse,
    PlanResponse,
    AssetResponse,
    AssetGenerationResponse,
    CampaignValidationResponse,
    CampaignLaunchRequest,
    CampaignLaunchResponse,
    AuditLogResponse
)

from backend.services.recommendations import (
    generate_recommendations,
    summarize_plan
)

from backend.services.approvals import (
    lock_campaign,
    refresh_campaign_status
)

from backend.services.audit import log_action

from backend.generators.base import TextGenerator

from backend.generators.template import (
    TemplateGenerator
)

from backend.dependencies import (
    get_current_user,
    require_marketing
)

from backend.services.validators import (
    validate_asset
)


router = APIRouter(
    prefix="/campaigns",
    tags=["Campaigns"]
)


# ==================================================
# 1. CREATE CAMPAIGN
# ==================================================

@router.post(
    "",
    response_model=CampaignResponse,
    status_code=status.HTTP_201_CREATED
)
def create_campaign(
    campaign: CampaignCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    new_campaign = Campaign(
        **campaign.model_dump(),
        status="DRAFT",
        created_by=user.id
    )

    db.add(new_campaign)

    db.flush()

    # Audit logging

    log_action(
        db=db,
        user_id=user.id,
        campaign_id=new_campaign.id,
        action="CAMPAIGN_CREATED",
        details={
            "event_title": new_campaign.event_title,
            "status": new_campaign.status
        }
    )

    db.commit()

    db.refresh(new_campaign)

    return new_campaign


# ==================================================
# 2. GET ALL CAMPAIGNS
# ==================================================

@router.get(
    "",
    response_model=list[CampaignResponse]
)
def get_campaigns(
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    campaigns = db.query(Campaign).order_by(
        Campaign.id.desc()
    ).all()

    return campaigns


# ==================================================
# 3. GET A SINGLE CAMPAIGN
# ==================================================

@router.get(
    "/{campaign_id}",
    response_model=CampaignResponse
)
def get_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    campaign = db.get(
        Campaign,
        campaign_id
    )

    if campaign is None:

        raise HTTPException(
            status_code=404,
            detail="Campaign not found"
        )

    return campaign


# ==================================================
# 4. GENERATE RECOMMENDATIONS
# DRAFT -> RECOMMENDED
# ==================================================

@router.post(
    "/{campaign_id}/recommendations",
    response_model=PlanResponse
)
def create_recommendations(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    campaign = lock_campaign(
        db,
        campaign_id
    )

    # Prevent modifications after plan approval

    if campaign.status not in (
        "DRAFT",
        "RECOMMENDED"
    ):

        raise HTTPException(
            status_code=409,
            detail="Approved campaign plan cannot be changed"
        )

    existing = db.query(
        Recommendation
    ).filter(
        Recommendation.campaign_id == campaign_id
    ).order_by(
        Recommendation.id
    ).all()

    # Prevent duplicate recommendations

    if existing:

        if campaign.status == "DRAFT":

            campaign.status = "RECOMMENDED"

            log_action(
                db=db,
                user_id=user.id,
                campaign_id=campaign.id,
                action="CAMPAIGN_STATUS_UPDATED",
                details={
                    "old_status": "DRAFT",
                    "new_status": "RECOMMENDED"
                }
            )

        db.commit()

        db.refresh(campaign)

        return summarize_plan(
            campaign,
            existing
        )

    generated = generate_recommendations(
        campaign
    )

    for item in generated:

        recommendation = Recommendation(
            campaign_id=campaign.id,
            **item
        )

        db.add(recommendation)

    # Update campaign lifecycle

    campaign.status = "RECOMMENDED"

    # Audit logging

    log_action(
        db=db,
        user_id=user.id,
        campaign_id=campaign.id,
        action="RECOMMENDATIONS_GENERATED",
        details={
            "total_recommendations": len(generated),
            "status": campaign.status
        }
    )

    db.commit()

    db.refresh(campaign)

    recommendations = db.query(
        Recommendation
    ).filter(
        Recommendation.campaign_id == campaign_id
    ).order_by(
        Recommendation.id
    ).all()

    return summarize_plan(
        campaign,
        recommendations
    )


# ==================================================
# 5. APPROVE CAMPAIGN PLAN
# RECOMMENDED -> PLAN_APPROVED
# ==================================================

@router.post(
    "/{campaign_id}/approve-plan",
    response_model=PlanResponse
)
def approve_plan(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    campaign = lock_campaign(
        db,
        campaign_id
    )

    # Only recommended campaigns can be approved

    if campaign.status != "RECOMMENDED":

        raise HTTPException(
            status_code=409,
            detail="Campaign must be in RECOMMENDED status"
        )

    recommendations = db.query(
        Recommendation
    ).filter(
        Recommendation.campaign_id == campaign_id
    ).order_by(
        Recommendation.id
    ).all()

    if not recommendations:

        raise HTTPException(
            status_code=400,
            detail="Generate recommendations first"
        )

    selected = [
        recommendation
        for recommendation in recommendations
        if recommendation.selected
    ]

    if not selected:

        raise HTTPException(
            status_code=400,
            detail="Select at least one channel"
        )

    plan = summarize_plan(
        campaign,
        recommendations
    )

    # Check campaign budget

    if plan["selected_budget"] > campaign.paid_budget:

        raise HTTPException(
            status_code=400,
            detail="Selected budget exceeds campaign budget"
        )

    # Approve and lock campaign plan

    campaign.status = "PLAN_APPROVED"

    # Audit logging

    log_action(
        db=db,
        user_id=user.id,
        campaign_id=campaign.id,
        action="PLAN_APPROVED",
        details={
            "selected_budget": float(
                plan["selected_budget"]
            ),
            "channels": [
                recommendation.channel
                for recommendation in selected
            ],
            "status": campaign.status
        }
    )

    db.commit()

    db.refresh(campaign)

    return summarize_plan(
        campaign,
        recommendations
    )


# ==================================================
# 6. GENERATE CAMPAIGN ASSETS
# PLAN_APPROVED -> ASSETS_PENDING
# ==================================================

@router.post(
    "/{campaign_id}/generate-assets",
    response_model=AssetGenerationResponse
)
@router.post(
    "/{campaign_id}/assets/generate",
    response_model=AssetGenerationResponse
)
def generate_assets(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    campaign = lock_campaign(
        db,
        campaign_id
    )

    # Only approved campaigns can generate assets

    if campaign.status not in (
        "PLAN_APPROVED",
        "ASSETS_PENDING",
        "READY_TO_LAUNCH"
    ):

        raise HTTPException(
            status_code=409,
            detail="Campaign is not in an allowed state for asset generation"
        )

    # Prevent duplicate asset generation

    existing_assets = db.query(
        Asset
    ).filter(
        Asset.campaign_id == campaign_id
    ).order_by(
        Asset.id
    ).all()

    if existing_assets:

        # Support campaigns created before Phase 10

        if campaign.status == "PLAN_APPROVED":

            campaign.status = "ASSETS_PENDING"

            log_action(
                db=db,
                user_id=user.id,
                campaign_id=campaign.id,
                action="CAMPAIGN_STATUS_UPDATED",
                details={
                    "old_status": "PLAN_APPROVED",
                    "new_status": "ASSETS_PENDING"
                }
            )

            db.commit()

            db.refresh(campaign)

        return {
            "campaign_id": campaign.id,
            "total_assets": len(existing_assets),
            "generator": "template",
            "assets": existing_assets
        }

    # Initial generation requires an approved plan

    if campaign.status != "PLAN_APPROVED":

        raise HTTPException(
            status_code=409,
            detail="Campaign is not ready for initial asset generation"
        )

    # Fetch selected recommendations

    recommendations = db.query(
        Recommendation
    ).filter(
        Recommendation.campaign_id == campaign_id,
        Recommendation.selected == True
    ).order_by(
        Recommendation.id
    ).all()

    if not recommendations:

        raise HTTPException(
            status_code=400,
            detail="No selected recommendations"
        )

    # Initialize offline template generator

    generator: TextGenerator = TemplateGenerator()

    generated_assets = []

    # Generate one advertisement per selected channel

    for recommendation in recommendations:

        ad_content = generator.generate_ad(
            campaign,
            recommendation.channel
        )

        asset = Asset(
            campaign_id=campaign.id,
            asset_type="AD",
            channel=recommendation.channel,
            content=ad_content,
            status="DRAFT",
            approved_by=None,
            approved_at=None
        )

        generated_assets.append(asset)

    # Generate landing page

    landing_page = Asset(
        campaign_id=campaign.id,
        asset_type="LANDING_PAGE",
        channel=None,
        content=generator.generate_landing_page(
            campaign
        ),
        status="DRAFT",
        approved_by=None,
        approved_at=None
    )

    generated_assets.append(landing_page)

    # Generate registration form

    registration_form = Asset(
        campaign_id=campaign.id,
        asset_type="REGISTRATION_FORM",
        channel=None,
        content=generator.generate_registration_form(
            campaign
        ),
        status="DRAFT",
        approved_by=None,
        approved_at=None
    )

    generated_assets.append(registration_form)

    # Save all assets

    db.add_all(generated_assets)

    # Assets now require human approval

    campaign.status = "ASSETS_PENDING"

    # Audit logging

    log_action(
        db=db,
        user_id=user.id,
        campaign_id=campaign.id,
        action="ASSETS_GENERATED",
        details={
            "total_assets": len(generated_assets),
            "generator": "template",
            "channels": [
                recommendation.channel
                for recommendation in recommendations
            ],
            "status": campaign.status
        }
    )

    db.commit()

    for asset in generated_assets:

        db.refresh(asset)

    return {
        "campaign_id": campaign.id,
        "total_assets": len(generated_assets),
        "generator": "template",
        "assets": generated_assets
    }


# ==================================================
# 7. GET CAMPAIGN ASSETS
# ==================================================

@router.get(
    "/{campaign_id}/assets",
    response_model=list[AssetResponse]
)
def get_campaign_assets(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    campaign = db.get(
        Campaign,
        campaign_id
    )

    if campaign is None:

        raise HTTPException(
            status_code=404,
            detail="Campaign not found"
        )

    assets = db.query(
        Asset
    ).filter(
        Asset.campaign_id == campaign_id
    ).order_by(
        Asset.id
    ).all()

    return assets


# ==================================================
# 8. VALIDATE ALL CAMPAIGN ASSETS
# ==================================================

@router.post(
    "/{campaign_id}/validate-assets",
    response_model=CampaignValidationResponse
)
def validate_campaign_assets(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    campaign = lock_campaign(
        db,
        campaign_id
    )

    assets = db.query(
        Asset
    ).filter(
        Asset.campaign_id == campaign_id
    ).order_by(
        Asset.id
    ).all()

    if not assets:

        raise HTTPException(
            status_code=400,
            detail="Generate assets first"
        )

    results = []

    passed_assets = 0

    failed_assets = 0

    for asset in assets:

        errors = validate_asset(
            asset.asset_type,
            asset.channel,
            asset.content
        )

        passed = len(errors) == 0

        if passed:

            passed_assets += 1

        else:

            failed_assets += 1

        check = PolicyCheck(
            asset_id=asset.id,
            passed=passed,
            errors=errors
        )

        db.add(check)

        results.append(check)

    # Audit logging

    log_action(
        db=db,
        user_id=user.id,
        campaign_id=campaign.id,
        action="CAMPAIGN_ASSETS_VALIDATED",
        details={
            "total_assets": len(assets),
            "passed_assets": passed_assets,
            "failed_assets": failed_assets,
            "eligible_for_approval": failed_assets == 0
        }
    )

    db.commit()

    for check in results:

        db.refresh(check)

    return {
        "campaign_id": campaign_id,
        "total_assets": len(assets),
        "passed_assets": passed_assets,
        "failed_assets": failed_assets,
        "eligible_for_approval": failed_assets == 0,
        "results": results
    }


# ==================================================
# 9. SIMULATED CAMPAIGN LAUNCH
# READY_TO_LAUNCH -> LAUNCHED
# ==================================================

@router.post(
    "/{campaign_id}/launch",
    response_model=CampaignLaunchResponse
)
def launch_campaign(
    campaign_id: int,
    data: CampaignLaunchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    # Lock campaign to prevent simultaneous launches

    campaign = lock_campaign(
        db,
        campaign_id
    )

    # Prevent duplicate launch

    if campaign.status == "LAUNCHED":

        raise HTTPException(
            status_code=409,
            detail="Campaign has already been launched"
        )

    # Require explicit human confirmation

    if data.confirm is not True:

        raise HTTPException(
            status_code=400,
            detail="Explicit launch confirmation is required"
        )

    # Check whether plan and assets are approved

    if campaign.status != "READY_TO_LAUNCH":

        raise HTTPException(
            status_code=409,
            detail="Campaign is not ready to launch"
        )

    # Fetch selected campaign channels

    recommendations = db.query(
        Recommendation
    ).filter(
        Recommendation.campaign_id == campaign_id,
        Recommendation.selected == True
    ).order_by(
        Recommendation.id
    ).all()

    if not recommendations:

        raise HTTPException(
            status_code=409,
            detail="No approved campaign channels found"
        )

    # Recheck selected budget

    plan = summarize_plan(
        campaign,
        recommendations
    )

    if plan["selected_budget"] > campaign.paid_budget:

        raise HTTPException(
            status_code=409,
            detail="Selected budget exceeds campaign budget"
        )

    # Recheck all required assets, approvals
    # and policy validations

    current_status = refresh_campaign_status(
        db,
        campaign
    )

    if current_status != "READY_TO_LAUNCH":

        log_action(
            db=db,
            user_id=user.id,
            campaign_id=campaign.id,
            action="LAUNCH_VALIDATION_FAILED",
            details={
                "reason": (
                    "Required asset approvals or "
                    "policy validations are incomplete"
                ),
                "status": campaign.status
            }
        )

        db.commit()

        raise HTTPException(
            status_code=409,
            detail="Required asset approvals or policy validations are incomplete"
        )

    # Extract selected channel names

    channels = [
        recommendation.channel
        for recommendation in recommendations
    ]

    # Perform simulated launch

    campaign.status = "LAUNCHED"

    campaign.launched_by = user.id

    campaign.launched_at = datetime.now(
        timezone.utc
    ).replace(tzinfo=None)

    # Audit logging

    log_action(
        db=db,
        user_id=user.id,
        campaign_id=campaign.id,
        action="CAMPAIGN_LAUNCHED",
        details={
            "simulated": True,
            "channels": channels,
            "selected_budget": float(
                plan["selected_budget"]
            ),
            "status": campaign.status,
            "launched_at": campaign.launched_at.isoformat()
        }
    )

    # Save campaign and audit event together

    db.commit()

    db.refresh(campaign)

    return {
        "campaign_id": campaign.id,
        "status": campaign.status,
        "simulated": True,
        "channels": channels,
        "launched_by": campaign.launched_by,
        "launched_at": campaign.launched_at
    }


# ==================================================
# 10. GET CAMPAIGN AUDIT HISTORY
# Marketing and Admissions are allowed
# ==================================================

@router.get(
    "/{campaign_id}/audit",
    response_model=list[AuditLogResponse]
)
def get_campaign_audit(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    campaign = db.get(
        Campaign,
        campaign_id
    )

    if campaign is None:

        raise HTTPException(
            status_code=404,
            detail="Campaign not found"
        )

    audit_logs = db.query(
        AuditLog
    ).filter(
        AuditLog.campaign_id == campaign_id
    ).order_by(
        AuditLog.created_at.desc(),
        AuditLog.id.desc()
    ).all()

    return audit_logs

@router.get(
    "/{campaign_id}/recommendations",
    response_model=PlanResponse
)
def get_campaign_recommendations(
    campaign_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):
    campaign = db.get(Campaign, campaign_id)

    if campaign is None:
        raise HTTPException(
            status_code=404,
            detail="Campaign not found"
        )

    recommendations = db.query(
        Recommendation
    ).filter(
        Recommendation.campaign_id == campaign_id
    ).order_by(
        Recommendation.id
    ).all()

    return summarize_plan(
        campaign,
        recommendations
    )