import io
import yfinance as yf
import pandas as pd

# Map common NinjaTrader / display names → yfinance ticker
FUTURES_MAP = {
    # Equity indices
    "YM": "YM=F", "DOW": "YM=F",
    "ES": "ES=F", "SP500": "ES=F",
    "NQ": "NQ=F", "NASDAQ": "NQ=F",
    "RTY": "RTY=F", "RUSSELL": "RTY=F",
    # Metals
    "GC": "GC=F", "GOLD": "GC=F",
    "SI": "SI=F", "SILVER": "SI=F",
    "HG": "HG=F", "COPPER": "HG=F",
    "PL": "PL=F", "PLATINUM": "PL=F",
    "PA": "PA=F", "PALLADIUM": "PA=F",
    # Energy
    "CL": "CL=F", "CRUDE": "CL=F", "OIL": "CL=F",
    "BZ": "BZ=F", "BRENT": "BZ=F",
    "NG": "NG=F", "GAS": "NG=F",
    "HO": "HO=F", "RB": "RB=F",
    # Grains
    "ZC": "ZC=F", "CORN": "ZC=F",
    "ZS": "ZS=F", "SOYBEANS": "ZS=F",
    "ZW": "ZW=F", "WHEAT": "ZW=F",
    # Softs
    "CC": "CC=F", "COCOA": "CC=F",
    "KC": "KC=F", "COFFEE": "KC=F",
    "CT": "CT=F", "COTTON": "CT=F",
    "SB": "SB=F", "SUGAR": "SB=F",
    # Financials / Rates
    "ZN": "ZN=F", "ZB": "ZB=F", "ZF": "ZF=F",
    # FX futures
    "6E": "6E=F", "EURO": "6E=F",
    "6J": "6J=F", "YEN": "6J=F",
    "6B": "6B=F", "GBP": "6B=F",
    "6A": "6A=F", "AUD": "6A=F",
    # Livestock
    "LE": "LE=F", "HE": "HE=F",
    # Forex spot pairs (standard lots, USD-denominated PnL)
    "EURUSD": "EURUSD=X", "EUR/USD": "EURUSD=X",
    "GBPUSD": "GBPUSD=X", "GBP/USD": "GBPUSD=X",
    "USDJPY": "USDJPY=X", "USD/JPY": "USDJPY=X",
    "AUDUSD": "AUDUSD=X", "AUD/USD": "AUDUSD=X",
    "USDCHF": "USDCHF=X", "USD/CHF": "USDCHF=X",
    "USDCAD": "USDCAD=X", "USD/CAD": "USDCAD=X",
    "NZDUSD": "NZDUSD=X", "NZD/USD": "NZDUSD=X",
    "EURGBP": "EURGBP=X", "EUR/GBP": "EURGBP=X",
    "EURJPY": "EURJPY=X", "EUR/JPY": "EURJPY=X",
    "GBPJPY": "GBPJPY=X", "GBP/JPY": "GBPJPY=X",
    # Crypto
    "BTCUSD": "BTC-USD", "BTC": "BTC-USD", "BITCOIN": "BTC-USD",
    "ETHUSD": "ETH-USD", "ETH": "ETH-USD", "ETHEREUM": "ETH-USD",
    "SOLUSD": "SOL-USD", "SOL": "SOL-USD",
    "XRPUSD": "XRP-USD", "XRP": "XRP-USD",
}

