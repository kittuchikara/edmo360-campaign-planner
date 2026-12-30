from fastapi import HTTPException

from backend.models import (
    Asset,
    Campaign,
    Recommendation
)

from backend.services.validators import (
    validate_asset
)


def lock_campaign(db, campaign_id):

    campaign = db.query(Campaign).filter(
        Campaign.id == campaign_id
    ).with_for_update().first()

    if campaign is None:

        raise HTTPException(
            status_code=404,
            detail="Campaign not found"
        )

    return campaign


def ensure_review_allowed(campaign):

    if campaign.status not in (
        "ASSETS_PENDING",
        "READY_TO_LAUNCH"
    ):

        raise HTTPException(
            status_code=409,
            detail="Campaign is not open for asset review"
        )


def reset_asset_approval(asset):

    asset.status = "DRAFT"

    asset.approved_by = None

    asset.approved_at = None


def refresh_campaign_status(db, campaign):

    db.flush()

    assets = db.query(Asset).filter(
        Asset.campaign_id == campaign.id
    ).all()

    selected = db.query(Recommendation).filter(
        Recommendation.campaign_id == campaign.id,
        Recommendation.selected == True
    ).all()

    expected = {
        ("AD", item.channel)
        for item in selected
    }

    expected.add(("LANDING_PAGE", None))

    expected.add(("REGISTRATION_FORM", None))

    actual = {
        (asset.asset_type, asset.channel)
        for asset in assets
    }

    complete = (
        bool(selected)
        and actual == expected
        and len(assets) == len(expected)
    )

    all_approved = all(
        asset.status == "APPROVED"
        and asset.approved_by is not None
        and asset.approved_at is not None
        and not validate_asset(
            asset.asset_type,
            asset.channel,
            asset.content
        )
        for asset in assets
    )

    if complete and all_approved:

        campaign.status = "READY_TO_LAUNCH"

    else:

        campaign.status = "ASSETS_PENDING"

    return campaign.status