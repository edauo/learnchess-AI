import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from backend.llm_service import LLMUnavailable
from experiments.prompt_engineering.__main__ import check_isolation
from experiments.prompt_engineering.examples import EXAMPLES
from experiments.prompt_engineering.examples_two_pass import annotated_library, select_for_editor
from experiments.prompt_engineering.experimental_verifier import verify
from experiments.prompt_engineering.facts_two_pass import catalog
from experiments.prompt_engineering.fixtures import ROOT, digest
from experiments.prompt_engineering.ollama_lab import lab_endpoint
from experiments.prompt_engineering.prompts import build
from experiments.prompt_engineering.runner import generate, sum_usage
from experiments.prompt_engineering.two_pass import editor_messages, planning_messages, run, validate_plan


def scenarios():
    return json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))["scenarios"]


def plan_for(scenario):
    return {"question_understood": scenario["question"], "fact_ids": list(catalog(scenario))[:2],
            "general_points": ["Contrôler le centre peut faciliter la coordination."] if scenario["general"] else [],
            "interpretations": [], "uncertainties": [], "teaching_ideas": ["Relier la décision à une fonction utile."]}


class ExperimentalVerifierTest(unittest.TestCase):
    def test_old_outputs_show_demonstrated_errors(self):
        folder=ROOT/"results/integration_2026-11-19/runs"
        s02=scenarios()[1]
        for config in ("C","D"):
            row=next(json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.json")
                     if (r:=json.loads(p.read_text(encoding="utf-8")))["configuration"]==config
                     and r["scenario"]=="S02" and r["status"]=="generated")
            review=verify(row["answer"],s02)
            self.assertTrue(any(error["rule"] in ("attacked_square_mismatch","move_attack_mismatch")
                                for error in review["errors"]),review)
            if config=="D":
                self.assertIn("castling_trajectory_mismatch",{error["rule"] for error in review["errors"]})

    def test_geometry_plural_and_correct_paraphrase(self):
        scenario=scenarios()[1]
        wrong=verify("Le cavalier en f3 contrôle les cases e4 et d5.",scenario)
        self.assertEqual(sum(e["rule"]=="attacked_square_mismatch" for e in wrong["errors"]),2)
        correct=verify("Le cavalier en f3 contrôle les cases d4 et e5.",scenario)
        self.assertFalse(correct["errors"],correct)
        clause = verify("Le cavalier en f3 ne sort pas juste pour occuper une case ; il attaque le pion e5.",scenario)
        self.assertFalse(clause["errors"],clause)
        negative = verify("Le cavalier en f3 ne contrôle pas e4.",scenario)
        self.assertFalse(negative["errors"],negative)

    def test_invented_piece_and_castling_rights(self):
        scenario=scenarios()[1]
        for text, code in (
            ("Le cavalier noir en c6 protège le centre.","piece_square_mismatch"),
            ("Au roque, le roi passe par g1 vers f1 et la tour par f1 vers g1.","castling_trajectory_mismatch"),
            ("Le roque est possible maintenant.","castling_not_legal_now"),
            ("Les pièces lourdes (fous et cavaliers) participent.","minor_piece_classification"),
        ):
            with self.subTest(text=text):
                self.assertIn(code,{error["rule"] for error in verify(text,scenario)["errors"]})

    def test_causal_piece_freedom_and_opening_name(self):
        self.assertIn("piece_not_freed_by_move",{error["rule"] for error in verify(
            "Ce coup libère le fou de f1.",scenarios()[1])["errors"]})
        self.assertFalse(verify("Ce coup libère le fou de f1.",scenarios()[0])["errors"])
        self.assertIn("opening_label_mismatch",{error["rule"] for error in verify(
            "La position actuelle est une ouverture italienne.",scenarios()[5])["errors"]})
        noun = verify("Nf5 s’inscrit dans une logique d’attaque, tandis que h3 prépare le roi.",scenarios()[11])
        self.assertNotIn("move_attack_mismatch",{error["rule"] for error in noun["errors"]})

    def test_history_is_recognized_and_general_is_not_forced_to_board(self):
        review=verify("Après 1. e4 e5, on peut jouer 2. Nf3.",scenarios()[1])
        self.assertFalse(review["errors"],review)
        general=scenarios()[17]
        review=verify("Le contrôle central peut faciliter les déplacements entre les ailes.",general)
        self.assertFalse(review["errors"],review)
        self.assertEqual(catalog(general),{})

    def test_illegal_line_capture_and_guided_disclosure(self):
        for text in ("2. Nf3 Nxe5","Nf3 capture la dame.","Au roque, le roi va de g1 vers f1."):
            self.assertTrue(verify(text,scenarios()[1])["errors"])
        self.assertIn("guided_disclosure",{e["rule"] for e in verify("Joue Qxf7#.",scenarios()[-1])["errors"]})


