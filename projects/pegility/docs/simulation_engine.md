# Pegility Stage 4: deterministic scenario simulation

## Install and run
Run the following commands from the Pegility directory. Python 3.9+ standard library; no package installs.

```powershell
python -m unittest discover -s tests -v
python -m src.simulation --scenario "Fast run"
python -m src.simulation --scenario all --output results/stress_results.json
```

The optional JSON output includes daily snapshots, an event ledger and scenario summary. The engine uses Decimal internally; JSON USD values are formatted to two decimal places and other Decimal values to six places, as strings. Ratios are decimals, not percentages. Formatting does not change the internal calculation precision. No execution timestamps or real operational activity are asserted by these hypothetical cases. The output can be regenerated; keep generated results outside source control unless intentionally publishing a documented example.

## Inputs

- `data/synthetic/simulation_portfolio.json`: independent issuer-level USD cash accounts and directly modeled synthetic reserve positions. Every account/position has an ID and counterparty; every position names its destination account. Market value and contractual maturity proceeds are separate fields. Each asset specifies annualized yield, sale permissions and limits, settlement delay, haircut and duration. No default values for unknown critical inputs. Do not use disclosed fund holdings as direct issuer assets.
- `data/synthetic/simulation_scenarios.json`: six illustrative cases matching the Excel prototype. Shock is applied once on Day 1. Front-loaded weights are proportional to remaining request days; uniform weights are equal. Cash restriction is applied uniformly to opening balances across all accounts, until the release day. New cleared inflows remain accessible.
- `data/synthetic/excel_fast_run_benchmark.json`: cached 31-day Fast run values extracted from the validated Excel workbook (Library revision 4). Unit tests compare 14 daily measures and all six scenario summaries; this is a reproducibility benchmark, not market validation.

## Daily event ordering

Day 0 is opening state. Each subsequent calendar day:
1. Apply the initial duration-based price shock on Day 1 only.
2. Receive contractual maturity proceeds, prorated by remaining quantity; remove the matured position.
3. Release opening restricted cash and settle previously executed sales due today.
4. Submit redemption requests with specified due dates, subject to remaining unrequested claims.
5. If cash-first, sell eligible assets against the unpaid queue less usable cash and pending sale proceeds. Sell in deterministic order: shortest effective settlement lag, lowest execution haircut, earliest maturity, then ID; each position has its own daily cap. Cash received immediately only for same-day settlement.
6. Pay FIFO from available accounts in ID order; remove paid claims. Record closing overdue amounts and preserve prior breaches (threshold greater than $0.01, matching Excel).
7. Validate reserve roll-forward, claims roll-forward, queue roll-forward and nonnegative balances.

Reserve value includes available cash, restricted cash, remaining repo and Treasury marks and unsettled sale receivables. Unsettled sale proceeds are not cash. Redemptions reduce both reserves and claims by the payment amount. Maturity replaces the carrying value with proceeds; differences enter the economic reserve reconciliation. Liquidation haircut reduces reserve value at execution, not again at settlement.

Annualized gross carry is the opening balance of each asset multiplied by its assumed rate. It is not cash received in the simulation, realized profit or a forecast of reinvestment.

## Current limitations

The engine accepts only explicitly synthetic USD portfolios and has zero opening unpaid queue and unsettled receivables by design. Multiple accounts and counterparties are tracked but counterparty-specific impairment and freeze policies, legal eligibility, bank cutoffs, weekends, collateral and MMF share redemption are not modeled. No funding, issuance, reinvestment, fees, or interest accrual is added. The cash-first sale policy is reactive, not optimal or forward-looking; it offsets all pending proceeds even if they settle after a deadline. Future due obligations beyond the horizon may remain outstanding: no observed breach is not a safety or compliance guarantee. External data are not promoted to simulation-ready by this module.

The next milestone is reverse stress testing with explicitly specified policy and scenarios. Reserve allocation optimization comes afterward and reuses this engine rather than reproducing its logic. A distinct market monitoring layer for peg and secondary-market liquidity is also proposed; it does not treat secondary-market trades as issuer redemptions.
