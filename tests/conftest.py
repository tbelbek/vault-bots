"""
Shared fixtures for copy trading tests.
"""

import pytest
from types import SimpleNamespace
from unittest.mock import MagicMock


@pytest.fixture
def config():
    return SimpleNamespace(
        MAX_SHARES=5,
        MIN_PROFIT_PER_SHARE=0.10,
        MAX_POSITION_HOLD_TIME=120,
        LOSS_CUTOFF=0.95,
        MAX_LOSS_PER_DAY=100.0,
        MAX_TRADES_PER_DAY=200,
    )


@pytest.fixture
def mock_client():
    client = MagicMock()
    book = MagicMock()
    book.bids = [MagicMock(price="0.70", size="100")]
    book.asks = [MagicMock(price="0.72", size="100")]
    client.get_order_book.return_value = book
    balance_data = {"balance": 500_000_000}
    client.get_balance_allowance.return_value = balance_data
    client.get_tick_size.return_value = "0.01"
    client.get_neg_risk.return_value = False
    return client
