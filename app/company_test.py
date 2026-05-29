import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv

load_dotenv()

APP_ID = os.getenv("MIPIM_COMPANIES_ALGOLIA_APP_ID")
INDEX = os.getenv("MIPIM_COMPANIES_ALGOLIA_INDEX")
API_KEY = os.getenv("MIPIM_COMPANIES_ALGOLIA_API_KEY")
REFERER = os.getenv(
    "MIPIM_COMPANY_DIRECTORY_URL",
    "https://www.mipim.com/en-gb/portal/company-directory.html"
)

OUTPUT_FILE = Path("companies_raw_all.json")


def get_url():
    return f"https://{APP_ID.lower()}-dsn.algolia.net/1/indexes/{INDEX}/query"


def fetch_page(client, page: int):
    params = {
        "query": "",
        "page": page,
        "hitsPerPage": 1000,
        "filters": "recordType:exhibitor AND locale:en-gb AND eventEditionId:eve-768c4c4d-36f1-41e7-a75b-3a984773d79f",
        "typoTolerance": "false",
    }

    payload = {
        "params": urlencode(params)
    }

    response = client.post(get_url(), json=payload)

    print(f"Company page {page} | status={response.status_code}")

    response.raise_for_status()
    return response.json()


def main():
    if not APP_ID or not INDEX or not API_KEY:
        raise RuntimeError("Chybí companies Algolia hodnoty v .env")

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Referer": REFERER,
        "Origin": "https://www.mipim.com",
        "X-Algolia-Application-Id": APP_ID,
        "X-Algolia-API-Key": API_KEY,
        "X-Algolia-Agent": "Algolia for JavaScript (3.35.1); Browser",
    }

    all_hits = []
    seen_ids = set()

    with httpx.Client(headers=headers, timeout=30) as client:
        first_page = fetch_page(client, page=0)

        nb_hits = int(first_page.get("nbHits") or 0)
        nb_pages = int(first_page.get("nbPages") or 1)

        print("nbHits:", nb_hits)
        print("nbPages:", nb_pages)

        for hit in first_page.get("hits", []):
            object_id = hit.get("objectID") or hit.get("id") or hit.get("organisationGuid")
            if object_id and object_id not in seen_ids:
                seen_ids.add(object_id)
                all_hits.append(hit)

        for page in range(1, nb_pages):
            page_data = fetch_page(client, page=page)

            for hit in page_data.get("hits", []):
                object_id = hit.get("objectID") or hit.get("id") or hit.get("organisationGuid")
                if object_id and object_id not in seen_ids:
                    seen_ids.add(object_id)
                    all_hits.append(hit)

            print(f"Staženo companies zatím: {len(all_hits)}")
            time.sleep(0.25)

    OUTPUT_FILE.write_text(
        json.dumps(all_hits, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"\nHotovo. Companies: {len(all_hits)}")
    print(f"Uloženo do: {OUTPUT_FILE.resolve()}")

    print("\nPreview:")
    for hit in all_hits[:10]:
        print(
            hit.get("companyName"),
            "| org:",
            hit.get("organisationGuid"),
            "| website:",
            hit.get("website"),
            "| phone:",
            hit.get("phone"),
        )


if __name__ == "__main__":
    main()