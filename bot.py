#!/usr/bin/env python3
"""
Copy Trading Bot: mirrors orders from target Polymarket wallets.
"""
from dotenv import load_dotenv
load_dotenv()

import logging
import os
import time
from threading import Thread
from types import SimpleNamespace

import yaml

from py_clob_client.client import ClobClient

from modules.data_collector import PolymarketDataCollector
from modules.event_monitor import OrderEventMonitor
from modules.trading_engine import CopyTradingEngine
from modules.position_manager import PositionManager
from modules.safety import SafetyManager
from modules.logger_config import setup_logger


def _load_config(path: str) -> SimpleNamespace:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    data.setdefault("TARGET_WALLETS", [])
    data.setdefault("MAX_SHARES", 5)
    data.setdefault("MIN_TRADE_CREDITS", 0)
    data.setdefault("MAX_TRADE_BUDGET", 40.0)
    data.setdefault("MAX_TRADE_BUDGET_FLEXIBILITY", 3.0)
    data.setdefault("MAX_LOSS_PER_DAY", 100.0)
    data.setdefault("MAX_TRADES_PER_DAY", 200)
    data.setdefault("MIN_PROFIT_PER_SHARE", 0.10)
    data.setdefault("TAKE_PROFIT_PERCENT", 0)
    data.setdefault("MAX_POSITION_HOLD_TIME", 120)
    data.setdefault("LOSS_CUTOFF", 0.95)
    data.setdefault("CLOSE_WHEN_TARGET_SELLS", True)
    data.setdefault("EXIT_ONLY_WHEN_TARGET_SELLS", False)
    data.setdefault("MAX_CONCURRENT_POSITIONS", 5)
    data.setdefault("LOG_LEVEL", "INFO")
    data.setdefault("LOG_FILE", "logs/bot.log")
    data.setdefault("WALLET_ORDERS_SOURCE", "data_api")
    data.setdefault("POLL_INTERVAL_SEC", 0.3)
    data.setdefault("WALLET_ORDERS_LIMIT", 40)
    data.setdefault("MAIN_LOOP_SLEEP_SEC", 0.1)
    data.setdefault("COPY_ONLY_WHEN_LIKELY_TO_FILL", False)
    data.setdefault("MAX_ORDER_AGE_SEC", 15)
    data.setdefault("SELL_NEAR_HIGH", False)
    data.setdefault("SELL_NEAR_HIGH_PRICE", 0.95)
    data.setdefault("EXIT_NEAR_END", False)
    data.setdefault("MIN_REMAINING_SEC", 3600)
    data.setdefault("MARKET_BLACKLIST_KEYWORDS", ["elon musk post", "tweets from"])
    data.setdefault("MIN_ENTRY_PRICE", 0.10)
    data.setdefault("MARKET_WEATHER_ONLY", False)
    return SimpleNamespace(**data)


def _create_client(host: str, private_key: str, proxy_address: str) -> ClobClient:
    temp_client = ClobClient(host=host, key=private_key, chain_id=137)
    user_api_creds = temp_client.create_or_derive_api_creds()
    return ClobClient(
        host=host,
        key=private_key,
        chain_id=137,
        creds=user_api_creds,
        signature_type=1,
        funder=proxy_address,
    )


