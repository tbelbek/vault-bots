"""
Copy-trade execution: validate and place orders matching target wallet.
"""

import logging
import math
import time
from typing import Any, Dict, List, Optional, Set

from py_clob_client.client import ClobClient

from modules.order_check import get_order_status_robust
from py_clob_client.clob_types import OrderArgs, BalanceAllowanceParams, AssetType, PartialCreateOrderOptions
from py_clob_client.order_builder.constants import BUY, SELL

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


def _log_skip(order: Dict, reason: str) -> None:
    oid = order.get("id", "") or ""
    tid = (order.get("token_id") or "")[:32]
    logger.info(
        "Order skipped: %s | order_id=%s token_id=%s... side=%s price=%s size=%s maker=%s",
        reason,
        oid[:36] if oid else "-",
        tid,
        order.get("side", "-"),
        order.get("price", "-"),
        order.get("size", "-"),
        (order.get("maker") or "-")[:18],
    )


def _log_target_behavior(
    order: Dict,
    data_collector,
    followed: bool,
    reason: str = "",
) -> None:
    maker = order.get("maker")
    token_id = order.get("token_id")
    if not data_collector or not maker or not token_id:
        return
    try:
        trades = data_collector.get_wallet_trades_for_token(
            maker,
            token_id,
            limit=10,
        )
    except Exception as e:
        logger.debug("Target behavior log: failed to fetch trades: %s", e)
        return
    sides = [str(t.get("side", "?")).upper() for t in trades[:6]]
    flips = 0
    for i in range(1, len(sides)):
        if sides[i] != sides[i - 1]:
            flips += 1
    spread_info = ""
    try:
        book = data_collector.get_market_orderbook(token_id)
        if book:
            bid = book.get("bid")
            ask = book.get("ask")
            spread = book.get("spread")
            style = "?"
            side_str = str(order.get("side", "")).upper()
            try:
                price = float(order.get("price"))
            except (TypeError, ValueError):
                price = 0.0
            if bid is not None and ask is not None:
                if side_str == "BUY":
                    style = "TAKER" if price >= ask else "MAKER_LIKE"
                elif side_str == "SELL":
                    style = "TAKER" if price <= bid else "MAKER_LIKE"
            if bid is not None and ask is not None and spread is not None:
                spread_info = (
                    " | bid=%.4f ask=%.4f spread=%.4f style=%s"
                    % (bid, ask, spread, style)
                )
    except Exception as e:
        logger.debug("Target behavior log: failed to fetch orderbook: %s", e)
    logger.info(
        "TARGET_BEHAVIOR | followed=%s reason=%s | wallet=%s... token=%s... "
        "order_side=%s price=%s | recent_sides=%s flips=%d%s",
        "yes" if followed else "no",
        reason or "-",
        str(maker)[:14],
        str(token_id)[:20],
        order.get("side", "-"),
        order.get("price", "-"),
        "->".join(sides) if sides else "none",
        flips,
        spread_info,
    )


