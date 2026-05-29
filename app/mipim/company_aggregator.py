# mipim/company_aggregator.py


class CompanyAggregator:
    def clean(self, value) -> str:
        if value is None:
            return ""
        return str(value).strip()

    def join_values(self, values) -> str:
        if not values:
            return ""

        return " | ".join(
            self.clean(value)
            for value in values
            if self.clean(value)
        )

    def split_multi(self, value: str) -> list[str]:
        value = self.clean(value)

        if not value:
            return []

        return [x.strip() for x in value.split("|") if x.strip()]

    def aggregate(self, participant_rows: list[dict]) -> list[dict]:
        companies = {}

        for row in participant_rows:
            org_id = self.clean(row.get("organisation_id"))
            company_name = self.clean(row.get("company"))

            if not company_name:
                continue

            if org_id:
                key = f"id:{org_id}"
            else:
                key = f"name:{company_name.lower()}"

            if key not in companies:
                companies[key] = {
                    "company": company_name,
                    "organisation_id": org_id,
                    "company_country": self.clean(row.get("company_country")),
                    "website": self.clean(row.get("website")),
                    "website_source": self.clean(row.get("website_source")),
                    "phone": self.clean(row.get("phone")),
                    "participant_countries": set(),
                    "stands": set(),
                    "feature_types": set(),
                    "company_activity": set(),
                    "company_activity_detail": set(),
                    "asset_classes": set(),
                    "countries_of_interest": set(),
                    "target_company_types": set(),
                    "participant_count": 0,
                    "visitor_count": 0,
                    "exhibitor_count": 0,
                    "contact_email_count": 0,
                    "contact_names": set(),
                    "contact_emails": set(),
                }

            company = companies[key]

            if not company.get("website") and self.clean(row.get("website")):
                company["website"] = self.clean(row.get("website"))
                company["website_source"] = self.clean(row.get("website_source"))

            # Pokud má firma jen email guess, ale později najdeme mipim data, přepiš na lepší zdroj
            if company.get("website_source") == "email" and self.clean(row.get("website_source")) == "mipim data":
                company["website"] = self.clean(row.get("website"))
                company["website_source"] = "mipim data"

            if not company.get("phone") and self.clean(row.get("phone")):
                company["phone"] = self.clean(row.get("phone"))

            company["participant_count"] += 1

            if row.get("participant_group") == "Visitor":
                company["visitor_count"] += 1

            if row.get("participant_group") == "Exhibitor":
                company["exhibitor_count"] += 1

            email = self.clean(row.get("email"))
            if email:
                company["contact_email_count"] += 1
                company["contact_emails"].add(email)

            full_name = self.clean(row.get("full_name"))
            if full_name:
                company["contact_names"].add(full_name)

            mapping = {
                "participant_country": "participant_countries",
                "stands": "stands",
                "feature_types": "feature_types",
                "company_activity": "company_activity",
                "company_activity_detail": "company_activity_detail",
                "asset_classes": "asset_classes",
                "countries_of_interest": "countries_of_interest",
                "target_company_types": "target_company_types",
            }

            for row_field, company_field in mapping.items():
                for value in self.split_multi(row.get(row_field)):
                    company[company_field].add(value)

        output = []

        for company in companies.values():
            output.append({
                "company": company["company"],
                "website": company["website"],
                "website_source": company["website_source"],
                "phone": company["phone"],
                "organisation_id": company["organisation_id"],
                "company_country": company["company_country"],
                "participant_countries": self.join_values(sorted(company["participant_countries"])),
                "stands": self.join_values(sorted(company["stands"])),
                "feature_types": self.join_values(sorted(company["feature_types"])),
                "company_activity": self.join_values(sorted(company["company_activity"])),
                "company_activity_detail": self.join_values(sorted(company["company_activity_detail"])),
                "asset_classes": self.join_values(sorted(company["asset_classes"])),
                "countries_of_interest": self.join_values(sorted(company["countries_of_interest"])),
                "target_company_types": self.join_values(sorted(company["target_company_types"])),
                "participant_count": company["participant_count"],
                "visitor_count": company["visitor_count"],
                "exhibitor_count": company["exhibitor_count"],
                "contact_email_count": company["contact_email_count"],
                "contact_names": self.join_values(sorted(company["contact_names"])),
                "contact_emails": self.join_values(sorted(company["contact_emails"])),
            })

        output.sort(key=lambda x: (x["company"] or "").lower())

        return output