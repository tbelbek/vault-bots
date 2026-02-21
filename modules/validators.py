"""
Pydantic models for order data validation.
"""

from typing import Optional

from pydantic import BaseModel, field_validator


class OrderData(BaseModel):
    token_id: str
    maker: str
    side: str
    price: float
    size: float
    timestamp: Optional[int] = None

    @field_validator("price")
    @classmethod
    def price_valid(cls, v: float) -> float:
        if v <= 0 or v > 1:
            raise ValueError("Price must be in (0, 1]")
        return v

    @field_validator("size")
    @classmethod
    def size_valid(cls, v: float) -> float:
        if v < 5:
            raise ValueError("Size must be >= 5 (Polymarket minimum)")
        return v

    @field_validator("side")
    @classmethod
    def side_valid(cls, v: str) -> str:
        if v.upper() not in ("BUY", "SELL"):
            raise ValueError("Side must be BUY or SELL")
        return v.upper()