class CopyTradingBot:
    def __init__(self, config_file: str):
        self.config = _load_config(config_file)
        self.logger = setup_logger(
            log_file=getattr(self.config, "LOG_FILE", "logs/bot.log"),
            level=getattr(self.config, "LOG_LEVEL", "INFO"),
        )
        self.logger.info("Initializing Copy Trading Bot")
        private_key = os.getenv("POLYMARKET_PRIVATE_KEY")
        if not private_key:
            raise ValueError("POLYMARKET_PRIVATE_KEY environment variable required")
        proxy_address = os.getenv("POLYMARKET_PROXY_ADDRESS")
        if not proxy_address:
            raise ValueError(
                "POLYMARKET_PROXY_ADDRESS required (Polymarket proxy wallet from polymarket.com/settings)"
            )
        host = getattr(self.config, "POLYMARKET_BASE_URL", "https://clob.polymarket.com")
        self.client = _create_client(host, private_key, proxy_address)
        self.logger.info("Connected to Polymarket")
        wallet_source = getattr(self.config, "WALLET_ORDERS_SOURCE", "data_api")
        self.data_collector = PolymarketDataCollector(self.client, wallet_orders_source=wallet_source)
        self.logger.info("Wallet orders source: %s", wallet_source)
        self.trading_engine = CopyTradingEngine(
            self.client, self.config, self.data_collector
        )
        self.position_manager = PositionManager(
            self.client, self.config, self.data_collector
        )
        self.safety_manager = SafetyManager(self.client, self.config)
        self.event_monitor = OrderEventMonitor(
            client=self.client,
            target_wallets=list(self.config.TARGET_WALLETS),
            on_new_order_callback=self._on_target_order_detected,
            data_collector=self.data_collector,
            poll_interval=getattr(self.config, "POLL_INTERVAL_SEC", 0.5),
            max_history=getattr(self.config, "WALLET_ORDERS_LIMIT", 30),
            max_order_age_sec=getattr(self.config, "MAX_ORDER_AGE_SEC", 15),
        )
        self.logger.info("All modules initialized")

    def _on_target_order_detected(self, order: dict) -> None:
        self.logger.info("Target wallet order detected: %s", order.get("id"))

    def _log_target_comparison(self, result: dict) -> None:
        target_wallet = result.get("target_wallet")
        token_id = result.get("token_id")
        if not target_wallet or not token_id or not self.data_collector:
            return
        try:
            trades = self.data_collector.get_wallet_trades_for_token(
                target_wallet, token_id, limit=5
            )
            if not trades:
                self.logger.info(
                    "COMPARISON | Target %s... token %s... | no recent trades | Our close: $%.4f PnL $%+.2f (%.1f%%)",
                    target_wallet[:14],
                    (token_id or "")[:20],
                    result.get("sell_price", 0),
                    result.get("net_pnl", 0),
                    result.get("roi_percent", 0),
                )
                return
            parts = []
            for t in trades[:3]:
                parts.append("%s %.2f @ $%.4f" % (t.get("side", "?"), t.get("size", 0), t.get("price", 0)))
            self.logger.info(
                "COMPARISON | Target %s... | %s | Our close: $%.4f PnL $%+.2f (%.1f%%)",
                target_wallet[:14],
                "; ".join(parts),
                result.get("sell_price", 0),
                result.get("net_pnl", 0),
                result.get("roi_percent", 0),
            )
        except Exception as e:
            self.logger.debug("Target comparison fetch failed: %s", e)

    def _log_skip(self, order: dict, reason: str) -> None:
        oid = (order.get("id") or "")[:36]
        tid = (str(order.get("token_id") or ""))[:32]
        self.logger.info(
            "Order skipped: %s | order_id=%s token_id=%s... side=%s price=%s size=%s status=%s maker=%s",
            reason,
            oid or "-",
            tid,
            order.get("side", "-"),
            order.get("price", "-"),
            order.get("size", "-"),
            order.get("status", "-"),
            (str(order.get("maker") or "-"))[:18],
        )

    def _validate_order(self, order: dict) -> bool:
        required = ("id", "token_id", "maker", "side", "price", "size", "status")
        for field in required:
            if field not in order:
                self._log_skip(order, "missing field: %s" % field)
                return False
        try:
            price = float(order["price"])
            size = float(order["size"])
        except (ValueError, TypeError):
            self._log_skip(order, "invalid price/size (not numeric)")
            return False
        if not (0 < price < 1):
            self._log_skip(order, "invalid price (must be 0-1): %s" % price)
            return False
        if size < 5:
            self._log_skip(order, "size %s below minimum 5" % size)
            return False
        if str(order["side"]).upper() not in ("BUY", "SELL"):
            self._log_skip(order, "invalid side: %s" % order["side"])
            return False
        if order.get("status") != "open":
            self._log_skip(order, "status not open: %s" % order.get("status"))
            return False
        return True

    def _apply_market_filters(self, order: dict) -> tuple[bool, str]:
        """Returns (should_skip, reason). If should_skip is True, do not copy this order."""
        price = float(order.get("price") or 0)
        min_price = getattr(self.config, "MIN_ENTRY_PRICE", None)
        if min_price is not None and min_price > 0 and price < min_price:
            return True, "entry price %.4f below MIN_ENTRY_PRICE %.2f" % (price, min_price)

        question = None
        token_id = order.get("token_id")
        if token_id and self.data_collector:
            question = self.data_collector.get_market_question(token_id)
        question_lower = (question or "").lower()

        blacklist = getattr(self.config, "MARKET_BLACKLIST_KEYWORDS", None)
        if blacklist and question_lower:
            for kw in blacklist:
                if kw.lower() in question_lower:
                    return True, "market blacklisted: '%s'" % (kw,)

        weather_only = getattr(self.config, "MARKET_WEATHER_ONLY", False)
        if weather_only and question_lower:
            if "highest temperature in" not in question_lower and "temperature in" not in question_lower:
                if "global temperature" not in question_lower and "temperature increase" not in question_lower:
                    return True, "market not weather (MARKET_WEATHER_ONLY)"

        return False, ""

    def run(self) -> None:
        self.logger.info(
            "Starting Copy Trading Bot | Wallets: %s | Max shares per bet: %s",
            len(self.config.TARGET_WALLETS),
            self.config.MAX_SHARES,
        )
        if not self.config.TARGET_WALLETS:
            self.logger.warning("TARGET_WALLETS is empty; no orders will be detected")
        thread = Thread(
            target=self.event_monitor.start_listening,
            daemon=True,
        )
        thread.start()
        self.logger.info("Order event monitor started")
        iteration = 0
        while True:
            try:
                iteration += 1
                pending = self.event_monitor.get_pending_orders()
                for order in pending:
                    if not self._validate_order(order):
                        self.event_monitor.mark_order_processed(order.get("id", ""))
                        continue
                    should_skip, filter_reason = self._apply_market_filters(order)
                    if should_skip:
                        self._log_skip(order, "market filter: %s" % filter_reason)
                        self.event_monitor.mark_order_processed(order.get("id", ""))
                        continue
                    filled_exposure = sum(
                        float(p.get("target_usdc_size")) if p.get("target_usdc_size") is not None
                        else float(p.get("entry_price", 0)) * float(p.get("size", 0))
                        for p in self.position_manager.positions.values()
                    )
                    pending_exposure = self.trading_engine.get_pending_exposure()
                    open_exposure = float(filled_exposure) + float(pending_exposure)
                    max_shares = getattr(self.config, "MAX_SHARES", 5)
                    order_price = float(order.get("price") or 0)
                    budget_check_amount = max_shares * order_price
                    safe, reason = self.safety_manager.can_trade(
                        budget_check_amount,
                        current_open_exposure=open_exposure,
                    )
                    if not safe:
                        self._log_skip(order, "safety check: %s" % reason)
                        self.event_monitor.mark_order_processed(order.get("id", ""))
                        continue
                    success = self.trading_engine.copy_order(order)
                    self.event_monitor.mark_order_processed(order.get("id", ""))
                for position in self.trading_engine.get_filled_pending_orders():
                    self.position_manager.add_position(position)
                if self.position_manager.positions:
                    self.position_manager.update_market_prices()
                    to_close = self.position_manager.check_exit_conditions()
                    for pos_id in to_close:
                        result = self.position_manager.close_position(pos_id)
                        if result:
                            self.trading_engine.remove_position(result["position_id"])
                            self.safety_manager.record_trade(result)
                            self._log_target_comparison(result)
                if iteration % 50 == 0:
                    open_count = len(self.position_manager.positions)
                    balance = self.data_collector.get_balance()
                    remainings = [
                        p.get("remaining_sec")
                        for p in self.position_manager.positions.values()
                        if p.get("remaining_sec") is not None
                    ]
                    min_rem = min(remainings) if remainings else None
                    msg = (
                        "METRICS | Trades: %s | Open: %s | P&L: $%+.2f | Balance: $%.2f"
                        % (
                            self.trading_engine.total_trades,
                            open_count,
                            self.safety_manager.daily_pnl,
                            balance,
                        )
                    )
                    if min_rem is not None:
                        msg += " | min_remaining: %.0fs" % min_rem
                    self.logger.info(msg)
            except Exception as e:
                self.logger.error("Error in main loop: %s", e)
            time.sleep(getattr(self.config, "MAIN_LOOP_SLEEP_SEC", 0.2))


def main() -> None:
    import sys
    config_path = os.environ.get("COPY_TRADING_CONFIG", "config_copy_trading.yaml")
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
    if not os.path.isfile(config_path):
        logging.getLogger().error("Config not found: %s", config_path)
        sys.exit(1)
    bot = CopyTradingBot(config_path)
    bot.run()


if __name__ == "__main__":
    main()