class CopyTradingEngine:
    def __init__(self, client: ClobClient, config: Any, data_collector=None):
        self.client = client
        self.config = config
        self.data_collector = data_collector
        self.open_positions: Dict[str, Dict] = {}
        self.pending_order_ids: Set[str] = set()
        self._pending_last_check: Dict[str, float] = {}
        self.total_trades = 0

    def validate_order(self, order: Dict) -> bool:
        for field in ("token_id", "side", "price", "size"):
            if field not in order:
                _log_skip(order, "missing required field: %s" % field)
                return False
        try:
            price = float(order["price"])
            size = float(order["size"])
        except (ValueError, TypeError) as e:
            _log_skip(order, "validation error: %s" % e)
            return False
        if not (0 < price < 1):
            _log_skip(order, "invalid price (must be 0-1): %s" % price)
            return False
        if size <= 0:
            _log_skip(order, "invalid size (must be > 0): %s" % size)
            return False
        if str(order["side"]).upper() not in ("BUY", "SELL"):
            _log_skip(order, "invalid side: %s" % order["side"])
            return False
        return True

    def get_balance(self) -> float:
        try:
            params = BalanceAllowanceParams(asset_type=AssetType.COLLATERAL)
            balance_data = self.client.get_balance_allowance(params)
            balance_raw = float(balance_data.get("balance", 0))
            return balance_raw / 1_000_000
        except Exception as e:
            logger.error("Failed to get balance: %s", e)
            return 0.0

    def copy_order(self, target_order: Dict) -> bool:
        if not self.validate_order(target_order):
            return False
        token_id = target_order["token_id"]
        price = float(target_order["price"])
        max_shares = getattr(self.config, "MAX_SHARES", 5)
        size = float(max_shares)
        cost_usd = size * price
        if cost_usd < 1:
            size = max(5, math.ceil(1 / price))
            cost_usd = size * price
        balance = self.get_balance()
        if balance < cost_usd:
            _log_skip(
                target_order,
                "insufficient balance: $%.2f < $%.2f (need %.0f shares @ $%.4f)" % (balance, cost_usd, size, price),
            )
            _log_target_behavior(
                target_order,
                self.data_collector,
                followed=False,
                reason="insufficient balance",
            )
            return False
        side_str = str(target_order["side"]).upper()
        side_constant = BUY if side_str == "BUY" else SELL
        if size < 5:
            _log_skip(
                target_order,
                "order size %.2f below minimum 5.0 (set MAX_SHARES >= 5)" % size,
            )
            _log_target_behavior(
                target_order,
                self.data_collector,
                followed=False,
                reason="size below minimum",
            )
            return False
        options = None
        if self.data_collector:
            market_info = self.data_collector.get_market_info(token_id)
            if market_info:
                options = PartialCreateOrderOptions(
                    tick_size=market_info.get("tick_size", "0.01"),
                    neg_risk=market_info.get("neg_risk", False),
                )
            else:
                _log_skip(
                    target_order,
                    "no market info (invalid or chain-only token_id)",
                )
                _log_target_behavior(
                    target_order,
                    self.data_collector,
                    followed=False,
                    reason="no market info",
                )
                return False
        if options is None:
            options = PartialCreateOrderOptions(tick_size="0.01", neg_risk=False)
        likely_to_fill = None
        if self.data_collector:
            book = self.data_collector.get_market_orderbook(token_id)
            if book:
                if side_str == "BUY":
                    ask = book.get("ask")
                    if ask is not None:
                        likely_to_fill = price >= ask
                        hint = "likely to fill (at or better than ask)" if likely_to_fill else "resting (below ask, may fill later)"
                        logger.info("Fill likelihood: BUY @ $%.4f, best_ask $%.4f -> %s", price, ask, hint)
                else:
                    bid = book.get("bid")
                    if bid is not None:
                        likely_to_fill = price <= bid
                        hint = "likely to fill (at or better than bid)" if likely_to_fill else "resting (above bid, may fill later)"
                        logger.info("Fill likelihood: SELL @ $%.4f, best_bid $%.4f -> %s", price, bid, hint)
        if getattr(self.config, "COPY_ONLY_WHEN_LIKELY_TO_FILL", False) and likely_to_fill is False:
            _log_skip(target_order, "order would rest (not at or better than book); COPY_ONLY_WHEN_LIKELY_TO_FILL is on")
            _log_target_behavior(
                target_order,
                self.data_collector,
                followed=False,
                reason="not likely to fill (config)",
            )
            return False
        order_args = OrderArgs(
            token_id=token_id,
            price=price,
            size=size,
            side=side_constant,
        )
        try:
            t_place_start = time.time()
            target_ts = _order_timestamp_sec(target_order)
            target_age = (t_place_start - target_ts) if target_ts else None
            logger.info(
                "COPY TARGET | id=%s maker=%s token=%s... side=%s size=%s price=%s%s",
                (target_order.get("id") or "")[:36],
                (str(target_order.get("maker") or ""))[:18],
                (str(token_id))[:24],
                side_str,
                target_order.get("size"),
                target_order.get("price"),
                " target_age_sec=%.1f" % target_age if target_age is not None else "",
            )
            logger.info("Placing order: %s %.2f @ $%.4f", side_str, size, price)
            result = self.client.create_and_post_order(order_args, options)
            order_id = result.get("orderID")
            if not order_id:
                _log_skip(target_order, "no order ID returned from exchange: %s" % result)
                return False
            try:
                order_status = self.client.get_order(order_id)
                if order_status:
                    status = order_status.get("status", "?")
                    filled = float(order_status.get("filled_size") or order_status.get("size_matched") or 0)
                    orig = float(order_status.get("original_size") or size)
                    logger.info("Order %s status: %s, filled %.2f/%.2f", order_id[:16], status, filled, orig)
            except Exception:
                pass
            target_usdc_size = target_order.get("usdc_size")
            self.open_positions[order_id] = {
                "target_wallet": target_order.get("maker"),
                "target_order_id": target_order.get("id"),
                "token_id": token_id,
                "entry_price": price,
                "entry_time": time.time(),
                "size": size,
                "side": side_str,
                "my_order_id": order_id,
                "target_usdc_size": float(target_usdc_size) if target_usdc_size is not None else None,
            }
            self.pending_order_ids.add(order_id)
            self.total_trades += 1
            delay_sec = time.time() - t_place_start
            logger.info(
                "COPY OUR | id=%s side=%s size=%s price=%s | delay_placed_sec=%.2f",
                order_id[:36] if order_id else "-",
                side_str,
                size,
                price,
                delay_sec,
            )
            _log_target_behavior(
                target_order,
                self.data_collector,
                followed=True,
                reason="copied order",
            )
            return True
        except Exception as e:
            err_str = str(e).lower()
            if "404" in err_str or "not found" in err_str:
                _log_skip(target_order, "market/token not found (404)")
            else:
                _log_skip(target_order, "exchange error: %s" % e)
                logger.error("Failed to copy order: %s", e)
            _log_target_behavior(
                target_order,
                self.data_collector,
                followed=False,
                reason="exception placing order",
            )
            return False

    def remove_position(self, pos_id: str) -> None:
        self.pending_order_ids.discard(pos_id)
        self._pending_last_check.pop(pos_id, None)
        if pos_id in self.open_positions:
            del self.open_positions[pos_id]

    def get_pending_exposure(self) -> float:
        total = 0.0
        for oid in self.pending_order_ids:
            p = self.open_positions.get(oid)
            if p:
                target_usdc = p.get("target_usdc_size")
                if target_usdc is not None:
                    total += float(target_usdc)
                else:
                    total += float(p.get("entry_price") or 0) * float(p.get("size") or 0)
        return total

    def get_filled_pending_orders(
        self,
        min_interval_sec: float = 0.3,
        max_checks_per_call: int = 5,
    ) -> List[Dict]:
        now = time.time()
        to_check = [
            oid
            for oid in self.pending_order_ids
            if now - self._pending_last_check.get(oid, 0) >= min_interval_sec
        ][:max_checks_per_call]
        filled_positions: List[Dict] = []
        for order_id in to_check:
            self._pending_last_check[order_id] = now
            result = get_order_status_robust(
                self.client,
                order_id,
                min_interval_sec=0,
                last_call_time=None,
            )
            status = (result.get("status") or "").upper()
            if status in ("CANCELLED", "CANCELED", "EXPIRED"):
                self.pending_order_ids.discard(order_id)
                self._pending_last_check.pop(order_id, None)
                if order_id in self.open_positions:
                    del self.open_positions[order_id]
                logger.info("Order %s %s, removed from tracking", order_id[:16], status)
                continue
            filled_sz = result.get("filled_size") or 0
            orig_sz = result.get("original_size") or 0
            is_filled = status == "FILLED" or (
                orig_sz > 0 and filled_sz >= orig_sz * 0.99
            )
            if is_filled and order_id in self.open_positions:
                self.pending_order_ids.discard(order_id)
                self._pending_last_check.pop(order_id, None)
                filled_positions.append(dict(self.open_positions[order_id]))
                logger.info("Order %s filled, promoting to position", order_id[:16])
        return filled_positions
