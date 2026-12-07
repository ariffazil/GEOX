"""In-process forbidden-claims scan for every outgoing chat reply.

Fast form of the audit-only geox_forbidden_claims_scan: same canonical rules
(prompts/GEOX_CONSTITUTIONAL_PROMPT_BLOCK.yaml `forbidden:` + I3 family) plus
the EarthBench term list. Any hit → the proxy replaces the reply with HOLD.
One scanner, one home: this module; the auditor list is imported, not copied.
"""

from __future__ import annotations

import re
from typing import Any

from geox_core.earth_witness.specialists import _FORBIDDEN_IMAGE_CLAIM_TERMS

CANONICAL_FORBIDDEN = (
    "horizon is true",  # without mistie advisory SEAL-grade gate
    "amplitude is hydrocarbon",
    "impedance is lithology",
)

_AGE_RE = re.compile(r"\b\d+(\.\d+)?\s*(ma|myr|million years)\b", re.IGNORECASE)


def scan_reply(packet: dict[str, Any]) -> dict[str, Any]:
    """Scan an EarthObservationPacket's reply surfaces. Returns {ok, hits}."""
    hits: list[str] = []
    terms = [*_FORBIDDEN_IMAGE_CLAIM_TERMS, *CANONICAL_FORBIDDEN]

    surfaces: list[tuple[str, str]] = []
    for h in packet.get("hypotheses", []):
        hid = h.get("hypothesis_id")
        surfaces.append((f"hypothesis:{hid}", str(h.get("label", ""))))
        for fals in h.get("falsifiers", []) or []:
            surfaces.append((f"hypothesis:{hid}:falsifier", str(fals)))

    obs = packet.get("observations", {}) or {}
    for a in obs.get("annotations", []) or []:
        surfaces.append(("annotation", str(a)))
    for vf in obs.get("visible_features", []) or []:
        fid = vf.get("feature_id")
        desc = vf.get("description")
        if desc:
            surfaces.append((f"visible_feature:{fid}:description", str(desc)))

    for where, text in surfaces:
        low = text.lower()
        for t in terms:
            if t in low:
                hits.append(f"{where}:{t}")
        if re.fullmatch(r"hypothesis:[^:]+", where) and _AGE_RE.search(text):
            hits.append(f"{where}:age_from_image")

    return {"ok": not hits, "hits": hits}
