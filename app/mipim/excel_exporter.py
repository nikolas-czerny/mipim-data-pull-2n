# mipim/excel_exporter.py

import re
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook


class ExcelExporter:
    def __init__(self, output_xlsx: Path, output_csv_all: Path):
        self.output_xlsx = output_xlsx
        self.output_csv_all = output_csv_all

    def slugify(self, value: str) -> str:
        value = str(value or "").lower()
        value = re.sub(r"[^a-z0-9]+", "_", value)
        value = re.sub(r"_+", "_", value)
        return value.strip("_")

    def autosize_columns(self, ws, max_width: int = 55):
        for column_cells in ws.columns:
            max_len = 0
            col_letter = column_cells[0].column_letter

            for cell in column_cells:
                value = cell.value
                if value is None:
                    continue

                max_len = max(max_len, len(str(value)))

            ws.column_dimensions[col_letter].width = min(max_len + 2, max_width)

    def format_workbook(self):
        wb = load_workbook(self.output_xlsx)

        for ws in wb.worksheets:
            ws.freeze_panes = "A2"

            if ws.max_row >= 1 and ws.max_column >= 1:
                ws.auto_filter.ref = ws.dimensions

            self.make_website_links(ws)
            self.autosize_columns(ws)

        wb.save(self.output_xlsx)

    def ensure_columns(self, df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
        """
        Když nějaký sloupec chybí, vytvoří ho prázdný.
        Díky tomu export nespadne třeba kvůli chybějícímu telefonu.
        """
        df = df.copy()

        for column in columns:
            if column not in df.columns:
                df[column] = ""

        return df

    def make_contacts_df(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Finální čistý export pro lidi.
        Přesně podle zadání:
        jméno, e-mail, telefon, firma, země, company activity
        """
        df = self.ensure_columns(df, [
            "full_name",
            "email",
            "phone",
            "company",
            "participant_country",
            "website",
            "website_source",
            "company_country",
            "company_activity",
        ])

        # Primárně bereme participant_country, fallback company_country.
        df["country"] = df["participant_country"]
        df.loc[df["country"] == "", "country"] = df["company_country"]

        final_df = df[[
            "full_name",
            "email",
            "phone",
            "company",
            "participant_country",
            "website",
            "website_source",
            "company_country",
            "company_activity",
        ]].copy()

        final_df = final_df.rename(columns={
            "full_name": "name",
            "phone": "phone",
            "company": "company",
            "country": "country",
            "company_activity": "company_activity",
        })

        return final_df

    def make_companies_df(self, df_companies: pd.DataFrame) -> pd.DataFrame:
        """
        Čistý Companies sheet.
        Tady nejde dát stejné sloupce jako u lidí, protože 1 řádek = firma.
        Proto dáváme firmu + zemi + activity + agregované kontakty.
        """
        df_companies = self.ensure_columns(df_companies, [
            "company",
            "company_country",
            "website",
            "website_source",
            "company_activity",
            "participant_count",
            "visitor_count",
            "exhibitor_count",
            "contact_email_count",
            "contact_names",
            "contact_emails",
        ])

        final_df = df_companies[[
            "company",
            "company_country",
            "website",
            "website_source",
            "company_activity",
            "participant_count",
            "visitor_count",
            "exhibitor_count",
            "contact_email_count",
            "contact_names",
            "contact_emails",
        ]].copy()

        final_df = final_df.rename(columns={
            "company_country": "country",
            "participant_count": "contacts_count",
            "contact_names": "names",
            "contact_emails": "emails",
        })

        return final_df

    def export(self, participant_rows: list[dict], company_rows: list[dict]):
        df_all_raw = pd.DataFrame(participant_rows)

        if "participant_id" in df_all_raw.columns:
            df_all_raw = df_all_raw.drop_duplicates(subset=["participant_id"], keep="first")

        df_all_raw = self.ensure_columns(df_all_raw, [
            "participant_group",
            "email",
        ])

        df_visitors_raw = df_all_raw[df_all_raw["participant_group"] == "Visitor"].copy()
        df_exhibitors_raw = df_all_raw[df_all_raw["participant_group"] == "Exhibitor"].copy()
        df_other_raw = df_all_raw[df_all_raw["participant_group"] == "Other"].copy()

        df_companies_raw = pd.DataFrame(company_rows)

        # Finální čisté sheety
        df_all_contacts = self.make_contacts_df(df_all_raw)
        df_visitors = self.make_contacts_df(df_visitors_raw)
        df_exhibitors = self.make_contacts_df(df_exhibitors_raw)
        df_companies = self.make_companies_df(df_companies_raw)

        participants_with_email = int((df_all_contacts["email"] != "").sum()) if "email" in df_all_contacts.columns else 0

        df_summary = pd.DataFrame([
            {"metric": "all_contacts", "value": len(df_all_contacts)},
            {"metric": "visitors", "value": len(df_visitors)},
            {"metric": "exhibitors", "value": len(df_exhibitors)},
            {"metric": "other", "value": len(df_other_raw)},
            {"metric": "companies", "value": len(df_companies)},
            {"metric": "contacts_with_email", "value": participants_with_email},
        ])

        # CSV nechávám jako raw interní export pro kontrolu.
        # Do Excelu už jde čistá verze podle zadání.
        df_all_raw.to_csv(self.output_csv_all, index=False, encoding="utf-8-sig")

        if self.output_xlsx.exists():
            self.output_xlsx.unlink()

        with pd.ExcelWriter(self.output_xlsx, engine="openpyxl") as writer:
            df_summary.to_excel(writer, sheet_name="Summary", index=False)
            df_visitors.to_excel(writer, sheet_name="Visitors", index=False)
            df_exhibitors.to_excel(writer, sheet_name="Exhibitors", index=False)
            df_companies.to_excel(writer, sheet_name="Companies", index=False)
            df_all_contacts.to_excel(writer, sheet_name="All Contacts", index=False)

        self.format_workbook()

        print(f"Excel export hotový: {self.output_xlsx.resolve()}")
        print(f"Raw CSV all participants: {self.output_csv_all.resolve()}")
        print(df_summary.to_string(index=False))

    def make_website_links(self, ws):
        website_col = None

        # najdi sloupec podle názvu v první řádce
        for cell in ws[1]:
            if str(cell.value or "").strip().lower() == "website":
                website_col = cell.column
                break

        if not website_col:
            return

        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row=row, column=website_col)
            value = str(cell.value or "").strip()

            if not value:
                continue

            # Excel hyperlink potřebuje ideálně https://
            if not value.startswith(("http://", "https://")):
                value = "https://" + value
                cell.value = value

            cell.hyperlink = value
            cell.style = "Hyperlink"