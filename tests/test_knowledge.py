"""Offline knowledge delivery and upgrade regression checks."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from orchestrator_local.core import Store, UserError, packed
from orchestrator_local.knowledge import GUIDANCE, IDENTITY, PROFILE_CONTEXT, PROFILES, compact_profiles, evidence
from orchestrator_local.routing import Router, run_luna


DECISION = {"route": "LUNA_REVIEW", "reason": "元資料で確認可能", "delegation_scope": "抽出",
            "verification": "元資料と照合", "state": "COMPLETE", "source": "LUNA"}


class KnowledgeTests(unittest.TestCase):
    def test_prompt_filters_contracts_by_input_and_closed_output(self):
        from orchestrator_local.routing import routing_prompt
        task = {"request": "部署ごとに明細を残す", "inputs": {
            "rows": [{"team": "A", "id": 1, "enabled": True, "amount": 2}]}}
        prompt = routing_prompt(task)
        self.assertIn("NESTED_TRANSFORM:BASIC", prompt)
        self.assertNotIn("GROUP_AGGREGATION", prompt)
        self.assertNotIn(PROFILE_CONTEXT, prompt)
        task["data_schema"] = {"type": "object", "properties": {"groups": {}}, "additionalProperties": False}
        self.assertNotIn("NESTED_TRANSFORM:BASIC", routing_prompt(task))

    def test_profile_lookups_separate_contract_scope_and_unknown_cost(self):
        value = evidence("MULTIHOP_LOOKUP")
        profiles = value["decision_profiles"]
        self.assertEqual({p["contract"] for p in profiles}, {"BASIC", "HARD"})
        hard = next(p for p in profiles if p["contract"] == "HARD")
        self.assertEqual(hard["arms"]["G"]["cost_unknown_tasks"], 1)
        self.assertEqual(hard["scope_max"]["reference_hops"], 6)
        self.assertIn("?1", compact_profiles([hard]))
        self.assertEqual(IDENTITY["completed_allocation_tasks"], 3000)

    def test_profiles_include_failures_and_full_check_risks(self):
        money = next(p for p in PROFILES if p["family"] == "DECIMAL_RULE_ORDER" and p["contract"] == "HARD")
        self.assertTrue(money["requires_executable_full_check"])
        self.assertEqual(money["arms"]["G"]["tasks"], 60)
        self.assertEqual(money["arms"]["G"]["wrong_adopted"], 1)
        self.assertIn("難化!", compact_profiles([money]))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = Store({"data_dir": str(self.root), "input_roots": [str(self.root / "inbox")],
                            "options": {"num_ctx": 65536, "num_predict": 32768}})
        self.store.set_dispatch_enabled(True)
        self.router = Router(self.store)

    def test_only_brief_guidance_is_sent_to_luna(self):
        folder = self.root / "call"
        folder.mkdir()
        with patch("orchestrator_local.routing.luna_command", return_value=(["fake"], {})), \
             patch("orchestrator_local.routing.record_luna_start"), \
             patch("orchestrator_local.routing.subprocess.run") as execute, \
             patch("orchestrator_local.routing.completed_result", return_value=DECISION):
            execute.return_value.returncode = 0
            run_luna({}, folder, {"request": "抽出", "inputs": {}})
        prompt = execute.call_args.kwargs["input"].decode("utf8")
        self.assertIn("NONE", prompt)
        self.assertNotIn('"family_evidence"', prompt)
        self.assertLess(len(GUIDANCE), 1500)

    def test_policy_upgrade_reuses_saved_decision_and_luna_sources(self):
        source = {"notes":[{"id":"001","text":"抽出してください"}]}
        with patch("orchestrator_local.routing.run_luna", return_value=DECISION) as invoke:
            first = self.router.route("one", "抽出", source)
            with patch("orchestrator_local.routing.KNOWLEDGE", "新しい知識"):
                second = self.router.route("one", "抽出", source)
                _, task = self.router.luna_task(first["routing_id"])
            self.assertEqual(invoke.call_count, 1)
            self.assertTrue(second["reused"])
            self.assertEqual(first["knowledge"], second["knowledge"])
            self.assertEqual(task["inputs"], source)
            with self.assertRaises(UserError):
                self.router.route("one", "抽出", {"rows": [9]})

    def test_legacy_record_is_reused_without_new_call(self):
        with patch("orchestrator_local.routing.run_luna", return_value=DECISION):
            first = self.router.route("legacy", "抽出", {"rows": [1]})
        with self.store.transaction() as db:
            db.execute("UPDATE routing_records SET task_hash=NULL,fingerprint='old-policy' WHERE request_key='legacy'")
        with patch("orchestrator_local.routing.run_luna") as invoke:
            result = self.router.route("legacy", "抽出", {"rows": [1]})
            self.assertEqual(result["routing_id"], first["routing_id"])
            self.assertTrue(result["reused"])
            invoke.assert_not_called()

    def test_knowledge_api_has_family_evidence_and_version_without_inference(self):
        value = evidence("NESTED_TRANSFORM")
        self.assertEqual(value["knowledge"], IDENTITY)
        self.assertGreaterEqual(len(value["studies"]), 3)
        self.assertIn("Credits", value["studies"][0]["by_arm"]["G"])
        self.assertNotIn("C:/Users/", packed(value))
        with self.assertRaises(ValueError):
            evidence("unseen family")
        self.assertIn("TIMEZONE_OFFSET", evidence()["families"])

    def test_bridge_knowledge_read_works_while_off_without_a_model_call(self):
        from orchestrator_local.tool_bridge import invoke

        self.store.set_dispatch_enabled(False)
        config = self.root / "settings.json"
        config.write_text(packed({"data_dir": str(self.root),
                                 "input_roots": [str(self.root / "inbox")],
                                 "ollama_url": "http://127.0.0.1:1", "model": "gemma4:26b",
                                 "options": {"num_ctx": 65536, "num_predict": 32768}}), encoding="utf8")
        with patch("orchestrator_local.routing.run_luna") as invoke_model:
            result = invoke(config, "get_routing_knowledge")
            self.assertEqual(result["knowledge"], IDENTITY)
            invoke_model.assert_not_called()


if __name__ == "__main__":
    unittest.main()
