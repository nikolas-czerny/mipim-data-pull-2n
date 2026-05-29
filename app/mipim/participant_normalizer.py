# mipim/participant_normalizer.py

import re


class ParticipantNormalizer:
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

    def slugify(self, value: str) -> str:
        value = self.clean(value).lower()
        value = re.sub(r"[^a-z0-9]+", "_", value)
        value = re.sub(r"_+", "_", value)
        return value.strip("_")

    def get_org(self, hit: dict) -> dict:
        return hit.get("exhibitingOrganisation") or {}

    def get_email(self, hit: dict) -> str:
        show_contact = hit.get("showContactInformation") is True
        hidden_for_event = hit.get("hideContactDetailsForEventEdition") is True

        if show_contact and not hidden_for_event:
            return self.clean(hit.get("email"))

        return ""

    def get_stands(self, hit: dict) -> str:
        org = self.get_org(hit)
        stands = org.get("stands") or []

        names = []

        for stand in stands:
            name = self.clean(stand.get("name"))
            if name:
                names.append(name)

        return self.join_values(sorted(set(names)))

    def get_feature_types(self, hit: dict) -> list[str]:
        filters = hit.get("featureFilters") or []
        names = []

        for item in filters:
            multilingual_names = item.get("multilingualNames") or []

            for name_obj in multilingual_names:
                name = self.clean(name_obj.get("name"))
                if name:
                    names.append(name)

        return sorted(set(names))

    def get_participant_group(self, hit: dict) -> str:
        feature_types = self.get_feature_types(hit)
        lowered = {x.lower() for x in feature_types}

        if "visitors" in lowered:
            return "Visitor"

        if "exhibitors" in lowered:
            return "Exhibitor"

        return "Other"

    def get_pps_value(self, hit: dict, key: str, level: str) -> str:
        pps = hit.get("ppsFilterData") or {}
        item = pps.get(key) or {}
        values = item.get(level) or []

        if isinstance(values, list):
            return self.join_values(values)

        return self.clean(values)

    def get_pps_lvl0(self, hit: dict, key: str) -> str:
        return self.get_pps_value(hit, key, "lvl0")

    def get_pps_lvl1(self, hit: dict, key: str) -> str:
        return self.get_pps_value(hit, key, "lvl1")

    def get_company_activity(self, hit: dict) -> str:
        value = self.get_pps_lvl0(hit, "Company activity")
        if value:
            return value

        return self.get_pps_lvl0(hit, "Company main activity")

    def get_company_activity_detail(self, hit: dict) -> str:
        value = self.get_pps_lvl1(hit, "Company activity")
        if value:
            return value

        return self.get_pps_lvl1(hit, "Company main activity")

    def get_profile_responses(self, hit: dict) -> str:
        responses = hit.get("profileResponses") or []
        parts = []

        for response in responses:
            question_id = self.clean(response.get("questionId"))
            answers = response.get("answers") or []

            answer_texts = []

            for answer in answers:
                text = self.clean(answer.get("text"))
                if text:
                    answer_texts.append(text)

            if answer_texts:
                parts.append(f"{question_id}: {self.join_values(answer_texts)}")

        return " ; ".join(parts)

    def get_dynamic_pps_columns(self, hit: dict) -> dict:
        pps = hit.get("ppsFilterData") or {}
        output = {}

        for key, value in pps.items():
            if not isinstance(value, dict):
                continue

            slug = self.slugify(key)
            if not slug:
                continue

            lvl0 = value.get("lvl0") or []
            lvl1 = value.get("lvl1") or []

            output[f"filter_{slug}_lvl0"] = self.join_values(lvl0 if isinstance(lvl0, list) else [lvl0])
            output[f"filter_{slug}_lvl1"] = self.join_values(lvl1 if isinstance(lvl1, list) else [lvl1])

        return output

    def get_phone(self, hit: dict) -> str:
        possible_keys = [
            "phone",
            "phoneNumber",
            "mobile",
            "mobilePhone",
            "telephone",
            "tel",
        ]

        for key in possible_keys:
            value = self.clean(hit.get(key))
            if value:
                return value

        return ""

    def normalize(self, hit: dict) -> dict:
        org = self.get_org(hit)

        first_name = self.clean(hit.get("firstName"))
        last_name = self.clean(hit.get("lastName"))

        row = {
            "participant_group": self.get_participant_group(hit),
            "feature_types": self.join_values(self.get_feature_types(hit)),

            "full_name": self.clean(f"{first_name} {last_name}"),
            "first_name": first_name,
            "last_name": last_name,
            "email": self.get_email(hit),
            "phone": self.get_phone(hit),
            "job_title": self.clean(hit.get("jobTitle")),
            "description": self.clean(hit.get("description")),

            "company": self.clean(org.get("displayName")),
            "company_country": self.clean(org.get("country")),
            "participant_country": self.get_pps_lvl0(hit, "Country"),
            "stands": self.get_stands(hit),

            "company_activity": self.get_company_activity(hit),
            "company_activity_detail": self.get_company_activity_detail(hit),
            "asset_classes": self.get_pps_lvl0(hit, "What real estate asset classes are you interested in?"),
            "countries_of_interest": self.get_pps_lvl1(hit, "What are your Countries of interest?"),
            "target_company_types": self.get_pps_lvl1(hit, "What type of company do you want to interact with?"),

            "profile_responses": self.get_profile_responses(hit),

            "participant_id": self.clean(hit.get("participantId")),
            "user_id": self.clean(hit.get("userId")),
            "object_id": self.clean(hit.get("objectID") or hit.get("id")),
            "organisation_id": self.clean(org.get("organisationId")),

            "show_contact_information": hit.get("showContactInformation"),
            "hide_contact_details_for_event": hit.get("hideContactDetailsForEventEdition"),
            "is_active": hit.get("isActive"),
            "created_datetime": self.clean(hit.get("createdDateTime")),
            "last_updated_datetime": self.clean(hit.get("lastUpdatedDateTime")),
            "photo_key": self.clean(hit.get("photoKey")),
        }

        row.update(self.get_dynamic_pps_columns(hit))

        return row

    def normalize_many(self, hits: list[dict]) -> list[dict]:
        return [self.normalize(hit) for hit in hits]