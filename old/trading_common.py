"""
Shared trading logic - source of truth aligned with real_trading_bot.
Used by both real_trading_bot.py and paper_trading.py.
"""

import json
import time
from datetime import datetime
from typing import List
from dataclasses import dataclass


# SAFETY LIMITS
MAX_TRADES = 20
MAX_CAPITAL_LOSS = 10.0
POSITION_SIZE_USD = 3.0
MIN_SPREAD = 0.005
MIN_ORDER_SIZE = 5.0

# Polymarket settings
POLYMARKET_BASE_URL = 'https://clob.polymarket.com'
MARKETS_FILE = 'c:/personal/polybot/polymarket-public-crypto-markets-regex-log-next4hrs.jsonl'

# Order management
MAX_WAIT_TIME = 120
CHECK_INTERVAL = 3
AGGRESSION = 0.002

# Position management
CLOSE_PROFIT_THRESHOLD = 0.01
MAX_POSITION_HOLD_TIME = 600
CHECK_POSITIONS_EVERY = 3


@dataclass
class Market:
    """Represents a Polymarket binary market"""
    question: str
    coin: str
    condition_id: str
    up_token_id: str
    down_token_id: str
    market_start: str
    market_end: str


def load_markets(markets_file: str = MARKETS_FILE) -> List[Market]:
    """Load markets from JSONL file"""
    markets = []
    try:
        with open(markets_file, 'r') as f:
            for line in f:
                if line.strip():
                    data = json.loads(line)
                    token_ids = json.loads(data['clobTokenIds'])
                    markets.append(Market(
                        question=data['question'],
                        coin=data['coin'],
                        condition_id=data['condition_id'],
                        up_token_id=token_ids[0],
                        down_token_id=token_ids[1],
                        market_start=data['market_start_et'],
                        market_end=data['market_end_et']
                    ))
    except FileNotFoundError:
        raise FileNotFoundError(
            f"Markets file not found: {markets_file}. "
            "Run: python polymarket-public-scheduled.py --once"
        )
    return markets


def is_market_active(market: Market) -> bool:
    """Check if market is currently active (within trading window)"""
    try:
        start_time = datetime.fromisoformat(market.market_start)
        end_time = datetime.fromisoformat(market.market_end)
        now = datetime.now(start_time.tzinfo)
        return start_time <= now <= end_time
    except Exception:
        return True
"""
Shared trading logic - source of truth aligned with real_trading_bot.
Used by both real_trading_bot.py and paper_trading.py.
"""

import json
import time
from datetime import datetime
from typing import List
from dataclasses import dataclass


# SAFETY LIMITS
MAX_TRADES = 20
MAX_CAPITAL_LOSS = 10.0
POSITION_SIZE_USD = 3.0
MIN_SPREAD = 0.005
MIN_ORDER_SIZE = 5.0

# Polymarket settings
POLYMARKET_BASE_URL = 'https://clob.polymarket.com'
MARKETS_FILE = 'c:/personal/polybot/polymarket-public-crypto-markets-regex-log-next4hrs.jsonl'

# Order management
MAX_WAIT_TIME = 120
CHECK_INTERVAL = 3
AGGRESSION = 0.002

# Position management
CLOSE_PROFIT_THRESHOLD = 0.01
MAX_POSITION_HOLD_TIME = 600
CHECK_POSITIONS_EVERY = 3


@dataclass
class Market:
    """Represents a Polymarket binary market"""
    question: str
    coin: str
    condition_id: str
    up_token_id: str
    down_token_id: str
    market_start: str
    market_end: str


def load_markets(markets_file: str = MARKETS_FILE) -> List[Market]:
    """Load markets from JSONL file"""
    markets = []
    try:
        with open(markets_file, 'r') as f:
            for line in f:
                if line.strip():
                    data = json.loads(line)
                    token_ids = json.loads(data['clobTokenIds'])
                    markets.append(Market(
                        question=data['question'],
                        coin=data['coin'],
                        condition_id=data['condition_id'],
                        up_token_id=token_ids[0],
                        down_token_id=token_ids[1],
                        market_start=data['market_start_et'],
                        market_end=data['market_end_et']
                    ))
    except FileNotFoundError:
        raise FileNotFoundError(
            f"Markets file not found: {markets_file}. "
            "Run: python polymarket-public-scheduled.py --once"
        )
    return markets


def is_market_active(market: Market) -> bool:
    """Check if market is currently active (within trading window)"""
    try:
        start_time = datetime.fromisoformat(market.market_start)
        end_time = datetime.fromisoformat(market.market_end)
        now = datetime.now(start_time.tzinfo)
        return start_time <= now <= end_time
    except Exception:
        return True
