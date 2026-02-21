"""
Robust order status checks and wallet-vs-mine order comparison.
Safe for frequent polling: retries, backoff, optional min interval.
"""

import time
from typing import Any, Dict, Optional

# Polymarket API may return size_matched or filled_size
FILLED_SIZE_KEYS = ("filled_size", "size_matched")


def _filled_size(order: Dict[str, Any]) -> float:
    for key in FILLED_SIZE_KEYS:
        if key in order and order[key] is not None:
            try:
                return float(order[key])
            except (TypeError, ValueError):
                pass
    return 0.0


def _original_size(order: Dict[str, Any]) -> float:
    v = order.get("original_size")
    if v is None:
        return 0.0
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def get_order_status_robust(
    client: Any,
    order_id: str,
    min_interval_sec: float = 0.2,
    retries: int = 3,
    backoff_base: float = 1.5,
    last_call_time: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Get order status with retries and optional rate-limit spacing.
    Use last_call_time to enforce min_interval across multiple calls (e.g. pass
    a module-level or instance variable updated after each call).

    Returns:
        status, filled (bool), filled_size, original_size; or status='ERROR', filled=False on failure.
    """
    now = time.time()
    if last_call_time is not None and min_interval_sec > 0:
        elapsed = now - last_call_time
        if elapsed < min_interval_sec:
            time.sleep(min_interval_sec - elapsed)

    last_error = None
    for attempt in range(retries):
        try:
            order = client.get_order(order_id)
            if not order:
                return {"status": "UNKNOWN", "filled": False, "filled_size": 0.0, "original_size": 0.0}
            status = order.get("status") or "UNKNOWN"
            filled_sz = _filled_size(order)
            orig_sz = _original_size(order)
            return {
                "status": status,
                "filled": filled_sz > 0,
                "filled_size": filled_sz,
                "original_size": orig_sz,
            }
        except Exception as e:
            last_error = e
            if attempt < retries - 1:
                time.sleep(backoff_base ** attempt)
    return {
        "status": "ERROR",
        "filled": False,
        "filled_size": 0.0,
        "original_size": 0.0,
        "error": str(last_error) if last_error else "unknown",
    }


def compare_wallet_and_my_order(
    client: Any,
    target_order_id: str,
    my_order_id: str,
    min_interval_sec: float = 0.2,
) -> Dict[str, Any]:
    """
    Fetch both target (wallet) and my order, compare status and filled size.
    Uses robust fetches with spacing to allow frequent checks.

    Returns:
        target_status, my_status, target_filled_size, my_filled_size,
        status_match (bool), filled_match (bool), in_sync (bool), message (str).
    """
    target = get_order_status_robust(
        client, target_order_id,
        min_interval_sec=min_interval_sec,
        last_call_time=None,
    )
    t1 = time.time()
    my_result = get_order_status_robust(
        client, my_order_id,
        min_interval_sec=min_interval_sec,
        last_call_time=t1,
    )

    target_ok = target["status"] != "ERROR"
    my_ok = my_result["status"] != "ERROR"
    target_filled = target["filled_size"]
    my_filled = my_result["filled_size"]
    status_match = target_ok and my_ok and target["status"] == my_result["status"]
    filled_match = abs(target_filled - my_filled) < 1e-6
    in_sync = status_match and filled_match
    if not target_ok:
        msg = f"target order error: {target.get('error', 'unknown')}"
    elif not my_ok:
        msg = f"my order error: {my_result.get('error', 'unknown')}"
    elif in_sync:
        msg = f"in_sync | status={target['status']} filled={my_filled:.4f}"
    else:
        msg = (
            f"target status={target['status']} filled={target_filled:.4f} | "
            f"my status={my_result['status']} filled={my_filled:.4f}"
        )

    return {
        "target_status": target["status"],
        "my_status": my_result["status"],
        "target_filled_size": target_filled,
        "my_filled_size": my_filled,
        "status_match": status_match,
        "filled_match": filled_match,
        "in_sync": in_sync,
        "message": msg,
        "target_result": target,
        "my_result": my_result,
    }
