"""Human scoring and paired, scenario-level descriptive statistics."""
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

from .runner import CRITICAL, load_results

RUBRIC = {
    "relevance": {"max": 20, "label": "Pertinence", "anchors": {
        "0": "Répond à un autre sujet.", "10": "Répond en partie, avec des détours.", "20": "Traite précisément la demande."}},
    "accuracy": {"max": 25, "label": "Exactitude", "anchors": {
        "0": "Erreur échiquéenne centrale.", "12": "Détails non étayés ou ambiguïtés.", "25": "Faits et variantes exacts, incertitudes correctement signalées."}},
    "teaching": {"max": 20, "label": "Profondeur pédagogique", "anchors": {
        "0": "Énumération sans explication.", "10": "Une idée expliquée partiellement.", "20": "Causes, conséquences et intuition adaptées à la demande."}},
    "naturalness": {"max": 15, "label": "Naturel et narration", "anchors": {
        "0": "Texte mécanique ou difficile à suivre.", "7": "Compréhensible mais répétitif.", "15": "Expression fluide, exemples ou narration employés à propos."}},
    "level": {"max": 10, "label": "Adaptation au niveau", "anchors": {
        "0": "Inadapté au niveau indiqué.", "5": "Quelques termes ou détails mal calibrés.", "10": "Vocabulaire et profondeur appropriés."}},
    "continuity": {"max": 10, "label": "Continuité conversationnelle", "anchors": {
        "0": "Ignore le contexte ou se contredit.", "5": "Lien partiel.", "10": "Reprend les éléments pertinents. Pour une question indépendante, n’invente pas un contexte."}},
}


def validate_rating(row):
    if not isinstance(row, dict) or set(row.get("scores", {})) != set(RUBRIC):
        raise ValueError("rating_dimensions")
    for key, definition in RUBRIC.items():
        value = row["scores"][key]
        if type(value) is not int or not 0 <= value <= definition["max"]:
            raise ValueError("rating_out_of_range")
    if not isinstance(row.get("critical"), list) or any(flag not in CRITICAL for flag in row["critical"]):
        raise ValueError("unknown_critical_error")
    if len(set(row["critical"])) != len(row["critical"]):
        raise ValueError("duplicate_critical_error")


def import_ratings(folder, ratings_path):
    folder = Path(folder)
    mapping = json.loads((folder/"review_key.json").read_text(encoding="utf-8"))
    packet = json.loads(Path(ratings_path).read_text(encoding="utf-8"))
    if packet.get("packet_id") != (folder/"packet_id.txt").read_text(encoding="utf-8"):
        raise ValueError("rating_packet_mismatch")
    ratings = packet["ratings"]
    known = {row["id"]: row for row in load_results(folder)}
    merged, seen = [], set()
    for row in ratings:
        validate_rating(row)
        blind_id = row["blind_id"]
        if blind_id not in mapping or blind_id in seen:
            raise ValueError("unknown_or_duplicate_blind_id")
        seen.add(blind_id)
        source = known[mapping[blind_id]]
        if source["status"] != "generated":
            raise ValueError("cannot_score_failed_attempt")
        merged.append({**row, "run_id": source["id"], "total": sum(row["scores"].values()),
                       "satisfactory": sum(row["scores"].values()) >= 70
                           and row["scores"]["accuracy"] >= 20 and not row["critical"]})
    destination = folder/"ratings_imported.json"
    if destination.exists():
        raise ValueError("ratings_already_imported")
    destination.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return merged


def mean(values):
    return statistics.mean(values) if values else None


def bootstrap(differences, *, samples=3000, seed=219):
    if len(differences) < 2:
        return None
    rng = random.Random(seed)
    estimates = sorted(mean(rng.choices(differences, k=len(differences))) for _ in range(samples))
    return [estimates[int(.025*samples)], estimates[min(samples-1, int(.975*samples))]]


