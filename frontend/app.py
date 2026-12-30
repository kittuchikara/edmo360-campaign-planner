import hashlib
import json
import os
from datetime import date, time

import pandas as pd
import requests
import streamlit as st


API_URL = os.getenv(
    "API_URL",
    "http://127.0.0.1:8000"
).rstrip("/")

TIMEOUT = 20

REVIEW_STATES = {
    "ASSETS_PENDING",
    "READY_TO_LAUNCH"
}

st.set_page_config(
    page_title="EDMO 360 | Campaign Planner",
    page_icon="📋",
    layout="wide"
)


# ==========================================
# API CONNECTION
# ==========================================

class APIError(Exception):
    pass


def error_message(detail):

    if isinstance(detail, list):
        messages = []

        for item in detail:

            if isinstance(item, dict):
                location = ".".join(
                    str(x) for x in item.get("loc", [])
                )

                messages.append(
                    f"{location}: {item.get('msg', str(item))}"
                )

            else:
                messages.append(str(item))

        return "\n".join(messages)

    return str(detail)


def api(method, path, payload=None, protected=True):

    headers = {
        "Accept": "application/json"
    }

    if protected:

        token = st.session_state.get("token")

        if not token:
            raise APIError("Please sign in.")

        headers["Authorization"] = f"Bearer {token}"

    try:

        response = requests.request(
            method,
            f"{API_URL}{path}",
            json=payload,
            headers=headers,
            timeout=TIMEOUT
        )

    except requests.exceptions.RequestException as exc:

        raise APIError(
            "Could not connect to the backend. "
            "Make sure FastAPI is running."
        ) from exc

    try:
        result = response.json()

    except ValueError:
        result = {}

    if not response.ok:

        if response.status_code == 401 and protected:

            st.session_state.clear()

            st.session_state["login_notice"] = (
                "Session expired. Please sign in again."
            )

            st.rerun()

        detail = (
            result.get("detail")
            if isinstance(result, dict)
            else None
        )

        detail = detail or "The backend returned an error."

        raise APIError(
            f"HTTP {response.status_code}: "
            f"{error_message(detail)}"
        )

    return result


def read_api(path):

    try:
        return api("GET", path)

    except APIError as exc:
        st.error(str(exc))
        st.stop()


def is_marketing():

    return st.session_state.get("role") == "marketing"


def navigate(page, campaign_id=None):

    st.session_state["next_page"] = page

    if campaign_id is not None:
        st.session_state["next_campaign"] = campaign_id

    st.rerun()


def perform(
    method,
    path,
    payload=None,
    message="Saved successfully."
):

    try:

        with st.spinner("Working..."):
            api(method, path, payload)

    except APIError as exc:
        st.error(str(exc))
        return

    st.session_state["notice"] = message

    st.rerun()


def logout():

    st.session_state.clear()

    st.rerun()


def money(value):

    return f"${float(value or 0):,.2f}"


def progress(value, total):

    if not total:
        return 0.0

    return min(1.0, max(0.0, value / total))


def show_brief(campaign):

    st.caption(
        f"{campaign['event_type']} · "
        f"{campaign['program']} · "
        f"{campaign['event_date']} · "
        f"{campaign['event_time']}"
    )

    columns = st.columns(3)

    columns[0].metric(
        "Registration goal",
        campaign["registration_goal"]
    )

    columns[1].metric(
        "Campaign budget",
        money(campaign["paid_budget"])
    )

    columns[2].metric(
        "Status",
        campaign["status"]
    )

    st.write(
        "**Audience:**",
        campaign["audience"]
    )


# ==========================================
# PAGE 1 — LOGIN
# ==========================================

