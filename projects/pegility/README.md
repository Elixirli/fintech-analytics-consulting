# Pegility

**Stablecoin Reserve & Liquidity Risk Management Platform**

*Stability is more than a 1:1 ratio.*

## Current status — December 2026

- Public reserve data: dated USDC snapshot (April 30, 2026), reconciled to disclosed totals; not simulation-ready.
- Excel: working reserve and redemption prototype with six illustrative scenarios.
- Python: deterministic daily simulation and accounting checks, with 16 unit tests across baseline validation and scenario simulation.
- Next: reverse stress testing and reserve allocation / liquidity–yield analysis, followed by a web interface. Secondary-market monitoring remains a proposed extension.

[Quick start](START_HERE.md) · [Simulation engine](docs/simulation_engine.md) · [Data dictionary](docs/data_dictionary.md)

## 1. Overview

Pegility is an independent risk management platform under development for USD-backed payment stablecoin issuers and their treasury and risk teams. It is designed to assess reserve adequacy, simulate redemption cash flows, evaluate asset monetization capacity and identify liquidity and reserve coverage breaches under normal and stressed conditions.

The objective is to turn reserve positions and operating assumptions into actionable, explainable risk diagnostics that support treasury planning, scenario reviews and management reporting. It is not a public stablecoin rating service or a market-price prediction tool.

## 2. Business needs and proposed capabilities

| Business need | Platform capability | Decision supported |
|---|---|---|
| Understand current reserve resilience | Reserve composition, coverage and liquidity ladder | Identify concentrated or inaccessible funding sources |
| Prepare for accelerated redemptions | Dynamic redemption cash-flow simulation | Estimate cash buffers and funding gaps |
| Assess access to reserve assets | Monetization waterfall, sale limits and settlement calendars | Plan which assets to monetize and when |
| Evaluate market shocks | Interest-rate repricing and execution haircuts | Estimate reserve losses and remaining coverage |
| Evaluate operational disruptions | Bank access restrictions and delayed settlement | Test contingency arrangements |
| Identify risk limits | Reverse stress testing and scenario comparison | Evaluate conditional redemption capacity and risk limits |
| Communicate risk | Reproducible scenario report with assumptions and daily results | Support internal review and escalation |

Primary intended users: issuer treasury managers, liquidity risk analysts and reserve management teams, especially emerging issuers that need a configurable analytical workflow. These needs are product hypotheses to validate through conversations with practitioners; no customer adoption is claimed.

## 3. Regulatory and methodological foundations

### GENIUS Act and OCC implementation

The GENIUS Act (Public Law 119-27, enacted July 18, 2025), particularly section 4, provides the statutory basis for eligible reserve backing, redemption policies, reserve disclosure and risk management. The OCC implementing final rule, published October 23, 2026, is scheduled to become effective January 18, 2027. Its application depends on issuer type and supervisory jurisdiction.

| Regulatory reference | Planned analytical support |
|---|---|
| GENIUS Act §4(a)(1)(A): at least one-to-one backing with qualifying reserves | Reserve reconciliation, coverage ratio and separate eligibility review flags |
| §4(a)(1)(B)–(C): redemption policy and reserve disclosure | Configurable redemption deadlines, dated reserve inputs and source records |
| OCC 12 CFR §15.11: reserve requirements | Reserve composition, accessibility and maturity diagnostics |
| OCC §15.13(a)(8): liquidity and concentration risk | Liquidity ladder and counterparty concentration where data permit |
| OCC §15.13(a)(9)(i): redemption scenario analysis | Baseline and stressed redemption simulations |
| OCC §15.13(a)(9)(ii): access and monetization | Market access, financing assumptions, haircuts and operational constraints |
| OCC §15.13(a)(9)(iii): recurring reserve stress tests including rising rates | Interest-rate scenarios, reserve coverage paths and repeatable scenario reports |

This is a selected requirements-to-capabilities map, not a complete legal checklist. Financing is excluded from the initial calculation engine; the MVP records this limitation and does not assume unverified funding facilities. Economic coverage is distinct from legally eligible reserve coverage. The tool cannot certify compliance, establish asset eligibility from a category name alone or demonstrate actual operational readiness. Rule versions, applicable issuer regime and waivers must be reviewed separately.

