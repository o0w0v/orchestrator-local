"""Offline knowledge delivery and upgrade regression checks."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from orchestrator_local.core import Store, UserError, packed
from orchestrator_local.knowledge import GUIDANCE, IDENTITY, evidence
from orchestrator_local.routing import Router, run_luna


DECISION = {"route": "LUNA_REVIEW", "reason": "元資料で確認可能", "delegation_scope": "抽出",
            "verification": "元資料と照合", "state": "COMPLETE", "source": "LUNA"}


class KnowledgeTests(unittest.TestCase):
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
        self.assertIn(GUIDANCE, prompt)
        self.assertNotIn('"family_evidence"', prompt)
        self.assertLess(len(GUIDANCE), 1500)

    def test_policy_upgrade_reuses_saved_decision_and_luna_sources(self):
        with patch("orchestrator_local.routing.run_luna", return_value=DECISION) as invoke:
            first = self.router.route("one", "抽出", {"rows": [1, 2]})
            with patch("orchestrator_local.routing.KNOWLEDGE", "新しい知識"):
                second = self.router.route("one", "抽出", {"rows": [1, 2]})
                _, task = self.router.luna_task(first["routing_id"])
            self.assertEqual(invoke.call_count, 1)
            self.assertTrue(second["reused"])
            self.assertEqual(first["knowledge"], second["knowledge"])
            self.assertEqual(task["inputs"], {"rows": [1, 2]})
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
