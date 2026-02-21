"""
Tests for CopyTradingEngine validation and copy_order path.
"""

from unittest.mock import MagicMock

import pytest

from modules.trading_engine import CopyTradingEngine


@pytest.fixture
def engine(mock_client, config):
    return CopyTradingEngine(mock_client, config)


def test_validate_order_accepts_valid(engine):
    order = {
        "token_id": "t1",
        "side": "BUY",
        "price": 0.65,
        "size": 10,
    }
    assert engine.validate_order(order) is True


def test_validate_order_rejects_missing_field(engine):
    order = {"token_id": "t1", "side": "BUY", "price": 0.65}
    assert engine.validate_order(order) is False


def test_validate_order_rejects_invalid_price(engine):
    order = {"token_id": "t1", "side": "BUY", "price": 1.5, "size": 10}
    assert engine.validate_order(order) is False


def test_validate_order_rejects_invalid_side(engine):
    order = {"token_id": "t1", "side": "INVALID", "price": 0.5, "size": 10}
    assert engine.validate_order(order) is False


def test_copy_order_places_order_when_balance_sufficient(engine, mock_client):
    mock_client.create_and_post_order.return_value = {"orderID": "my-order-123"}
    target = {
        "id": "target-1",
        "token_id": "t1",
        "maker": "0xabc",
        "side": "BUY",
        "price": 0.70,
        "size": 20,
    }
    result = engine.copy_order(target)
    assert result is True
    assert "my-order-123" in engine.open_positions
    assert engine.total_trades == 1
    call_args = mock_client.create_and_post_order.call_args
    assert call_args[0][0].token_id == "t1"
    assert call_args[0][0].side == "BUY"


def test_copy_order_blocks_when_balance_insufficient(engine, mock_client, config):
    config.MAX_SHARES = 5
    mock_client.get_balance_allowance.return_value = {"balance": 1_000_000}
    target = {
        "id": "target-1",
        "token_id": "t1",
        "maker": "0x",
        "side": "BUY",
        "price": 0.5,
        "size": 10,
    }
    result = engine.copy_order(target)
    assert result is False
    mock_client.create_and_post_order.assert_not_called()