def login_page():

    _, center, _ = st.columns([1, 1.4, 1])

    with center:

        st.title("EDMO 360")

        st.subheader("Connected University")

        st.caption("Sign in to your campaign planner.")

        notice = st.session_state.pop(
            "login_notice",
            None
        )

        if notice:
            st.warning(notice)

        with st.form(
            "login",
            clear_on_submit=True
        ):

            email = st.text_input(
                "Email",
                placeholder="marketing@example.edu"
            )

            password = st.text_input(
                "Password",
                type="password"
            )

            submitted = st.form_submit_button(
                "Sign in",
                type="primary"
            )

        if submitted:

            if not email.strip() or not password:

                st.error(
                    "Enter both your email and password."
                )

                return

            try:

                result = api(
                    "POST",
                    "/auth/login",
                    {
                        "email": email.strip(),
                        "password": password
                    },
                    protected=False
                )

                token = result["access_token"]

                role = result["role"]

                if role not in {
                    "marketing",
                    "admissions"
                }:

                    raise APIError(
                        "This account does not have an assigned role."
                    )

            except (APIError, KeyError) as exc:

                st.error(str(exc))

                return

            st.session_state.clear()

            st.session_state.update({
                "token": token,
                "email": result.get(
                    "email",
                    email.strip()
                ),
                "role": role,
                "page": "Dashboard"
            })

            st.rerun()


# ==========================================
# PAGE 2 — DASHBOARD
# ==========================================

def dashboard(campaigns, selected_id):

    heading, action = st.columns([4, 1])

    heading.title("Campaign dashboard")

    if is_marketing():

        if action.button(
            "+ New campaign",
            type="primary"
        ):
            navigate("Event brief")

    launched = sum(
        c["status"] == "LAUNCHED"
        for c in campaigns
    )

    in_review = sum(
        c["status"] in {
            "RECOMMENDED",
            "PLAN_APPROVED",
            "ASSETS_PENDING",
            "READY_TO_LAUNCH"
        }
        for c in campaigns
    )

    cells = st.columns(3)

    cells[0].metric(
        "Campaigns",
        len(campaigns)
    )

    cells[1].metric(
        "Launched",
        launched
    )

    cells[2].metric(
        "In review",
        in_review
    )

    if not campaigns:

        st.info("No campaigns yet.")

        return

    records = []

    for campaign in campaigns:

        records.append({
            "ID": campaign["id"],
            "Event": campaign["event_title"],
            "Program": campaign["program"],
            "Date": campaign["event_date"],
            "Budget": money(campaign["paid_budget"]),
            "Status": campaign["status"]
        })

    st.dataframe(
        pd.DataFrame(records),
        use_container_width=True,
        hide_index=True
    )

    if selected_id is not None:

        selected = next(
            c for c in campaigns
            if c["id"] == selected_id
        )

        st.subheader(selected["event_title"])

        show_brief(selected)

        cols = st.columns(3)

        if cols[0].button("Open recommendations"):
            navigate("Recommendations")

        if cols[1].button("Review assets"):
            navigate("Asset review")

        if cols[2].button("View audit history"):
            navigate("Audit history")


# ==========================================
# PAGE 3 — EVENT BRIEF
# ==========================================

