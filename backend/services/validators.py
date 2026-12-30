import re


# 1. Google Ads character limit validation

def validate_google_ad(content):

    errors = []

    headline = content.get("headline", "")

    # Phase 8 uses "body" instead of "description"
    description = content.get(
        "description",
        content.get("body", "")
    )

    if not isinstance(headline, str) or not headline.strip():

        errors.append("Headline is required")

    elif len(headline) > 30:

        errors.append(
            "Headline exceeds 30 characters"
        )

    if not isinstance(description, str) or not description.strip():

        errors.append("Description is required")

    elif len(description) > 90:

        errors.append(
            "Description exceeds 90 characters"
        )

    return errors


# 2. Prohibited promise detection

PROHIBITED_PATTERNS = {

    "Guaranteed admission":
        r"\b(?:guaranteed\s+admissions?|"
        r"guarantee\s+(?:you\s+)?admissions?|"
        r"admissions?\s+(?:is\s+)?guaranteed)\b",

    "Guaranteed employment":
        r"\b(?:guaranteed\s+(?:employment|jobs?)|"
        r"guarantee\s+(?:you\s+)?(?:employment|jobs?)|"
        r"(?:employment|jobs?)\s+(?:is\s+)?guaranteed)\b",

    "100% placement":
        r"\b100\s*(?:%|percent)\s*"
        r"(?:job\s+)?placements?\b",

    "Guaranteed placement":
        r"\bguaranteed\s+(?:job\s+)?placements?\b"
}


def extract_text(content):

    if isinstance(content, str):

        return content

    if isinstance(content, dict):

        return " ".join(
            extract_text(value)
            for value in content.values()
        )

    if isinstance(content, list):

        return " ".join(
            extract_text(item)
            for item in content
        )

    return ""


def validate_prohibited_promises(content):

    errors = []

    text = extract_text(content)

    for name, pattern in PROHIBITED_PATTERNS.items():

        if re.search(
            pattern,
            text,
            re.IGNORECASE
        ):

            errors.append(
                f"Prohibited promise detected: {name}"
            )

    return errors


# 3. Email consent validation

def validate_email_consent(content):

    errors = []

    fields = content.get("fields", [])

    if not isinstance(fields, list):

        return ["Invalid registration form fields"]

    for field in fields:

        if not isinstance(field, dict):

            continue

        if field.get("type") != "checkbox":

            continue

        label = str(
            field.get("label", "")
        ).lower()

        has_consent = re.search(
            r"\b(agree|consent|opt.in)\b",
            label
        )

        has_communication = re.search(
            r"\b(email|emails|marketing communications)\b",
            label
        )

        if has_consent and has_communication:

            if field.get("required", False) is not False:

                return [
                    "Marketing consent must be optional"
                ]

            if field.get("default", False) is not False:

                return [
                    "Consent checkbox must not be pre-selected"
                ]

            return []

    errors.append(
        "Registration form must include a meaningful "
        "email consent checkbox"
    )

    return errors


# 4. Common validation function

def validate_asset(asset_type, channel, content):

    errors = []

    if not isinstance(content, dict):

        return ["Asset content must be a JSON object"]

    if (
        asset_type == "AD"
        and channel == "Google Search"
    ):

        errors.extend(
            validate_google_ad(content)
        )

    errors.extend(
        validate_prohibited_promises(content)
    )

    if asset_type == "REGISTRATION_FORM":

        errors.extend(
            validate_email_consent(content)
        )

    return errors