"""Evidence Passport: owner-scoped provenance and independently recomputed file integrity.

A digest establishes byte-for-byte identity, not truth, authorship, admissibility,
or independent verification. Passport manifests contain metadata, not file bodies.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def observed_provenance(observation: dict[str, Any], reviewed: bool = False) -> str:
    """Conservative provenance levels. External confirmation is never inferred."""
    if reviewed:
        return "USER_REVIEWED"
    # Existing API accepts source_type strings from clients; those are NOT a
    # trustworthy attestation that the system itself extracted the observation.
    # Do not promote user-controlled labels to higher confidence.
    return "USER_REPORTED"


def integrity_of_artifact(artifact: dict[str, Any]) -> str:
    """Recompute physical file digest; do not trust a database-only SHA-256."""
    path = Path(artifact["vault_path"])
    if not path.is_file():
        return "MISSING"
    hasher = hashlib.sha256()
    count = 0
    try:
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                hasher.update(block)
                count += len(block)
    except OSError:
        return "UNREADABLE"
    return "MATCH" if count == artifact["file_size"] and hasher.hexdigest() == artifact["sha256"] else "MISMATCH"


def build_passport(conn: Any, case_id: str) -> dict[str, Any]:
    case = conn.execute("SELECT id, title FROM cases WHERE id = ?", (case_id,)).fetchone()
    if case is None:
        raise LookupError("Case not found")

    artifacts = [dict(row) for row in conn.execute(
        "SELECT * FROM artifacts WHERE case_id = ? ORDER BY ingested_at, id", (case_id,)
    ).fetchall()]
    review_ids = {row["observation_id"] for row in conn.execute(
        "SELECT observation_id FROM observation_reviews WHERE case_id = ? AND decision='REVIEWED'",
        (case_id,)
    ).fetchall()}
    observations = [dict(row) for row in conn.execute(
        "SELECT * FROM observations WHERE case_id = ? ORDER BY created_at, id", (case_id,)
    ).fetchall()]
    disclosure_events = [dict(row) for row in conn.execute(
        "SELECT id, recipient_type, pdf_sha256, generated_at FROM disclosure_events "
        "WHERE case_id = ? ORDER BY generated_at, id", (case_id,)
    ).fetchall()]

    evidence = [
        {
            "id": row["id"],
            "filename": row["filename"],
            "file_type": row["file_type"],
            "sha256": row["sha256"],
            "file_size": row["file_size"],
            "ingested_at": row["ingested_at"],
            "integrity": integrity_of_artifact(row),
        }
        for row in artifacts
    ]
    provenance = [
        {
            "id": o["id"],
            "artifact_id": o["artifact_id"],
            "field": o["field"],
            "source_type": o["source_type"],
            "provenance_level": observed_provenance(o, o["id"] in review_ids),
            "reviewed": o["id"] in review_ids,
        }
        for o in observations
    ]
    core = {
        "passport_version": "1.0",
        "case": {"id": case["id"], "title": case["title"]},
        "evidence": evidence,
        "observations": provenance,
        "disclosure_generations": disclosure_events,
        "integrity_summary": {
            "total": len(evidence),
            "matching": sum(e["integrity"] == "MATCH" for e in evidence),
            "requires_attention": sum(e["integrity"] != "MATCH" for e in evidence),
        },
        "notices": [
            "SHA-256 verifies stored bytes, not authenticity or legal admissibility.",
            "Observation review means the user reviewed a record, not that its content was independently confirmed.",
            "Disclosure history records PDFs generated on the server, not whether anyone received or opened them.",
            "This manifest contains sensitive filenames and record metadata. Share only with informed consent.",
            "The manifest digest is not a digital signature; it cannot establish who created the manifest.",
        ],
    }
    serialized = json.dumps(core, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return {**core, "manifest_sha256": hashlib.sha256(serialized.encode("utf-8")).hexdigest()}


def verify_manifest_against_vault(conn: Any, case_id: str, claimed: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare supplied saved manifest entries to owned case artifacts, with physical digest check."""
    actual = {
        row["id"]: dict(row)
        for row in conn.execute("SELECT * FROM artifacts WHERE case_id = ?", (case_id,)).fetchall()
    }
    if len(claimed) > 500:
        raise ValueError("Too many manifest entries")
    results = []
    seen: set[str] = set()
    for item in claimed:
        artifact_id = item.get("id", "")
        if artifact_id in seen:
            results.append({"id": artifact_id, "status": "DUPLICATE_ENTRY"})
            continue
        seen.add(artifact_id)
        art = actual.get(artifact_id)
        if not art:
            results.append({"id": artifact_id, "status": "NOT_IN_CASE"})
            continue
        integrity = integrity_of_artifact(art)
        if integrity != "MATCH":
            status = integrity
        elif item.get("sha256") != art["sha256"] or item.get("file_size") != art["file_size"]:
            status = "MANIFEST_MISMATCH"
        else:
            status = "MATCH"
        results.append({"id": artifact_id, "status": status})
    return {
        "passed": bool(results) and len(seen) == len(actual) and all(r["status"] == "MATCH" for r in results),
        "checked": len(results),
        "missing_from_manifest": sorted(set(actual) - seen),
        "results": results,
        "notice": "This compares a manifest with the CURRENT vault. It does not independently attest provenance or authenticity.",
    }
