from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from sqlalchemy.orm import Session

from backend.database import get_db

from backend.models import (
    Recommendation,
    User
)

from backend.schemas import (
    RecommendationUpdate,
    PlanResponse
)

from backend.dependencies import require_marketing

from backend.services.recommendations import (
    summarize_plan
)

from backend.services.approvals import (
    lock_campaign
)

from backend.services.audit import log_action


router = APIRouter(
    prefix="/recommendations",
    tags=["Recommendations"]
)


# ==================================================
# UPDATE RECOMMENDATION
# ==================================================

@router.patch(
    "/{recommendation_id}",
    response_model=PlanResponse
)
def update_recommendation(
    recommendation_id: int,
    data: RecommendationUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_marketing)
):

    recommendation = db.get(
        Recommendation,
        recommendation_id
    )

    if recommendation is None:

        raise HTTPException(
            status_code=404,
            detail="Recommendation not found"
        )

    # Lock the campaign during modification

    campaign = lock_campaign(
        db,
        recommendation.campaign_id
    )

    # Only allow editing before plan approval

    if campaign.status != "RECOMMENDED":

        raise HTTPException(
            status_code=409,
            detail="Campaign plan is locked. Only RECOMMENDED campaigns can be modified."
        )

    db.refresh(recommendation)

    # Store previous values for audit logging

    old_budget = recommendation.budget

    old_selected = recommendation.selected

    # Update channel budget

    if data.budget is not None:

        recommendation.budget = data.budget

        recommendation.estimated_registrations = int(
            recommendation.budget
            / recommendation.cost_per_registration
        )

    # Update channel selection

    if data.selected is not None:

        recommendation.selected = data.selected

    # ==================================================
    # AUDIT LOG: BUDGET EDITED
    # ==================================================

    if old_budget != recommendation.budget:

        log_action(
            db=db,
            user_id=user.id,
            campaign_id=campaign.id,
            action="BUDGET_EDITED",
            details={
                "recommendation_id": recommendation.id,
                "channel": recommendation.channel,
                "old_budget": float(old_budget),
                "new_budget": float(
                    recommendation.budget
                ),
                "estimated_registrations":
                    recommendation.estimated_registrations
            }
        )

    # ==================================================
    # AUDIT LOG: CHANNEL SELECTION CHANGED
    # ==================================================

    if old_selected != recommendation.selected:

        log_action(
            db=db,
            user_id=user.id,
            campaign_id=campaign.id,
            action="CHANNEL_SELECTION_CHANGED",
            details={
                "recommendation_id": recommendation.id,
                "channel": recommendation.channel,
                "old_selected": old_selected,
                "new_selected": recommendation.selected
            }
        )

    # Commit recommendation changes and audit logs
    # in the same database transaction

    db.commit()

    # Fetch updated recommendations

    recommendations = db.query(
        Recommendation
    ).filter(
        Recommendation.campaign_id == campaign.id
    ).order_by(
        Recommendation.id
    ).all()

    return summarize_plan(
        campaign,
        recommendations
    )