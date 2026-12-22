# Pegility — data layer v0.1

## Public disclosures (baseline only)

Use a dated reserve snapshot, a single USD denomination, integer USD source amounts and explicit location. The CSV describes disclosed positions on a look-through basis, not legal ownership or direct operational access.

| Field | Meaning |
|---|---|
| position_id | Unique security or aggregate row identifier |
| reserve_location | Fund or other reserve accounts |
| asset_type | Treasury, overnight reverse repo, cash, or net settlement adjustment |
| maturity_date | Disclosed security maturity; blank for aggregate rows without a stated date |
| fair_value_usd | Disclosed value, signed only for settlement adjustments |
| provenance | Disclosed; never mix assumptions into this raw source table |

Metadata holds the source URL, snapshot time, report date, retrieval date, circulation, total reserves, and two reserve subtotals. The validator checks exact reconciliation. It does not attest accuracy of the original data.

## Simulation input (synthetic for now)

| Field | Meaning |
|---|---|
| outstanding_claims_usd | Initial unpaid redeemable claims |
| available_cash_usd | Opening cash actually available to pay redemptions |
| restricted_cash_usd | Economically owned, but not accessible |
| unsettled_receivables_usd | Sale proceeds not yet available |
| initial_unpaid_claims_usd | Existing queue, included in outstanding claims |
| market_value_usd | Opening asset value |
| maturity_day / maturity_proceeds_usd | Day and cash amount at contractual maturity |
| sale_allowed / daily_sale_limit_usd | Whether and how much can be monetized |
| settlement_lag_days | Assumed sale-to-cash delay; current engine uses calendar-day lags; business-day rules are planned |
| execution_haircut_bps | Incremental execution cost; 100 bps = 1% |
| modified_duration_years | Sensitivity to a yield shock |
| new_requests_usd / deadline_days | Demand submitted that day and maximum allowed payment delay |

These fields describe the initial synthetic examples and conceptual ledger. The current multi-account simulation schema is specified in [simulation_engine.md](simulation_engine.md) and implemented in src/simulation_inputs.py. Real issuer data are not yet supported. Real analysis will additionally need counterparty IDs, access constraints, business-day calendars, fund redemption cutoffs, outstanding queue cohorts, approved price and haircut models, and field-level provenance. Unknown critical values remain unknown; do not replace them with zero.

## Public data decision

Circle's April 30, 2026 report contains Treasury-level maturity and market value plus fund and other reserve subtotals. The negative fund adjustment and positive other-reserve adjustment must reconcile but cannot be mapped automatically to spendable cash. The fund is an investment vehicle; inside-fund cash and repos are not issuer bank cash. Do not add both fund shares and underlying assets. Public reported circulation is not a verified complete payable-claims ledger.

Source: Circle USDC Reserve Report, April 30, 2026, examination report issued May 28, 2026, pp. 2, 4–5. Exact source URL is recorded in the metadata. The public baseline remains blocked for stress simulation until access and timing assumptions are explicitly supplied.
