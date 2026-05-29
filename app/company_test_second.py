import json
from pathlib import Path

PARTICIPANTS_FILE = Path("mipim_participants_raw.json")
COMPANIES_FILE = Path("companies_raw_all.json")


def main():
    participants = json.loads(PARTICIPANTS_FILE.read_text(encoding="utf-8"))
    companies_payload = json.loads(COMPANIES_FILE.read_text(encoding="utf-8"))

    if isinstance(companies_payload, dict):
        companies = companies_payload.get("hits", [])
    elif isinstance(companies_payload, list):
        companies = companies_payload
    else:
        raise RuntimeError("Neznámý formát companies souboru.")

    participant_org_ids = set()

    for hit in participants:
        org = hit.get("exhibitingOrganisation") or {}
        org_id = org.get("organisationId")
        if org_id:
            participant_org_ids.add(org_id)

    company_org_ids = set()

    for company in companies:
        org_id = company.get("organisationGuid")
        if org_id:
            company_org_ids.add(org_id)

    matches = participant_org_ids & company_org_ids

    print("Participant organisation IDs:", len(participant_org_ids))
    print("Company organisation IDs:", len(company_org_ids))
    print("Matches:", len(matches))

    print("\nFirst matches:")
    for org_id in list(matches)[:10]:
        print(org_id)


if __name__ == "__main__":
    main()