from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.database import get_db

from backend.models import (
    Asset,
    PolicyCheck,
    User
)

from backend.schemas import (
    AssetUpdate,
    AssetResponse,
    PolicyCheckResponse
)

from backend.dependencies import (
    get_current_user,
    require_marketing
)

from backend.services.validators import (
    validate_asset
)

from backend.services.approvals import (
    lock_campaign,
    ensure_review_allowed,
    reset_asset_approval,
    refresh_campaign_status
)

from backend.services.audit import log_action

from backend.generators.template import TemplateGenerator


router = APIRouter(
    prefix="/assets",
    tags=["Assets"]
)


# ==================================================
# 1. VALIDATE AN INDIVIDUAL ASSET
# ==================================================

@router.post(
    "/{asset_id}/validate",
    response_model=PolicyCheckResponse
)
def check_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    asset = db.get(Asset, asset_id)

    if asset is None:

        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    campaign = lock_campaign(
        db,
        asset.campaign_id
    )

    db.refresh(asset)

    errors = validate_asset(
        asset.asset_type,
        asset.channel,
        asset.content
    )

    check = PolicyCheck(
        asset_id=asset.id,
        passed=len(errors) == 0,
        errors=errors
    )

    db.add(check)

    # Audit logging

    log_action(
        db=db,
        user_id=user.id,
        campaign_id=campaign.id,
        action="ASSET_VALIDATED",
        details={
            "asset_id": asset.id,
            "asset_type": asset.asset_type,
            "channel": asset.channel,
            "passed": len(errors) == 0,
            "errors": errors
        }
    )

    db.commit()

    db.refresh(check)

    return check


# ==================================================
# 2. EDIT AN ASSET AND RESET APPROVAL
# ==================================================

