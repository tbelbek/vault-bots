"""
Fetch orderbook, wallet orders, market info and balance using py_clob_client.
Wallet orders can come from Polymarket Data API or Polygonscan (Etherscan V2).
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from py_clob_client.client import ClobClient
from py_clob_client.clob_types import BalanceAllowanceParams, AssetType

logger = logging.getLogger(__name__)

POLYGON_EXCHANGE_ADDRESSES = [
    "0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E",
    "0xC5d563A36AE78145C45a50134d48A1215220f80a",
]


GAMMA_MARKETS_URL = "https://gamma-api.polymarket.com/markets"
MAX_END_TIME_CACHE = 200


class PolymarketDataCollector:
    def __init__(self, client: ClobClient, wallet_orders_source: str = "data_api"):
        self.client = client
        self.wallet_orders_source = (wallet_orders_source or "data_api").strip().lower()
        self._market_cache: Dict[str, Dict[str, Any]] = {}

    def get_market_orderbook(self, token_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch orderbook for a token. Returns best bid/ask, sizes, spread.
        """
        try:
            book = self.client.get_order_book(token_id)
            if not book or not book.bids or not book.asks:
                return None
            best_bid = max(book.bids, key=lambda b: float(b.price))
            best_ask = min(book.asks, key=lambda a: float(a.price))
            bid_p = float(best_bid.price)
            ask_p = float(best_ask.price)
            return {
                "bid": bid_p,
                "ask": ask_p,
                "bid_size": float(best_bid.size),
                "ask_size": float(best_ask.size),
                "spread": ask_p - bid_p,
            }
        except Exception as e:
            logger.error("Failed to get orderbook for %s: %s", token_id, e)
            return None

    def get_wallet_orders(
        self, wallet_address: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Fetch recent trades for a wallet. Source: config wallet_orders_source
        (data_api = Polymarket Data API, polygonscan = Etherscan V2 getLogs on Polygon).
        """
        if self.wallet_orders_source == "polygonscan":
            return self._get_wallet_orders_polygonscan(wallet_address, limit)
        return self._get_wallet_orders_data_api(wallet_address, limit)

    def get_wallet_trades_for_token(
        self, wallet_address: str, token_id: str, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Recent trades for this wallet on this token (for comparison with our close)."""
        all_trades = self.get_wallet_orders(wallet_address, limit=min(limit * 3, 100))
        out = []
        for t in all_trades:
            if t.get("token_id") == token_id:
                out.append(t)
                if len(out) >= limit:
                    break
        return out

    def _get_wallet_orders_data_api(
        self, wallet_address: str, limit: int
    ) -> List[Dict[str, Any]]:
        try:
            import httpx
            url = "https://data-api.polymarket.com/activity"
            params = {
                "user": wallet_address,
                "type": "TRADE",
                "limit": min(limit, 500),
                "sortBy": "TIMESTAMP",
                "sortDirection": "DESC",
            }
            resp = httpx.get(url, params=params, timeout=15)
            if resp.status_code != 200:
                logger.warning(
                    "get_wallet_orders data_api %s returned %s",
                    wallet_address,
                    resp.status_code,
                )
                return []
            data = resp.json()
            if not isinstance(data, list):
                return []
            parsed = []
            for item in data[:limit]:
                if not isinstance(item, dict) or item.get("type") != "TRADE":
                    continue
                asset = item.get("asset")
                if not asset:
                    continue
                ts = item.get("timestamp") or 0
                tx = item.get("transactionHash") or ""
                parsed.append({
                    "id": f"{tx}_{asset}_{ts}" if tx else f"{wallet_address}_{asset}_{ts}",
                    "token_id": asset,
                    "maker": item.get("proxyWallet") or wallet_address,
                    "side": item.get("side", "BUY"),
                    "price": float(item.get("price", 0)),
                    "size": float(item.get("size", 0)),
                    "usdc_size": float(item.get("usdcSize", 0)) if item.get("usdcSize") is not None else None,
                    "status": "open",
                    "timestamp": ts,
                    "transaction_hash": tx,
                })
            return parsed
        except Exception as e:
            logger.error("Failed to get orders for %s: %s", wallet_address, e)
            return []

    def _get_wallet_orders_polygonscan(
        self, wallet_address: str, limit: int
    ) -> List[Dict[str, Any]]:
        """
        Fetch recent fills for a wallet via Polygonscan (Etherscan API V2).
        Uses getLogs on Polymarket CTF Exchange with topic2 = maker address.
        Requires POLYGONSCAN_API_KEY or ETHERSCAN_API_KEY in env.
        """
        apikey = os.getenv("POLYGONSCAN_API_KEY") or os.getenv("ETHERSCAN_API_KEY")
        if not apikey:
            logger.warning(
                "polygonscan source requires POLYGONSCAN_API_KEY or ETHERSCAN_API_KEY"
            )
            return []
        try:
            import httpx
            base = "https://api.etherscan.io/v2/api"
            maker_topic = "0x" + wallet_address.lower().replace("0x", "").zfill(64)
            parsed = []
            from_block = 0
            to_block = "latest"
            for addr in POLYGON_EXCHANGE_ADDRESSES:
                params = {
                    "chainid": 137,
                    "module": "logs",
                    "action": "getLogs",
                    "address": addr,
                    "topic2": maker_topic,
                    "fromBlock": from_block,
                    "toBlock": to_block,
                    "page": 1,
                    "offset": min(limit, 1000),
                    "apikey": apikey,
                }
                resp = httpx.get(base, params=params, timeout=15)
                if resp.status_code != 200:
                    continue
                data = resp.json()
                if not isinstance(data, dict) or data.get("status") != "1":
                    continue
                result = data.get("result")
                if not isinstance(result, list):
                    continue
                for log in result:
                    if not isinstance(log, dict):
                        continue
                    tx_hash = log.get("transactionHash", "")
                    data_hex = log.get("data", "")
                    ts_raw = log.get("timeStamp", 0)
                    try:
                        ts = int(ts_raw, 0) if isinstance(ts_raw, str) else int(ts_raw)
                    except (ValueError, TypeError):
                        ts = 0
                    if len(data_hex) < 256:
                        continue
                    try:
                        maker_asset = int(data_hex[2:66], 16)
                        taker_asset = int(data_hex[66:130], 16)
                        maker_amount = int(data_hex[130:194], 16)
                        taker_amount = int(data_hex[194:258], 16)
                    except (ValueError, IndexError):
                        continue
                    if maker_asset == 0 and taker_asset != 0:
                        token_id = hex(taker_asset)
                        price = (maker_amount / 1e6) / (taker_amount / 1e6) if taker_amount else 0
                        size = taker_amount / 1e6
                        side = "BUY"
                    elif taker_asset == 0 and maker_asset != 0:
                        token_id = hex(maker_asset)
                        price = (taker_amount / 1e6) / (maker_amount / 1e6) if maker_amount else 0
                        size = maker_amount / 1e6
                        side = "SELL"
                    else:
                        continue
                    if not (0 < price <= 1):
                        continue
                    parsed.append({
                        "id": f"{tx_hash}_{token_id}_{ts}",
                        "token_id": token_id,
                        "maker": wallet_address,
                        "side": side,
                        "price": price,
                        "size": size,
                        "status": "open",
                        "timestamp": ts,
                        "transaction_hash": tx_hash,
                    })
                if len(parsed) >= limit:
                    break
            parsed.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
            parsed = parsed[:limit]
            tx_to_clob_token = {}
            try:
                data_api_list = self._get_wallet_orders_data_api(wallet_address, limit)
                for item in data_api_list:
                    tx = item.get("transaction_hash") or ""
                    if tx and item.get("token_id"):
                        tx_to_clob_token[tx.lower()] = item["token_id"]
            except Exception:
                pass
            for order in parsed:
                tx = order.get("transaction_hash") or ""
                if tx and tx.lower() in tx_to_clob_token:
                    order["token_id"] = tx_to_clob_token[tx.lower()]
            return parsed
        except Exception as e:
            logger.error("Polygonscan get_wallet_orders for %s: %s", wallet_address, e)
            return []

    def _fetch_market_metadata(self, token_id: str) -> Dict[str, Any]:
        """Fetch end_time and question from Gamma API; result cached."""
        if token_id in self._market_cache:
            return self._market_cache[token_id]
        entry: Dict[str, Any] = {"end_time": None, "question": None}
        try:
            import httpx
            resp = httpx.get(
                GAMMA_MARKETS_URL,
                params={"closed": "false", "limit": 500},
                timeout=15,
            )
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, list):
                    token_str = str(token_id).strip()
                    for m in data:
                        raw = m.get("clobTokenIds")
                        if not raw:
                            continue
                        try:
                            ids = json.loads(raw) if isinstance(raw, str) else raw
                        except (json.JSONDecodeError, TypeError):
                            continue
                        if token_str in (str(i) for i in ids):
                            end_date = m.get("endDate") or m.get("endDateIso")
                            if end_date:
                                try:
                                    dt = datetime.fromisoformat(
                                        end_date.replace("Z", "+00:00")
                                    )
                                    if dt.tzinfo is None:
                                        dt = dt.replace(tzinfo=timezone.utc)
                                    entry["end_time"] = dt.timestamp()
                                except (ValueError, TypeError):
                                    pass
                            entry["question"] = m.get("question") or m.get("groupItemTitle") or ""
                            break
        except Exception as e:
            logger.debug("_fetch_market_metadata for %s: %s", (token_id or "")[:20], e)
        if len(self._market_cache) >= MAX_END_TIME_CACHE:
            self._market_cache.clear()
        self._market_cache[token_id] = entry
        return entry

    def get_market_end_time(self, token_id: str) -> Optional[float]:
        """Get market end time (resolution) as Unix timestamp, or None if unknown. Uses Gamma API; result cached."""
        return self._fetch_market_metadata(token_id).get("end_time")

    def get_market_question(self, token_id: str) -> Optional[str]:
        """Get market question/title from Gamma API; result cached. Returns None if not found."""
        return self._fetch_market_metadata(token_id).get("question") or None

    def get_market_info(self, token_id: str) -> Optional[Dict[str, Any]]:
        """Get tick_size and neg_risk for a token (for order creation)."""
        try:
            tick_size = self.client.get_tick_size(token_id)
            neg_risk = self.client.get_neg_risk(token_id)
            return {
                "tick_size": str(tick_size) if tick_size else "0.01",
                "neg_risk": bool(neg_risk),
                "expiry": None,
            }
        except Exception as e:
            err_str = str(e).lower()
            if "404" in err_str or "not found" in err_str:
                logger.debug("Market not found for %s (token may be chain ID not CLOB)", token_id[:20])
            else:
                logger.error("Failed to get market info for %s: %s", token_id, e)
            return None

    def get_balance(self) -> float:
        """Get current USDC balance (6 decimals)."""
        try:
            params = BalanceAllowanceParams(asset_type=AssetType.COLLATERAL)
            balance_data = self.client.get_balance_allowance(params)
            balance_raw = float(balance_data.get("balance", 0))
            return balance_raw / 1_000_000
        except Exception as e:
            logger.error("Failed to get balance: %s", e)
            return 0.0
