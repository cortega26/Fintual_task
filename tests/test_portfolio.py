import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from portfolio import (
    Allocation,
    MIN_TRADE_VALUE,
    Portfolio,
    Stock,
    TRADE_VALUE_TOLERANCE,
    TradeInstruction,
    load_price_data,
)

# --- Stock --------------------------------------------------------------------

def test_stock_market_value():
    stock = Stock(symbol="TEST", shares=10.0, last_price=12.5)
    assert stock.current_price() == 12.5
    assert stock.market_value == pytest.approx(125.0)


@pytest.mark.parametrize(
    "symbol,shares,price,error_message",
    [
        ("", 1.0, 10.0, "Stock symbol must be a non-empty string."),
        ("BAD", -1.0, 10.0, "Invalid share count -1.0 for BAD."),
        ("BAD", 1.0, 0.0, "Invalid price 0.0 for BAD."),
    ],
)
def test_stock_validation_errors(symbol, shares, price, error_message):
    with pytest.raises(ValueError, match=error_message):
        Stock(symbol=symbol, shares=shares, last_price=price)


def test_stock_nan_inputs_raise():
    with pytest.raises(ValueError, match="Share count is NaN"):
        Stock(symbol="TEST", shares=math.nan, last_price=10.0)
    with pytest.raises(ValueError, match="Price is NaN"):
        Stock(symbol="TEST", shares=1.0, last_price=math.nan)


# --- Allocation ---------------------------------------------------------------


def test_allocation_accepts_bounds():
    stock = Stock("BOUND", shares=1.0, last_price=5.0)
    Allocation(stock=stock, weight=0.0)
    Allocation(stock=stock, weight=1.0)


def test_allocation_weight_out_of_range():
    stock = Stock("BOUND", shares=1.0, last_price=5.0)
    with pytest.raises(ValueError, match="Weight has to be between 0 and 1"):
        Allocation(stock=stock, weight=1.1)
    with pytest.raises(ValueError, match="Weight has to be between 0 and 1"):
        Allocation(stock=stock, weight=-0.1)


def test_allocation_nan_weight():
    stock = Stock("BOUND", shares=1.0, last_price=5.0)
    with pytest.raises(ValueError, match="Allocation weight is NaN"):
        Allocation(stock=stock, weight=math.nan)


# --- Portfolio ----------------------------------------------------------------


def _base_portfolio():
    holdings = {
        "AAA": Stock("AAA", shares=100.0, last_price=10.0),
        "BBB": Stock("BBB", shares=50.0, last_price=10.0),
    }
    allocations = {
        "AAA": Allocation(stock=Stock("AAA", shares=0.0, last_price=10.0), weight=0.5),
        "BBB": Allocation(stock=Stock("BBB", shares=0.0, last_price=10.0), weight=0.5),
    }
    return holdings, allocations


def test_portfolio_symbol_mismatch_raises():
    holdings, allocations = _base_portfolio()
    holdings["AAA"] = Stock("ZZZ", shares=50.0, last_price=10.0)

    with pytest.raises(ValueError, match="Holding key AAA mismatches stock symbol ZZZ"):
        Portfolio(holdings=holdings, allocated=allocations)


def test_portfolio_requires_two_allocations():
    holdings, allocations = _base_portfolio()
    allocations.pop("BBB")
    with pytest.raises(ValueError, match="Provide allocations for at least two stocks"):
        Portfolio(holdings=holdings, allocated=allocations)


@pytest.mark.parametrize(
    "modifier,message",
    [
        (-0.05, "Total allocation below 100%"),
        (0.05, "Total allocation exceeds 100%"),
    ],
)
def test_portfolio_checks_total_allocation(modifier, message):
    holdings, allocations = _base_portfolio()
    allocations["AAA"] = Allocation(
        stock=Stock("AAA", shares=0.0, last_price=10.0), weight=0.5 + modifier
    )
    allocations["BBB"] = Allocation(
        stock=Stock("BBB", shares=0.0, last_price=10.0), weight=0.5
    )

    with pytest.raises(ValueError, match=message):
        Portfolio(holdings=holdings, allocated=allocations)


def test_portfolio_total_value():
    holdings, allocations = _base_portfolio()
    portfolio = Portfolio(holdings=holdings, allocated=allocations)
    assert portfolio.total_value() == pytest.approx(1500.0)


def test_rebalance_generates_buy_and_sell_trades():
    holdings, allocations = _base_portfolio()
    portfolio = Portfolio(holdings=holdings, allocated=allocations)

    trades = portfolio.rebalance()

    assert isinstance(trades["AAA"], TradeInstruction)
    assert trades["AAA"].action == "sell"
    assert trades["AAA"].shares == pytest.approx(25.0)
    assert trades["AAA"].value == pytest.approx(250.0)

    assert trades["BBB"].action == "buy"
    assert trades["BBB"].shares == pytest.approx(25.0)
    assert trades["BBB"].value == pytest.approx(250.0)


def test_rebalance_handles_extra_holding():
    holdings, allocations = _base_portfolio()
    holdings["CCC"] = Stock("CCC", shares=10.0, last_price=20.0)
    portfolio = Portfolio(holdings=holdings, allocated=allocations)

    trades = portfolio.rebalance()

    assert trades["CCC"].action == "sell"
    assert trades["CCC"].shares == pytest.approx(10.0)
    assert trades["CCC"].value == pytest.approx(200.0)