def event_brief():

    st.title("Create event brief")

    if not is_marketing():

        st.warning(
            "Only Marketing users can create campaigns."
        )

        return

    with st.form("event_brief"):

        c1, c2 = st.columns(2)

        event_type = c1.selectbox(
            "Event type",
            [
                "Webinar",
                "Open House",
                "Information Session",
                "Workshop",
                "Other"
            ]
        )

        program = c2.text_input(
            "Program",
            max_chars=150,
            placeholder="Online MBA"
        )

        event_title = st.text_input(
            "Event title",
            max_chars=255,
            placeholder="Explore Your MBA Future"
        )

        c1, c2, c3 = st.columns(3)

        event_date = c1.date_input(
            "Event date",
            value=date.today()
        )

        event_time = c2.time_input(
            "Event time",
            value=time(18, 0)
        )

        zone = c3.selectbox(
            "Time zone",
            ["ET", "CT", "MT", "PT", "IST", "UTC"]
        )

        audience = st.text_input(
            "Target audience",
            max_chars=255,
            placeholder="Working professionals"
        )

        c1, c2 = st.columns(2)

        registration_goal = c1.number_input(
            "Registration goal",
            min_value=1,
            max_value=2147483647,
            value=200,
            step=1
        )

        paid_budget = c2.number_input(
            "Paid budget ($)",
            min_value=0.0,
            max_value=9999999999.99,
            value=4000.0,
            step=100.0,
            format="%.2f"
        )

        submitted = st.form_submit_button(
            "Create campaign",
            type="primary"
        )

    if not submitted:
        return

    if (
        not program.strip()
        or not event_title.strip()
        or not audience.strip()
    ):

        st.error(
            "Program, event title and audience are required."
        )

        return

    payload = {
        "event_type": event_type,
        "program": program.strip(),
        "event_title": event_title.strip(),
        "event_date": event_date.isoformat(),
        "event_time": (
            f"{event_time.strftime('%I:%M %p').lstrip('0')} {zone}"
        ),
        "audience": audience.strip(),
        "registration_goal": int(registration_goal),
        "paid_budget": round(paid_budget, 2)
    }

    try:

        result = api(
            "POST",
            "/campaigns",
            payload
        )

    except APIError as exc:

        st.error(str(exc))

        return

    st.session_state["notice"] = (
        "Campaign created successfully."
    )

    navigate(
        "Recommendations",
        result["id"]
    )


# ==========================================
# PAGE 4 — RECOMMENDATIONS
# ==========================================

def recommendations_page(campaign):

    cid = campaign["id"]

    st.title("Campaign recommendations")

    st.subheader(campaign["event_title"])

    show_brief(campaign)

    plan = read_api(
        f"/campaigns/{cid}/recommendations"
    )

    items = plan["recommendations"]

    editable = (
        is_marketing()
        and campaign["status"] == "RECOMMENDED"
    )

    if not items:

        st.info(
            "No recommendations have been generated yet."
        )

        if (
            is_marketing()
            and campaign["status"] in {
                "DRAFT",
                "RECOMMENDED"
            }
        ):

            if st.button(
                "Generate recommendations",
                type="primary"
            ):

                perform(
                    "POST",
                    f"/campaigns/{cid}/recommendations",
                    message="Recommendations generated."
                )

        return

    cols = st.columns(3)

    cols[0].metric(
        "Selected budget",
        money(plan["selected_budget"])
    )

    cols[1].metric(
        "Estimated registrations",
        f"{plan['estimated_registrations']} / "
        f"{plan['registration_goal']}"
    )

    cols[2].metric(
        "Goal achievement",
        f"{float(plan['goal_percentage']):.1f}%"
    )

    st.progress(
        progress(
            plan["estimated_registrations"],
            plan["registration_goal"]
        )
    )

    available = float(plan["total_budget"])

    selected_budget = float(
        plan["selected_budget"]
    )

    over_budget = (
        selected_budget > available + 0.000001
    )

    any_selected = any(
        item["selected"]
        for item in items
    )

    if over_budget:

        st.error(
            "Selected budget exceeds the limit by "
            f"{money(selected_budget - available)}."
        )

    else:

        st.caption(
            f"Unallocated budget: "
            f"{money(available - selected_budget)}"
        )

    if not editable:

        if not is_marketing():
            st.info("Plan is read-only.")

        else:
            st.info("The approved plan is locked.")

    st.caption(
        "Registration estimates use illustrative "
        "channel costs, not actual advertising benchmarks."
    )

    for item in items:

        rid = item["id"]

        with st.container(border=True):

            left, right = st.columns([3, 2])

            with left:

                st.subheader(item["channel"])

                st.caption(
                    f"{money(item['cost_per_registration'])} "
                    "per estimated registration"
                )

                st.write(
                    "**Audience:**",
                    item["audience"]
                )

                st.write(
                    "**Reason:**",
                    item["reason"]
                )

            with right:

                st.metric(
                    "Estimated registrations",
                    item["estimated_registrations"]
                )

                if editable:

                    version = (
                        f"{rid}_"
                        f"{item['budget']}_"
                        f"{item['selected']}"
                    )

                    with st.form(
                        f"recommendation_{version}"
                    ):

                        selected = st.checkbox(
                            "Include channel",
                            value=item["selected"]
                        )

                        budget = st.number_input(
                            "Channel budget ($)",
                            min_value=0.0,
                            max_value=9999999999.99,
                            value=float(item["budget"]),
                            step=50.0,
                            format="%.2f"
                        )

                        saved = st.form_submit_button(
                            "Save channel"
                        )

                    if saved:

                        perform(
                            "PATCH",
                            f"/recommendations/{rid}",
                            {
                                "budget": round(budget, 2),
                                "selected": selected
                            },
                            "Channel updated."
                        )

                else:

                    st.write(
                        f"Budget: **{money(item['budget'])}**"
                    )

                    st.write(
                        "Selected"
                        if item["selected"]
                        else "Not selected"
                    )

    if editable:

        if not any_selected:

            st.warning(
                "Select at least one channel before approval."
            )

        if st.button(
            "Approve plan",
            type="primary",
            disabled=over_budget or not any_selected
        ):

            perform(
                "POST",
                f"/campaigns/{cid}/approve-plan",
                message="Plan approved and locked."
            )

    if campaign["status"] in {
        "PLAN_APPROVED",
        "ASSETS_PENDING",
        "READY_TO_LAUNCH",
        "LAUNCHED"
    }:

        if st.button("Continue to asset review"):

            navigate("Asset review")


