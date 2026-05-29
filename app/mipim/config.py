import os
from pathlib import Path
from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parents[1]      # .../app
ROOT_DIR = APP_DIR.parent                          # hlavní složka projektu
ENV_FILE = ROOT_DIR / ".env"

load_dotenv(ENV_FILE)


def clean_env_value(value):
    if value is None:
        return ""

    value = str(value).strip()

    if value.lower() in ("none", "null", "undefined", "false"):
        return ""

    return value


class MipimConfig:
    def __init__(self):
        self.env_file = ENV_FILE

        self.algolia_app_id = clean_env_value(os.getenv("MIPIM_ALGOLIA_APP_ID"))
        self.algolia_index = clean_env_value(os.getenv("MIPIM_ALGOLIA_INDEX"))
        self.algolia_api_key = clean_env_value(os.getenv("MIPIM_ALGOLIA_API_KEY"))

        self.companies_algolia_app_id = clean_env_value(os.getenv("MIPIM_COMPANIES_ALGOLIA_APP_ID"))
        self.companies_algolia_index = clean_env_value(os.getenv("MIPIM_COMPANIES_ALGOLIA_INDEX"))
        self.companies_algolia_api_key = clean_env_value(os.getenv("MIPIM_COMPANIES_ALGOLIA_API_KEY"))

        self.company_directory_url = os.getenv(
            "MIPIM_COMPANY_DIRECTORY_URL",
            "https://www.mipim.com/en-gb/portal/company-directory.html"
        )

        self.companies_hits_per_page = int(os.getenv("MIPIM_COMPANIES_HITS_PER_PAGE", "1000"))
        self.companies_raw_file = ROOT_DIR / "mipim_companies_raw.json"

        self.update_env_key = os.getenv("MIPIM_UPDATE_ENV_KEY", "true").lower() == "true"

        self.directory_url = os.getenv(
            "MIPIM_DIRECTORY_URL",
            "https://www.mipim.com/en-gb/portal/participant-portal/participant-directory.html?search="
        )

        self.hits_per_page = int(os.getenv("MIPIM_HITS_PER_PAGE", "100"))
        self.max_pages = int(os.getenv("MIPIM_MAX_PAGES", "3"))

        self.raw_dir = ROOT_DIR / "raw_participants_pages"
        self.merged_raw_file = ROOT_DIR / "mipim_participants_raw.json"
        self.output_xlsx = ROOT_DIR / "mipim_export.xlsx"
        self.output_csv_all = ROOT_DIR / "mipim_all_participants.csv"

    def validate(self):
        missing = []

        if not self.algolia_app_id:
            missing.append("MIPIM_ALGOLIA_APP_ID")

        if not self.algolia_index:
            missing.append("MIPIM_ALGOLIA_INDEX")

        if not self.companies_algolia_app_id:
            missing.append("MIPIM_COMPANIES_ALGOLIA_APP_ID")

        if not self.companies_algolia_index:
            missing.append("MIPIM_COMPANIES_ALGOLIA_INDEX")

        if not self.companies_algolia_api_key:
            missing.append("MIPIM_COMPANIES_ALGOLIA_API_KEY")

        if missing:
            raise RuntimeError(f"Chybí v .env: {', '.join(missing)}")

