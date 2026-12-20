"""Versioned, packaged empirical guidance for the routing model."""
import hashlib
from importlib.resources import files
import json
from decimal import Decimal


_RAW = files("orchestrator_local").joinpath("routing_knowledge.json").read_bytes()
_PACK = json.loads(_RAW)
if _PACK["format_version"] != 1 or not _PACK["routing_guidance"].strip():
    raise ValueError("Unsupported routing knowledge")
GUIDANCE = _PACK["routing_guidance"]


def compact_profiles(profiles):
    """Bounded numerical evidence, with contract/scale and unknowns kept explicit."""
    if not profiles:
        return ""
    lines = [
        "S=Sol単独、L=Luna作成+Sol確認、G=Gemma作成+Sol確認。各欄は採用データ正解/件数@確認・修復・引取り込み平均Credits相当。",
        "基本/難化は別契約。上限=b:独立block数,a:block内最大配列長,p:path階層,h:参照表数。契約と規模の両方が合う行だけを根拠にする。",
        "平均は費用完全計測分のみ。?は費用欠測件数で0ではない。誤採用0も将来の保証ではない。!は全対象の実行検算が必要。",
    ]
    for profile in profiles:
        scope = profile["scope_max"]
        fields = []
        for arm in ("A", "L", "G"):
            row = profile["arms"][arm]
            cost = row["mean_known_Credits"]
            value = "不明" if cost is None else f"{Decimal(cost):.3f}"
            missing = f"?{row['cost_unknown_tasks']}" if row["cost_unknown_tasks"] else ""
            fields.append(f"{'S' if arm=='A' else arm}{row['exact_adopted']}/{row['tasks']}@{value}{missing}")
        marker = "!" if profile["requires_executable_full_check"] else ""
        kind = "難化" if profile["contract"] == "HARD" else "基本"
        keys = '/'.join(sorted({','.join(s['input_keys']) for s in profile.get('input_signatures', [])}))
        lines.append(f"{profile['family']}:{kind}{marker} b{scope['blocks']}a{scope['max_array']}p{scope['path_depth']}h{scope['reference_hops']} src={keys} " + " ".join(fields))
    result = "\n".join(lines)
    if len(result) > 4800:
        raise ValueError("Routing profile context exceeds its bounded budget")
    return result


PROFILES = _PACK.get("decision_profiles", [])
PROFILE_CONTEXT = compact_profiles(PROFILES)
IDENTITY = {
    "version": _PACK["version"],
    "sha256": hashlib.sha256(_RAW).hexdigest(),
    "completed_allocation_tasks": _PACK["completed_allocation_tasks"],
    "decision_profile_sha256": hashlib.sha256(PROFILE_CONTEXT.encode("utf8")).hexdigest(),
}


def evidence(family=None):
    result = {"knowledge": dict(IDENTITY), "guidance": GUIDANCE,
              "limitations": list(_PACK["limitations"]), "decision_profile_context": PROFILE_CONTEXT}
    if family is None:
        result["families"] = sorted(_PACK["family_evidence"])
    elif family in _PACK["family_evidence"]:
        result["family"] = family
        result["studies"] = _PACK["family_evidence"][family]
        result["decision_profiles"] = [p for p in PROFILES if p["family"] == family]
    else:
        raise ValueError("知識にない処理型です")
    return result
