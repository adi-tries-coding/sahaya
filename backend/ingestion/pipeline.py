from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
import yaml
from bs4 import BeautifulSoup

from app.core.config import REPO_ROOT, get_settings
from app.services.rag.retriever import Retriever, simple_chunks
from app.services.rag.seed import load_seed_into

logger = logging.getLogger("ingestion")
USER_AGENT = "SahayaBot/0.1 (open-source educational; local; respectful)"


def load_registry() -> list[dict]:
    path = Path(get_settings().sources_path)
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f).get("sources", [])


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def robots_allows(url: str) -> bool:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = RobotFileParser()
    try:
        rp.set_url(robots_url)
        rp.read()
        return rp.can_fetch(USER_AGENT, url)
    except Exception:
        return False


def fetch_who_gho(source: dict) -> list[dict]:
    base = source.get("base_url") or get_settings().who_gho_base_url
    query = source.get("indicator_query", "mental")
    country = source.get("country", "IND")
    docs: list[dict] = []
    try:
        with httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT}) as client:
            ind = client.get(f"{base}/Indicator", params={"$filter": f"contains(IndicatorName,'{query}')"})
            status = ind.status_code
            if status != 200:
                logger.warning("WHO GHO indicators HTTP %s", status)
                return []
            items = ind.json().get("value", [])[:8]
            lines = []
            retrieved = datetime.now(timezone.utc).isoformat()
            for item in items:
                code = item.get("IndicatorCode")
                name = item.get("IndicatorName")
                data = client.get(f"{base}/{code}", params={"$filter": f"SpatialDim eq '{country}'"})
                rows = data.json().get("value", [])[:5]
                if not rows:
                    continue
                sample = "; ".join(
                    f"{r.get('TimeDim')}: {r.get('NumericValue')}" for r in rows if r.get("NumericValue") is not None
                )
                lines.append(f"{name} ({code}) for India: {sample}")
            if not lines:
                return []
            body = (
                "WHO Global Health Observatory live indicators related to mental health (India filter). "
                "These are statistics, not clinical advice.\n\n" + "\n".join(lines)
            )
            docs.append(
                {
                    "title": "WHO GHO mental-health indicators (India)",
                    "source": source["name"],
                    "url": base,
                    "text": body,
                    "retrieved_at": retrieved,
                    "trust_level": source.get("trust_level", "official_international"),
                    "is_live": True,
                    "category": source.get("category", "statistics"),
                    "language": "en",
                    "content_hash": content_hash(body),
                    "http_status": 200,
                }
            )
    except Exception as exc:
        logger.warning("WHO GHO fetch failed: %s", exc)
    return docs


def fetch_data_gov(source: dict) -> list[dict]:
    key = get_settings().data_gov_api_key or get_settings().datagov_api_key
    if not key:
        logger.info("Skipping data.gov.in — no DATA_GOV_API_KEY")
        return []
    try:
        with httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT}) as client:
            r = client.get(
                "https://api.data.gov.in/resource/search",
                params={"api-key": key, "format": "json", "filters[title]": source.get("search_query", "mental health")},
            )
            if r.status_code != 200:
                return []
            body = f"data.gov.in search snapshot HTTP {r.status_code}: {r.text[:2000]}"
            retrieved = datetime.now(timezone.utc).isoformat()
            return [
                {
                    "title": "Open Government Data India — mental health search",
                    "source": source["name"],
                    "url": "https://data.gov.in",
                    "text": body,
                    "retrieved_at": retrieved,
                    "trust_level": source.get("trust_level"),
                    "is_live": True,
                    "category": source.get("category"),
                    "language": "en",
                    "content_hash": content_hash(body),
                    "http_status": r.status_code,
                }
            ]
    except Exception as exc:
        logger.warning("data.gov.in fetch failed: %s", exc)
        return []


def fetch_web(source: dict) -> list[dict]:
    docs = []
    with httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        for url in source.get("urls", []):
            if source.get("respect_robots", True) and not robots_allows(url):
                logger.info("robots.txt disallows %s", url)
                continue
            try:
                r = client.get(url)
                if r.status_code != 200:
                    continue
                soup = BeautifulSoup(r.text, "lxml")
                for tag in soup(["script", "style", "nav", "footer"]):
                    tag.decompose()
                text = " ".join(soup.get_text(" ").split())[:12000]
                if len(text) < 200:
                    continue
                title = (soup.title.string if soup.title else url) or url
                retrieved = datetime.now(timezone.utc).isoformat()
                docs.append(
                    {
                        "title": str(title).strip(),
                        "source": source["name"],
                        "url": url,
                        "text": text,
                        "retrieved_at": retrieved,
                        "trust_level": source.get("trust_level"),
                        "is_live": True,
                        "category": source.get("category"),
                        "language": source.get("language", "en"),
                        "content_hash": content_hash(text),
                        "http_status": r.status_code,
                    }
                )
            except Exception as exc:
                logger.warning("web fetch failed %s: %s", url, exc)
    return docs


def run_ingestion(retriever: Retriever | None = None) -> dict:
    retriever = retriever or Retriever()
    summary = {"seed": 0, "live": 0, "errors": []}
    summary["seed"] = load_seed_into(retriever)
    for source in load_registry():
        if not source.get("enabled"):
            continue
        kind = source.get("type")
        try:
            if kind in {"local_kb", "dataset"}:
                continue
            if source.get("id") == "who_gho" or kind == "who_gho":
                docs = fetch_who_gho(source)
            elif source.get("id") in {"datagov_in", "data_gov"} or kind == "data_gov":
                docs = fetch_data_gov(source)
            elif kind in {"web", "api"} and source.get("urls"):
                docs = fetch_web(source)
            elif kind == "web":
                docs = fetch_web(source)
            else:
                continue
            records = []
            for doc in docs:
                for i, chunk in enumerate(simple_chunks(doc["text"], size=180, overlap=30)):
                    rec = {**doc, "text": chunk, "id": f"{doc['content_hash'][:12]}-{i}"}
                    records.append(rec)
            summary["live"] += retriever.ingest_texts(records)
        except Exception as exc:
            summary["errors"].append(f"{source.get('id')}: {exc}")
    return summary
