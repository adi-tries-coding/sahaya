# Live data

Ingestion is modular: fetch → validate → extract → clean → hash/dedupe → chunk → embed → store.

## Sources

Configured only in `config/sources.yaml`.

- WHO GHO OData (`https://ghoapi.azureedge.net/api`) — live statistics, no key
- data.gov.in — live when `DATAGOV_API_KEY` is set
- Official WHO / MoHFW / Tele-MANAS pages — fetched if robots.txt allows, cached, hashed

## Honesty

WHO GHO and data.gov.in ingestion is an **optional job**. Normal chat does not need it.

A source is **live** only if the last ingestion run succeeded and `retrieved_at` is set. Curated `knowledge/` files are labelled `curated`, not live.

Helpline numbers are not scraped into prompts; they come from `config/crisis_resources.yaml`.

```bash
python -m ingestion.run
```