# ==========================================
# PAGE 5 — ASSET REVIEW
# ==========================================

def asset_label(asset):

    return (
        asset["channel"]
        or asset["asset_type"].replace("_", " ").title()
    )


def render_content(asset):

    content = asset["content"]

    if asset["asset_type"] == "AD":

        if content.get("subject"):

            st.write(
                "**Subject:**",
                content["subject"]
            )

        st.subheader(
            content.get(
                "headline",
                "Advertisement"
            )
        )

        st.write(
            content.get(
                "description",
                content.get("body", "")
            )
        )

        st.write(
            "**Call to action:**",
            content.get("cta", "")
        )

    elif asset["asset_type"] == "LANDING_PAGE":

        st.subheader(
            content.get(
                "headline",
                "Landing page"
            )
        )

        st.write(
            content.get("subheadline", "")
        )

        st.write(
            content.get("description", "")
        )

        details = content.get("event_details")

        if isinstance(details, dict):

            for label, value in details.items():

                st.write(
                    f"**{label.replace('_', ' ').title()}:**",
                    value
                )

        for highlight in content.get("highlights", []):

            st.write("•", highlight)

        st.write(
            "**Call to action:**",
            content.get("cta", "")
        )

    else:

        st.subheader(
            content.get(
                "title",
                "Registration form"
            )
        )

        st.write(
            content.get("description", "")
        )

        fields = content.get("fields", [])

        if isinstance(fields, list) and fields:

            st.dataframe(
                pd.DataFrame(fields),
                use_container_width=True,
                hide_index=True
            )

        st.write(
            "**Submit button:**",
            content.get("submit_button", "")
        )

        st.caption(
            "Form preview only. "
            "No real registrations are collected."
        )


