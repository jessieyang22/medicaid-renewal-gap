import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import analyze as a  # noqa: E402


def _final():
    return a.identity_checks(a.pick_final(a.load_renewals()))


def test_one_row_per_state_month():
    f = _final()
    assert not f.duplicated(["state", "period"]).any()


def test_updated_row_preferred():
    raw = a.load_renewals()
    has_u = raw[(raw["ou"] == "U") & raw["due"].notna()][["state", "period"]]
    f = _final().merge(has_u, on=["state", "period"])
    assert (f["source_row"] == "U").all()


def test_identities_mostly_hold():
    f = _final()
    assert f["fail_any"].mean() < 0.01


def test_rates_bounded_and_ranked_count():
    f = _final()
    win = f[(f["period"] >= a.WINDOW[0]) & (f["period"] <= a.WINDOW[1])]
    r = a.state_rates(win)
    for c in ["procedural_rate", "ineligible_rate", "ex_parte_rate"]:
        assert r[c].between(0, 1).all()
    assert (r["procedural_rate"] + r["ineligible_rate"] <= 1 + 1e-9).all()
    assert r["ranked"].sum() >= 45
