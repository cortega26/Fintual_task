"""Profiling helpers for the portfolio rebalancing module."""

from __future__ import annotations

import argparse
import cProfile
import pstats
import random
from dataclasses import dataclass
from typing import Iterable, Tuple

from portfolio import Allocation, Portfolio, Stock


@dataclass
class SyntheticUniverse:
    """Collection of holdings and allocations for profiling."""

    holdings: dict[str, Stock]
    allocations: dict[str, Allocation]


def build_universe(size: int, seed: int = 13) -> SyntheticUniverse:
    """
    Generate synthetic holdings/allocations of the requested size.

    Assumptions:
        - Prices and shares are randomly generated but deterministic for a seed.
        - All allocations target equal weights (1 / size).
    """
    if size < 2:
        raise ValueError("Universe size must be at least two to rebalance.")

    rng = random.Random(seed)
    holdings: dict[str, Stock] = {}
    allocations: dict[str, Allocation] = {}
    target_weight = 1.0 / size

    for idx in range(size):
        symbol = f"S{idx:05d}"
        price = round(20 + rng.random() * 180, 2)
        shares = round(5 + rng.random() * 95, 4)

        holdings[symbol] = Stock(symbol=symbol, shares=shares, last_price=price)
        allocations[symbol] = Allocation(
            stock=Stock(symbol=symbol, shares=0.0, last_price=price),
            weight=target_weight,
        )

    return SyntheticUniverse(holdings=holdings, allocations=allocations)


def profile_portfolio(size: int) -> Tuple[int, float]:
    """Profile a portfolio of the given size and return call count + duration."""
    universe = build_universe(size)
    portfolio = Portfolio(universe.holdings, universe.allocations)

    profiler = cProfile.Profile()
    profiler.enable()
    portfolio.rebalance()
    profiler.disable()

    stats = pstats.Stats(profiler)
    total_time = stats.total_tt

    # Display the top cumulative time hogs for quick inspection.
    print(f"\n--- Profiling {size} positions ---")
    stats.sort_stats("cumtime").print_stats(10)
    print(f"Total time: {total_time:.4f}s | Total calls: {stats.total_calls}")

    return stats.total_calls, total_time


def profile_many(sizes: Iterable[int]) -> None:
    """Profile several universe sizes sequentially."""
    for size in sizes:
        profile_portfolio(size)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Profile the portfolio.rebalance performance on synthetic data."
    )
    parser.add_argument(
        "sizes",
        nargs="*",
        type=int,
        default=[1_000, 5_000, 10_000],
        help="Universe sizes to profile (default: 1000 5000 10000)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=13,
        help="Random seed for reproducible synthetic data (default: 13).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    for size in args.sizes:
        # Ensure deterministic results per seed by rebuilding the RNG each time.
        profile_portfolio(size)


if __name__ == "__main__":
    main()
