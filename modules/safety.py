"""
Pre-trade checks: balance, daily loss/trade limits, API health.
"""

import logging
from datetime import date
from typing import Any, Dict, Tuple

from py_clob_client.clob_types import BalanceAllowanceParams, AssetType

logger = logging.getLogger(__name__)


class SafetyManager:
    def __init__(self, client: Any, config: Any):
        self.client = client
        self.config = config
        self.daily_pnl = 0.0
        self.trades_today = 0
        self._last_date: date = date.today()

    def get_balance(self) -> float:
        try:
            params = BalanceAllowanceParams(asset_type=AssetType.COLLATERAL)
            balance_data = self.client.get_balance_allowance(params)
            balance_raw = float(balance_data.get("balance", 0))
            return balance_raw / 1_000_000
        except Exception as e:
            logger.error("Failed to get balance: %s", e)
            return 0.0

    def is_api_healthy(self) -> bool:
        try:
            params = BalanceAllowanceParams(asset_type=AssetType.COLLATERAL)
            self.client.get_balance_allowance(params)
            return True
        except Exception:
            return False

    def _reset_daily_if_new_day(self) -> None:
        today = date.today()
        if today != self._last_date:
            self._last_date = today
            self.daily_pnl = 0.0
            self.trades_today = 0

    def can_trade(
        self, position_size_usd: float, current_open_exposure: float = 0.0
    ) -> Tuple[bool, str]:
        self._reset_daily_if_new_day()
        balance = self.get_balance()
        if balance < position_size_usd:
            return False, "Insufficient balance"
        max_budget = float(getattr(self.config, "MAX_TRADE_BUDGET", 40.0))
        flexibility = float(getattr(self.config, "MAX_TRADE_BUDGET_FLEXIBILITY", 3.0))
        effective_cap = max_budget + flexibility
        exposure = float(current_open_exposure)
        size_usd = float(position_size_usd)
        if exposure + size_usd > effective_cap:
            return False, "Max trade budget exceeded (%.2f + %.2f > %.2f)" % (
                exposure,
                size_usd,
                effective_cap,
            )
        max_loss = getattr(self.config, "MAX_LOSS_PER_DAY", 100.0)
        if self.daily_pnl < -max_loss:
            return False, "Daily loss limit exceeded"
        max_trades = getattr(self.config, "MAX_TRADES_PER_DAY", 200)
        if self.trades_today >= max_trades:
            return False, "Daily trade limit reached"
        if not self.is_api_healthy():
            return False, "API not responding"
        return True, "OK"

    def record_trade(self, trade_result: Dict[str, Any]) -> None:
        self.daily_pnl += trade_result.get("net_pnl", 0)
        self.trades_today += 1
