#!/usr/bin/env python3
"""
Compare MAKER vs TAKER trading modes
Shows the dramatic difference in profitability
"""

import subprocess
import json
import sys
from pathlib import Path

def run_paper_trading(mode, num_trades=50):
    """Run paper trading in specified mode"""
    print(f"\n{'='*80}")
    print(f"Running {mode.upper()} mode - {num_trades} trades")
    print(f"{'='*80}\n")

    # Modify paper_trading.py to use the specified mode
    script_path = Path("c:/personal/polybot/paper_trading.py")
    content = script_path.read_text(encoding='utf-8')

    # Change trading mode
    if mode == 'maker':
        content = content.replace("TRADING_MODE = 'maker'", "TRADING_MODE = 'maker'")
        content = content.replace("TRADING_MODE = 'taker'", "TRADING_MODE = 'maker'")
    else:
        content = content.replace("TRADING_MODE = 'maker'", "TRADING_MODE = 'taker'")
        content = content.replace("TRADING_MODE = 'taker'", "TRADING_MODE = 'taker'")

    # Change target trades
    content = content.replace(
        f"TARGET_TRADES = 500",
        f"TARGET_TRADES = {num_trades}"
    )

    # Write modified version
    temp_script = Path("c:/personal/polybot/paper_trading_temp.py")
    temp_script.write_text(content, encoding='utf-8')

    # Run it
    try:
        result = subprocess.run(
            [sys.executable, str(temp_script)],
            capture_output=True,
            text=True,
            timeout=300
        )

        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)

        # Find the JSON output file
        import re
        match = re.search(r'paper-trading-(\d{8}-\d{6})\.json', result.stdout)
        if match:
            json_file = f"c:/personal/polybot/paper-trading-{match.group(1)}.json"
            with open(json_file, 'r') as f:
                return json.load(f)

    finally:
        # Clean up
        if temp_script.exists():
            temp_script.unlink()

    return None

def compare_results(maker_results, taker_results):
    """Compare and display results"""
    print("\n" + "="*80)
    print("COMPARISON: MAKER vs TAKER")
    print("="*80)

    if not maker_results or not taker_results:
        print("ERROR: Could not get results from one or both modes")
        return

    # Extract key metrics
    maker_profit = maker_results['capital']['profit']
    taker_profit = taker_results['capital']['profit']

    maker_roi = maker_results['capital']['roi_percent']
    taker_roi = taker_results['capital']['roi_percent']

    maker_trades = maker_results['performance']['total_trades']
    taker_trades = taker_results['performance']['total_trades']

    maker_avg = maker_results['performance']['avg_profit_per_trade']
    taker_avg = taker_results['performance']['avg_profit_per_trade']

    maker_fees = sum(t['fees'] for t in maker_results['all_trades'])
    taker_fees = sum(t['fees'] for t in taker_results['all_trades'])

    # Display comparison
    print(f"\n{'Metric':<30} {'MAKER':>15} {'TAKER':>15} {'Difference':>15}")
    print("-"*80)
    print(f"{'Total Trades':<30} {maker_trades:>15} {taker_trades:>15} {maker_trades-taker_trades:>15}")
    print(f"{'Total Profit':<30} ${maker_profit:>14.2f} ${taker_profit:>14.2f} ${maker_profit-taker_profit:>14.2f}")
    print(f"{'ROI %':<30} {maker_roi:>14.1f}% {taker_roi:>14.1f}% {maker_roi-taker_roi:>14.1f}%")
    print(f"{'Avg Profit/Trade':<30} ${maker_avg:>14.4f} ${taker_avg:>14.4f} ${maker_avg-taker_avg:>14.4f}")
    print(f"{'Total Fees Paid':<30} ${maker_fees:>14.2f} ${taker_fees:>14.2f} ${maker_fees-taker_fees:>14.2f}")
    print("-"*80)

    # Winner
    print()
    if maker_profit > taker_profit:
        improvement = ((maker_profit - taker_profit) / abs(taker_profit) * 100) if taker_profit != 0 else float('inf')
        print(f"WINNER: MAKER mode")
        print(f"  {improvement:+.1f}% more profitable than TAKER")
        print(f"  ${maker_profit - taker_profit:+.2f} additional profit")
    else:
        improvement = ((taker_profit - maker_profit) / abs(maker_profit) * 100) if maker_profit != 0 else float('inf')
        print(f"WINNER: TAKER mode")
        print(f"  {improvement:+.1f}% more profitable than MAKER")
        print(f"  ${taker_profit - maker_profit:+.2f} additional profit")

    # Extrapolations
    print()
    print("EXTRAPOLATIONS (500 trades):")
    print("-"*80)

    maker_500 = maker_avg * 500
    taker_500 = taker_avg * 500

    print(f"{'MAKER:':<30} ${maker_500:>10.2f} profit")
    print(f"{'TAKER:':<30} ${taker_500:>10.2f} profit")
    print(f"{'Difference:':<30} ${maker_500 - taker_500:>10.2f}")

    print("="*80)

def main():
    num_trades = 50  # Quick test with 50 trades

    print("="*80)
    print("MAKER vs TAKER COMPARISON TEST")
    print("="*80)
    print(f"This will run {num_trades} trades in MAKER mode, then {num_trades} in TAKER mode")
    print(f"Expected duration: 2-5 minutes")
    print()
    input("Press Enter to continue...")

    # Run both modes
    print("\n[1/2] Running MAKER mode...")
    maker_results = run_paper_trading('maker', num_trades)

    print("\n[2/2] Running TAKER mode...")
    taker_results = run_paper_trading('taker', num_trades)

    # Compare
    compare_results(maker_results, taker_results)

if __name__ == '__main__':
    main()