### Financial methodology

The following foundations inform implementation rather than constitute a separate academic research agenda:

- Narrow banking and asset-liability management: redeemable liabilities can require cash before reserve assets settle or mature; full backing does not ensure timely redemption.
- Liquidity and capital buffers: readily accessible funds address payment timing, while reserve surplus absorbs economic losses. BIS Working Paper 1355 informs this distinction.
- Liquidity–solvency feedback: IMF WP/26/005 motivates separate modeling of redemption pressure, mark-to-market changes and forced-sale losses. V1 uses externally specified demand rather than an uncalibrated run prediction model.
- Liquidation policies: IMF WP/26/170 motivates comparing feasible asset-sale sequences subject to market access and timing constraints.
- Operational access versus credit impairment: the 2023 USDC/SVB event motivates separating temporary restrictions on bank balances from permanent economic losses.

## 4. Product workflow

1. Load a dated reserve snapshot and outstanding claims through a structured CSV or manual input form.
2. Validate amounts, units, dates, reserve reconciliation, asset identifiers and missing fields; review assumptions before running.
3. Review the baseline reserve profile and maturity/access ladder.
4. Select a standard or custom scenario, horizon, redemption path, deadline and liquidation policy.
5. Run the deterministic daily cash-flow and valuation engine.
6. Review daily liquidity, unpaid and overdue redemptions, losses, reserve coverage and binding constraints.
7. Compare alternative cash buffers, monetization policies and access assumptions; export the scenario and results for internal review.

## 5. MVP scope and data strategy

V1 supports a single USD-denominated fiat-backed stablecoin reserve portfolio over 1–30 calendar days, with assumed calendar-day settlement lags; business-day calendars are planned. The intended input modes are:

- **Public demonstration:** synthetic examples for simulation, and dated public issuer disclosures for baseline reconciliation. The disclosed USDC snapshot cannot be simulated without additional verified operational inputs. Unobserved operating parameters are scenario assumptions, not issuer facts.
- **Issuer analysis:** user-supplied reserve positions, actual redemption obligations, operating calendars, limits and approved stress assumptions using a standardized template. Initially local execution only for confidential data; no production custody or live account integrations.

| Required input | Public demonstration | Issuer mode |
|---|---|---|
| Reserve values and outstanding claims | Issuer disclosures | Reconciled internal ledger |
| Asset maturities and duration | Fund holdings where available; estimates flagged | Instrument-level positions |
| Cash accessibility and concentration | Disclosed values or scenario ranges | Bank/custodian balances and access restrictions |
| Redemption path and deadlines | Synthetic paths and documented historical anchors | Actual queue, forecasts and contractual policy |
| Haircuts, sale capacity and settlement | Configurable assumptions | Approved execution and operating assumptions |
| Interest rates | FRED / Treasury | Approved market data or public curves |

Record source, as-of date, retrieval date, units, classification (observed, user supplied, estimated, scenario), transformation and missing-data flags. Do not double count fund shares and underlying assets or treat net supply changes as gross redemption requests. Public-source coverage and licenses have not yet been verified through ingestion. Missing critical fields block calculations or require explicit assumptions; incomplete results are labeled conditional.

## 6. Calculation engine

### 6.1 Reserve balance sheet

Track available cash `C`, restricted cash `F`, remaining marked assets `V[i]`, unsettled sale receivables `U`, outstanding claims `L`, and unpaid redemption queue `Q` (a subset of `L`).

```
A[t] = C[t] + F[t] + sum(V[i,t]) + U[t]
B[t] = A[t] - L[t]
CR[t] = A[t] / L[t]    # undefined when L[t] = 0
```

`B` is reserve surplus, not necessarily corporate equity or regulatory capital. The reserve perimeter excludes unrelated corporate assets and liabilities. V1 assumes no new issuance, operating expenses or external funding. Track eligibility separately from economic value; do not treat an unsettled receivable as qualifying regulatory reserves without a supported rule determination.

### 6.2 Asset valuation and monetization

