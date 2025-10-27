"""Simple portfolio rebalancing utilities."""

import json
import math
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Literal, Optional


WEIGHT_TOLERANCE = 1e-6         # unitless proportion for allocation sums
TRADE_VALUE_TOLERANCE = 1e-6    # USD, treat as pure rounding dust
MIN_TRADE_VALUE = 1.0           # USD, skip trades below this notional

if WEIGHT_TOLERANCE <= 0:
    raise ValueError("WEIGHT_TOLERANCE must be a positive float.")
if TRADE_VALUE_TOLERANCE < 0:
    raise ValueError("TRADE_VALUE_TOLERANCE cannot be negative.")
if MIN_TRADE_VALUE < 0:
    raise ValueError("MIN_TRADE_VALUE cannot be negative.")
if TRADE_VALUE_TOLERANCE >= MIN_TRADE_VALUE:
    raise ValueError(
        "TRADE_VALUE_TOLERANCE must remain smaller than MIN_TRADE_VALUE.")


@dataclass
class Stock:
    """
    Represents a tradable stock position.

    Assumptions:
        - `symbol` uniquely identifies the stock.
        - `shares` contains the currently held quantity in units.
        - `last_price` already reflects the most recent market data.
    Inputs:
        - `symbol`: str ticker symbol.
        - `shares`: float number of shares currently held.
        - `last_price`: float representing the latest price in currency units.
    Outputs:
        - Instances that expose valuation helpers for portfolio calculations.
    """

    symbol: str
    shares: float
    last_price: float

    def __post_init__(self) -> None:
        """
        Validate incoming stock data.

        Raises:
            - ValueError: when symbol is empty.
            - ValueError: when shares is negative.
            - ValueError: when last_price is non-positive.
            - ValueError: when numeric fields contain NaN.
        """
        if not self.symbol:
            raise ValueError("Stock symbol must be a non-empty string.")
        if math.isnan(self.shares):
            raise ValueError(f"Share count is NaN for {self.symbol}.")
        if self.shares < 0:
            raise ValueError(
                f"Invalid share count {self.shares} for {self.symbol}.")
        if math.isnan(self.last_price):
            raise ValueError(f"Price is NaN for {self.symbol}.")
        if self.last_price <= 0:
            raise ValueError(
                f"Invalid price {self.last_price} for {self.symbol}.")

    def current_price(self) -> float:
        """
        Retrieve the most recent price.

        Assumptions:
            - `last_price` is up to date when called.
        Inputs:
            - none (uses the instance state populated at construction time).
        Returns:
            - float: latest price for downstream valuation.
        """
        return self.last_price

    @property
    def market_value(self) -> float:
        """
        Compute the market value of the position.

        Assumptions:
            - Price retrieved via `current_price` is valid.
        Inputs:
            - none (relies on `shares` and `current_price`).
        Returns:
            - float: shares multiplied by current price.
        """
        return self.shares * self.current_price()


@dataclass
class Allocation:
    """
    Target weight configuration for a stock.

    Assumptions:
        - `weight` is expressed as a proportion (e.g., 0.4 for 40%).
    Inputs:
        - `stock`: Stock used to source price information.
        - `weight`: float representing the desired allocation share.
    Outputs:
        - Instances that describe how a portfolio should be distributed.
    """

    stock: Stock
    weight: float  # expressed as 0-1 proportion

    def __post_init__(self) -> None:
        """
        Validate allocation parameters.

        Raises:
            - ValueError: when weight is out of the inclusive [0, 1] range.
            - ValueError: when weight is NaN.
        """
        if math.isnan(self.weight):
            raise ValueError(
                f"Allocation weight is NaN for {self.stock.symbol}.")
        if not 0 <= self.weight <= 1:
            raise ValueError(
                f"Weight has to be between 0 and 1. Got {self.weight} for {self.stock.symbol}."
            )


@dataclass(frozen=True)
class TradeInstruction:
    """
    Trade recommendation for a given symbol.

    Assumptions:
        - `action` is either "buy" or "sell".
        - `shares` represents the absolute quantity to trade.
        - `value` is the absolute notional in USD.
    Inputs:
        - `action`: trade direction.
        - `shares`: number of shares (rounded externally).
        - `value`: trade notional amount.
    """

    action: Literal["buy", "sell"]
    shares: float
    value: float  # USD


