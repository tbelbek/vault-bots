"""
Listen for new orders from target wallets via polling.
"""

import logging
import time
from typing import Callable, Dict, List, Optional, Set

from py_clob_client.client import ClobClient

logger = logging.getLogger(__name__)


def _order_timestamp_sec(order: Dict) -> Optional[float]:
    ts = order.get("timestamp")
    if ts is None:
        return None
    try:
        t = float(ts)
        if t > 1e12:
            t = t / 1000.0
        return t
    except (TypeError, ValueError):
        return None


class OrderEventMonitor:
    def __init__(
        self,
        client: ClobClient,
        target_wallets: List[str],
        on_new_order_callback: Callable[[Dict], None],
        data_collector=None,
        poll_interval: float = 2,
        max_history: int = 10,
        max_order_age_sec: float = 15,
    ):
        self.client = client
        self.target_wallets = set(target_wallets)
        self.on_new_order = on_new_order_callback
        self._data_collector = data_collector
        self.seen_orders: Set[str] = set()
        self.pending_orders: Dict[str, Dict] = {}
        self.poll_interval = max(0.3, float(poll_interval))
        self.max_history = max(5, int(max_history))
        self.max_order_age_sec = max(1.0, float(max_order_age_sec))

    def _get_wallet_orders(self, wallet_address: str) -> List[Dict]:
        if self._data_collector:
            return self._data_collector.get_wallet_orders(
                wallet_address, limit=self.max_history
            )
        return []

    def check_wallet_orders(self, wallet_address: str) -> None:
        orders = self._get_wallet_orders(wallet_address)
        now = time.time()
        for order in orders:
            order_id = order.get("id")
            if not order_id or order_id in self.seen_orders:
                continue
            if order.get("status") != "open":
                self.seen_orders.add(order_id)
                continue
            ts_sec = _order_timestamp_sec(order)
            if ts_sec is not None and (now - ts_sec) > self.max_order_age_sec:
                self.seen_orders.add(order_id)
                logger.debug(
                    "Skip old order %s (age %.0fs > %.0fs)",
                    order_id[:20] if order_id else "-",
                    now - ts_sec,
                    self.max_order_age_sec,
                )
                continue
            logger.info(
                "New order from %s... id=%s token=%s side=%s price=%s size=%s",
                wallet_address[:10],
                order_id,
                order.get("token_id"),
                order.get("side"),
                order.get("price"),
                order.get("size"),
            )
            self.pending_orders[order_id] = order
            self.seen_orders.add(order_id)
            try:
                self.on_new_order(order)
            except Exception as e:
                logger.error("Callback error for order %s: %s", order_id, e)

    def start_listening(self) -> None:
        logger.info("Starting order monitor for %s wallets", len(self.target_wallets))
        while True:
            try:
                for wallet in self.target_wallets:
                    self.check_wallet_orders(wallet)
                time.sleep(self.poll_interval)
            except Exception as e:
                logger.error("Error in order monitoring: %s", e)
                time.sleep(5)

    def get_pending_orders(self) -> List[Dict]:
        return list(self.pending_orders.values())

    def mark_order_processed(self, order_id: str) -> None:
        if order_id in self.pending_orders:
            del self.pending_orders[order_id]
