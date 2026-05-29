import json
import time
from urllib.parse import urlencode

import httpx

from .algolia_key_manager import AlgoliaKeyManager


class AlgoliaClient:
    def __init__(self, config):
        self.config = config
        self.config.validate()
        self.config.raw_dir.mkdir(exist_ok=True)

    def get_url(self) -> str:
        return (
            f"https://{self.config.algolia_app_id.lower()}-dsn.algolia.net"
            f"/1/indexes/{self.config.algolia_index}/query"
        )

    def create_client(self) -> httpx.Client:
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Referer": self.config.directory_url,
            "Origin": "https://www.mipim.com",
            "X-Algolia-Application-Id": self.config.algolia_app_id,
            "X-Algolia-API-Key": self.config.algolia_api_key,
            "X-Algolia-Agent": "Algolia for JavaScript (3.35.1); Browser",
        }

        return httpx.Client(headers=headers, timeout=30)

    def fetch_page(self, client: httpx.Client, page: int, query: str = "", filters: str = "") -> dict:
        params = {
            "query": query,
            "page": page,
            "hitsPerPage": self.config.hits_per_page,
        }

        if filters:
            params["filters"] = filters

        payload = {
            "params": urlencode(params)
        }

        response = client.post(self.get_url(), json=payload)

        print(f"Page {page} | status={response.status_code}")

        response.raise_for_status()

        data = response.json()

        raw_path = self.config.raw_dir / f"page_{page}.json"
        raw_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        return data

    def get_hit_id(self, hit: dict) -> str:
        return (
            hit.get("objectID")
            or hit.get("id")
            or hit.get("participantId")
            or hit.get("userId")
            or ""
        )

    def download_segment(self, client: httpx.Client, label: str, filters: str = "") -> list[dict]:
        segment_hits = []
        seen_ids = set()

        print(f"\n--- Stahuji segment: {label} ---")
        if filters:
            print(f"Filters: {filters}")

        first_page = self.fetch_page(client, page=0, filters=filters)

        nb_hits = int(first_page.get("nbHits") or 0)
        nb_pages = int(first_page.get("nbPages") or 1)

        print(f"{label}: nbHits={nb_hits}, nbPages={nb_pages}")

        if self.config.max_pages and self.config.max_pages > 0:
            pages_to_download = min(self.config.max_pages, nb_pages)
        else:
            pages_to_download = nb_pages

        if nb_hits > nb_pages * self.config.hits_per_page:
            print(
                f"POZOR: Segment {label} má {nb_hits}, ale stránkování pustí cca "
                f"{nb_pages * self.config.hits_per_page}. Bude potřeba ho dál dělit."
            )

        def add_hits(page_data: dict):
            for hit in page_data.get("hits", []):
                hit_id = self.get_hit_id(hit)
                if not hit_id or hit_id in seen_ids:
                    continue

                seen_ids.add(hit_id)
                segment_hits.append(hit)

        add_hits(first_page)

        for page in range(1, pages_to_download):
            page_data = self.fetch_page(client, page=page, filters=filters)
            add_hits(page_data)

            print(f"{label}: staženo zatím {len(segment_hits)}")
            time.sleep(0.25)

        print(f"{label}: hotovo, unikátních záznamů {len(segment_hits)}")

        return segment_hits

    def download_participants(self) -> list[dict]:
        all_hits = []
        seen_ids = set()

        segments = [
            {
                "label": "Visitors",
                "filters": 'featureFilters.multilingualNames.name:"Visitors"',
            },
            {
                "label": "Exhibitors",
                "filters": 'featureFilters.multilingualNames.name:"Exhibitors"',
            },
        ]

        with self.create_client() as client:
            for segment in segments:
                hits = self.download_segment(
                    client=client,
                    label=segment["label"],
                    filters=segment["filters"],
                )

                for hit in hits:
                    hit_id = self.get_hit_id(hit)

                    if not hit_id or hit_id in seen_ids:
                        continue

                    seen_ids.add(hit_id)
                    all_hits.append(hit)

        self.config.merged_raw_file.write_text(
            json.dumps(all_hits, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        print(f"\nRaw data uložena do: {self.config.merged_raw_file.resolve()}")
        print(f"Celkem unikátních participantů: {len(all_hits)}")

        return all_hits

    def _add_hits(self, page_data: dict, all_hits: list[dict], seen_ids: set):
        for hit in page_data.get("hits", []):
            hit_id = self.get_hit_id(hit)

            if not hit_id or hit_id in seen_ids:
                continue

            seen_ids.add(hit_id)
            all_hits.append(hit)
