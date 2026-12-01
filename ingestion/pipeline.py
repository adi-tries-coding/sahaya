from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from backend.core.config import get_settings
from backend.core.yaml_store import load_sources

logger = logging.getLogger(__name__)


def _headers() -> dict[str, str]:
    return {"User-Agent": get_settings().ingestion_user_agent, "Accept": "application/json,text/html"}


def allowed_by_robots(url: str, robots_url: str | None) -> bool:
    if not robots_url:
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = RobotFileParser()
    try:
        parser.set_url(robots_url)
        parser.read()
        return parser.can_fetch(get_settings().ingestion_user_agent, url)
    except Exception:
        logger.info("robots_unreadable host=%s", urlparse(url).netloc)
        return False


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def save_document(doc: dict) -> Path:
    folder = Path(get_settings().ingestion_cache_dir) / "documents"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{doc['chunk_id']}.json"
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


class WhoGhoFetcher:
    source_id = "who_gho"

    def fetch(self) -> list[dict]:
        settings = get_settings()
        base = settings.who_gho_base_url.rstrip("/")
        query = f"{base}/Indicator?$filter=contains(IndicatorName,'Mental')"
        with httpx.Client(timeout=30.0, headers=_headers()) as client:
            response = client.get(query)
            response.raise_for_status()
            indicators = response.json().get("value", [])[:8]
            now = datetime.now(timezone.utc).isoformat()
            docs = []
            lines = []
            for item in indicators:
                name = item.get("IndicatorName", "")
                code = item.get("IndicatorCode", "")
                lines.append(f"{code}: {name}")
            text = (
                "WHO Global Health Observatory mental-health related indicators "
                f"(live fetch {now}):\n" + "\n".join(lines)
            )
            docs.append(
                {
                    "chunk_id": "who_gho_mental_indicators",
                    "title": "WHO GHO mental health indicators",
                    "source": "WHO Global Health Observatory",
                    "url": query,
                    "category": "statistics",
                    "language": "en",
                    "trust_level": "official",
                    "retrieved_at": now,
                    "content_hash": content_hash(text),
                    "text": text,
                    "live": True,
                }
            )
            return docs


class DataGovFetcher:
    source_id = "datagov_in"

    def fetch(self) -> list[dict]:
        settings = get_settings()
        if not settings.datagov_api_key:
            logger.info("datagov_skipped_no_key")
            return []
        url = f"{settings.datagov_base_url}/resource/search"
        params = {"api-key": settings.datagov_api_key, "format": "json", "filters": '{"sector":"Health"}'}
        with httpx.Client(timeout=30.0, headers=_headers()) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            now = datetime.now(timezone.utc).isoformat()
            text = json.dumps(response.json())[:4000]
            return [
                {
                    "chunk_id": "datagov_health",
                    "title": "data.gov.in health datasets",
                    "source": "Open Government Data India",
                    "url": url,
                    "category": "statistics",
                    "language": "en",
                    "trust_level": "official",
                    "retrieved_at": now,
                    "content_hash": content_hash(text),
                    "text": text,
                    "live": True,
                }
            ]


class WebPageFetcher:
    def __init__(self, source: dict) -> None:
        self.source = source

    def fetch(self) -> list[dict]:
        docs = []
        delay = float(self.source.get("rate_limit_seconds") or get_settings().ingestion_rate_limit_seconds)
        robots = self.source.get("robots_url")
        with httpx.Client(timeout=30.0, headers=_headers(), follow_redirects=True) as client:
            for url in self.source.get("urls", []):
                if not allowed_by_robots(url, robots):
                    logger.info("robots_disallow url_host=%s", urlparse(url).netloc)
                    continue
                response = client.get(url)
                if response.status_code >= 400:
                    continue
                soup = BeautifulSoup(response.text, "lxml")
                for tag in soup(["script", "style", "nav", "footer"]):
                    tag.decompose()
                text = " ".join(soup.get_text(" ").split())[:6000]
                if len(text) < 80:
                    continue
                now = datetime.now(timezone.utc).isoformat()
                docs.append(
                    {
                        "chunk_id": content_hash(url)[:16],
                        "title": (soup.title.string.strip() if soup.title and soup.title.string else url),
                        "source": self.source.get("name"),
                        "url": url,
                        "category": self.source.get("category", "education"),
                        "language": self.source.get("language", "en"),
                        "trust_level": self.source.get("trust_level", "official"),
                        "retrieved_at": now,
                        "content_hash": content_hash(text),
                        "text": text,
                        "live": True,
                    }
                )
                time.sleep(delay)
        return docs


def run_ingestion() -> dict:
    registry = load_sources()
    summary = {"fetched": 0, "skipped": 0, "errors": []}
    for source in registry.get("sources", []):
        if not source.get("enabled"):
            summary["skipped"] += 1
            continue
        try:
            if source["id"] == "who_gho":
                docs = WhoGhoFetcher().fetch()
            elif source["id"] == "datagov_in":
                docs = DataGovFetcher().fetch()
            elif source["type"] == "web":
                docs = WebPageFetcher(source).fetch()
            else:
                summary["skipped"] += 1
                continue
            for doc in docs:
                save_document(doc)
                summary["fetched"] += 1
        except Exception as exc:
            summary["errors"].append({"source": source["id"], "error": type(exc).__name__})
            logger.info("ingestion_error source=%s", source["id"])
    from backend.services.rag.indexer import _store, ensure_index

    global_store = _store
    if global_store is not None:
        global_store.chunks = []
    ensure_index()
    return summary
