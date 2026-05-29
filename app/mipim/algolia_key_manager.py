from urllib.parse import urlparse, parse_qs, urlencode

import httpx
from dotenv import set_key
from playwright.sync_api import sync_playwright


class AlgoliaKeyManager:
    def __init__(self, config):
        self.config = config

    def normalize_key(self, key: str) -> str:
        if key is None:
            return ""

        key = str(key).strip().strip('"').strip("'")

        if key.lower() in ("none", "null", "undefined", "false"):
            return ""

        return key

    def get_algolia_url(self, app_id: str, index: str) -> str:
        return f"https://{app_id.lower()}-dsn.algolia.net/1/indexes/{index}/query"

    def is_key_valid(
        self,
        app_id: str,
        index: str,
        api_key: str,
        referer: str,
        params: dict | None = None,
    ) -> bool:
        api_key = self.normalize_key(api_key)

        if not app_id or not index or not api_key:
            return False

        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Referer": referer,
            "Origin": "https://www.mipim.com",
            "X-Algolia-Application-Id": app_id,
            "X-Algolia-API-Key": api_key,
            "X-Algolia-Agent": "Algolia for JavaScript (3.35.1); Browser",
        }

        if params is None:
            params = {
                "query": "",
                "page": 0,
                "hitsPerPage": 1,
            }

        payload = {
            "params": urlencode(params)
        }

        try:
            with httpx.Client(headers=headers, timeout=15) as client:
                response = client.post(
                    self.get_algolia_url(app_id, index),
                    json=payload,
                )

            if response.status_code != 200:
                print(f"Key test failed for {app_id}. Status: {response.status_code}")
                return False

            data = response.json()
            return isinstance(data.get("hits"), list)

        except Exception as e:
            print(f"Key test failed for {app_id}: {e}")
            return False

    def get_targets(self) -> list[dict]:
        return [
            {
                "name": "participants",
                "env_key": "MIPIM_ALGOLIA_API_KEY",
                "config_attr": "algolia_api_key",
                "app_id": self.config.algolia_app_id,
                "index": self.config.algolia_index,
                "api_key": self.config.algolia_api_key,
                "directory_url": self.config.directory_url,
                "test_params": {
                    "query": "",
                    "page": 0,
                    "hitsPerPage": 1,
                },
            },
            {
                "name": "companies",
                "env_key": "MIPIM_COMPANIES_ALGOLIA_API_KEY",
                "config_attr": "companies_algolia_api_key",
                "app_id": self.config.companies_algolia_app_id,
                "index": self.config.companies_algolia_index,
                "api_key": self.config.companies_algolia_api_key,
                "directory_url": self.config.company_directory_url,
                "test_params": {
                    "query": "",
                    "page": 0,
                    "hitsPerPage": 1,
                    "filters": (
                        "recordType:exhibitor AND locale:en-gb AND "
                        "eventEditionId:eve-768c4c4d-36f1-41e7-a75b-3a984773d79f"
                    ),
                    "typoTolerance": "false",
                },
            },
        ]

    def get_invalid_targets(self) -> list[dict]:
        invalid_targets = []

        for target in self.get_targets():
            valid = self.is_key_valid(
                app_id=target["app_id"],
                index=target["index"],
                api_key=target["api_key"],
                referer=target["directory_url"],
                params=target["test_params"],
            )

            if valid:
                print(f"Algolia key OK: {target['name']}")
            else:
                print(f"Algolia key missing/invalid: {target['name']}")
                invalid_targets.append(target)

        return invalid_targets

    def extract_query_value(self, url: str, key: str) -> str:
        parsed = urlparse(url)
        query = parse_qs(parsed.query)

        values = query.get(key)
        if values:
            return self.normalize_key(values[0])

        return ""

    def extract_key_from_request(self, request) -> tuple[str, str, str]:
        """
        Vrací: app_id, index, api_key
        """
        url = request.url

        if "algolia.net" not in url:
            return "", "", ""

        api_key = self.extract_query_value(url, "x-algolia-api-key")
        app_id = self.extract_query_value(url, "x-algolia-application-id")

        try:
            headers = request.headers

            if not api_key:
                api_key = self.normalize_key(headers.get("x-algolia-api-key"))

            if not app_id:
                app_id = self.normalize_key(headers.get("x-algolia-application-id"))

        except Exception:
            pass

        # index je v URL: /1/indexes/{index}/query
        parsed = urlparse(url)
        path_parts = parsed.path.split("/")

        index = ""
        if "indexes" in path_parts:
            try:
                index = path_parts[path_parts.index("indexes") + 1]
            except Exception:
                index = ""

        return app_id, index, api_key

    def save_key(self, target: dict, key: str):
        key = self.normalize_key(key)

        if not key:
            return

        setattr(self.config, target["config_attr"], key)

        if getattr(self.config, "update_env_key", False):
            set_key(str(self.config.env_file), target["env_key"], key)
            print(f"Saved {target['name']} key to .env")

    def safe_goto(self, page, url: str):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
        except Exception as e:
            message = str(e)

            if "interrupted by another navigation" in message:
                print("Navigation was interrupted by login redirect. Waiting for page to settle...")

                try:
                    page.wait_for_load_state("domcontentloaded", timeout=15000)
                except Exception:
                    page.wait_for_timeout(3000)

                return

            raise

    def capture_missing_keys_with_one_browser(self, missing_targets: list[dict]):
        print("\nOpening Chrome once to refresh missing Algolia keys...")

        target_by_app_id = {
            target["app_id"].upper(): target
            for target in missing_targets
        }

        found = {}

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            context = browser.new_context()
            page = context.new_page()

            def on_request(request):
                app_id, index, api_key = self.extract_key_from_request(request)

                if not app_id or not api_key:
                    return

                target = target_by_app_id.get(app_id.upper())
                if not target:
                    return

                if target["index"] not in index:
                    return

                target_name = target.get("name")

                if not isinstance(target_name, str):
                    raise RuntimeError(
                        f"Invalid target name. Expected string, got {type(target_name)}: {target_name}"
                    )

                if target_name not in found:
                    found[target_name] = api_key
                    print(f"Captured Algolia key: {target_name}")

            page.on("request", on_request)

            print("\nIf login page appears, log in manually.")
            print("For each opened directory, search or scroll if needed so Algolia requests fire.")

            for target in missing_targets:
                target_name = target.get("name")

                if not isinstance(target_name, str):
                    raise RuntimeError(
                        f"Invalid target name. Expected string, got {type(target_name)}: {target_name}"
                    )

                if target_name in found:
                    continue

                print(f"\nOpening {target_name} directory...")
                self.safe_goto(page, target["directory_url"])

                for attempt in range(1, 6):
                    if target_name in found:
                        break

                    input(f"Press ENTER after {target_name} directory loads / search request fires...")

                    try:
                        page.wait_for_timeout(2000)
                    except Exception:
                        pass

                    if target_name in found:
                        break

            browser.close()

        missing_names = []

        for target in missing_targets:
            target_name = target.get("name")

            if not isinstance(target_name, str):
                raise RuntimeError(
                    f"Invalid target name. Expected string, got {type(target_name)}: {target_name}"
                )

            key = found.get(target_name)

            if not key:
                missing_names.append(target_name)
                continue

            if not self.is_key_valid(
                    app_id=target["app_id"],
                    index=target["index"],
                    api_key=key,
                    referer=target["directory_url"],
                    params=target["test_params"],
            ):
                raise RuntimeError(f"Captured key for {target_name} failed validation.")

            self.save_key(target, key)

        if missing_names:
            raise RuntimeError(
                "Could not capture keys for: "
                + ", ".join(missing_names)
            )

    def ensure_all_keys(self):
        missing_targets = self.get_invalid_targets()

        if not missing_targets:
            print("All Algolia keys are valid.")
            return

        self.capture_missing_keys_with_one_browser(missing_targets)