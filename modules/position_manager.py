"""
Track open positions and close them based on exit rules.
"""

import logging
import time
from typing import Any, Dict, List, Optional

from py_clob_client.client import ClobClient
from py_clob_client.clob_types import OrderArgs, PartialCreateOrderOptions
from py_clob_client.order_builder.constants import SELL

logger = logging.getLogger(__name__)


class PositionManager:
    DROP_AFTER_CLOSE_FAILURES = 5

    def __init__(self, client: ClobClient, config: Any = None, data_collector=None):
        self.client = client
        self.config = config or type("Config", (), {})()
        self.data_collector = data_collector
        self.positions: Dict[str, Dict] = {}
        self._close_failures: Dict[str, int] = {}

    def add_position(self, position_data: Dict) -> None:
        pos_id = position_data.get("my_order_id")
        if pos_id:
            self.positions[pos_id] = dict(position_data)

    def update_market_prices(self) -> None:
        to_drop = []
        for pos_id, position in list(self.positions.items()):
            try:
                token_id = position["token_id"]
                book = self.client.get_order_book(token_id)
                if book and book.bids and len(book.bids) > 0:
                    best_bid = max(book.bids, key=lambda b: float(b.price))
                    position["current_price"] = float(best_bid.price)
                else:
                    position["current_price"] = None
                if self.data_collector:
                    end_sec = self.data_collector.get_market_end_time(token_id)
                    if end_sec is not None:
                        position["end_time_sec"] = end_sec
                        position["remaining_sec"] = end_sec - time.time()
                    else:
                        position["end_time_sec"] = None
                        position["remaining_sec"] = None
            except Exception as e:
                err_str = str(e).lower()
                if "404" in err_str or "no orderbook" in err_str or "does not exist" in err_str:
                    to_drop.append((pos_id, token_id))
                else:
                    logger.error("Failed to update price for %s: %s", pos_id, e)
                position["current_price"] = None
        for pos_id, token_id in to_drop:
            if pos_id in self.positions:
                del self.positions[pos_id]
                logger.info(
                    "Dropped position %s (token %s...): no orderbook, market likely resolved",
                    pos_id[:16],
                    (token_id or "")[:24],
                )

    def check_exit_conditions(self) -> List[str]:
        close_when_target_sells = getattr(self.config, "CLOSE_WHEN_TARGET_SELLS", True)
        exit_only_when_target_sells = getattr(self.config, "EXIT_ONLY_WHEN_TARGET_SELLS", False)
        positions_to_close = []

        wallet_orders_cache: Dict[str, List[Dict]] = {}
        if (close_when_target_sells or exit_only_when_target_sells) and self.data_collector:
            unique_wallets = {
                (p.get("target_wallet") or "").lower()
                for p in self.positions.values()
                if p.get("target_wallet")
            }
            for w in unique_wallets:
                if not w:
                    continue
                try:
                    wallet_orders_cache[w] = self.data_collector.get_wallet_orders(
                        w, limit=30
                    )
                except Exception as e:
                    logger.debug("Failed to fetch target wallet orders for %s: %s", w[:14], e)
                    wallet_orders_cache[w] = []

        for pos_id, position in self.positions.items():
            current_price = position.get("current_price")
            if current_price is None:
                continue
            entry_price = position["entry_price"]
            if entry_price <= 0:
                continue
            token_id = position.get("token_id")
            target_wallet = position.get("target_wallet")
            cache_key = (target_wallet or "").lower()

            target_status_known = False
            target_still_in = False
            if target_wallet and token_id and cache_key in wallet_orders_cache:
                token_str = str(token_id).strip()
                trades_on_token = [
                    t
                    for t in wallet_orders_cache[cache_key]
                    if str(t.get("token_id") or "").strip() == token_str
                ]
                if trades_on_token:
                    target_status_known = True
                    latest_side = str(trades_on_token[0].get("side", "")).upper()
                    logger.debug(
                        "Target sell check pos=%s wallet=%s token=%s trades=%s latest_side=%s",
                        pos_id[:12],
                        cache_key[:14],
                        token_str[:20] if token_str else "-",
                        len(trades_on_token),
                        latest_side,
                    )
                    if latest_side == "SELL":
                        if close_when_target_sells or exit_only_when_target_sells:
                            positions_to_close.append(pos_id)
                            logger.info(
                                "Close %s: target sold (exit at %.4f)",
                                pos_id[:16],
                                current_price,
                            )
                            continue
                    elif latest_side == "BUY":
                        target_still_in = True
                else:
                    logger.debug(
                        "Target sell check pos=%s wallet=%s token=%s: no trades in last 30 for this token",
                        pos_id[:12],
                        cache_key[:14],
                        (str(token_id) or "")[:20],
                    )

            if pos_id in positions_to_close:
                continue

            if exit_only_when_target_sells:
                if target_still_in:
                    continue
                elif not target_status_known and target_wallet:
                    continue

            sell_near_high = getattr(self.config, "SELL_NEAR_HIGH", False)
            if sell_near_high:
                threshold = float(getattr(self.config, "SELL_NEAR_HIGH_PRICE", 0.90))
                if current_price >= threshold:
                    positions_to_close.append(pos_id)
                    logger.info(
                        "Close %s: sell near high (price %.4f >= %.2f)",
                        pos_id[:16],
                        current_price,
                        threshold,
                    )
                    continue
        return positions_to_close

    def close_position(self, pos_id: str) -> Optional[Dict[str, Any]]:
        if pos_id not in self.positions:
            logger.error("Position %s not found", pos_id)
            return None
        position = self.positions[pos_id]
        token_id = position["token_id"]
        current_price = position.get("current_price")
        entry_price = position["entry_price"]
        size = position["size"]
        if current_price is None:
            logger.error(
                "Cannot close position: no price data | pos_id=%s token_id=%s (fetch orderbook failed or no bids)",
                pos_id[:16],
                token_id[:24] if token_id else "-",
            )
            return None
        try:
            market_info = None
            if self.data_collector:
                market_info = self.data_collector.get_market_info(token_id)
            options = PartialCreateOrderOptions(
                tick_size=market_info.get("tick_size", "0.01") if market_info else "0.01",
                neg_risk=market_info.get("neg_risk", False) if market_info else False,
            )
            price = max(0.01, min(0.99, float(current_price)))
            sell_args = OrderArgs(
                token_id=token_id,
                price=price,
                size=size,
                side=SELL,
            )
            sell_result = self.client.create_and_post_order(sell_args, options)
            sell_order_id = sell_result.get("orderID")
            if not sell_order_id:
                logger.error(
                    "Failed to close position: sell order rejected | pos_id=%s token_id=%s price=%s size=%s response=%s",
                    pos_id[:16],
                    token_id[:24] if token_id else "-",
                    current_price,
                    size,
                    sell_result,
                )
                return None
            buy_cost = entry_price * size
            sell_revenue = price * size
            total_fees = (buy_cost + sell_revenue) * 0.02
            net_pnl = sell_revenue - buy_cost - total_fees
            result = {
                "position_id": pos_id,
                "token_id": token_id,
                "buy_price": entry_price,
                "sell_price": price,
                "size": size,
                "gross_profit": sell_revenue - buy_cost,
                "fees": total_fees,
                "net_pnl": net_pnl,
                "roi_percent": (net_pnl / buy_cost) * 100 if buy_cost > 0 else 0,
                "target_wallet": position.get("target_wallet"),
                "target_order_id": position.get("target_order_id"),
            }
            self._close_failures.pop(pos_id, None)
            del self.positions[pos_id]
            logger.info(
                "Closed %s | Buy: $%.4f -> Sell: $%.4f | P&L: $%+.4f (%.1f%%)",
                pos_id,
                entry_price,
                price,
                net_pnl,
                result["roi_percent"],
            )
            return result
        except Exception as e:
            err_str = str(e).lower()
            if "404" in err_str or "not found" in err_str:
                reason = "market/token not found (404) - token may be expired or delisted"
                drop = False
            elif "balance" in err_str or "insufficient" in err_str:
                reason = "insufficient balance/allowance (position may already be sold manually)"
                drop = True
            elif "price" in err_str or "tick" in err_str:
                reason = "invalid price for market tick size"
                drop = False
            else:
                reason = err_str[:80]
                drop = False
            logger.error(
                "Failed to close position: %s | pos_id=%s token_id=%s entry=%s current=%s size=%s error=%s",
                reason,
                pos_id[:16],
                (token_id or "")[:24],
                entry_price,
                current_price,
                size,
                e,
            )
            if drop and pos_id in self.positions:
                self._close_failures[pos_id] = self._close_failures.get(pos_id, 0) + 1
                if self._close_failures[pos_id] >= self.DROP_AFTER_CLOSE_FAILURES:
                    del self.positions[pos_id]
                    del self._close_failures[pos_id]
                    logger.info(
                        "Dropped position %s from tracking after %d close failures (assume closed manually)",
                        pos_id[:16],
                        self.DROP_AFTER_CLOSE_FAILURES,
                    )
            return None