def edit_asset(asset):

    aid = asset["id"]

    original = asset["content"]

    content = dict(original)

    fingerprint = hashlib.sha256(
        json.dumps(
            original,
            sort_keys=True,
            default=str
        ).encode("utf-8")
    ).hexdigest()[:12]

    with st.form(
        f"edit_asset_{aid}_{fingerprint}_{asset['status']}"
    ):

        st.write("**Edit content**")

        # Advertisement editor

        if asset["asset_type"] == "AD":

            content["headline"] = st.text_input(
                "Headline",
                value=original.get("headline", "")
            )

            if (
                "subject" in original
                or asset["channel"] == "Email"
            ):

                content["subject"] = st.text_input(
                    "Email subject",
                    value=original.get("subject", "")
                )

            body_key = (
                "description"
                if "description" in original
                else "body"
            )

            content[body_key] = st.text_area(
                "Description / body",
                value=original.get(body_key, ""),
                height=120
            )

            if (
                "body" in original
                and "description" in original
            ):

                content["body"] = content[body_key]

            content["cta"] = st.text_input(
                "Call to action",
                value=original.get("cta", "")
            )

            if asset["channel"] == "Google Search":

                st.caption(
                    "Google Search: headline maximum "
                    "30 characters; description maximum "
                    "90 characters."
                )

        # Landing page editor

        elif asset["asset_type"] == "LANDING_PAGE":

            content["headline"] = st.text_input(
                "Headline",
                value=original.get("headline", "")
            )

            content["subheadline"] = st.text_input(
                "Subheadline",
                value=original.get("subheadline", "")
            )

            content["description"] = st.text_area(
                "Description",
                value=original.get("description", "")
            )

            highlights = st.text_area(
                "Highlights (one per line)",
                value="\n".join(
                    original.get("highlights", [])
                )
            )

            content["highlights"] = [
                line.strip()
                for line in highlights.splitlines()
                if line.strip()
            ]

            content["cta"] = st.text_input(
                "Call to action",
                value=original.get("cta", "")
            )

        # Registration form editor

        else:

            content["title"] = st.text_input(
                "Form title",
                value=original.get("title", "")
            )

            content["description"] = st.text_area(
                "Description",
                value=original.get("description", "")
            )

            fields_text = st.text_area(
                "Form fields (JSON)",
                value=json.dumps(
                    original.get("fields", []),
                    indent=2,
                    ensure_ascii=False
                ),
                height=230,
                help=(
                    "Keep the email consent checkbox "
                    "optional and unchecked by default."
                )
            )

            content["submit_button"] = st.text_input(
                "Submit button",
                value=original.get("submit_button", "")
            )

            content["success_message"] = st.text_area(
                "Success message",
                value=original.get("success_message", "")
            )

        saved = st.form_submit_button(
            "Save edits"
        )

    if saved:

        if asset["asset_type"] == "REGISTRATION_FORM":

            try:

                fields = json.loads(fields_text)

                if (
                    not isinstance(fields, list)
                    or not all(
                        isinstance(f, dict)
                        for f in fields
                    )
                ):

                    raise ValueError(
                        "Fields must be a JSON array of objects."
                    )

                content["fields"] = fields

            except (ValueError, TypeError) as exc:

                st.error(
                    f"Invalid form fields: {exc}"
                )

                return

        perform(
            "PATCH",
            f"/assets/{aid}",
            {
                "content": content
            },
            "Asset edited. Approval reset."
        )


