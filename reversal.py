"""Daily Bollinger reversal detection. Uses only completed OHLCV bars."""
import pandas as pd

BB_PERIOD = 20
BB_STD = 2.0
PIN_MIN_WICK = 0.60
PIN_MAX_BODY = 0.30
PIN_MAX_OPPOSITE_WICK = 0.20
REQUIRE_REENTRY = True

COLUMNS = ["Ticker", "Segnale", "Pattern", "Data", "Chiusura",
           "BB inferiore", "BB centrale", "BB superiore", "Estensione σ",
           "Contatto banda", "RSI2", "Volume relativo", "Volume medio 20G",
           "Controvalore medio 20G (M$)"]

def detect_reversal(bars, symbol):
    """bars: ascending, completed daily rows, columns open/high/low/close/volume."""
    if len(bars) < BB_PERIOD + 1:
        return None
    close = bars["close"]
    mid = close.rolling(BB_PERIOD).mean()
    sd = close.rolling(BB_PERIOD).std(ddof=0)
    lower, upper = mid - BB_STD * sd, mid + BB_STD * sd
    a, b = bars.iloc[-2], bars.iloc[-1]
    if pd.isna(sd.iloc[-1]) or pd.isna(sd.iloc[-2]) or min(sd.iloc[-1], sd.iloc[-2]) <= 0:
        return None
    o, h, l, c = map(float, [b.open, b.high, b.low, b.close])
    po, pc = float(a.open), float(a.close)
    width = h - l
    if width <= 0:
        return None
    body = abs(c-o)
    low_wick, high_wick = min(o,c)-l, h-max(o,c)
    pin_long = low_wick/width >= PIN_MIN_WICK and body/width <= PIN_MAX_BODY and high_wick/width <= PIN_MAX_OPPOSITE_WICK
    pin_short = high_wick/width >= PIN_MIN_WICK and body/width <= PIN_MAX_BODY and low_wick/width <= PIN_MAX_OPPOSITE_WICK
    engulf_long = pc < po and c > o and o <= pc and c >= po and (o < pc or c > po)
    engulf_short = pc > po and c < o and o >= pc and c <= po and (o > pc or c < po)
    current_low, previous_low = l <= lower.iloc[-1], a.low <= lower.iloc[-2]
    current_high, previous_high = h >= upper.iloc[-1], a.high >= upper.iloc[-2]
    inside = lower.iloc[-1] <= c <= upper.iloc[-1]
    if REQUIRE_REENTRY and not inside:
        return None
    long_patterns = []
    short_patterns = []
    if pin_long and current_low:
        long_patterns.append("Pin Bar")
    if engulf_long and (current_low or previous_low):
        long_patterns.append("Engulfing")
    if pin_short and current_high:
        short_patterns.append("Pin Bar")
    if engulf_short and (current_high or previous_high):
        short_patterns.append("Engulfing")
    if bool(long_patterns) == bool(short_patterns):
        return None  # none or ambiguous two-sided pattern
    is_long = bool(long_patterns)
    patterns = long_patterns if is_long else short_patterns
    current_touch = current_low if is_long else current_high
    prior_touch = previous_low if is_long else previous_high
    z_now = (mid.iloc[-1]-l)/sd.iloc[-1] if is_long else (h-mid.iloc[-1])/sd.iloc[-1]
    z_prev = (mid.iloc[-2]-a.low)/sd.iloc[-2] if is_long else (a.high-mid.iloc[-2])/sd.iloc[-2]
    use_previous = prior_touch and "Engulfing" in patterns
    z = max(z_now, z_prev) if use_previous else z_now
    touch = "Entrambe" if current_touch and use_previous else "Precedente" if use_previous else "Attuale"
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=0.5, adjust=False, min_periods=2).mean().iloc[-1]
    loss = (-delta.clip(upper=0)).ewm(alpha=0.5, adjust=False, min_periods=2).mean().iloc[-1]
    rsi = 100*gain/(gain+loss) if gain+loss > 0 else 50.0
    prev_vol = bars.volume.iloc[-21:-1].mean() if bars.volume.iloc[-21:-1].count() == 20 else float("nan")
    rel_vol = b.volume/prev_vol if pd.notna(prev_vol) and prev_vol > 0 else float("nan")
    recent = bars.tail(20)
    avg_vol = recent.volume.mean() if recent.volume.count() == 20 else float("nan")
    turnover = (recent.close*recent.volume).mean()/1_000_000 if recent.volume.count() == 20 else float("nan")
    return {"Ticker": symbol, "Segnale": "LONG" if is_long else "SHORT",
            "Pattern": " + ".join(patterns), "Data": str(pd.Timestamp(bars.index[-1]).date()),
            "Chiusura": round(c,2), "BB inferiore": round(lower.iloc[-1],4),
            "BB centrale": round(mid.iloc[-1],4), "BB superiore": round(upper.iloc[-1],4),
            "Estensione σ": round(z,3), "Contatto banda": touch,
            "RSI2": round(rsi,2), "Volume relativo": round(rel_vol,2),
            "Volume medio 20G": round(avg_vol) if pd.notna(avg_vol) else None,
            "Controvalore medio 20G (M$)": round(turnover,2)}