class Portfolio:
    """
    Portfolio encapsulating current holdings and target allocations.

    Assumptions:
        - Holdings dictionary keys match ticker symbols in allocations when present.
        - Prices accessed through `Stock.current_price` are accurate.
    Inputs:
        - `holdings`: Dict[str, Stock] representing current positions.
        - `allocated`: Dict[str, Allocation] representing desired weights.
    Outputs:
        - Instances capable of producing rebalance instructions.
    """

    def __init__(self, holdings: Dict[str, Stock], allocated: Dict[str, Allocation]):
        """
        Initialize the portfolio with holdings and target allocations.

        Assumptions:
            - Callers provide consistent pricing data across holdings and allocations.
        Inputs:
            - `holdings`: mapping of ticker to existing `Stock` positions.
            - `allocated`: mapping of ticker to `Allocation` targets.
        Returns:
            - None
        Raises:
            - ValueError: if allocations are invalid per `_validate_allocations`.
            - ValueError: when dictionary keys do not match the embedded symbols.
        """
        self.holdings = holdings
        self.allocated = allocated
        self._validate_symbols()
        self._validate_allocations()

    def _validate_symbols(self) -> None:
        """
        Confirm mapping keys align with the symbols in the contained objects.

        Assumptions:
            - Mapping keys are intended to match their corresponding `Stock` symbols.
        Inputs:
            - none (uses `self.holdings` and `self.allocated`).
        Returns:
            - None
        Raises:
            - ValueError: when a mapping key does not match the object's symbol.
        """
        for symbol, stock in self.holdings.items():
            if stock.symbol != symbol:
                raise ValueError(
                    f"Holding key {symbol} mismatches stock symbol {stock.symbol}."
                )
        for symbol, allocation in self.allocated.items():
            if allocation.stock.symbol != symbol:
                raise ValueError(
                    f"Allocation key {symbol} mismatches stock symbol {allocation.stock.symbol}."
                )

    def _validate_allocations(self) -> None:
        """
        Ensure provided allocation weights and counts are valid.

        Assumptions:
            - Allocations represent a complete distribution for rebalancing.
            - Allocation comparisons allow `WEIGHT_TOLERANCE` slack for float error.
        Inputs:
            - none (operates on `self.allocated`).
        Returns:
            - None
        Raises:
            - ValueError: when fewer than two allocations are supplied.
            - ValueError: when total weight deviates from exactly 100%.
        """
        if len(self.allocated) < 2:
            raise ValueError("Provide allocations for at least two stocks.")

        total_weight = sum(
            allocation.weight for allocation in self.allocated.values())
        if total_weight < 1 - WEIGHT_TOLERANCE:
            raise ValueError(
                "Total allocation below 100%. Please adjust the percentages.")
        if total_weight > 1 + WEIGHT_TOLERANCE:
            raise ValueError(
                "Total allocation exceeds 100%. Please adjust the percentages.")

    def total_value(self) -> float:
        """
        Calculate the aggregate market value of the holdings.

        Assumptions:
            - Each holding's `market_value` reflects current tradable value.
        Inputs:
            - none (derives from `self.holdings`).
        Returns:
            - float: sum of market values across all held positions.
        """
        return sum(stock.market_value for stock in self.holdings.values())

    def _stock_for_price(self, symbol: str) -> Optional[Stock]:
        """
        Retrieve a `Stock` instance usable for pricing purposes.

        Assumptions:
            - Either holdings or allocation data supply a valid `Stock`.
        Inputs:
            - `symbol`: str ticker symbol to resolve.
        Returns:
            - Stock or None when neither holdings nor allocations supply pricing.
        """
        if symbol in self.holdings:
            return self.holdings[symbol]
        if symbol in self.allocated:
            return self.allocated[symbol].stock
        return None

    def rebalance(self) -> Dict[str, TradeInstruction]:
        """
        Compute the trades needed to reach the target allocation.

        Assumptions:
            - Prices remain constant during the rebalance calculation.
            - Fractional shares can be traded; adjust as needed for real markets.
            - Trades with absolute value below `MIN_TRADE_VALUE` are ignored.
        Inputs:
            - none (operates on stored holdings and allocations).
        Returns:
            - Dict mapping ticker to `TradeInstruction` detailing action, shares,
              and absolute trade value.
        """
        trades: Dict[str, TradeInstruction] = {}

        # Cache prices and market values for holdings to avoid repeated method calls.
        holding_prices: Dict[str, float] = {}
        holding_values: Dict[str, float] = {}
        total_value = 0.0

        for symbol, stock in self.holdings.items():
            price = stock.current_price()
            if price <= 0:
                raise ValueError(f"Invalid price for stock {symbol}.")
            value = stock.shares * price
            holding_prices[symbol] = price
            holding_values[symbol] = value
            total_value += value

        if total_value == 0:
            raise ValueError("Cannot rebalance an empty portfolio.")

        allocated_symbols = set(self.allocated.keys())
        for symbol, allocation in self.allocated.items():
            price = holding_prices.get(symbol)
            if price is None:
                price_source = self._stock_for_price(symbol)
                if price_source is None:
                    raise ValueError(
                        f"No price information for stock {symbol}.")
                price = price_source.current_price()
                if price <= 0:
                    raise ValueError(f"Invalid price for stock {symbol}.")
                holding_prices[symbol] = price

            target_value = allocation.weight * total_value
            current_value = holding_values.get(symbol, 0.0)
            delta_value = target_value - current_value

            # Skip negligible trades originating from floating point noise.
            if abs(delta_value) <= TRADE_VALUE_TOLERANCE:
                continue
            if abs(delta_value) < MIN_TRADE_VALUE:
                continue

            shares_to_trade = delta_value / price
            rounded_shares = round(abs(shares_to_trade), 6)
            rounded_value = round(abs(delta_value), 2)
            if rounded_shares == 0:
                rounded_value = 0.0
            if rounded_shares == 0 and rounded_value == 0:
                continue

            trades[symbol] = TradeInstruction(
                action="buy" if shares_to_trade > 0 else "sell",
                shares=rounded_shares,
                value=rounded_value,
            )

        extra_symbols = set(self.holdings.keys()) - allocated_symbols
        for symbol in extra_symbols:
            stock = self.holdings[symbol]
            if stock.shares == 0:
                continue
            position_value = holding_values[symbol]
            if position_value < MIN_TRADE_VALUE:
                continue
            rounded_shares = round(stock.shares, 6)
            rounded_value = round(holding_values[symbol], 2)
            if rounded_shares == 0:
                rounded_value = 0.0
            if rounded_shares == 0 and rounded_value == 0:
                continue
            trades[symbol] = TradeInstruction(
                action="sell",
                shares=rounded_shares,
                value=rounded_value,
            )

        return trades