def asset_card(asset, can_edit, can_validate):

    aid = asset["id"]

    with st.expander(
        f"{asset_label(asset)} · "
        f"{asset['status']} · #{aid}",
        expanded=True
    ):

        render_content(asset)

        if asset["status"] == "APPROVED":

            st.success(
                f"Approved by user {asset['approved_by']} "
                f"at {asset['approved_at']} (UTC)."
            )

        # Policy history

        if st.button(
            "View policy history",
            key=f"history_{aid}"
        ):

            try:

                checks = api(
                    "GET",
                    f"/assets/{aid}/policy-checks"
                )

                if checks:

                    st.dataframe(
                        pd.DataFrame(checks),
                        use_container_width=True,
                        hide_index=True
                    )

                    st.caption(
                        "History includes prior checks "
                        "and rejected edits."
                    )

                else:

                    st.info(
                        "No policy checks have been recorded."
                    )

            except APIError as exc:

                st.error(str(exc))

        # Validate individual asset

        if can_validate:

            if st.button(
                "Validate",
                key=f"validate_{aid}"
            ):

                try:

                    result = api(
                        "POST",
                        f"/assets/{aid}/validate"
                    )

                    if result["passed"]:

                        st.success(
                            "Policy checks passed."
                        )

                    else:

                        for error in result["errors"]:

                            st.error(error)

                except APIError as exc:

                    st.error(str(exc))

        # Human-in-the-loop approval

        if can_edit:

            st.divider()

            edit_asset(asset)

            left, right = st.columns(2)

            if left.button(
                "Regenerate",
                key=f"regenerate_{aid}"
            ):

                perform(
                    "POST",
                    f"/assets/{aid}/regenerate",
                    message=(
                        "Asset regenerated. "
                        "Review and approve it again."
                    )
                )

            if right.button(
                "Approve",
                key=f"approve_{aid}",
                type="primary",
                disabled=asset["status"] == "APPROVED"
            ):

                perform(
                    "POST",
                    f"/assets/{aid}/approve",
                    message=(
                        "Asset approved after policy checks."
                    )
                )


def asset_review(campaign):

    cid = campaign["id"]

    st.title("Asset review")

    st.subheader(campaign["event_title"])

    assets = read_api(
        f"/campaigns/{cid}/assets"
    )

    can_edit = (
        is_marketing()
        and campaign["status"] in REVIEW_STATES
    )

    if not assets:

        st.info("No generated assets yet.")

        if (
            is_marketing()
            and campaign["status"] == "PLAN_APPROVED"
        ):

            if st.button(
                "Generate assets",
                type="primary"
            ):

                perform(
                    "POST",
                    f"/campaigns/{cid}/assets/generate",
                    message="Draft assets generated."
                )

        else:

            st.caption(
                "Approve a plan before generating assets."
            )

        return

    approved = sum(
        asset["status"] == "APPROVED"
        for asset in assets
    )

    st.metric(
        "Human approvals",
        f"{approved} / {len(assets)}"
    )

    st.progress(
        progress(approved, len(assets))
    )

    if not can_edit:

        st.info(
            "Assets are read-only in this role "
            "or campaign state."
        )

    if is_marketing():

        if st.button("Validate all assets"):

            try:

                result = api(
                    "POST",
                    f"/campaigns/{cid}/validate-assets"
                )

                if result["eligible_for_approval"]:

                    st.success(
                        f"All {result['total_assets']} assets "
                        "pass policy checks."
                    )

                else:

                    st.error(
                        f"{result['failed_assets']} assets "
                        "failed policy checks."
                    )

                    for check in result["results"]:

                        if not check["passed"]:

                            st.error(
                                f"Asset #{check['asset_id']}: "
                                f"{', '.join(check['errors'])}"
                            )

            except APIError as exc:

                st.error(str(exc))

    tabs = st.tabs([
        "Advertisements",
        "Landing page",
        "Registration form"
    ])

    asset_types = [
        "AD",
        "LANDING_PAGE",
        "REGISTRATION_FORM"
    ]

    for tab, asset_type in zip(tabs, asset_types):

        with tab:

            group = [
                asset for asset in assets
                if asset["asset_type"] == asset_type
            ]

            if not group:

                st.info("No assets of this type.")

            for asset in group:

                asset_card(
                    asset,
                    can_edit,
                    is_marketing()
                )

    if campaign["status"] == "READY_TO_LAUNCH":

        if st.button("Continue to launch"):

            navigate("Launch")


# ==========================================
# PAGE 6 — SIMULATED LAUNCH
# ==========================================

