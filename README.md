# medicaid-renewal-gap

How many people lose Medicaid at renewal because of paperwork rather than because they stopped qualifying, state by state, from CMS's own eligibility processing data. Plus a rough look at what twice-a-year renewals for expansion adults could add.

## Why this exists

[Fortuna Health](https://www.fortunahealth.com) (YC S23, New York City) helps people check Medicaid eligibility, enroll, and renew, and sells that navigation through health plans and providers ([YC profile](https://www.ycombinator.com/companies/fortuna-health)). Its site also has an "HR1 Readiness" page for plans getting ready for the 2025 federal law.

The people a renewal navigator can help most are the ones dropped for procedural reasons (a form not returned, a missed deadline) while still eligible. CMS publishes how many of those there are every month for every state. This repo turns that file into clean state rates, checks the data, and asks two questions.

1. Where is procedural loss highest, and does automatic (ex parte) renewal explain the gap between states?
2. If expansion adults move to 6-month renewals, roughly how many more procedural losses does that add per year at today's state rates?

## Data

| File | Source | What it is |
|---|---|---|
| `data/raw/renewal-dataset-november-2026-release.csv` | [CMS, State Medicaid and CHIP Eligibility Processing Data](https://data.medicaid.gov/dataset/5abea2e0-3f8e-4b49-a50d-d63d5fd9103c) (modified 2026-11-30) | Monthly renewals due, renewed (ex parte or form), disenrolled (ineligible or procedural), and pending, per state, March 2023 to August 2026 |
| `data/raw/medicaid-enrollment-new-adult-group-02052026.csv` | [CMS, Medicaid Enrollment, New Adult Group](https://data.medicaid.gov/dataset/6c114b2c-cb83-559b-832f-4d8b06d6c1b9) (modified 2026-02-05) | Expansion adult (VIII group) enrollment by state, latest month June 2025 |

Both are U.S. government works published by CMS on data.medicaid.gov.

## Method

- Each state-month has an original row (O) and, three months later, an updated row (U). I keep one row per state-month, the U row when it exists, else the O row, and never add the two.
- Window is May 2025 to April 2026, the last 12 months that have U rows. That is after the 2023 to 2024 unwinding, so it reflects normal renewals.
- State-months carrying CMS footnotes that make them not comparable (terminations held, case-level counts, completion-month cohorts, and similar) are dropped. None fell in this window.
- Identity checks on every row. Due = renewed + disenrolled + pending, renewed = ex parte + form, disenrolled = ineligible + procedural, each within 1% of renewals due. Failing rows are dropped.
- A state is ranked only if it has at least 9 clean months.
- Rates use completed renewals (renewed + disenrolled) as the denominator, so a state with a big pending backlog is not made to look better.

## Results

Window May 2025 to April 2026, 50 ranked states (49 states plus DC). Idaho is left out because 5 of its 12 months fail the due identity.

**National.** 9,958,025 people were disenrolled for procedural reasons out of 65,774,361 completed renewals, a procedural rate of 15.1%. Procedural reasons were 69.7% of all disenrollments at renewal. About 7 in 10 people who lose Medicaid at renewal lose it for paperwork, not a finding that they are ineligible.

**Spread across states.** The procedural rate runs from 48.6% in Indiana to 4.3% in Connecticut, with a median state at 13.8%.

| State | Procedural rate | Ex parte rate | Procedural share of disenrolled | Procedural disenrollments |
|---|---|---|---|---|
| Indiana | 48.6% | 29.2% | 94.2% | 583,889 |
| Montana | 28.3% | 42.4% | 82.2% | 47,402 |
| Oklahoma | 28.0% | 40.4% | 71.5% | 215,401 |
| Utah | 27.9% | 38.9% | 86.0% | 99,846 |
| New Hampshire | 26.6% | 35.2% | 83.7% | 37,588 |
| New Mexico | 22.9% | 51.6% | 89.4% | 106,974 |
| Maryland | 22.3% | 53.1% | 85.2% | 269,605 |
| Missouri | 21.8% | 65.3% | 89.5% | 218,649 |
| Louisiana | 21.3% | 48.4% | 79.3% | 279,288 |
| Wyoming | 20.9% | 38.1% | 63.6% | 12,360 |
| Tennessee | 7.1% | 70.3% | 66.0% | 84,069 |
| North Carolina | 6.5% | 88.4% | 58.6% | 155,902 |
| South Carolina | 5.8% | 64.0% | 24.0% | 57,958 |
| Maine | 5.3% | 79.1% | 76.3% | 19,740 |
| Connecticut | 4.3% | 83.2% | 45.6% | 48,151 |

Full table in `results/state_rates.csv`.

**Ex parte renewal explains about a quarter of the gap.** Across the 50 ranked states, the ex parte rate and the procedural rate have a correlation of -0.50 (Spearman -0.51). Each 10 points of ex parte renewal goes with 2.2 fewer points of procedural loss. States in the top quarter for ex parte renewal lose 9.7% of completed renewals to procedure, against 17.6% in the bottom quarter. So automatic renewal matters, but it leaves most of the variation unexplained, which is the part that comes down to whether people actually return forms.

**New York.** All 12 months are clean. 792,506 New Yorkers were disenrolled for procedural reasons, a 15.8% procedural rate with a 37.0% ex parte rate. Procedure was 60.4% of New York's disenrollments, and New York ranks 17 of 50 from the top.

**Pending renewals mostly end up renewed.** Comparing each O row with its U row three months later (612 state-months), pending renewals fell from 7,540,080 to 3,078,190. Of the people who came off pending, 3,182,792 were renewed, 592,969 were found ineligible, and 701,324 were disenrolled for procedure. That is 71.3% of resolved pending cases ending in renewal, so the first monthly report understates final renewals and procedural losses both.

**Six-month renewal scenario.** The 2025 reconciliation law (P.L. 119-21) requires states to redetermine eligibility for expansion adults every 6 months, for renewals scheduled on or after December 31, 2026 ([KFF summary](https://www.kff.org/medicaid/health-provisions-in-the-2025-federal-budget-reconciliation-law/)). One extra renewal a year per expansion adult, at each state's current procedural rate, gives about 3,186,000 more procedural disenrollments a year across 40 ranked expansion states (including DC). New York's share is about 315,000. Per-state numbers are in `results/six_month_scenario.csv`.

This is a static what-if, not a forecast. It assumes expansion adults lose coverage for procedure at the same rate as everyone renewing in their state, uses June 2025 enrollment, and ignores work requirements, any change in ex parte rates, and people who come back after being dropped.

## How to run

```bash
python3.12 -m venv .venv
.venv/bin/pip install pandas numpy pytest
.venv/bin/python src/analyze.py      # writes results/
.venv/bin/python -m pytest -q        # data checks + README numbers match results
```

## Files

- `src/analyze.py` builds every number above from the two raw files.
- `results/summary.json` holds the headline numbers, `results/state_rates.csv` the state table, `results/six_month_scenario.csv` the scenario, and `results/identity_checks.csv` the per-row checks.
- `tests/test_data.py` checks row selection, identities, and rate bounds.
- `tests/test_readme_numbers.py` fails if any headline number in this README differs from `results/`.

## Limits

- These are state-reported counts. CMS footnotes some states for reporting differences, and the identity checks only catch rows that do not add up.
- "Procedural" means the state closed the case without an eligibility finding. Some of those people were in fact ineligible, and some re-enroll later. The data does not show either.
- Rates are state-level only. Nothing here is broken out by county, plan, or age.
- The ex parte correlation is across 50 states and says nothing causal on its own.