For small yield shocks, use modified duration: `delta_P / P ≈ -D_mod * delta_y` (yield change in decimal units). Where instrument data permit, use consistent instrument-level pricing and maturity proceeds. Apply a valuation shock once to the appropriate reference value, not repeatedly to an already shocked position.

A sale of stressed market value `x` with incremental haircut `h` generates `x * (1-h)` in receivables and `x*h` in execution loss. Cash becomes available only on settlement. Distinguish a bank access freeze from impairment; release transfers restricted cash back to available cash, while impairment reduces economic value. Sale limits, asset maturities, market closures and settlement lags constrain execution.

### 6.3 Daily redemption engine

Process scheduled shocks, releases, maturities and settlements; add eligible redemption requests; execute a documented liquidation policy; pay requests using settled available cash; reconcile closing balances. Same-day sales count as cash only if explicitly modeled as settled. V1 uses FIFO queue cohorts with configurable deadlines and no foresight by default.

```
D[t] = Q[t-1] + R[t]
P[t] = min(D[t], cash_before_payment[t])
Q[t] = D[t] - P[t]
C[t] = cash_before_payment[t] - P[t]
L[t] = L[t-1] - P[t]
```

Cap new demand by unrequested outstanding claims. Only completed payments reduce claims in this model; burned but unpaid tokens remain payable. Track overdue cohorts separately from requests not yet due. A later payment does not erase a prior deadline breach.

### 6.4 Liquidation strategy comparison

The current engine supports cash-first or no-sale policies. Cash-first ranks eligible assets by settlement lag, execution haircut, maturity and ID. A constrained proportional-sale policy is proposed for later comparison. Respect inventory, settlement calendars and sale limits. Disclose whether planned maturities or future requests are known to a policy; do not claim either rule is optimal.

### 6.5 Reverse stress testing (planned)

Set daily weights `w[t]` summing to one and a cumulative demand scale `s` between zero and one: `R[t] = s * L[0] * w[t]`, subject to unrequested claims. Search scenario grids for the first tested severity producing overdue payments or economic reserve coverage below 100%, or a user-defined internal risk-limit breach. Report grid resolution, binding constraint and cases without a breach in the tested range. Use bisection only if monotonicity is established. Thresholds are conditional capacities, not failure probabilities.

### 6.6 Reserve allocation and secondary-market liquidity (planned)

Use the existing simulation engine to compare alternative reserve allocations and assumed gross annualized carry subject to scenario-specific overdue-payment and coverage constraints. The result is conditional on the tested scenarios, assumptions and available instruments, not an optimal allocation for every issuer.

A separate market-monitoring layer may track observed peg deviations, pool liquidity, imbalance and standardized trade-size slippage. Secondary-market swaps are not automatically issuer redemption requests. Market observations may motivate explicit scenario inputs; no causal conversion from DEX trading to redemption demand is assumed. The reserve engine continues to value contractual USD redemption claims at par.

## 7. Scenarios and decision outputs

Implemented scenarios: Baseline, Fast run, Gradual run, Bank restriction, Rate shock and Combined stress. Settlement delay is included in Combined stress. All shock sizes and timing are configurable and explicitly labeled.

Current outputs include daily cash and receivables, paid/unpaid/overdue claims, peak overdue funding gap, asset sales and execution losses, stressed reserve coverage and surplus, first breach day and gross opening carry. Liquidity capacity metrics and reverse-stress boundaries are planned. Show outstanding claims and assumptions beside coverage ratios. A scenario comparison should identify the binding driver and quantify how alternative assumptions or policies change the outcome, rather than produce unsupported automatic recommendations.

Illustration (synthetic USD millions): reserves 105, claims 100, available cash 15, other assets 90. A same-day request of 30 yields payment 15 and overdue claims 15 on day 1. If a repo matures for 20 on day 2, the remaining 15 can be paid and cash closes at 5. Day-1 coverage is 90/85 = 105.88%, despite a missed deadline. This is the type of operational risk the platform should expose.

## 8. Reliability and practical acceptance criteria