def launch_page(campaign):

    cid = campaign["id"]

    st.title("Simulated launch")

    st.subheader(campaign["event_title"])

    show_brief(campaign)

    assets = read_api(
        f"/campaigns/{cid}/assets"
    )

    plan = read_api(
        f"/campaigns/{cid}/recommendations"
    )

    selected = [
        recommendation
        for recommendation in plan["recommendations"]
        if recommendation["selected"]
    ]

    expected = {
        ("AD", r["channel"])
        for r in selected
    }

    expected.update({
        ("LANDING_PAGE", None),
        ("REGISTRATION_FORM", None)
    })

    actual = {
        (a["asset_type"], a["channel"])
        for a in assets
    }

    complete = (
        bool(selected)
        and actual == expected
        and len(assets) == len(expected)
    )

    approved = sum(
        a["status"] == "APPROVED"
        and a.get("approved_by") is not None
        and a.get("approved_at") is not None
        for a in assets
    )

    required_count = (
        len(expected)
        if selected
        else 0
    )

    cols = st.columns(2)

    cols[0].metric(
        "Approved assets",
        f"{approved} / {required_count}"
    )

    cols[1].metric(
        "Selected channels",
        len(selected)
    )

    st.progress(
        progress(
            approved,
            required_count
        )
    )

    st.write(
        "**Channels:**",
        ", ".join(
            r["channel"]
            for r in selected
        ) or "None"
    )

    if assets:

        records = [
            {
                "Asset": asset_label(asset),
                "Status": asset["status"],
                "Approver": asset.get("approved_by")
            }
            for asset in assets
        ]

        st.dataframe(
            pd.DataFrame(records),
            use_container_width=True,
            hide_index=True
        )

    # Already launched

    if campaign["status"] == "LAUNCHED":

        st.success(
            "Campaign launched in simulation mode. "
            "No money was spent and no ads were published."
        )

        if campaign.get("launched_at"):

            st.write(
                "**Launched at (UTC):**",
                campaign["launched_at"]
            )

        if campaign.get("launched_by") is not None:

            st.write(
                "**Launched by:**",
                campaign["launched_by"]
            )

        logs = read_api(
            f"/campaigns/{cid}/audit"
        )

        launch = next(
            (
                log for log in logs
                if log["action"] == "CAMPAIGN_LAUNCHED"
            ),
            None
        )

        if launch:

            st.json(launch["details"])

        return

    if not is_marketing():

        st.info(
            "Only Marketing users can launch campaigns."
        )

        return

    budget_ok = (
        float(plan["selected_budget"])
        <= float(plan["total_budget"]) + 0.000001
    )

    ready = (
        campaign["status"] == "READY_TO_LAUNCH"
        and complete
        and approved == len(expected)
        and budget_ok
    )

    if not ready:

        st.warning(
            "Approve the plan and every required "
            "asset before launching."
        )

        return

    st.info(
        "The backend will re-check approvals, "
        "asset completeness, budget and policy "
        "compliance before launch."
    )

    with st.form(
        f"launch_{cid}",
        clear_on_submit=True
    ):

        confirm = st.checkbox(
            "I confirm that I want to launch "
            "this campaign in simulation mode."
        )

        submitted = st.form_submit_button(
            "Launch campaign",
            type="primary"
        )

    if submitted:

        if not confirm:

            st.error(
                "You must explicitly confirm the launch."
            )

            return

        perform(
            "POST",
            f"/campaigns/{cid}/launch",
            {
                "confirm": True
            },
            "Simulated launch successful."
        )


# ==========================================
# PAGE 7 — AUDIT HISTORY
# ==========================================

