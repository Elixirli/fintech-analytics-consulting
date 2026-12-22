import copy
import json
import unittest
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path

from src.simulation import simulate
from src.simulation_inputs import load_portfolio, load_scenarios, parse_portfolio, parse_scenario

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data/synthetic"
PORT=load_portfolio(DATA/"simulation_portfolio.json")
SCENARIOS=load_scenarios(DATA/"simulation_scenarios.json")
RAW=json.loads((DATA/"simulation_portfolio.json").read_text())

class SimulationTests(unittest.TestCase):
    def assert_money(self, actual, expected):
        self.assertLessEqual(abs(actual-D(str(expected))),D(".01"))

    def test_excel_fast_run_daily_benchmark(self):
        expected=json.loads((DATA/"excel_fast_run_benchmark.json").read_text())["rows"]
        actual=simulate(PORT,SCENARIOS["Fast run"])["daily"]
        self.assertEqual(len(actual),31)
        for e,a in zip(expected,actual):
            for key,value in e.items():
                with self.subTest(day=e["day"],field=key):
                    if key=="coverage_ratio":
                        self.assertLessEqual(abs(a[key]-D(str(value))),D("0.0000000001"))
                    elif key in ("day","historic_breach"): self.assertEqual(a[key],value)
                    else: self.assert_money(a[key],value)

    def test_all_scenario_metrics_against_excel(self):
        expected={
            "Baseline":(0,1.05,0,None),
            "Fast run":(15000000,1.05,0,1),
            "Gradual run":(0,1.05,0,None),
            "Bank restriction":(0,1.05,0,None),
            "Rate shock":(0,1.049231654676259,0,None),
            "Combined stress":(2500000,1.05,25125.62814070351,1)}
        for name,(overdue,coverage,loss,breach) in expected.items():
            with self.subTest(scenario=name):
                z=simulate(PORT,SCENARIOS[name])["summary"]
                self.assert_money(z["peak_overdue_usd"],overdue)
                self.assert_money(z["execution_loss_usd"],loss)
                self.assertLess(abs(z["min_coverage_ratio"]-D(str(coverage))),D(".000000001"))
                self.assertEqual(z["first_breach_day"],breach)
                self.assertEqual(z["end_overdue_usd"],0)
                self.assert_money(z["annualized_gross_income_usd"],3890000)

    def test_multiple_accounts_and_maturities(self):
        raw=copy.deepcopy(RAW)
        raw["cash_accounts"][0]["balance_usd"]=5000000
        raw["cash_accounts"].append(dict(id="cash_2",counterparty="Bank B",balance_usd=10000000,annual_yield=".01"))
        repo=raw["positions"][0]
        repo["market_value_usd"]=repo["maturity_proceeds_usd"]=10000000
        raw["positions"].append(dict(repo,id="repo_2",counterparty="Dealer B",receipt_account="cash_2"))
        bill=raw["positions"][1]
        bill["market_value_usd"]=bill["maturity_proceeds_usd"]=35000000
        raw["positions"].append(dict(bill,id="bill_2",receipt_account="cash_2",counterparty="Custodian B"))
        res=simulate(parse_portfolio(raw),SCENARIOS["Fast run"])
        old=simulate(PORT,SCENARIOS["Fast run"])
        self.assertEqual(res["daily"],old["daily"])
        self.assertEqual(len([e for e in res["ledger"] if e["event"]=="maturity_receipt"]),4)
        self.assertEqual({e["id"] for e in res["ledger"] if e["event"]=="redemption_payment"},{"cash_1","cash_2"})

    def test_sale_orders_by_lag_and_no_double_sale_pending(self):
        raw=copy.deepcopy(RAW)
        raw["positions"]=[dict(raw["positions"][1],id="slow",settlement_lag_days=3,daily_sale_limit_usd=20000000,
            market_value_usd=40000000,maturity_proceeds_usd=40000000,haircut_bps=0),
            dict(raw["positions"][1],id="fast",settlement_lag_days=1,daily_sale_limit_usd=20000000,
            market_value_usd=40000000,maturity_proceeds_usd=40000000,haircut_bps=0)]
        s=replace(SCENARIOS["Fast run"],sale_policy="Cash-first")
        r=simulate(parse_portfolio(raw),s)
        sales=[e for e in r["ledger"] if e["event"]=="sale_execution"]
        self.assertEqual([(e["id"],e["amount_usd"]) for e in sales],[("fast",D(15000000))])
        self.assertEqual(r["daily"][1]["unsettled_receivables_usd"],15000000)
        self.assertEqual(r["daily"][2]["unsettled_receivables_usd"],0)
        self.assertEqual(r["daily"][2]["overdue_usd"],0)
        self.assertTrue(r["daily"][2]["historic_breach"])
        receipts=[e for e in r["ledger"] if e["event"]=="maturity_receipt" and e["id"]=="fast"]
        self.assertEqual(receipts[0]["amount_usd"],25000000)

    def test_same_day_sale_can_avoid_breach(self):
        pos=replace(PORT.positions[1],lag=0,daily_limit=D(20000000))
        p=replace(PORT,positions=(PORT.positions[0],pos))
        r=simulate(p,replace(SCENARIOS["Fast run"],sale_policy="Cash-first"))["summary"]
        self.assertFalse(r["historic_breach"])
        self.assert_money(r["total_paid_usd"],30000000)
        self.assertGreater(r["execution_loss_usd"],0)

    def test_deadline_one_day(self):
        r=simulate(PORT,replace(SCENARIOS["Fast run"],deadline_days=1))
        self.assertEqual(r["daily"][1]["unpaid_queue_usd"],15000000)
        self.assertFalse(r["summary"]["historic_breach"])

    def test_pending_beyond_horizon_is_asset_not_cash(self):
        p=replace(PORT,positions=(replace(PORT.positions[1],lag=40,daily_limit=D(20000000)),))
        r=simulate(p,replace(SCENARIOS["Fast run"],sale_policy="Cash-first"),horizon=1)
        self.assertGreater(r["summary"]["end_unsettled_receivables_usd"],0)
        self.assertEqual(r["daily"][1]["available_cash_usd"],0)
        self.assertTrue(r["summary"]["historic_breach"])

    def test_zero_claims(self):
        r=simulate(replace(PORT,claims=D(0)),SCENARIOS["Fast run"])
        self.assertIsNone(r["summary"]["min_coverage_ratio"])
        self.assertEqual(r["summary"]["total_requested_usd"],0)

    def test_full_redemption(self):
        p=replace(PORT,claims=D(15000000))
        r=simulate(p,replace(SCENARIOS["Fast run"],redemption_fraction=D(1)))
        self.assertEqual(r["daily"][1]["outstanding_claims_usd"],0)
        self.assertIsNone(r["daily"][1]["coverage_ratio"])

    def test_order_invariance_and_determinism(self):
        s=SCENARIOS["Combined stress"]
        a=simulate(PORT,s)
        self.assertEqual(a,simulate(PORT,s))
        self.assertEqual(a,simulate(replace(PORT,positions=tuple(reversed(PORT.positions))),s))

    def test_reject_bad_inputs(self):
        for key,value in [("provenance","disclosed"),("currency","EUR"),("outstanding_claims_usd",-1)]:
            raw=copy.deepcopy(RAW); raw[key]=value
            with self.assertRaises(ValueError): parse_portfolio(raw)
        raw=copy.deepcopy(RAW); raw["positions"][1]["receipt_account"]="wrong"
        with self.assertRaisesRegex(ValueError,"receipt account"): parse_portfolio(raw)
        raw=copy.deepcopy(RAW);raw["positions"].append(raw["positions"][1])
        with self.assertRaisesRegex(ValueError,"Duplicate"): parse_portfolio(raw)
        with self.assertRaises(ValueError): simulate(PORT,replace(SCENARIOS["Combined stress"],extra_haircut_bps=D(9999)))
        with self.assertRaises(ValueError): simulate(PORT,replace(SCENARIOS["Rate shock"],yield_shock_bps=D(200000)))

    def test_reallocation(self):
        p=replace(PORT,accounts=(replace(PORT.accounts[0],balance=D(30000000)),),
                  positions=(PORT.positions[0],replace(PORT.positions[1],market_value=D(55000000),maturity_proceeds=D(55000000))))
        r=simulate(p,SCENARIOS["Fast run"])["summary"]
        self.assertFalse(r["historic_breach"])
        self.assertEqual(r["annualized_gross_income_usd"],3410000)

if __name__=="__main__":
    unittest.main()