# Point value per contract (USD per 1 point move)
CONTRACT_SPECS = {
    "YM=F":  {"point_value": 5.0,   "tick_size": 1.0,    "tick_value": 5.0},
    "ES=F":  {"point_value": 50.0,  "tick_size": 0.25,   "tick_value": 12.5},
    "NQ=F":  {"point_value": 20.0,  "tick_size": 0.25,   "tick_value": 5.0},
    "RTY=F": {"point_value": 50.0,  "tick_size": 0.1,    "tick_value": 5.0},
    "GC=F":  {"point_value": 100.0, "tick_size": 0.1,    "tick_value": 10.0},
    "SI=F":  {"point_value": 5000.0,"tick_size": 0.005,  "tick_value": 25.0},
    "HG=F":  {"point_value": 25000.0,"tick_size": 0.0005,"tick_value": 12.5},
    "CL=F":  {"point_value": 1000.0,"tick_size": 0.01,   "tick_value": 10.0},
    "NG=F":  {"point_value": 10000.0,"tick_size": 0.001, "tick_value": 10.0},
    "ZC=F":  {"point_value": 50.0,  "tick_size": 0.25,   "tick_value": 12.5},
    "ZS=F":  {"point_value": 50.0,  "tick_size": 0.25,   "tick_value": 12.5},
    "ZW=F":  {"point_value": 50.0,  "tick_size": 0.25,   "tick_value": 12.5},
    # Forex spot — 1 standard lot = 100,000 base units; pip value ≈ $10/lot
    "EURUSD=X": {"point_value": 100000.0, "tick_size": 0.00001, "tick_value": 1.0},
    "GBPUSD=X": {"point_value": 100000.0, "tick_size": 0.00001, "tick_value": 1.0},
    "AUDUSD=X": {"point_value": 100000.0, "tick_size": 0.00001, "tick_value": 1.0},
    "NZDUSD=X": {"point_value": 100000.0, "tick_size": 0.00001, "tick_value": 1.0},
    "USDCHF=X": {"point_value": 100000.0, "tick_size": 0.00001, "tick_value": 1.0},
    "USDCAD=X": {"point_value": 100000.0, "tick_size": 0.00001, "tick_value": 1.0},
    "EURGBP=X": {"point_value": 100000.0, "tick_size": 0.00001, "tick_value": 1.0},
    # JPY pairs — pip = 0.01; point_value scaled for approx USD PnL
    "USDJPY=X": {"point_value": 1000.0,   "tick_size": 0.001,   "tick_value": 0.01},
    "EURJPY=X": {"point_value": 1000.0,   "tick_size": 0.001,   "tick_value": 0.01},
    "GBPJPY=X": {"point_value": 1000.0,   "tick_size": 0.001,   "tick_value": 0.01},
    # Crypto — 1 contract = 1 coin, USD-denominated
    "BTC-USD":  {"point_value": 1.0,      "tick_size": 0.01,    "tick_value": 0.01},
    "ETH-USD":  {"point_value": 1.0,      "tick_size": 0.01,    "tick_value": 0.01},
    "SOL-USD":  {"point_value": 1.0,      "tick_size": 0.01,    "tick_value": 0.01},
    "XRP-USD":  {"point_value": 1.0,      "tick_size": 0.001,   "tick_value": 0.001},
}
DEFAULT_SPEC = {"point_value": 1.0, "tick_size": 0.01, "tick_value": 0.01}

VALID_INTERVALS = ["1m", "2m", "5m", "15m", "30m", "60m", "1d"]


def resolve_ticker(symbol: str) -> str:
    s = symbol.upper().strip()
    if s in FUTURES_MAP:
        return FUTURES_MAP[s]
    # Already looks like a yfinance ticker
    return s


# Max lookback in days per interval (Yahoo Finance limits)
INTERVAL_MAX_DAYS = {
    "1m": 7, "2m": 60, "5m": 60, "15m": 60, "30m": 60,
    "60m": 730, "1h": 730, "90m": 60, "1d": 9999, "5d": 9999,
}