def audit_page(campaign):

    st.title("Audit history")

    st.subheader(campaign["event_title"])

    logs = read_api(
        f"/campaigns/{campaign['id']}/audit"
    )

    if not logs:

        st.info(
            "No audit events have been recorded "
            "for this campaign."
        )

        return

    actions = sorted({
        log["action"]
        for log in logs
    })

    selected = st.multiselect(
        "Filter actions",
        actions,
        default=actions
    )

    filtered = [
        log for log in logs
        if log["action"] in selected
    ]

    st.metric(
        "Matching audit records",
        len(filtered)
    )

    st.caption(
        "Server timestamps are displayed "
        "as returned by the API."
    )

    rows = []

    for log in filtered:

        rows.append({
            "ID": log["id"],
            "User ID": log["user_id"],
            "Action": log["action"],
            "Created at": log["created_at"],
            "Details": json.dumps(
                log["details"],
                ensure_ascii=False,
                default=str
            )
        })

    st.dataframe(
        pd.DataFrame(
            rows,
            columns=[
                "ID",
                "User ID",
                "Action",
                "Created at",
                "Details"
            ]
        ),
        use_container_width=True,
        hide_index=True
    )

    if filtered:

        by_id = {
            log["id"]: log
            for log in filtered
        }

        selected_log = st.selectbox(
            "Inspect audit record",
            list(by_id),
            format_func=lambda lid: (
                f"#{lid} — {by_id[lid]['action']}"
            )
        )

        st.json(
            by_id[selected_log]["details"]
        )


# ==========================================
# MAIN — AUTHORIZATION AND NAVIGATION
# ==========================================

def main():

    # Check whether user is authenticated

    if not st.session_state.get("token"):

        login_page()

        return

    # IMPORTANT:
    # Admissions users cannot access the planner

    if not is_marketing():

        st.title("EDMO 360")

        st.subheader("Connected University")

        st.warning(
            "Access denied. Only Marketing users "
            "can use the campaign planner."
        )

        st.write(
            f"Signed in as: "
            f"{st.session_state.get('email', '')}"
        )

        st.write(
            f"Role: "
            f"{st.session_state.get('role', '').title()}"
        )

        if st.button("Logout"):

            logout()

        return

    # Fetch campaign data only for Marketing users

    campaigns = read_api("/campaigns")

    campaign_by_id = {
        campaign["id"]: campaign
        for campaign in campaigns
    }

    campaign_ids = list(
        campaign_by_id
    )

    pages = [
        "Dashboard",
        "Event brief",
        "Recommendations",
        "Asset review",
        "Launch",
        "Audit history"
    ]

    pending_page = st.session_state.pop(
        "next_page",
        None
    )

    if pending_page in pages:

        st.session_state["page"] = pending_page

    if st.session_state.get("page") not in pages:

        st.session_state["page"] = "Dashboard"

    pending_campaign = st.session_state.pop(
        "next_campaign",
        None
    )

    if pending_campaign in campaign_by_id:

        st.session_state["selected_campaign_id"] = (
            pending_campaign
        )

    if (
        campaign_ids
        and st.session_state.get(
            "selected_campaign_id"
        ) not in campaign_ids
    ):

        st.session_state["selected_campaign_id"] = (
            campaign_ids[0]
        )

    st.sidebar.title("EDMO 360")

    st.sidebar.caption(
        "Connected University"
    )

    st.sidebar.write(
        st.session_state.get("email", "")
    )

    st.sidebar.write(
        f"Role: **{st.session_state.get('role', '').title()}**"
    )

    if st.sidebar.button("Logout"):

        logout()

    page = st.sidebar.radio(
        "Navigation",
        pages,
        key="page"
    )

    selected_id = None

    if campaign_ids:

        selected_id = st.sidebar.selectbox(
            "Active campaign",
            campaign_ids,
            key="selected_campaign_id",
            format_func=lambda cid: (
                f"#{cid} — "
                f"{campaign_by_id[cid]['event_title']}"
            )
        )

    notice = st.session_state.pop(
        "notice",
        None
    )

    if notice:

        st.success(notice)

    if page == "Dashboard":

        dashboard(
            campaigns,
            selected_id
        )

    elif page == "Event brief":

        event_brief()

    else:

        if selected_id is None:

            st.info(
                "Create a campaign first."
            )

            return

        campaign = read_api(
            f"/campaigns/{selected_id}"
        )

        views = {
            "Recommendations": recommendations_page,
            "Asset review": asset_review,
            "Launch": launch_page,
            "Audit history": audit_page
        }

        views[page](campaign)


if __name__ == "__main__":

    main()