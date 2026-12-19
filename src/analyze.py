"""Medicaid renewal gap: who loses coverage for paperwork, not eligibility.

Reads two public CMS files in data/raw and writes results/*.csv and results/summary.json.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "results"
RENEWAL_CSV = RAW / "renewal-dataset-november-2026-release.csv"
ADULT_CSV = RAW / "medicaid-enrollment-new-adult-group-02052026.csv"

WINDOW = (202505, 202604)  # last 12 months that have CMS "updated" (U) rows
MIN_CLEAN_MONTHS = 9
TOL = 0.01  # identity tolerance, share of renewals due

COLS = {
    "State Abbreviation": "state",
    "State Name": "state_name",
    "Reporting Period": "period",
    "Original or Updated": "ou",
    "Beneficiaries with a Renewal Due": "due",
    "Beneficiaries Whose Coverage Was Renewed (Total)": "renewed",
    "Beneficiaries Whose Coverage Was Renewed on an Ex Parte Basis": "ex_parte",
    "Beneficiaries Whose Coverage Was Renewed based on a Renewal Form": "form",
    "Beneficiaries Disenrolled at Renewal (Total)": "disenrolled",
    "Beneficiaries Determined Ineligible at Renewal": "ineligible",
    "Beneficiaries Disenrolled for Procedural Reasons at Renewal": "procedural",
    "Beneficiaries with a Pending Renewal": "pending",
}

# Footnotes that make a state-month not comparable with others.
NONCOMPARABLE = [
    "Held Some or All Procedural",
    "Case Level",
    "Rather Than the Cohort Due",
    "Unable to Report",
    "Did Not Initiate or Complete",
    "Reflect Renewals and Other Eligibility",
    "Only Processed Renewals in the Report Month That Could Be Completed on an Ex Parte",
    "Do Not Reflect All Medicaid and CHIP Enrollees",
    "Undercount Renewals",
    "Held and Reassigned to a Future Month",
]


def load_renewals(path=RENEWAL_CSV):
    raw = pd.read_csv(path)
    fn_cols = [c for c in raw.columns if c.endswith("- footnotes")]
    raw["footnotes"] = raw[fn_cols].fillna("").agg(" | ".join, axis=1)
    df = raw[list(COLS) + ["footnotes"]].rename(columns=COLS)
    return df


def pick_final(df):
    """One row per state-month: the updated (U) row when it has data, else the original (O)."""
    df = df[df["due"].notna()].copy()
    df["rank"] = (df["ou"] == "U").astype(int)
    df = df.sort_values(["state", "period", "rank"]).groupby(["state", "period"]).tail(1)
    df = df.drop(columns="rank")
    df["source_row"] = df["ou"]
    df["noncomparable"] = df["footnotes"].apply(lambda s: any(k in s for k in NONCOMPARABLE))
    return df.reset_index(drop=True)


def identity_checks(df):
    d = df.copy()
    due = d["due"].where(d["due"] > 0)
    d["gap_total"] = (d["due"] - d["renewed"] - d["disenrolled"] - d["pending"]).abs() / due
    d["gap_renewed"] = (d["renewed"] - d["ex_parte"] - d["form"]).abs() / due
    d["gap_disenrolled"] = (d["disenrolled"] - d["ineligible"] - d["procedural"]).abs() / due
    for k in ["gap_total", "gap_renewed", "gap_disenrolled"]:
        d["fail_" + k[4:]] = d[k] > TOL
    d["fail_any"] = d[["fail_total", "fail_renewed", "fail_disenrolled"]].any(axis=1)
    return d


def state_rates(win):
    clean = win[~win["noncomparable"] & ~win["fail_any"]]
    g = clean.groupby(["state", "state_name"])
    s = g[["due", "renewed", "ex_parte", "form", "disenrolled", "ineligible", "procedural", "pending"]].sum()
    s["clean_months"] = g.size()
    s = s.reset_index()
    # Denominator is completed renewals (renewed + disenrolled), so pending backlogs don't dilute rates.
    s["completed"] = s["renewed"] + s["disenrolled"]
    s["procedural_rate"] = s["procedural"] / s["completed"]
    s["ineligible_rate"] = s["ineligible"] / s["completed"]
    s["ex_parte_rate"] = s["ex_parte"] / s["completed"]
    s["procedural_share_of_disenrolled"] = s["procedural"] / s["disenrolled"]
    s["ranked"] = s["clean_months"] >= MIN_CLEAN_MONTHS
    return s.sort_values("procedural_rate", ascending=False).reset_index(drop=True)


def o_to_u(df_all, window):
    """How the original (O) report changes three months later (U), same state-months, national."""
    a = df_all[(df_all["period"] >= window[0]) & (df_all["period"] <= window[1]) & df_all["due"].notna()]
    o = a[a["ou"] == "O"].set_index(["state", "period"])
    u = a[a["ou"] == "U"].set_index(["state", "period"])
    idx = o.index.intersection(u.index)
    o, u = o.loc[idx], u.loc[idx]
    cols = ["renewed", "ineligible", "procedural", "pending"]
    tot_o = o[cols].sum()
    tot_u = u[cols].sum()
    pend_drop = tot_o["pending"] - tot_u["pending"]
    return {
        "pairs": int(len(idx)),
        "pending_original": int(tot_o["pending"]),
        "pending_updated": int(tot_u["pending"]),
        "renewed_added": int(tot_u["renewed"] - tot_o["renewed"]),
        "ineligible_added": int(tot_u["ineligible"] - tot_o["ineligible"]),
        "procedural_added": int(tot_u["procedural"] - tot_o["procedural"]),
        "share_of_resolved_pending_renewed": float((tot_u["renewed"] - tot_o["renewed"]) / pend_drop),
    }


def adult_group(path=ADULT_CSV):
    d = pd.read_csv(path)
    d["State"] = d["State"].astype(str).str.replace("*", "", regex=False).str.strip()
    d["State"] = d["State"].replace({"Dist. Of Col.": "District of Columbia", "District Of Columbia": "District of Columbia"})
    d = d[d["State"] != "Totals"]
    latest = d.sort_values(["Enrollment Year", "Enrollment Month"]).groupby("State").tail(1)
    latest = latest.rename(columns={"State": "state_name", "Total VIII Group Enrollees": "viii"})
    latest["viii"] = pd.to_numeric(latest["viii"], errors="coerce")
    latest["as_of"] = latest["Enrollment Year"] * 100 + latest["Enrollment Month"]
    return latest[["state_name", "viii", "as_of"]]


def main():
    OUT.mkdir(exist_ok=True)
    df_all = load_renewals()
    final = identity_checks(pick_final(df_all))
    win = final[(final["period"] >= WINDOW[0]) & (final["period"] <= WINDOW[1])]

    rates = state_rates(win)
    ranked = rates[rates["ranked"]].copy()

    # Cross-state link between ex parte and procedural rates (ranked states only).
    x, y = ranked["ex_parte_rate"].values, ranked["procedural_rate"].values
    r = float(np.corrcoef(x, y)[0, 1])
    slope = float(np.polyfit(x, y, 1)[0])
    rho = float(pd.Series(x).rank().corr(pd.Series(y).rank()))
    top_q = ranked[ranked["ex_parte_rate"] >= ranked["ex_parte_rate"].quantile(0.75)]
    bot_q = ranked[ranked["ex_parte_rate"] <= ranked["ex_parte_rate"].quantile(0.25)]

    # Six-month renewal scenario for expansion adults.
    ag = adult_group()
    sc = ranked.merge(ag, on="state_name", how="left")
    sc = sc[sc["viii"].fillna(0) > 0].copy()
    sc["extra_procedural_per_year"] = sc["viii"] * sc["procedural_rate"]
    sc = sc.sort_values("extra_procedural_per_year", ascending=False)

    ny = rates[rates["state"] == "NY"].iloc[0]
    ny_sc = sc[sc["state"] == "NY"]

    clean_win = win[~win["noncomparable"] & ~win["fail_any"]]
    summary = {
        "window": f"{WINDOW[0]}-{WINDOW[1]}",
        "state_months_in_window": int(len(win)),
        "state_months_noncomparable": int(win["noncomparable"].sum()),
        "state_months_identity_fail": int(win["fail_any"].sum()),
        "identity_fail_pct_all_months": round(100 * final["fail_any"].mean(), 1),
        "states_ranked": int(len(ranked)),
        "clean_due": int(clean_win["due"].sum()),
        "clean_procedural": int(clean_win["procedural"].sum()),
        "clean_ineligible": int(clean_win["ineligible"].sum()),
        "clean_completed": int(clean_win["renewed"].sum() + clean_win["disenrolled"].sum()),
        "procedural_rate_pct": round(
            100 * clean_win["procedural"].sum() / (clean_win["renewed"].sum() + clean_win["disenrolled"].sum()), 1),
        "procedural_share_of_disenrolled_pct": round(
            100 * clean_win["procedural"].sum() / clean_win["disenrolled"].sum(), 1),
        "top_state": ranked.iloc[0]["state"],
        "top_state_procedural_rate_pct": round(100 * ranked.iloc[0]["procedural_rate"], 1),
        "bottom_state": ranked.iloc[-1]["state"],
        "bottom_state_procedural_rate_pct": round(100 * ranked.iloc[-1]["procedural_rate"], 1),
        "median_state_procedural_rate_pct": round(100 * ranked["procedural_rate"].median(), 1),
        "corr_ex_parte_vs_procedural": round(r, 2),
        "spearman_ex_parte_vs_procedural": round(rho, 2),
        "r_squared_ex_parte_vs_procedural": round(r * r, 2),
        "slope_pp_procedural_per_10pp_ex_parte": round(10 * slope, 1),
        "top_quartile_ex_parte_procedural_rate_pct": round(
            100 * top_q["procedural"].sum() / (top_q["renewed"].sum() + top_q["disenrolled"].sum()), 1),
        "bottom_quartile_ex_parte_procedural_rate_pct": round(
            100 * bot_q["procedural"].sum() / (bot_q["renewed"].sum() + bot_q["disenrolled"].sum()), 1),
        "ny_clean_months": int(ny["clean_months"]),
        "ny_procedural": int(ny["procedural"]),
        "ny_procedural_rate_pct": round(100 * ny["procedural_rate"], 1),
        "ny_ex_parte_rate_pct": round(100 * ny["ex_parte_rate"], 1),
        "ny_procedural_share_of_disenrolled_pct": round(100 * ny["procedural_share_of_disenrolled"], 1),
        "ny_rank": int(ranked.index[ranked["state"] == "NY"][0] + 1) if (ranked["state"] == "NY").any() else None,
        "scenario_states": int(len(sc)),
        "scenario_extra_procedural_per_year": int(round(sc["extra_procedural_per_year"].sum(), -3)),
        "scenario_ny_extra_procedural_per_year": int(round(ny_sc["extra_procedural_per_year"].sum(), -3)),
        "o_to_u": o_to_u(df_all, WINDOW),
    }
    summary["o_to_u"]["share_of_resolved_pending_renewed_pct"] = round(
        100 * summary["o_to_u"]["share_of_resolved_pending_renewed"], 1)

    rates.to_csv(OUT / "state_rates.csv", index=False, float_format="%.4f")
    sc[["state", "state_name", "viii", "as_of", "procedural_rate", "extra_procedural_per_year"]].to_csv(
        OUT / "six_month_scenario.csv", index=False, float_format="%.4f")
    final[["state", "period", "source_row", "due", "noncomparable", "gap_total", "gap_renewed",
           "gap_disenrolled", "fail_any"]].to_csv(OUT / "identity_checks.csv", index=False, float_format="%.5f")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    json.dump(summary, sys.stdout, indent=2, default=str)
    print()


if __name__ == "__main__":
    main()
