"""Versioned, packaged empirical guidance for the routing model."""
import hashlib
from importlib.resources import files
import json


_RAW = files("orchestrator_local").joinpath("routing_knowledge.json").read_bytes()
_PACK = json.loads(_RAW)
if _PACK["format_version"] != 1 or not _PACK["routing_guidance"].strip():
    raise ValueError("Unsupported routing knowledge")
GUIDANCE = _PACK["routing_guidance"]
IDENTITY = {
    "version": _PACK["version"],
    "sha256": hashlib.sha256(_RAW).hexdigest(),
    "completed_allocation_tasks": _PACK["completed_allocation_tasks"],
}


def evidence(family=None):
    result = {"knowledge": dict(IDENTITY), "guidance": GUIDANCE,
              "limitations": list(_PACK["limitations"])}
    if family is None:
        result["families"] = sorted(_PACK["family_evidence"])
    elif family in _PACK["family_evidence"]:
        result["family"] = family
        result["studies"] = _PACK["family_evidence"][family]
    else:
        raise ValueError("知識にない処理型です")
    return result
