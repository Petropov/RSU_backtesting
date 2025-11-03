#!/usr/bin/env python3
import argparse
from datetime import date, timedelta
import sys
import pandas as pd
try:
    import yfinance as yf
except ImportError:
    print("Missing deps. Run: pip install -r requirements.txt", file=sys.stderr)
    sys.exit(1)
def next_trading_day_close(ticker, d):
    start = (d - timedelta(days=7)).isoformat()
    end = (d + timedelta(days=14)).isoformat()
    df = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=False)
    if df.empty:
        raise ValueError(f"No price data for {ticker} around {d}")
    df = df[~df.index.duplicated(keep="last")]
    ts = pd.Timestamp(d)
    for _ in range(21):
        if ts in df.index:
            return ts.date(), float(df.loc[ts, "Adj Close"])
        ts += pd.Timedelta(days=1)
    raise ValueError(f"No trading day found for {ticker} near {d}")
def latest_adj_close(ticker):
    today = date.today()
    start = (today - timedelta(days=30)).isoformat()
    end = (today + timedelta(days=1)).isoformat()
    df = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=False)
    if df.empty:
        raise ValueError(f"No recent price data for {ticker}")
    last = df.tail(1)
    return last.index[0].date(), float(last["Adj Close"].iloc[0])
def annualized_return(start_val, end_val, start_date, end_date):
    days = (end_date - start_date).days
    if days <= 0 or start_val <= 0:
        return 0.0
    years = days / 365.25
    return (end_val / start_val) ** (1 / years) - 1
def compute_row(grant_date, ticker, shares):
    gd, px_grant = next_trading_day_close(ticker, grant_date)
    gd_spy, px_spy_grant = next_trading_day_close("SPY", grant_date)
    ld, px_now = latest_adj_close(ticker)
    ld_spy, px_spy_now = latest_adj_close("SPY")
    initial = float(shares) * px_grant
    value_hold = float(shares) * px_now
    spy_shares = initial / px_spy_grant
    value_spy = spy_shares * px_spy_now
    return {
        "grant_date": grant_date.isoformat(),
        "effective_grant_trade_date": gd.isoformat(),
        "ticker": ticker.upper(),
        "shares": float(shares),
        "px_at_grant_adj": round(px_grant, 6),
        "px_latest_adj": round(px_now, 6),
        "initial_value": round(initial, 2),
        "value_hold_company": round(value_hold, 2),
        "value_if_switched_to_spy": round(value_spy, 2),
        "pct_return_hold": round((value_hold / initial - 1) * 100, 2),
        "pct_return_spy": round((value_spy / initial - 1) * 100, 2),
        "cagr_hold": round(annualized_return(initial, value_hold, gd, ld) * 100, 2),
        "cagr_spy": round(annualized_return(initial, value_spy, gd_spy, ld_spy) * 100, 2),
        "latest_company_price_date": ld.isoformat(),
        "latest_spy_price_date": ld_spy.isoformat(),
    }
def main():
    parser = argparse.ArgumentParser(description="RSU vs S&P500 outcome calculator")
    parser.add_argument("csv", help="CSV with grant_date,ticker,shares")
    parser.add_argument("--out", default="rsu_results.csv", help="Output CSV path")
    args = parser.parse_args()
    df = pd.read_csv(args.csv)
    required = {"grant_date", "ticker", "shares"}
    if not required.issubset(df.columns):
        missing = ", ".join(sorted(required - set(df.columns)))
        raise SystemExit(f"Input CSV missing columns: {missing}")
    rows = []
    for i, r in df.iterrows():
        try:
            gd = pd.to_datetime(str(r["grant_date"])).date()
            t = str(r["ticker"]).strip()
            sh = float(r["shares"])
            rows.append(compute_row(gd, t, sh))
        except Exception as e:
            print(f"Row {i} failed: {e}", file=sys.stderr)
    if not rows:
        raise SystemExit("No successful rows.")
    out_df = pd.DataFrame(rows).sort_values("effective_grant_trade_date")
    view = ["grant_date","ticker","shares","initial_value","value_hold_company","pct_return_hold","cagr_hold","value_if_switched_to_spy","pct_return_spy","cagr_spy"]
    with pd.option_context("display.max_columns", None, "display.width", 140):
        print(out_df[view].to_string(index=False))
    out_df.to_csv(args.out, index=False)
    print(f"\nSaved results to {args.out}")
if __name__ == "__main__":
    main()
