import json
from pathlib import Path

import pandas as pd

INPUT_FILE = Path("sample_participants_merged.json")
OUTPUT_CSV = Path("participants_preview.csv")
OUTPUT_XLSX = Path("participants_preview.xlsx")


def clean(value):
    if value is None:
        return ""

    return str(value).strip()


def join_list(values):
    if not values:
        return ""

    return " | ".join(clean(v) for v in values if clean(v))


def get_org(hit):
    return hit.get("exhibitingOrganisation") or {}


def get_stands(hit):
    org = get_org(hit)
    stands = org.get("stands") or []

    names = []
    for stand in stands:
        name = stand.get("name")
        if name:
            names.append(name)

    return join_list(names)


def get_feature_type(hit):
    filters = hit.get("featureFilters") or []
    names = []

    for item in filters:
        multilingual_names = item.get("multilingualNames") or []

        for name_obj in multilingual_names:
            name = name_obj.get("name")
            if name:
                names.append(name)

    return join_list(sorted(set(names)))


def get_pps_lvl0(hit, key):
    pps = hit.get("ppsFilterData") or {}
    value = pps.get(key) or {}
    return join_list(value.get("lvl0") or [])


def get_pps_lvl1(hit, key):
    pps = hit.get("ppsFilterData") or {}
    value = pps.get(key) or {}
    return join_list(value.get("lvl1") or [])


def get_company_activity(hit):
    value = get_pps_lvl0(hit, "Company activity")
    if value:
        return value

    return get_pps_lvl0(hit, "Company main activity")


def get_company_activity_detail(hit):
    value = get_pps_lvl1(hit, "Company activity")
    if value:
        return value

    return get_pps_lvl1(hit, "Company main activity")


def get_profile_responses(hit):
    responses = hit.get("profileResponses") or []
    parts = []

    for response in responses:
        question_id = clean(response.get("questionId"))
        answers = response.get("answers") or []

        answer_texts = []
        for answer in answers:
            text = clean(answer.get("text"))
            if text:
                answer_texts.append(text)

        if answer_texts:
            parts.append(f"{question_id}: {join_list(answer_texts)}")

    return " ; ".join(parts)


def get_email(hit):
    show_contact = hit.get("showContactInformation") is True
    hidden_for_event = hit.get("hideContactDetailsForEventEdition") is True

    if show_contact and not hidden_for_event:
        return clean(hit.get("email"))

    return ""


def normalize_hit(hit):
    org = get_org(hit)

    first_name = clean(hit.get("firstName"))
    last_name = clean(hit.get("lastName"))

    return {
        "full_name": clean(f"{first_name} {last_name}"),
        "first_name": first_name,
        "last_name": last_name,
        "email": get_email(hit),
        "job_title": clean(hit.get("jobTitle")),
        "company": clean(org.get("displayName")),
        "company_country": clean(org.get("country")),
        "participant_country": get_pps_lvl0(hit, "Country"),
        "stands": get_stands(hit),
        "type": get_feature_type(hit),
        "company_activity": get_company_activity(hit),
        "company_activity_detail": get_company_activity_detail(hit),
        "asset_classes": get_pps_lvl0(hit, "What real estate asset classes are you interested in?"),
        "countries_of_interest": get_pps_lvl1(hit, "What are your Countries of interest?"),
        "target_company_types": get_pps_lvl1(hit, "What type of company do you want to interact with?"),
        "description": clean(hit.get("description")),
        "profile_responses": get_profile_responses(hit),
        "participant_id": clean(hit.get("participantId")),
        "user_id": clean(hit.get("userId")),
        "object_id": clean(hit.get("objectID") or hit.get("id")),
        "organisation_id": clean(org.get("organisationId")),
        "is_active": hit.get("isActive"),
        "created_datetime": clean(hit.get("createdDateTime")),
        "last_updated_datetime": clean(hit.get("lastUpdatedDateTime")),
        "photo_key": clean(hit.get("photoKey")),
    }


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Soubor neexistuje: {INPUT_FILE}")

    hits = json.loads(INPUT_FILE.read_text(encoding="utf-8"))

    rows = [normalize_hit(hit) for hit in hits]

    df = pd.DataFrame(rows)

    if "participant_id" in df.columns:
        df = df.drop_duplicates(subset=["participant_id"], keep="first")

    df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    df.to_excel(OUTPUT_XLSX, index=False)

    print(f"Načteno raw záznamů: {len(hits)}")
    print(f"Uloženo unikátních řádků: {len(df)}")
    print(f"CSV: {OUTPUT_CSV.resolve()}")
    print(f"XLSX: {OUTPUT_XLSX.resolve()}")

    print("\nPreview prvních 10 řádků:")
    print(df[[
        "full_name",
        "email",
        "job_title",
        "company",
        "participant_country",
        "type"
    ]].head(10).to_string(index=False))


if __name__ == "__main__":
    main()