def clamp_dates(interval: str, start: str, end: str):
    """Clamp start date to within Yahoo Finance's allowed lookback for the interval."""
    from datetime import date, timedelta
    max_days = INTERVAL_MAX_DAYS.get(interval, 60)
    today    = date.today()
    end_dt   = min(pd.to_datetime(end).date(), today)
    earliest = today - timedelta(days=max_days - 1)
    start_dt = max(pd.to_datetime(start).date(), earliest)
    if start_dt >= end_dt:
        start_dt = end_dt - timedelta(days=max(1, max_days // 2))
    return str(start_dt), str(end_dt)


def get_bars(symbol: str, interval: str, start: str, end: str):
    ticker = resolve_ticker(symbol)

    # Enforce Yahoo Finance lookback limits
    start, end = clamp_dates(interval, start, end)

    df = yf.download(ticker, start=start, end=end, interval=interval,
                     auto_adjust=True, progress=False)

    if df is None or df.empty:
        raise ValueError(
            f"No data returned for {ticker} ({interval}) from {start} to {end}.\n"
            f"Note: Yahoo Finance only provides ~60 days of intraday data. "
            f"Dates were auto-adjusted to {start} → {end}. "
            f"Try switching to '1h' or '1d' for longer history."
        )

    # Flatten MultiIndex columns — yfinance 1.2.x returns (Price, Ticker) tuples
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0].lower() for c in df.columns]
    else:
        df.columns = [c.lower() if isinstance(c, str) else str(c).lower() for c in df.columns]

    df.index = pd.to_datetime(df.index)

    # Convert to Eastern Time
    if df.index.tz is not None:
        df.index = df.index.tz_convert("America/New_York")
    else:
        df.index = df.index.tz_localize("UTC").tz_convert("America/New_York")

    # Keep only OHLCV; drop rows with any NaN
    cols = [c for c in ["open", "high", "low", "close", "volume"] if c in df.columns]
    df = df[cols].dropna()
    df = df.sort_index()

    if df.empty:
        raise ValueError(
            f"Data downloaded for {ticker} but all rows were empty after cleaning. "
            f"Try a different interval or symbol."
        )

    return df, ticker


def get_contract_spec(ticker: str) -> dict:
    return CONTRACT_SPECS.get(ticker, DEFAULT_SPEC)


def parse_csv_data(csv_text: str, symbol: str):
    """Parse uploaded CSV text into a OHLCV DataFrame.

    Accepts any CSV with columns date/datetime/time + open/high/low/close/volume.
    Returns (df, ticker) where ticker is resolved from symbol for spec lookup.
    """
    try:
        df = pd.read_csv(io.StringIO(csv_text))
    except Exception as e:
        raise ValueError(f"Could not parse CSV: {e}")

    df.columns = [c.strip().lower() for c in df.columns]

    # NinjaTrader exports sometimes split datetime into separate 'date' and 'time' columns
    if "date" in df.columns and "time" in df.columns:
        df.index = pd.to_datetime(df["date"].astype(str) + " " + df["time"].astype(str))
        df = df.drop(columns=["date", "time"])
    else:
        time_col = next((c for c in ["datetime", "date", "time", "timestamp"] if c in df.columns), None)
        if time_col is None:
            raise ValueError(
                "CSV must have a date/time column named 'date', 'datetime', 'time', or 'timestamp'. "
                f"Found columns: {list(df.columns)}"
            )
        df.index = pd.to_datetime(df[time_col])
        df = df.drop(columns=[time_col])

    # Rename common aliases to standard names
    aliases = {"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume",
               "vol": "volume"}
    df = df.rename(columns=aliases)

    required = ["open", "high", "low", "close"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(
            f"CSV is missing required columns: {missing}. "
            f"Found columns: {list(df.columns)}"
        )

    if "volume" not in df.columns:
        df["volume"] = 0.0

    df = df[["open", "high", "low", "close", "volume"]].apply(pd.to_numeric, errors="coerce")
    df = df.dropna(subset=["open", "high", "low", "close"]).sort_index()

    if df.empty:
        raise ValueError("CSV contained no valid OHLCV rows after parsing.")

    ticker = resolve_ticker(symbol)
    return df, ticker
