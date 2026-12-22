"""Explicit synthetic inputs. Public disclosure imports are deliberately blocked."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
import json

D = Decimal
ZERO = D(0)
ONE = D(1)

def decimal(value, name, minimum=None, maximum=None):
    if isinstance(value, bool):
        raise ValueError(f"{name}: numeric value required")
    try:
        number = D(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{name}: numeric value required") from None
    if not number.is_finite() or (minimum is not None and number < minimum) or (maximum is not None and number > maximum):
        raise ValueError(f"{name}: out of range")
    return number

def day(value, name, minimum=0):
    n = decimal(value, name, minimum)
    if n != n.to_integral_value():
        raise ValueError(f"{name}: whole day required")
    return int(n)

def label(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name}: nonempty text required")
    return value.strip()

@dataclass(frozen=True)
class CashAccount:
    id: str
    counterparty: str
    balance: D
    annual_yield: D

@dataclass(frozen=True)
class Position:
    id: str
    counterparty: str
    kind: str
    market_value: D
    maturity_day: int
    maturity_proceeds: D
    sale_allowed: bool
    lag: int
    haircut_bps: D
    daily_limit: D
    duration: D
    annual_yield: D
    receipt_account: str

@dataclass(frozen=True)
class Portfolio:
    claims: D
    accounts: tuple
    positions: tuple

@dataclass(frozen=True)
class Scenario:
    name: str
    redemption_fraction: D
    request_days: int
    profile: str
    deadline_days: int
    yield_shock_bps: D
    extra_haircut_bps: D
    extra_lag_days: int
    restricted_fraction: D
    release_day: int
    sale_policy: str

def parse_portfolio(raw):
    if raw.get("provenance") != "synthetic" or raw.get("currency") != "USD":
        raise ValueError("Only explicit synthetic USD portfolios are simulation-ready")
    accounts = tuple(CashAccount(label(a["id"],"account ID"),label(a["counterparty"],"counterparty"),
        decimal(a["balance_usd"],"cash balance",0),decimal(a["annual_yield"],"annual yield"))
        for a in raw["cash_accounts"])
    if not accounts:
        raise ValueError("At least one cash account required")
    account_ids = {a.id for a in accounts}
    positions = []
    for p in raw["positions"]:
        kind = p["type"]
        if kind not in {"treasury","reverse_repo"}:
            raise ValueError("Unsupported position type")
        sale = p["sale_allowed"]
        if type(sale) is not bool:
            raise ValueError("sale_allowed must be boolean")
        pos = Position(label(p["id"],"position ID"),label(p["counterparty"],"counterparty"),kind,
            decimal(p["market_value_usd"],"market value",0),day(p["maturity_day"],"maturity day",1),
            decimal(p["maturity_proceeds_usd"],"maturity proceeds",0),sale,
            day(p["settlement_lag_days"],"settlement lag"),decimal(p["haircut_bps"],"haircut",0,9999.999),
            decimal(p["daily_sale_limit_usd"],"daily limit",0),decimal(p["modified_duration"],"duration",0),
            decimal(p["annual_yield"],"annual yield"),label(p["receipt_account"],"receipt account"))
        if pos.receipt_account not in account_ids:
            raise ValueError("Unknown receipt account")
        if (not sale and pos.daily_limit != 0) or (kind == "reverse_repo" and sale):
            raise ValueError("Non-saleable positions must have zero sale limit; repo sale is unsupported")
        if pos.market_value == 0 and pos.maturity_proceeds != 0:
            raise ValueError("Zero-value position cannot imply positive proceeds")
        if kind == "reverse_repo" and pos.duration != 0:
            raise ValueError("Repo market shock is not supported")
        positions.append(pos)
    ids = [a.id for a in accounts]+[p.id for p in positions]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate account or position ID")
    return Portfolio(decimal(raw["outstanding_claims_usd"],"opening claims",0),accounts,tuple(positions))

def parse_scenario(name, raw):
    s = Scenario(label(name,"scenario"),decimal(raw["redemption_fraction"],"redemption fraction",0,1),
        day(raw["request_days"],"request days",1),raw["profile"],day(raw["deadline_days"],"deadline"),
        decimal(raw["yield_shock_bps"],"yield shock"),decimal(raw["extra_haircut_bps"],"extra haircut",0,9999.999),
        day(raw["extra_lag_days"],"extra lag"),decimal(raw["restricted_fraction"],"restricted fraction",0,1),
        day(raw["release_day"],"release day"),raw["sale_policy"])
    if s.profile not in {"Uniform","Front-loaded"} or s.sale_policy not in {"Cash-first","No sale"}:
        raise ValueError("Unknown request profile or sale policy")
    if (s.restricted_fraction > 0) != (s.release_day > 0):
        raise ValueError("Cash restriction requires a positive release day, and vice versa")
    return s

def load_portfolio(path):
    return parse_portfolio(json.loads(Path(path).read_text(encoding="utf-8"),parse_float=D))

def load_scenarios(path):
    return {name:parse_scenario(name,raw) for name,raw in json.loads(Path(path).read_text(encoding="utf-8"),parse_float=D).items()}