class TwoPassTest(unittest.IsolatedAsyncioTestCase):
    async def test_plan_requires_grounded_ids(self):
        scenario=scenarios()[1]
        plan=plan_for(scenario)
        plan["fact_ids"]=["invented"]
        self.assertEqual(validate_plan(plan,scenario)[1][0]["rule"],"unknown_or_duplicate_fact_id")
        plan=plan_for(scenario)
        plan["interpretations"]=["Le cavalier f3 contrôle e4."]
        self.assertTrue(validate_plan(plan,scenario)[1])

    async def test_one_controlled_editor_repair_and_trace(self):
        scenario=scenarios()[1]
        answers=[plan_for(scenario),"Le cavalier en f3 contrôle e4.","Le cavalier en f3 contrôle d4 et e5."]
        caller=AsyncMock(side_effect=[(answer,{"stage":str(i),"usage":{"completion_tokens":3}})
                                      for i,answer in enumerate(answers)])
        row={}
        await run(scenario,"ollama",row,caller=caller)
        self.assertEqual(row["status"],"generated",row)
        self.assertEqual(caller.await_count,3)
        self.assertEqual(len(row["corrections"]),1)
        self.assertTrue(row["fact_plan"]["verified_facts"])
        self.assertIn("attacked_square_mismatch",json.dumps(row["detected_errors"]))

    async def test_failed_first_pass_does_not_leak_an_editor_response(self):
        scenario=scenarios()[1]
        bad=plan_for(scenario)
        bad["fact_ids"]=["missing"]
        caller=AsyncMock(return_value=(bad,{"stage":"facts"}))
        row={}
        await run(scenario,"ollama",row,caller=caller)
        self.assertEqual(row["status"],"validation_error")
        self.assertEqual(caller.await_count,2)
        self.assertIsNone(row.get("answer"))

    async def test_repair_is_shared_between_stages(self):
        scenario=scenarios()[1]
        bad=plan_for(scenario)
        bad["fact_ids"]=["missing"]
        caller=AsyncMock(side_effect=[(bad,{"stage":"facts"}),
            (plan_for(scenario),{"stage":"facts"}),("Le cavalier f3 contrôle e4.",{"stage":"editor"})])
        row={}
        await run(scenario,"ollama",row,caller=caller)
        self.assertEqual(row["status"],"validation_error")
        self.assertEqual(caller.await_count,3)

    async def test_full_generate_reuses_provider_and_sums_all_tokens(self):
        scenario=scenarios()[1]
        with patch("experiments.prompt_engineering.runner.llm_service.complete",side_effect=[
            plan_for(scenario),{"answer":"Le cavalier en f3 contrôle d4 et e5."},
        ]) as complete:
            row=await generate(scenario,"E","ollama",1,"fixture")
        self.assertEqual(row["status"],"generated",row)
        self.assertEqual(row["external_calls"],2)
        self.assertEqual(complete.await_count,2)
        self.assertEqual(complete.await_args_list[0].args[0],"ollama")
        self.assertIsNotNone(complete.await_args_list[0].args[2])
        self.assertIsNone(complete.await_args_list[1].args[2])

    async def test_provider_failure_is_explicit_and_only_one_call(self):
        with patch("experiments.prompt_engineering.runner.llm_service.complete",
                   side_effect=LLMUnavailable("offline",reason="ConnectError")) as complete:
            row=await generate(scenarios()[1],"E","ollama",1,"fixture")
        self.assertEqual(row["status"],"api_error",row)
        self.assertEqual(row["error"],"ConnectError")
        self.assertEqual(len(row["passes"]),1)
        complete.assert_awaited_once()

    async def test_annotated_examples_and_diversity_do_not_change_a_to_d(self):
        library=annotated_library()
        for row in library:
            self.assertIn("position_facts",row)
            self.assertIn("teaching_reasoning",row)
            self.assertIn("narration_technique",row)
            self.assertIn("communication_errors",row)
        for scenario in scenarios():
            selected=select_for_editor(scenario)
            self.assertEqual(len(selected),len({r["category"] for r in selected}))
        old=ROOT/"results/integration_2026-11-19/runs"
        for file in old.glob("*.json"):
            row=json.loads(file.read_text(encoding="utf-8"))
            scenario=next(s for s in scenarios() if s["id"]==row["scenario"])
            messages,selected=await build(scenario,row["configuration"],row["provider"])
            self.assertEqual(digest(messages),row["prompt_hash"])
            self.assertEqual(selected,row["examples"])

    async def test_general_knowledge_and_guided_mode(self):
        general=scenarios()[17]
        validated,errors=validate_plan(plan_for(general),general)
        self.assertFalse(errors)
        self.assertFalse(validated["verified_facts"])
        self.assertIn("output_schema",planning_messages(general)[1]["content"])
        guided=scenarios()[-1]
        self.assertFalse(catalog(guided))
        prompt=planning_messages(guided)[1]["content"]
        self.assertNotIn("Qxf7",prompt)
        data=plan_for(guided)
        data["interpretations"]=["Joue Qxf7#."]
        self.assertTrue(validate_plan(data,guided)[1])


class IsolationTest(unittest.TestCase):
    def test_lab_override_is_restored(self):
        old=os.environ.get("OLLAMA_URL")
        with lab_endpoint("http://127.0.0.1:11434"):
            self.assertEqual(os.environ["OLLAMA_URL"],"http://127.0.0.1:11434")
        self.assertEqual(os.environ.get("OLLAMA_URL"),old)
        with self.assertRaises(ValueError),lab_endpoint("https://example.org"):
            pass

    def test_production_and_previous_measurements_are_untouched(self):
        import hashlib
        self.assertEqual(check_isolation(),112)
        manifest=json.loads((ROOT/"two_pass_previous_manifest.json").read_text(encoding="utf-8"))
        for name,value in manifest.items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),value,name)

    def test_usage_aggregation(self):
        self.assertEqual(sum_usage([{"prompt_tokens":20,"completion_tokens":10,"cost":0},
                                    {"prompt_tokens":30,"completion_tokens":5,"cost":0}]),
                         {"prompt_tokens":50,"completion_tokens":15,"cost":0})
