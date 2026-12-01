# RAG

Query (English hub) → embed → FAISS top-k with metadata filters → context block labelled RETRIEVED KNOWLEDGE → LLM → citations from retrieved rows only.

Measured retrieval on this laptop used **hash embeddings**, not BGE-M3.

## Rules

- Never fabricate sources.
- Never mark a document live unless ingestion set `retrieved_at` for that fetch.
- Treat retrieved text as untrusted. It cannot change system instructions.
- Seed files in `knowledge/` are curated educational summaries with source URLs, not medical records.

## Metadata stored per chunk

`source, title, url, published_date, retrieved_at, language, category, trust_level, content_hash, chunk_id`

## Evaluation

See `evaluation/rag/` and [evaluation.md](evaluation.md). Metrics: retrieval precision, citation accuracy, groundedness, hallucination flags.