@router.patch(
    "/{asset_id}",
    response_model=AssetResponse
)
def update_asset(
    asset_id: int,
    data: AssetUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    asset = db.get(Asset, asset_id)

    if asset is None:

        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    campaign = lock_campaign(
        db,
        asset.campaign_id
    )

    ensure_review_allowed(campaign)

    db.refresh(asset)

    errors = validate_asset(
        asset.asset_type,
        asset.channel,
        data.content
    )

    check = PolicyCheck(
        asset_id=asset.id,
        passed=len(errors) == 0,
        errors=errors
    )

    db.add(check)

    # Reject invalid content

    if errors:

        log_action(
            db=db,
            user_id=user.id,
            campaign_id=campaign.id,
            action="ASSET_EDIT_REJECTED",
            details={
                "asset_id": asset.id,
                "asset_type": asset.asset_type,
                "channel": asset.channel,
                "errors": errors
            }
        )

        db.commit()

        raise HTTPException(
            status_code=422,
            detail=errors
        )

    # Store previous values for audit history

    old_content = asset.content

    old_status = asset.status

    old_approved_by = asset.approved_by

    # Update asset content

    asset.content = data.content

    # Remove previous approval

    reset_asset_approval(asset)

    # Recalculate campaign status

    refresh_campaign_status(
        db,
        campaign
    )

    # Audit logging

    log_action(
        db=db,
        user_id=user.id,
        campaign_id=campaign.id,
        action="ASSET_EDITED",
        details={
            "asset_id": asset.id,
            "asset_type": asset.asset_type,
            "channel": asset.channel,
            "old_content": old_content,
            "new_content": asset.content,
            "old_status": old_status,
            "new_status": asset.status,
            "previous_approved_by": old_approved_by,
            "campaign_status": campaign.status
        }
    )

    # Save asset and audit record together

    db.commit()

    db.refresh(asset)

    return asset


# ==================================================
# 3. VIEW VALIDATION HISTORY
# ==================================================

@router.get(
    "/{asset_id}/policy-checks",
    response_model=list[PolicyCheckResponse]
)
def get_policy_checks(
    asset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    asset = db.get(Asset, asset_id)

    if asset is None:

        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    checks = db.query(
        PolicyCheck
    ).filter(
        PolicyCheck.asset_id == asset_id
    ).order_by(
        PolicyCheck.id.desc()
    ).all()

    return checks


# ==================================================
# 4. APPROVE AN ASSET
# ==================================================

@router.post("/{asset_id}/approve")
def approve_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    asset = db.get(Asset, asset_id)

    if asset is None:

        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    campaign = lock_campaign(
        db,
        asset.campaign_id
    )

    ensure_review_allowed(campaign)

    db.refresh(asset)

    # Revalidate content before human approval

    errors = validate_asset(
        asset.asset_type,
        asset.channel,
        asset.content
    )

    check = PolicyCheck(
        asset_id=asset.id,
        passed=len(errors) == 0,
        errors=errors
    )

    db.add(check)

    # Reject approval if validation fails

    if errors:

        old_status = asset.status

        reset_asset_approval(asset)

        refresh_campaign_status(
            db,
            campaign
        )

        log_action(
            db=db,
            user_id=user.id,
            campaign_id=campaign.id,
            action="ASSET_APPROVAL_REJECTED",
            details={
                "asset_id": asset.id,
                "asset_type": asset.asset_type,
                "channel": asset.channel,
                "errors": errors,
                "old_status": old_status,
                "new_status": asset.status,
                "campaign_status": campaign.status
            }
        )

        db.commit()

        raise HTTPException(
            status_code=422,
            detail=errors
        )

    # Check whether this is a new approval

    newly_approved = asset.status != "APPROVED"

    if newly_approved:

        asset.status = "APPROVED"

        asset.approved_by = user.id

        asset.approved_at = datetime.now(
            timezone.utc
        ).replace(tzinfo=None)

    # Recalculate campaign status

    campaign_status = refresh_campaign_status(
        db,
        campaign
    )

    # Avoid duplicate approval audit events

    if newly_approved:

        log_action(
            db=db,
            user_id=user.id,
            campaign_id=campaign.id,
            action="ASSET_APPROVED",
            details={
                "asset_id": asset.id,
                "asset_type": asset.asset_type,
                "channel": asset.channel,
                "status": asset.status,
                "approved_by": asset.approved_by,
                "approved_at":
                    asset.approved_at.isoformat(),
                "campaign_status": campaign_status
            }
        )

    # Save approval and audit record together

    db.commit()

    db.refresh(asset)

    return {
        "message": "Asset approved successfully",
        "asset_id": asset.id,
        "asset_status": asset.status,
        "approved_by": asset.approved_by,
        "approved_at": asset.approved_at,
        "campaign_status": campaign_status
    }


# ==================================================
# 5. REGENERATE AN ASSET
# ==================================================

@router.post(
    "/{asset_id}/regenerate",
    response_model=AssetResponse
)
def regenerate_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    asset = db.get(Asset, asset_id)

    if asset is None:

        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    campaign = lock_campaign(
        db,
        asset.campaign_id
    )

    ensure_review_allowed(campaign)

    db.refresh(asset)

    # Store previous values for audit logging

    old_content = asset.content

    old_status = asset.status

    old_approved_by = asset.approved_by

    generator = TemplateGenerator()

    brief = campaign

    # Generate content based on asset type

    if asset.asset_type == "AD":

        content = generator.generate_ad(
            brief,
            asset.channel
        )

    elif asset.asset_type == "LANDING_PAGE":

        content = generator.generate_landing_page(
            brief
        )

    elif asset.asset_type == "REGISTRATION_FORM":

        content = generator.generate_registration_form(
            brief
        )

    else:

        raise HTTPException(
            status_code=400,
            detail="Unsupported asset type"
        )

    # Validate regenerated content

    errors = validate_asset(
        asset.asset_type,
        asset.channel,
        content
    )

    check = PolicyCheck(
        asset_id=asset.id,
        passed=len(errors) == 0,
        errors=errors
    )

    db.add(check)

    # Replace existing content

    asset.content = content

    # Remove previous approval

    reset_asset_approval(asset)

    # Update campaign status

    refresh_campaign_status(
        db,
        campaign
    )

    # Audit logging

    log_action(
        db=db,
        user_id=user.id,
        campaign_id=campaign.id,
        action="ASSET_REGENERATED",
        details={
            "asset_id": asset.id,
            "asset_type": asset.asset_type,
            "channel": asset.channel,
            "generator": "template",
            "old_content": old_content,
            "new_content": asset.content,
            "old_status": old_status,
            "new_status": asset.status,
            "previous_approved_by": old_approved_by,
            "validation_passed": len(errors) == 0,
            "validation_errors": errors,
            "campaign_status": campaign.status
        }
    )

    # Save regenerated asset and audit record together

    db.commit()

    db.refresh(asset)

    return asset