def test_rebalance_uses_allocation_price_when_missing_from_holdings():
    holdings, allocations = _base_portfolio()
    # Remove BBB holding to ensure price is taken from allocation.
    holdings.pop("BBB")
    portfolio = Portfolio(holdings=holdings, allocated=allocations)

    trades = portfolio.rebalance()

    assert trades["BBB"].action == "buy"
    assert trades["BBB"].shares == pytest.approx(50.0)
    assert trades["BBB"].value == pytest.approx(500.0)


def test_rebalance_ignores_trades_below_trade_value_tolerance():
    holdings = {
        "AAA": Stock("AAA", shares=1.0, last_price=100.0),
        "BBB": Stock("BBB", shares=1.0, last_price=100.0),
    }
    total_value = sum(stock.market_value for stock in holdings.values())
    epsilon = (TRADE_VALUE_TOLERANCE / total_value) / 2

    allocations = {
        "AAA": Allocation(stock=Stock("AAA", shares=0.0, last_price=100.0), weight=0.5 + epsilon),
        "BBB": Allocation(stock=Stock("BBB", shares=0.0, last_price=100.0), weight=0.5 - epsilon),
    }

    portfolio = Portfolio(holdings=holdings, allocated=allocations)
    trades = portfolio.rebalance()

    assert trades == {}


def test_rebalance_ignores_trades_below_min_trade_value():
    holdings = {
        "AAA": Stock("AAA", shares=1.0, last_price=100.0),
        "BBB": Stock("BBB", shares=1.0, last_price=100.0),
    }
    total_value = sum(stock.market_value for stock in holdings.values())
    epsilon = (MIN_TRADE_VALUE / total_value) / \
        2  # delta value = MIN_TRADE_VALUE / 2

    allocations = {
        "AAA": Allocation(stock=Stock("AAA", shares=0.0, last_price=100.0), weight=0.5 + epsilon),
        "BBB": Allocation(stock=Stock("BBB", shares=0.0, last_price=100.0), weight=0.5 - epsilon),
    }

    portfolio = Portfolio(holdings=holdings, allocated=allocations)
    trades = portfolio.rebalance()

    assert trades == {}


def test_rebalance_rejects_zero_total_value():
    holdings = {
        "AAA": Stock("AAA", shares=0.0, last_price=10.0),
        "BBB": Stock("BBB", shares=0.0, last_price=10.0),
    }
    allocations = {
        "AAA": Allocation(stock=Stock("AAA", shares=0.0, last_price=10.0), weight=0.5),
        "BBB": Allocation(stock=Stock("BBB", shares=0.0, last_price=10.0), weight=0.5),
    }
    portfolio = Portfolio(holdings=holdings, allocated=allocations)

    with pytest.raises(ValueError, match="Cannot rebalance an empty portfolio."):
        portfolio.rebalance()


def test_rebalance_requires_price_data_when_missing_everywhere():
    holdings, allocations = _base_portfolio()
    # Remove from holdings and provide allocation with invalid price.
    holdings.pop("BBB")
    allocations["BBB"] = Allocation(stock=Stock(
        "BBB", shares=0.0, last_price=15.0), weight=0.5)
    portfolio = Portfolio(holdings=holdings, allocated=allocations)

    # Corrupt cache so price lookup fails by removing allocation stock symbol.
    portfolio.allocated["BBB"].stock.last_price = -1.0
    with pytest.raises(ValueError, match="Invalid price for stock BBB."):
        portfolio.rebalance()


# --- load_price_data ---------------------------------------------------------


def test_load_price_data_success(tmp_path):
    price_file = tmp_path / "prices.json"
    payload = [
        {"symbol": "AAA", "last_price": 10.5},
        {"symbol": "BBB", "last_price": 20},
    ]
    price_file.write_text(json.dumps(payload), encoding="utf-8")

    prices = load_price_data(price_file)

    assert prices == {"AAA": 10.5, "BBB": 20.0}


def test_load_price_data_missing_file(tmp_path):
    missing = tmp_path / "does_not_exist.json"
    with pytest.raises(FileNotFoundError):
        load_price_data(missing)


def test_load_price_data_rejects_non_dict_entry(tmp_path):
    price_file = tmp_path / "prices.json"
    price_file.write_text(json.dumps([123]), encoding="utf-8")
    with pytest.raises(ValueError, match="Each price entry must be an object"):
        load_price_data(price_file)


def test_load_price_data_rejects_duplicate_symbol(tmp_path):
    price_file = tmp_path / "prices.json"
    payload = [
        {"symbol": "AAA", "last_price": 10.0},
        {"symbol": "AAA", "last_price": 11.0},
    ]
    price_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="Duplicate price entry for symbol AAA"):
        load_price_data(price_file)


def test_load_price_data_rejects_negative_price(tmp_path):
    price_file = tmp_path / "prices.json"
    payload = [{"symbol": "AAA", "last_price": -1.0}]
    price_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid price -1.0 for symbol AAA"):
        load_price_data(price_file)
