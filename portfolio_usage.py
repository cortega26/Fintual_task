"""Example showing how to rebalance a portfolio using the provided classes."""

from pathlib import Path
from typing import Dict

from portfolio import Allocation, Portfolio, Stock, load_price_data


def build_portfolio(price_data: Dict[str, float]) -> Portfolio:
    """
    Create a sample portfolio with holdings and target allocations.

    Assumptions:
        - `price_data` supplies prices for all referenced symbols.
    Inputs:
        - `price_data`: mapping of ticker symbols to their latest price.
    Returns:
        - Portfolio instance populated with holdings and allocations.
    """
    holdings = {
        "META": Stock("META", shares=25.0, last_price=price_data["META"]),
        "AAPL": Stock("AAPL", shares=10.0, last_price=price_data["AAPL"]),
        "MSFT": Stock("MSFT", shares=8.0, last_price=price_data["MSFT"]),
    }

    allocations = {
        "META": Allocation(
            stock=Stock("META", shares=0.0, last_price=price_data["META"]), weight=0.4
        ),
        "AAPL": Allocation(
            stock=Stock("AAPL", shares=0.0, last_price=price_data["AAPL"]), weight=0.35
        ),
        "MSFT": Allocation(
            stock=Stock("MSFT", shares=0.0, last_price=price_data["MSFT"]), weight=0.25
        ),
    }

    return Portfolio(holdings=holdings, allocated=allocations)


def main() -> None:
    """
    Load synthetic price data and output a rebalance recommendation.

    Assumptions:
        - Synthetic prices reside in `data/synthetic_prices.json`.
    Inputs:
        - none (reads the file from disk).
    Returns:
        - None
    """
    data_file = Path(__file__).resolve().parent / "data" / "synthetic_prices.json"
    price_data = load_price_data(data_file)
    portfolio = build_portfolio(price_data)
    trades = portfolio.rebalance()

    print("Current portfolio value:", f"${portfolio.total_value():,.2f}")
    print("Suggested trades to reach target allocation:")
    for symbol, instruction in trades.items():
        action = instruction.action
        shares = instruction.shares
        value = instruction.value
        print(f"  {symbol}: {action} {shares:.6f} shares (${value:,.2f})")


if __name__ == "__main__":
    main()
