"""Deterministic multi-position cash-flow stress engine; no third-party dependencies."""
import argparse
import json
from decimal import Decimal, localcontext
from pathlib import Path

try:  # both python -m src.simulation and python src/simulation.py
    from .simulation_inputs import D, ZERO, ONE, load_portfolio, load_scenarios
except ImportError:
    from simulation_inputs import D, ZERO, ONE, load_portfolio, load_scenarios

ROOT = Path(__file__).resolve().parents[1]
CENT = D("0.01")
EPS = D("0.0000000001")

def total(items):
    return sum(items, ZERO)

def require_close(a, b, name):
    if abs(a-b) > EPS:
        raise ArithmeticError(f"{name} failed: {a} != {b}")

def simulate(portfolio, scenario, horizon=30):
    """Return daily snapshots, per-event ledger and scenario summary.
    Financial calculations use high precision Decimal; report rounding is separate.
    """
    if type(horizon) is not int or horizon < scenario.request_days:
        raise ValueError("Horizon must cover all request days")
    with localcontext() as ctx:
        ctx.prec = 40
        return _simulate(portfolio, scenario, horizon)

def _simulate(p, s, horizon):
    assets = sorted(p.positions,key=lambda x:x.id)
    accounts = sorted(p.accounts,key=lambda x:x.id)
    available = {a.id:a.balance*(ONE-s.restricted_fraction) for a in accounts}
    restricted = {a.id:a.balance*s.restricted_fraction for a in accounts}
    values = {a.id:a.market_value for a in assets}
    fraction = {a.id:ONE if a.market_value else ZERO for a in assets}
    shock = {a.id:ONE-a.duration*s.yield_shock_bps/D(10000) for a in assets}
    haircut = {a.id:(a.haircut_bps+s.extra_haircut_bps)/D(10000) for a in assets}
    if any(shock[a.id]<=0 for a in assets) or any(haircut[a.id]>=1 for a in assets if a.sale_allowed):
        raise ValueError("Price shock or execution haircut makes sale valuation invalid")
    pending = []  # (settlement day, destination account, value, position id)
    queue = []    # [request day, due day, remaining principal], FIFO
    requests = paid = ZERO
    claims = p.claims
    historic = False
    rows, events = [], []
    def emit(day, kind, ident, amount, **fields):
        events.append(dict(day=day,event=kind,id=ident,amount_usd=amount,**fields))
    def snapshot(day, **flows):
        cash = total(available.values())
        rest = total(restricted.values())
        repo = total(values[a.id] for a in assets if a.kind=="reverse_repo")
        bill = total(values[a.id] for a in assets if a.kind=="treasury")
        receivable = total(v for _,_,v,_ in pending)
        reserve = cash+rest+repo+bill+receivable
        unpaid = total(q[2] for q in queue)
        overdue = total(q[2] for q in queue if q[1]<=day)
        return dict(day=day,available_cash_usd=cash,restricted_cash_usd=rest,repo_value_usd=repo,
            treasury_value_usd=bill,unsettled_receivables_usd=receivable,outstanding_claims_usd=claims,
            unpaid_queue_usd=unpaid,reserve_assets_usd=reserve,coverage_ratio=reserve/claims if claims else None,
            reserve_surplus_usd=reserve-claims,cumulative_requests_usd=requests,cumulative_payments_usd=paid,
            overdue_usd=overdue,historic_breach=historic,**flows)
    rows.append(snapshot(0,new_requests_usd=ZERO,redemptions_paid_usd=ZERO,execution_loss_usd=ZERO,
        mark_to_market_usd=ZERO,maturity_adjustment_usd=ZERO))
    opening_reserve = rows[0]["reserve_assets_usd"]
    opening_income = total(a.balance*a.annual_yield for a in accounts)+total(a.market_value*a.annual_yield for a in assets)
    target = p.claims*s.redemption_fraction
    weight_total = D(s.request_days if s.profile=="Uniform" else s.request_days*(s.request_days+1)//2)
    # Earliest settlement, then lower haircut, then nearest maturity, then ID; fixed policy, not optimization.
    sale_order = sorted((a for a in assets if a.sale_allowed),
        key=lambda a:(a.lag+s.extra_lag_days,haircut[a.id],a.maturity_day,a.id))
    for day in range(1,horizon+1):
        mark = maturity_adj = loss = ZERO
        if day == 1:
            for a in assets:
                change = values[a.id]*(shock[a.id]-ONE)
                values[a.id] += change
                mark += change
                if change:
                    emit(day,"market_shock",a.id,change)
        for a in assets:
            if a.maturity_day == day:
                receipt = a.maturity_proceeds*fraction[a.id]
                maturity_adj += receipt-values[a.id]
                available[a.receipt_account] += receipt
                values[a.id] = fraction[a.id] = ZERO
                if receipt:
                    emit(day,"maturity_receipt",a.id,receipt,account=a.receipt_account)
        if day == s.release_day:
            for a in accounts:
                amount=restricted[a.id]
                available[a.id] += amount
                restricted[a.id] = ZERO
                if amount: emit(day,"restriction_release",a.id,amount)
        later=[]
        for due,account,amount,ident in pending:
            if due == day:
                available[account] += amount
                emit(day,"sale_settlement",ident,amount,account=account)
            else:
                later.append((due,account,amount,ident))
        pending = later
        new = ZERO
        if day <= s.request_days:
            weight = ONE if s.profile=="Uniform" else D(s.request_days-day+1)
            scheduled = target-requests if day==s.request_days else target*weight/weight_total
            new = max(ZERO,min(scheduled,claims-total(q[2] for q in queue)))
            if new:
                queue.append([day,day+s.deadline_days,new])
                requests += new
                emit(day,"redemption_request","claims",new,due_day=day+s.deadline_days)
        if s.sale_policy == "Cash-first":
            for a in sale_order:
                gap = max(ZERO,total(q[2] for q in queue)-total(available.values())-total(t[2] for t in pending))
                if gap <= EPS: break
                old = values[a.id]
                sold = min(old,a.daily_limit,gap/(ONE-haircut[a.id]))
                if sold <= EPS: continue
                cost = sold*haircut[a.id]
                proceeds = sold-cost
                loss += cost
                fraction[a.id] *= ONE-sold/old
                values[a.id] -= sold
                due = day+a.lag+s.extra_lag_days
                emit(day,"sale_execution",a.id,sold,proceeds_usd=proceeds,execution_loss_usd=cost,settlement_day=due)
                if due==day:
                    available[a.receipt_account] += proceeds
                    emit(day,"sale_settlement",a.id,proceeds,account=a.receipt_account)
                else:
                    pending.append((due,a.receipt_account,proceeds,a.id))
        payment = ZERO
        for q in queue:
            for a in accounts:
                amount = min(q[2],available[a.id])
                if amount:
                    q[2] -= amount
                    available[a.id] -= amount
                    payment += amount
                    emit(day,"redemption_payment",a.id,amount,request_day=q[0],due_day=q[1])
                if q[2]<=EPS: break
        queue = [q for q in queue if q[2]>EPS]
        paid += payment
        claims -= payment
        if abs(claims)<=EPS: claims=ZERO
        overdue = total(q[2] for q in queue if q[1]<=day)
        historic = historic or overdue>CENT  # mirrors Excel >$0.01 threshold
        row = snapshot(day,new_requests_usd=new,redemptions_paid_usd=payment,
            execution_loss_usd=loss,mark_to_market_usd=mark,maturity_adjustment_usd=maturity_adj)
        require_close(row["reserve_assets_usd"],rows[-1]["reserve_assets_usd"]+mark+maturity_adj-loss-payment,"reserve roll-forward")
        require_close(claims,p.claims-paid,"claims roll-forward")
        require_close(row["unpaid_queue_usd"],requests-paid,"queue roll-forward")
        if min([claims,*available.values(),*restricted.values(),*values.values(),*fraction.values()])<-EPS:
            raise ArithmeticError("Negative closing position")
        rows.append(row)
    coverages=[r["coverage_ratio"] for r in rows if r["coverage_ratio"] is not None]
    return {"scenario":s.name,"horizon_days":horizon,"ledger":events,"daily":rows,"summary":{
        "opening_reserve_usd":opening_reserve,"opening_claims_usd":p.claims,
        "annualized_gross_income_usd":opening_income,"annualized_yield":opening_income/opening_reserve if opening_reserve else None,
        "peak_overdue_usd":max(r["overdue_usd"] for r in rows),
        "peak_unpaid_usd":max(r["unpaid_queue_usd"] for r in rows),
        "first_breach_day":next((r["day"] for r in rows if r["historic_breach"]),None),
        "historic_breach":historic,"end_unpaid_usd":rows[-1]["unpaid_queue_usd"],"end_overdue_usd":rows[-1]["overdue_usd"],
        "end_unsettled_receivables_usd":rows[-1]["unsettled_receivables_usd"],
        "min_coverage_ratio":min(coverages) if coverages else None,
        "minimum_reserve_surplus_usd":min(r["reserve_surplus_usd"] for r in rows),
        "minimum_closing_cash_usd":min(r["available_cash_usd"] for r in rows[1:]),
        "execution_loss_usd":total(r["execution_loss_usd"] for r in rows),
        "total_requested_usd":requests,"total_paid_usd":paid}}

def json_ready(value, key=""):
    if isinstance(value, Decimal):
        if key.endswith("_usd"):
            return format(value, ".2f")
        return format(value, ".6f")

    if isinstance(value, dict):
        return {
            k: json_ready(v, k)
            for k, v in value.items()
        }

    if isinstance(value, list):
        return [json_ready(v, key) for v in value]

    return value

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portfolio",type=Path,default=ROOT/"data/synthetic/simulation_portfolio.json")
    parser.add_argument("--scenarios",type=Path,default=ROOT/"data/synthetic/simulation_scenarios.json")
    parser.add_argument("--scenario",default="Fast run",help="Exact scenario name or all")
    parser.add_argument("--horizon",type=int,default=30)
    parser.add_argument("--output",type=Path,help="Optional JSON file with daily snapshots and event ledger")
    args=parser.parse_args()
    p=load_portfolio(args.portfolio)
    scenarios=load_scenarios(args.scenarios)
    if args.scenario!="all" and args.scenario not in scenarios:
        parser.error("Unknown scenario: "+args.scenario)
    selected=scenarios.values() if args.scenario=="all" else [scenarios[args.scenario]]
    results=[simulate(p,s,args.horizon) for s in selected]
    print(json.dumps(json_ready({r["scenario"]: r["summary"] for r in results}),indent=2))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(json_ready(results), indent=2),
            encoding="utf-8"
        )

if __name__=="__main__":
    main()
