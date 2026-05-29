from mipim.config import MipimConfig
from mipim.algolia_client import AlgoliaClient
from mipim.company_client import CompanyClient
from mipim.participant_normalizer import ParticipantNormalizer
from mipim.company_aggregator import CompanyAggregator
from mipim.excel_exporter import ExcelExporter
from mipim.algolia_client import AlgoliaKeyManager


def main():
    config = MipimConfig()

    AlgoliaKeyManager(config).ensure_all_keys()

    participant_client = AlgoliaClient(config)
    company_client = CompanyClient(config)

    normalizer = ParticipantNormalizer()
    company_aggregator = CompanyAggregator()
    exporter = ExcelExporter(
        output_xlsx=config.output_xlsx,
        output_csv_all=config.output_csv_all,
    )

    participant_hits = participant_client.download_participants()
    participant_rows = normalizer.normalize_many(participant_hits)

    companies = company_client.download_companies()
    participant_rows = company_client.enrich_participants(participant_rows, companies)

    company_rows = company_aggregator.aggregate(participant_rows)

    exporter.export(participant_rows, company_rows)


if __name__ == "__main__":
    main()
    # TODO - dodelat link na firmy, zkontrolovat export (zase to nejde otevrit) - hotovo
    # TODO - mozna udelat provizorni tabulku, kde by byla vsechna data (ta ktera jsou ted filtrovana)