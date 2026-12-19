"""Fails if a headline number in README.md differs from what src/analyze.py wrote to results/."""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text()
S = json.loads((ROOT / "results" / "summary.json").read_text())
RESULTS = README.split("## Results", 1)[1].split("## How to run", 1)[0]


def c(n):
    return f"{int(n):,}"


def expected_strings():
    o = S["o_to_u"]
    return {
        "states_ranked": f"{S['states_ranked']} ranked states",
        "clean_procedural": c(S["clean_procedural"]),
        "clean_completed": c(S["clean_completed"]),
        "procedural_rate_pct": f"procedural rate of {S['procedural_rate_pct']}%",
        "procedural_share": f"{S['procedural_share_of_disenrolled_pct']}% of all disenrollments",
        "top": f"{S['top_state_procedural_rate_pct']}% in Indiana",
        "bottom": f"{S['bottom_state_procedural_rate_pct']}% in Connecticut",
        "median": f"median state at {S['median_state_procedural_rate_pct']}%",
        "corr": f"correlation of {S['corr_ex_parte_vs_procedural']:.2f}",
        "spearman": f"Spearman {S['spearman_ex_parte_vs_procedural']:.2f}",
        "slope": f"{abs(S['slope_pp_procedural_per_10pp_ex_parte'])} fewer points",
        "topq": f"lose {S['top_quartile_ex_parte_procedural_rate_pct']}%",
        "botq": f"against {S['bottom_quartile_ex_parte_procedural_rate_pct']}%",
        "ny_months": f"All {S['ny_clean_months']} months",
        "ny_proc": c(S["ny_procedural"]),
        "ny_rate": f"{S['ny_procedural_rate_pct']}% procedural rate",
        "ny_exparte": f"{S['ny_ex_parte_rate_pct']}% ex parte rate",
        "ny_share": f"{S['ny_procedural_share_of_disenrolled_pct']}% of New York",
        "ny_rank": f"ranks {S['ny_rank']} of {S['states_ranked']}",
        "pairs": f"({o['pairs']} state-months)",
        "pend_o": c(o["pending_original"]),
        "pend_u": c(o["pending_updated"]),
        "ren_add": c(o["renewed_added"]),
        "inel_add": c(o["ineligible_added"]),
        "proc_add": c(o["procedural_added"]),
        "share_renewed": f"{o['share_of_resolved_pending_renewed_pct']}% of resolved",
        "scenario": f"about {c(S['scenario_extra_procedural_per_year'])} more",
        "scenario_states": f"across {S['scenario_states']} ranked expansion states",
        "scenario_ny": f"about {c(S['scenario_ny_extra_procedural_per_year'])}",
        "id_fail": f"{S['state_months_identity_fail']} of its 12 months",
    }


def test_each_headline_number_appears():
    missing = {k: v for k, v in expected_strings().items() if v not in RESULTS}
    assert not missing, f"README out of date: {missing}"


def test_r_squared_matches_quarter_claim():
    assert 0.2 <= S["r_squared_ex_parte_vs_procedural"] <= 0.3
    assert "about a quarter" in RESULTS


def test_state_table_matches_csv():
    df = pd.read_csv(ROOT / "results" / "state_rates.csv")
    df = df[df["ranked"]].set_index("state_name")
    rows = re.findall(r"^\| ([A-Z][A-Za-z ]+) \| ([\d.]+)% \| ([\d.]+)% \| ([\d.]+)% \| ([\d,]+) \|$", RESULTS, re.M)
    assert len(rows) == 15
    for name, proc, exp, share, n in rows:
        r = df.loc[name]
        assert f"{100 * r['procedural_rate']:.1f}" == proc, name
        assert f"{100 * r['ex_parte_rate']:.1f}" == exp, name
        assert f"{100 * r['procedural_share_of_disenrolled']:.1f}" == share, name
        assert int(r["procedural"]) == int(n.replace(",", "")), name


def test_every_number_in_results_is_backed():
    """Every number in the Results section must appear in results/ or be a fixed label."""
    allowed = set()
    for v in json.dumps(S).replace('"', " ").replace(",", " ").replace(":", " ").replace("{", " ").replace("}", " ").split():
        allowed.add(v)
    allowed |= {f"{S['corr_ex_parte_vs_procedural']:.2f}", f"{S['spearman_ex_parte_vs_procedural']:.2f}",
                str(abs(S["slope_pp_procedural_per_10pp_ex_parte"]))}
    df = pd.read_csv(ROOT / "results" / "state_rates.csv")
    for col in ["procedural_rate", "ex_parte_rate", "procedural_share_of_disenrolled"]:
        allowed |= {f"{100 * x:.1f}" for x in df[col]}
    allowed |= {str(int(x)) for x in df["procedural"]}
    fixed = {"2025", "2026", "2024", "2023", "12", "49", "10", "7", "6", "9", "1", "31", "119", "21", "50", "3"}
    nums = re.findall(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?", RESULTS.split("Full table", 1)[0] + RESULTS.split("Full table", 1)[1])
    bad = [n for n in nums if n.replace(",", "") not in allowed and n.lstrip("-") not in fixed
           and n.replace(",", "") not in fixed]
    assert not bad, f"numbers in README not found in results: {bad}"
