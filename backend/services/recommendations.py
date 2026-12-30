from decimal import Decimal, ROUND_DOWN


CHANNEL_COSTS = {
    "Meta Ads": Decimal("15"),
    "LinkedIn Ads": Decimal("30"),
    "Google Search": Decimal("20"),
    "Retargeting": Decimal("10"),
    "Email": Decimal("5")
}


def generate_recommendations(campaign):

    budget = Decimal(str(campaign.paid_budget))

    context = (
        f"{campaign.program} "
        f"{campaign.audience} "
        f"{campaign.event_type}"
    ).lower()

    # Contextual budget allocation

    if any(
        word in context
        for word in [
            "mba",
            "professional",
            "executive",
            "working"
        ]
    ):

        weights = {
            "Meta Ads": Decimal("0.30"),
            "LinkedIn Ads": Decimal("0.225"),
            "Google Search": Decimal("0.25"),
            "Retargeting": Decimal("0.15"),
            "Email": Decimal("0.075")
        }

    elif any(
        word in context
        for word in [
            "undergraduate",
            "school",
            "teen",
            "high school"
        ]
    ):

        weights = {
            "Meta Ads": Decimal("0.40"),
            "LinkedIn Ads": Decimal("0.05"),
            "Google Search": Decimal("0.25"),
            "Retargeting": Decimal("0.20"),
            "Email": Decimal("0.10")
        }

    else:

        weights = {
            "Meta Ads": Decimal("0.30"),
            "LinkedIn Ads": Decimal("0.15"),
            "Google Search": Decimal("0.30"),
            "Retargeting": Decimal("0.15"),
            "Email": Decimal("0.10")
        }

    audiences = {

        "Meta Ads":
            f"{campaign.audience} interested in "
            f"{campaign.program}",

        "LinkedIn Ads":
            f"{campaign.audience} exploring career "
            f"growth through {campaign.program}",

        "Google Search":
            f"People actively searching for "
            f"{campaign.program} and related events",

        "Retargeting":
            f"Previous website visitors interested "
            f"in {campaign.program}",

        "Email":
            f"Opted-in prospective students interested "
            f"in {campaign.program}"
    }

    reasons = {

        "Meta Ads":
            f"Build awareness of {campaign.event_title} "
            f"among {campaign.audience}.",

        "LinkedIn Ads":
            f"Reach career-focused prospects who may "
            f"benefit from {campaign.program}.",

        "Google Search":
            f"Capture high-intent searches related "
            f"to {campaign.program}.",

        "Retargeting":
            f"Re-engage interested visitors who have "
            f"not registered for {campaign.event_type}.",

        "Email":
            f"Invite opted-in prospects to register "
            f"for {campaign.event_title}."
    }

    recommendations = []

    remaining_budget = budget

    channels = list(CHANNEL_COSTS.keys())

    for index, channel in enumerate(channels):

        if index == len(channels) - 1:

            channel_budget = remaining_budget

        else:

            channel_budget = (
                budget * weights[channel]
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_DOWN
            )

        remaining_budget -= channel_budget

        cost = CHANNEL_COSTS[channel]

        estimated_registrations = int(
            channel_budget / cost
        )

        recommendations.append({
            "channel": channel,
            "budget": channel_budget,
            "cost_per_registration": cost,
            "estimated_registrations":
                estimated_registrations,
            "audience": audiences[channel],
            "reason": reasons[channel],
            "selected": True
        })

    return recommendations


def summarize_plan(campaign, recommendations):

    selected_recommendations = [
        recommendation
        for recommendation in recommendations
        if recommendation.selected
    ]

    selected_budget = sum(
        (
            recommendation.budget
            for recommendation
            in selected_recommendations
        ),
        Decimal("0.00")
    )

    estimated_registrations = sum(
        recommendation.estimated_registrations
        for recommendation
        in selected_recommendations
    )

    goal_percentage = round(
        (
            estimated_registrations
            / campaign.registration_goal
        ) * 100,
        2
    )

    return {
        "campaign_id": campaign.id,
        "status": campaign.status,
        "total_budget": campaign.paid_budget,
        "selected_budget": selected_budget,
        "registration_goal":
            campaign.registration_goal,
        "estimated_registrations":
            estimated_registrations,
        "goal_percentage": goal_percentage,
        "recommendations": recommendations
    }