def summarize(folder):
    folder = Path(folder)
    results = load_results(folder)
    ratings_file = folder/"ratings_imported.json"
    ratings = json.loads(ratings_file.read_text(encoding="utf-8")) if ratings_file.exists() else []
    by_run = {row["run_id"]: row for row in ratings}
    groups = defaultdict(list)
    for row in results:
        groups[(row["provider"], row["configuration"])].append(row)
    summaries = []
    scenario_scores = defaultdict(dict)
    for (provider, config), rows in sorted(groups.items()):
        scored = [by_run[row["id"]] for row in rows if row["id"] in by_run]
        scores = [rating["total"] for rating in scored]
        generated = [row for row in rows if row["status"] == "generated"]
        by_scenario = defaultdict(list)
        for row in rows:
            if row["id"] in by_run:
                by_scenario[row["scenario"]].append(by_run[row["id"]]["total"])
        for scenario, values in by_scenario.items():
            scenario_scores[(provider, config)][scenario] = mean(values)
        repeat_variability = [statistics.stdev(values) for values in by_scenario.values() if len(values) > 1]
        reviews = [row["final_verification"] for row in rows if row.get("final_verification")]
        checked = [review for review in reviews if review.get("claims_checked", 0)]
        factual_rules = {"piece_square_mismatch", "attacked_square_mismatch", "move_attack_mismatch",
                         "castling_trajectory_mismatch", "castling_not_legal_now", "minor_piece_classification",
                         "piece_not_freed_by_move", "opening_label_mismatch"}
        usages = [row["usage"] for row in rows if row.get("usage")]
        summaries.append({
            "provider": provider, "configuration": config, "attempts": len(rows), "generated": len(generated),
            "scored": len(scored), "score_mean": mean(scores),
            "score_median": statistics.median(scores) if scores else None,
            "score_stdev": statistics.stdev(scores) if len(scores) > 1 else None,
            "critical_error_rate": mean([bool(row["critical"]) for row in scored]),
            "satisfactory_rate": mean([row["satisfactory"] for row in scored]),
            "automatic_flag_rate": mean([bool(row["automatic_flags"]) for row in generated]),
            "api_failure_rate": mean([row["status"] == "api_error" for row in rows]),
            "truncated_rate": mean([row["status"] == "truncated" for row in rows]),
            "latency_mean_ms": mean([row["latency_ms"] for row in generated]),
            "attempt_latency_mean_ms": mean([row["latency_ms"] for row in rows]),
            "repeat_score_stdev_mean": mean(repeat_variability),
            "validation_failure_rate": mean([row["status"] == "validation_error" for row in rows]),
            "delivered_rate": len(generated)/len(rows),
            "incorrect_detected_claims": sum(error["rule"] in factual_rules
                                            for review in reviews for error in review["errors"]),
            "passed_recognized_checks_rate": mean([not review["errors"] for review in checked]),
            "recognized_claim_reviews": len(checked),
            "corrections": sum(len(row.get("corrections", ())) for row in rows),
            "external_calls": sum(row.get("external_calls", 1) for row in rows),
            "repetitions_detected": sum(review.get("writing", {}).get("exact_repetitions", 0) for review in reviews),
            "formulaic_praise": sum(review.get("writing", {}).get("formulaic_praise", 0) for review in reviews),
            "input_tokens_mean": mean([u.get("prompt_tokens", u.get("prompt_eval_count")) for u in usages
                                      if u.get("prompt_tokens", u.get("prompt_eval_count")) is not None]),
            "output_tokens_mean": mean([u.get("completion_tokens", u.get("eval_count")) for u in usages
                                       if u.get("completion_tokens", u.get("eval_count")) is not None]),
        })
    comparisons = []
    for provider, config in sorted(groups):
        if config == "A":
            continue
        baseline = scenario_scores[(provider, "A")]
        candidate = scenario_scores[(provider, config)]
        common = sorted(set(baseline) & set(candidate))
        differences = [candidate[key]-baseline[key] for key in common]
        comparisons.append({
            "provider": provider, "configuration": config, "reference": "A", "paired_scenarios": len(common),
            "mean_difference_points": mean(differences), "bootstrap_95_scenario": bootstrap(differences),
            "scenario_differences": {key: candidate[key]-baseline[key] for key in common},
        })
        categories = {row["scenario"]: row["category"] for row in results}
        by_category = defaultdict(list)
        for scenario, difference in zip(common, differences):
            by_category[categories[scenario]].append(difference)
        comparisons[-1]["category_differences_points"] = {
            category: {"scenarios": len(values), "mean_difference": mean(values)}
            for category, values in sorted(by_category.items())
        }
    for provider in sorted({row["provider"] for row in results if row["configuration"] == "E"}):
        baseline, candidate = scenario_scores[(provider, "D")], scenario_scores[(provider, "E")]
        common = sorted(set(baseline) & set(candidate))
        differences = [candidate[key]-baseline[key] for key in common]
        comparisons.append({
            "provider": provider, "configuration": "E", "reference": "D",
            "paired_scenarios": len(common), "mean_difference_points": mean(differences),
            "bootstrap_95_scenario": bootstrap(differences),
            "scenario_differences": {key: candidate[key]-baseline[key] for key in common},
        })
    overhead = []
    for provider in sorted({row["provider"] for row in results}):
        e_rows = {(row["scenario"], row["repetition"]): row for row in results
                  if row["provider"] == provider and row["configuration"] == "E"}
        for reference in ("A", "D"):
            base_rows = {(row["scenario"], row["repetition"]): row for row in results
                         if row["provider"] == provider and row["configuration"] == reference}
            common = sorted(set(e_rows) & set(base_rows))
            latency_differences = [e_rows[key]["latency_ms"]-base_rows[key]["latency_ms"] for key in common]
            token_differences = []
            for key in common:
                left, right = e_rows[key].get("usage"), base_rows[key].get("usage")
                if left and right and "total_tokens" in left and "total_tokens" in right:
                    token_differences.append(left["total_tokens"]-right["total_tokens"])
            overhead.append({
                "provider": provider, "reference": reference, "paired_attempts": len(common),
                "latency_difference_mean_ms": mean(latency_differences),
                "token_difference_mean": mean(token_differences),
                "token_pairs_measured": len(token_differences),
                "note": "Inclut les tentatives sans réponse finale. Consulter aussi le taux de livraison.",
            })
    return {"groups": summaries, "comparisons": comparisons, "two_pass_overhead": overhead, "ratings_count": len(ratings),
            "warning": "Absence de score = réponse non notée. Les drapeaux automatiques nécessitent une revue humaine."}
