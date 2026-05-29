import json
import time
from urllib.parse import urlencode

import httpx


class CompanyClient:
    def __init__(self, config):
        self.config = config

    def get_url(self) -> str:
        return (
            f"https://{self.config.companies_algolia_app_id.lower()}-dsn.algolia.net"
            f"/1/indexes/{self.config.companies_algolia_index}/query"
        )

    def create_client(self) -> httpx.Client:
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Referer": self.config.company_directory_url,
            "Origin": "https://www.mipim.com",
            "X-Algolia-Application-Id": self.config.companies_algolia_app_id,
            "X-Algolia-API-Key": self.config.companies_algolia_api_key,
            "X-Algolia-Agent": "Algolia for JavaScript (3.35.1); Browser",
        }

        return httpx.Client(headers=headers, timeout=30)

    def fetch_page(self, client: httpx.Client, page: int) -> dict:
        params = {
            "query": "",
            "page": page,
            "hitsPerPage": self.config.companies_hits_per_page,
            "filters": (
                "recordType:exhibitor AND locale:en-gb AND "
                "eventEditionId:eve-768c4c4d-36f1-41e7-a75b-3a984773d79f"
            ),
            "typoTolerance": "false",
        }

        payload = {
            "params": urlencode(params)
        }

        if page == 0:
            print("DEBUG company app_id:", self.config.companies_algolia_app_id)
            print("DEBUG company index:", self.config.companies_algolia_index)
            print("DEBUG company key prefix:", str(self.config.companies_algolia_api_key)[:8])
            print("DEBUG company url:", self.get_url())
            print("DEBUG company params:", payload["params"])

        response = client.post(self.get_url(), json=payload)

        print(f"Company page {page} | status={response.status_code}")

        response.raise_for_status()
        return response.json()

    def get_company_id(self, company: dict) -> str:
        return (
            company.get("objectID")
            or company.get("id")
            or company.get("organisationGuid")
            or ""
        )

    def add_companies(self, page_data: dict, all_companies: list[dict], seen_ids: set):
        for company in page_data.get("hits", []):
            company_id = self.get_company_id(company)

            if not company_id:
                continue

            if company_id in seen_ids:
                continue

            seen_ids.add(company_id)
            all_companies.append(company)

    def download_companies(self) -> list[dict]:
        all_companies = []
        seen_ids = set()

        with self.create_client() as client:
            first_page = self.fetch_page(client, page=0)

            print("DEBUG first company page keys:", first_page.keys())
            print("DEBUG nbHits:", first_page.get("nbHits"))
            print("DEBUG nbPages:", first_page.get("nbPages"))
            print("DEBUG hits len:", len(first_page.get("hits", [])))

            if first_page.get("hits"):
                first = first_page["hits"][0]
                print("DEBUG first company:")
                print("companyName:", first.get("companyName"))
                print("organisationGuid:", first.get("organisationGuid"))
                print("website:", first.get("website"))
                print("phone:", first.get("phone"))

            nb_hits = int(first_page.get("nbHits") or 0)
            nb_pages = int(first_page.get("nbPages") or 1)

            print(f"Companies: nbHits={nb_hits}, nbPages={nb_pages}")

            self.add_companies(first_page, all_companies, seen_ids)

            for page in range(1, nb_pages):
                page_data = self.fetch_page(client, page=page)
                self.add_companies(page_data, all_companies, seen_ids)

                print(f"Staženo companies zatím: {len(all_companies)}")
                time.sleep(0.25)

        self.config.companies_raw_file.write_text(
            json.dumps(all_companies, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        print(f"Companies raw uložené do: {self.config.companies_raw_file.resolve()}")
        print(f"Celkem companies: {len(all_companies)}")

        return all_companies

    def build_company_map(self, companies: list[dict]) -> dict:
        company_map = {}

        for company in companies:
            organisation_guid = str(company.get("organisationGuid") or "").strip()

            if not organisation_guid:
                continue

            company_map[organisation_guid] = company

        return company_map

    def enrich_participants(self, participant_rows: list[dict], companies: list[dict]) -> list[dict]:
        company_map = self.build_company_map(companies)

        enriched_rows = []
        matched = 0
        websites_added = 0
        phones_added = 0

        for row in participant_rows:
            row = dict(row)

            organisation_id = str(row.get("organisation_id") or "").strip()
            company = company_map.get(organisation_id)

            if company:
                matched += 1

                phone = str(company.get("phone") or "").strip()

                website = str(company.get("website") or "").strip()
                email = str(row.get("email") or "").strip()

                if website:
                    row["website"] = website
                    row["website_source"] = "mipim data"
                    websites_added += 1
                else:
                    guessed_website = self.guess_website_from_email(email)

                    if guessed_website:
                        row["website"] = guessed_website
                        row["website_source"] = "email"
                        websites_added += 1
                    else:
                        row["website"] = ""
                        row["website_source"] = ""

                if phone:
                    row["phone"] = phone
                    phones_added += 1

                if not row.get("company"):
                    row["company"] = str(company.get("companyName") or "").strip()

                if not row.get("participant_country"):
                    row["participant_country"] = str(company.get("countryName") or "").strip()


            else:
                email = str(row.get("email") or "").strip()

                guessed_website = self.guess_website_from_email(email)

                if guessed_website:

                    row["website"] = guessed_website

                    row["website_source"] = "email"

                    websites_added += 1

                else:

                    row.setdefault("website", "")

                    row.setdefault("website_source", "")

                row.setdefault("phone", "")

            enriched_rows.append(row)

        print(f"Participants enriched with company data: {matched}/{len(participant_rows)}")
        print(f"Websites added: {websites_added}")
        print(f"Phones added: {phones_added}")

        return enriched_rows

    FREE_EMAIL_DOMAINS = {
        "gmail.com",
        "googlemail.com",
        "outlook.com",
        "hotmail.com",
        "live.com",
        "msn.com",
        "yahoo.com",
        "icloud.com",
        "me.com",
        "aol.com",
        "proton.me",
        "protonmail.com",

        # CZ
        "seznam.cz",
        "email.cz",
        "post.cz",
        "centrum.cz",
        "volny.cz",
        "atlas.cz",

        # common EU / world
        "gmx.de",
        "web.de",
        "orange.fr",
        "wanadoo.fr",
        "free.fr",
        "laposte.net",
        "tiscali.it",
        "libero.it",
        "mail.ru",
        "yandex.ru",
        "qq.com",
        "163.com",
        "126.com",
        "naver.com",
        "daum.net",
    }

    def get_domain_from_email(self, email: str) -> str:
        email = str(email or "").strip().lower()

        if "@" not in email:
            return ""

        domain = email.split("@", 1)[1].strip()

        if not domain or "." not in domain:
            return ""

        return domain

    def is_free_email_domain(self, domain: str) -> bool:
        domain = str(domain or "").strip().lower()

        if not domain:
            return True

        if domain in self.FREE_EMAIL_DOMAINS:
            return True

        # extra safety for subdomains / variants
        blocked_keywords = [
            "gmail",
            "hotmail",
            "outlook",
            "yahoo",
            "icloud",
            "proton",
            "seznam",
            "centrum",
        ]

        return any(keyword in domain for keyword in blocked_keywords)

    def guess_website_from_email(self, email: str) -> str:
        domain = self.get_domain_from_email(email)

        if not domain:
            return ""

        if self.is_free_email_domain(domain):
            return ""

        return f"https://{domain}"