import re
from urllib.parse import urlencode

import httpx

from . import algolia_app_id, algolia_index, algolia_api_key, algolia_directory_url, hits_per_range, max_pages

class GetData:
    def __init__(self):
        pass

    def clean(value) -> str:
        if value is None:
            return ""
        return str(value).strip()

    def join_values(self, values) -> str:
        if not values:
            return ""

        cleaned = []
        for value in values:
            value = self.clean(value)
            if value:
                cleaned.append(value)

        return " | ".join(cleaned)

    def slugify(self, value: str) -> str:
        value = self.clean(value).lower()
        value = re.sub(r"[^a-z0-9]+", "_", value)
        value = re.sub(r"_+", "_", value)
        return value.strip("_")

    def require_env(self):
        missing = []

        required = {
            "MIPIM_ALGOLIA_APP_ID": algolia_app_id,
            "MIPIM_ALGOLIA_INDEX": algolia_index,
            "MIPIM_ALGOLIA_API_KEY": algolia_api_key,
        }

        for key, value in required.items():
            if not value:
                missing.append(key)

        if missing:
            raise RuntimeError(f"Chybí v .env: {', '.join(missing)}")

    # algolia download
    def get_algolia_url(self) -> str:
        return (
            f"https://{algolia_app_id.lower()}-dsn.algolia.net"
            f"/1/indexes/{algolia_index}/query"
        )

    def create_client(self) -> httpx.Client:
        self.require_env()

        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Referer": algolia_directory_url,
            "Origin": "https://www.mipim.com",
            "X-Algolia-Application-Id": algolia_app_id,
            "X-Algolia-API-Key": algolia_api_key,
            "X-Algolia-Agent": "Algolia for JavaScript (3.35.1); Browser",
        }

        return httpx.Client(headers=headers, timeout=30)

    def fetch_page(client: httpx.Client, page: int, query: str = "") -> dict:
        params = {
            "query": query,
            "page": page,
            "hitsPerPage": hits_per_range,
        }

        payload = {
            "params": urlencode(params)
        }

        response = client.post(seget_algolia_url(), json=payload)

        print(f"Page {page} | status={response.status_code}")

        response.raise_for_status()

        data = response.json()

        raw_path = RAW_DIR / f"page_{page}.json"
        raw_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        return data

    def get_hit_id(hit: dict) -> str:
        return (
                clean(hit.get("objectID"))
                or clean(hit.get("id"))
                or clean(hit.get("participantId"))
                or clean(hit.get("userId"))
        )

    def download_participants() -> list[dict]:
        all_hits = []
        seen_ids = set()

        with create_client() as client:
            first_page = fetch_page(client, page=0)

            nb_hits = int(first_page.get("nbHits") or 0)
            nb_pages = int(first_page.get("nbPages") or 1)

            print(f"Algolia says: nbHits={nb_hits}, nbPages={nb_pages}")

            if MAX_PAGES and MAX_PAGES > 0:
                pages_to_download = min(MAX_PAGES, nb_pages)
            else:
                pages_to_download = nb_pages

            theoretical_limit = pages_to_download * HITS_PER_PAGE
            if nb_hits > nb_pages * HITS_PER_PAGE:
                print(
                    f"POZOR: nbHits={nb_hits}, ale dostupné stránkování vrací cca "
                    f"{nb_pages * HITS_PER_PAGE}. Zbytek bude potřeba později dělit přes filtry."
                )

            def add_hits(page_data: dict):
                for hit in page_data.get("hits", []):
                    hit_id = get_hit_id(hit)
                    if not hit_id:
                        continue

                    if hit_id in seen_ids:
                        continue

                    seen_ids.add(hit_id)
                    all_hits.append(hit)

            add_hits(first_page)

            for page in range(1, pages_to_download):
                page_data = fetch_page(client, page=page)
                add_hits(page_data)

                print(f"Staženo unikátních lidí zatím: {len(all_hits)}")

                # Bezpečně, neagresivně.
                time.sleep(0.25)

        MERGED_RAW_FILE.write_text(
            json.dumps(all_hits, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        print(f"\nRaw merged uložen do: {MERGED_RAW_FILE.resolve()}")
        print(f"Celkem unikátních participantů: {len(all_hits)}")

        return all_hits