def load_price_data(path: Path | str) -> Dict[str, float]:
    """
    Load price information from a JSON file into a symbol-to-price mapping.

    Assumptions:
        - The JSON file contains an array of objects with `symbol` and `last_price`.
        - `last_price` values are positive numbers representing currency amounts.
    Inputs:
        - `path`: filesystem path (str or Path) to the JSON data source.
    Returns:
        - Dict[str, float]: mapping of ticker symbols to latest prices.
    Raises:
        - FileNotFoundError: when the provided path does not exist.
        - ValueError: when payload format is invalid or contains duplicates.
    """
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Price data file not found: {file_path}")

    raw_data = json.loads(file_path.read_text(encoding="utf-8"))
    prices: Dict[str, float] = {}
    for entry in raw_data:
        if not isinstance(entry, dict):
            raise ValueError(
                "Each price entry must be an object with symbol/last_price.")
        symbol = entry.get("symbol")
        price = entry.get("last_price")
        if not symbol:
            raise ValueError("Encountered price entry without a symbol.")
        if symbol in prices:
            raise ValueError(f"Duplicate price entry for symbol {symbol}.")
        if price is None or not isinstance(price, (int, float)):
            raise ValueError(f"Invalid price payload for symbol {symbol}.")
        if math.isnan(price) or price <= 0:
            raise ValueError(f"Invalid price {price} for symbol {symbol}.")
        prices[symbol] = float(price)
    return prices
