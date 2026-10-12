"""File adapter normalization. Acquisition is an explicit command, never a GET."""
from .domain import identity, validate_envelope


def normalize(data):
    validate_envelope(data)
    sources = {}
    for raw in data["sources"]:
        ref = raw.get("source_ref")
        if not isinstance(ref, str) or not ref.strip():
            raise ValueError("source_reference_missing")
        item = dict(raw)
        # Original bytes/text are mandatory evidence for hashes, not a title date.
        if "raw" not in item:
            raise ValueError("source_original_missing")
        item["raw_hash"] = identity(item["raw"])
        if raw.get("raw_hash") and raw["raw_hash"] != item["raw_hash"]:
            item["integrity_error"] = "source_hash_mismatch"
        item["source_id"] = identity({"ref": ref, "raw_hash": item["raw_hash"]})
        for key in ("market", "exchange", "timezone", "published_at", "modified_at",
                    "collected_at", "first_collected_at", "provider_at", "trading_day", "precision"):
            item.setdefault(key, None)
        if item.get("first_collected_at") and not item.get("collection_evidence_ref"):
            item["reported_first_collected_at"]=item["first_collected_at"]
            item["first_collected_at"]=None
        alias = raw.get("source_id")
        if not alias or alias in sources:
            raise ValueError("source_alias_duplicate_or_missing")
        sources[alias] = item
    records = []
    for raw in data["records"]:
        record = dict(raw)
        links = list(dict.fromkeys(raw.get("source_ids", [])))
        if any(ref not in sources for ref in links):
            raise ValueError("dangling_source")
        record["source_ids"] = [sources[ref]["source_id"] for ref in links]
        # Every supplied claim must identify its actual dependencies.
        for group in ("facts", "hypotheses", "counterevidence", "events"):
            record[group] = []
            for claim in raw.get(group, []):
                refs = claim.get("source_ids", [])
                if not refs or any(ref not in links for ref in refs):
                    raise ValueError("claim_source_missing")
                record[group].append(dict(claim, source_ids=[sources[ref]["source_id"] for ref in refs]))
        records.append(record)
    unique = {row["source_id"]: row for row in sources.values()}
    return dict(data, records=records, sources=list(unique.values()))
