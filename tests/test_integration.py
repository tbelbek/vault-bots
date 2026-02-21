"""
Integration-style test: inject target order, run one bot iteration, assert position added.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from modules.data_collector import PolymarketDataCollector
from modules.trading_engine import CopyTradingEngine
from modules.position_manager import PositionManager
from modules.safety import SafetyManager


@pytest.fixture
def mock_client():
    client = MagicMock()
    client.get_balance_allowance.return_value = {"balance": 500_000_000}
    client.get_tick_size.return_value = "0.01"
    client.get_neg_risk.return_value = False
    client.create_and_post_order.return_value = {"orderID": "our-order-1"}
    book = MagicMock()
    book.bids = [MagicMock(price="0.72", size="100")]
    book.asks = [MagicMock(price="0.74", size="100")]
    client.get_order_book.return_value = book
    return client


def test_copy_workflow_creates_position_and_tracks(mock_client, config):
    collector = PolymarketDataCollector(mock_client)
    from types import SimpleNamespace
    cfg = SimpleNamespace(
        MAX_SHARES=5,
        MAX_LOSS_PER_DAY=100.0,
        MAX_TRADES_PER_DAY=200,
    )
    engine = CopyTradingEngine(mock_client, cfg, collector)
    position_manager = PositionManager(mock_client, cfg, collector)
    safety = SafetyManager(mock_client, cfg)
    target_order = {
        "id": "target-order-1",
        "token_id": "token123",
        "maker": "0xtarget",
        "side": "BUY",
        "price": 0.72,
        "size": 15,
    }
    safe, _ = safety.can_trade(50.0)
    assert safe is True
    success = engine.copy_order(target_order)
    assert success is True
    assert len(engine.open_positions) == 1
    pos_id = list(engine.open_positions.keys())[0]
    position_manager.add_position(engine.open_positions[pos_id])
    assert len(position_manager.positions) == 1
    position_manager.update_market_prices()
    assert position_manager.positions[pos_id].get("current_price") is not None