- Reconcile asset, liability, cash and loss movements every day within a documented numerical tolerance.
- Reproduce manually calculated cash-only, delayed settlement, freeze/release, impairment, maturity, haircut and partial payment cases; prevent negative positions, double sales and duplicate claims.
- Verify consistent output for identical versioned inputs, assumptions and engine version; retain a run manifest and exportable daily ledger.
- Block invalid units, dates, negative balances and unsupported critical inputs; visibly distinguish estimated results.
- Replay the March 2023 USDC/SVB episode as a historical mechanism check using public information and explicit assumptions, not as proof of predictive accuracy.
- Validate usability with issuer/risk practitioners: can they import a snapshot, configure a scenario, explain a breach and compare a mitigation without editing code?

## 9. Implementation plan

| Stage | Deliverable / exit condition |
|---|---|
| 1. Product and regulatory specification (initial specification complete) | Defined workflow, scope and selected regulatory mapping |
| 2. Data feasibility (initial baseline complete) | Reconciled public reserve snapshot, CSV schema and data dictionary; synthetic fallback |
| 3. Excel prototype (implemented) | Daily reserve and redemption ledger with hand-checked scenarios |
| 4. Python engine (implemented) | Deterministic calculation modules and passing accounting tests |
| 5. Reverse stress / allocation (planned) | Conditional breach thresholds and liquidity–yield comparison |
| 6. Web MVP (planned) | Import, baseline dashboard, scenario runner, comparison, reverse stress and CSV report export |
| 7. Validation and feedback (planned) | Historical replay, limitations, practitioner feedback and prioritized improvements |

Current stack: Python standard library (Decimal, unittest), CSV/JSON and Excel. Proposed interface: Streamlit and Plotly; local CSV/SQLite for early development. Public demo uses nonconfidential sample data only. Authentication, access controls, encryption, retention rules, deployment review and independent model validation are prerequisites for production use with confidential issuer data.

```
pegility/
  README.md
  docs/          # regulatory mapping, methodology, user workflow
  data/          # permitted public/synthetic inputs and provenance
  models/        # Excel validation prototype
  src/           # data validation and calculation engine
  tests/         # accounting and scenario tests
  app/           # planned web interface (not yet present)
```

Out of scope for V1: public ratings, live market monitoring, trading or custody, endogenous run prediction, automated legal compliance, financing optimization, full corporate solvency and systemwide contagion modeling.

## 10. References

**Primary regulatory sources**

- [GENIUS Act, Public Law 119-27 (2025)](https://www.govinfo.gov/content/pkg/PLAW-119publ27/html/PLAW-119publ27.htm), section 4.
- [OCC implementing final rule (October 23, 2026)](https://www.govinfo.gov/content/pkg/FR-2026-10-23/html/2026-21706.htm), particularly §§15.11 and 15.13.

**Methodology and case references**

- [BIS Working Paper 1355, Making stablecoins stable(r): can regulation help?](https://www.bis.org/publications/working-paper-1355-making-stablecoins-stabler-can-regulation-help)
- [IMF WP/26/005, From Par to Pressure](https://doi.org/10.5089/9798229036795.001)
- [IMF WP/26/170, Systemwide Stress Test at the IMF](https://www.elibrary.imf.org/view/journals/001/2026/170/article-A001-en.xml)
- [Federal Reserve, In the Shadow of Bank Runs (December 17, 2025)](https://www.federalreserve.gov/econres/notes/feds-notes/in-the-shadow-of-bank-run-lessons-from-the-silicon-valley-bank-failure-and-its-impact-on-stablecoins-20251217.html)

**Candidate data sources**: [Circle transparency](https://www.circle.com/transparency), BlackRock Circle Reserve Fund (USDXX) disclosures, [FRED](https://fred.stlouisfed.org/), [DefiLlama](https://defillama.com/stablecoins).

## 11. Limitations and independence

Pegility is an early decision-support prototype, not a production-ready risk system, regulatory certification, audit opinion, investment recommendation or guarantee of redemption. Outputs depend on data completeness, operating constraints and scenario assumptions. No confidential issuer information or proprietary partner materials should be published without permission. The model specification is independently developed using public references; actual usability, calibration and commercial demand remain to be validated.
