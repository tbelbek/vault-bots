"""
Tests for PositionManager exit conditions and tracking.
"""

import time
from unittest.mock import MagicMock

import pytest

from modules.position_manager import PositionManager


@pytest.fixture
def manager(mock_client, config):
    return PositionManager(mock_client, config)


def test_add_position(manager):
    manager.add_position({
        "my_order_id": "pos1",
        "token_id": "t1",
        "entry_price": 0.70,
        "size": 10,
        "entry_time": time.time(),
    })
    assert "pos1" in manager.positions
    assert manager.positions["pos1"]["entry_price"] == 0.70


def test_check_exit_conditions_profit_target(manager, mock_client):
    manager.add_position({
        "my_order_id": "pos1",
        "token_id": "t1",
        "entry_price": 0.70,
        "size": 10,
        "entry_time": time.time(),
    })
    manager.positions["pos1"]["current_price"] = 0.82
    to_close = manager.check_exit_conditions()
    assert "pos1" in to_close


def test_check_exit_conditions_loss_cutoff(manager, config):
    config.LOSS_CUTOFF = 0.95
    manager.add_position({
        "my_order_id": "pos1",
        "token_id": "t1",
        "entry_price": 0.70,
        "size": 10,
        "entry_time": time.time(),
    })
    manager.positions["pos1"]["current_price"] = 0.65
    to_close = manager.check_exit_conditions()
    assert "pos1" in to_close


def test_check_exit_conditions_hold_time_exceeded(manager, config):
    config.MAX_POSITION_HOLD_TIME = 1
    manager.add_position({
        "my_order_id": "pos1",
        "token_id": "t1",
        "entry_price": 0.70,
        "size": 10,
        "entry_time": time.time() - 5,
    })
    manager.positions["pos1"]["current_price"] = 0.71
    to_close = manager.check_exit_conditions()
    assert "pos1" in to_close


def test_check_exit_conditions_no_exit_when_profit_small(manager):
    manager.add_position({
        "my_order_id": "pos1",
        "token_id": "t1",
        "entry_price": 0.70,
        "size": 10,
        "entry_time": time.time(),
    })
    manager.positions["pos1"]["current_price"] = 0.72
    to_close = manager.check_exit_conditions()
    assert "pos1" not in to_close
