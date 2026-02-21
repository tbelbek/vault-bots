"""
Tests for order data validators.
"""

import pytest
from pydantic import ValidationError

from modules.validators import OrderData


@pytest.mark.parametrize("side", ["BUY", "SELL", "buy", "sell"])
def test_valid_order_accepted(side):
    order = OrderData(
        token_id="abc123",
        maker="0xabc",
        side=side,
        price=0.65,
        size=10.0,
    )
    assert order.price == 0.65
    assert order.size == 10.0
    assert order.side in ("BUY", "SELL")


def test_invalid_price_above_one_raises():
    with pytest.raises(ValidationError):
        OrderData(
            token_id="abc",
            maker="0x",
            side="BUY",
            price=1.5,
            size=10,
        )


def test_invalid_price_zero_raises():
    with pytest.raises(ValidationError):
        OrderData(
            token_id="abc",
            maker="0x",
            side="BUY",
            price=0,
            size=10,
        )


def test_invalid_size_below_minimum_raises():
    with pytest.raises(ValidationError):
        OrderData(
            token_id="abc",
            maker="0x",
            side="BUY",
            price=0.5,
            size=4,
        )


def test_invalid_side_raises():
    with pytest.raises(ValidationError):
        OrderData(
            token_id="abc",
            maker="0x",
            side="INVALID",
            price=0.5,
            size=10,
        )
