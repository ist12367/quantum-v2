"""
core.py — Quantum Scan Pro v2
Ortak motor: tarama, ML, win-rate, ayarlar
"""
import math, json, os, time, requests
from datetime import datetime, timezone

# ── Dosya yolları ─────────────────────────────────────────────────────────────
DB_FILE       = os.environ.get("DB_FILE",       "signals_db.json")
SETTINGS_FILE = os.environ.get("SETTINGS_FILE", "settings.json")

# ── TradingView ───────────────────────────────────────────────────────────────
TV_SCAN_URL = "https://scanner.tradingview.com/crypto/scan"
TV_HEADERS  = {
    "User-Agent":   "Mozilla/5.0",
    "Accept":       "application/json",
    "Content-Type": "application/json",
    "Origin":       "https://www.tradingview.com",
    "Referer":      "https://www.tradingview.com/",
}
TF_CONFIG = {
    "5m":  {"res":"5",   "prefix":"|5"},
    "15m": {"res":"15",  "prefix":"|15"},
    "30m": {"res":"30",  "prefix":"|30"},
    "1h":  {"res":"60",  "prefix":"|60"},
    "4h":  {"res":"240", "prefix":"|240"},
    "1D":  {"res":"D",   "prefix":""},
}

# ── Varsayılan ayarlar ────────────────────────────────────────────────────────
DEFAULT_SETTINGS = {
    "tf":           "1h",
    "interval":     15,       # dakika
    "min_cond":     5,        # 0-6
    "pine_only":    False,
    "tg_token":     "",
    "tg_chat_id":   "",
    "running":      False,
    "report_hour":  20,       # EU 20:00 = UTC 18:00 için offset ayarla
    "report_tz_offset": 2,    # UTC+2 (yaz saati) veya 1 (kış)
}

DEFAULT_WEIGHTS = {
    "c_vol":1.5,"c_rsi":1.4,"c_macd":1.3,
    "c_ma50":1.2,"c_dmi":1.2,"c_mom":1.0,
    "vol_mag":0.8,"rsi_pos":0.7,"adx_str":0.6,"bb_sq":0.5,
}

# ══════════════════════════════════════════════════════════════════════════════
# AYARLAR
# ══════════════════════════════════════════════════════════════════════════════
def load_settings():
    try:
        with open(SETTINGS_FILE) as f:
            s = json.load(f)
        # Eksik anahtarları varsayılanla doldur
        for k, v in DEFAULT_SETTINGS.items():
            if k not in s:
                s[k] = v
        return s
    except:
        return DEFAULT_SETTINGS.copy()

def save_settings(s):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(s, f, indent=2)

def update_setting(key, value):
    s = load_settings()
    s[key] = value
    save_settings(s)
    return s

# ══════════════════════════════════════════════════════════════════════════════
# VERİTABANI
# ══════════════════════════════════════════════════════════════════════════════
def load_db():
    try:
        with open(DB_FILE) as f:
            return json.load(f)
    except:
        return {"signals": [], "ml_weights": DEFAULT_WEIGHTS.copy()}

def save_db(db):
    try:
        with open(DB_FILE, "w") as f:
            json.dump(db, f, indent=2)
    except: pass

def load_weights():
    db = load_db()
    w  = DEFAULT_WEIGHTS.copy()
    w.update(db.get("ml_weights", {}))
    return w

def save_weights(w):
    db = load_db()
    db["ml_weights"] = w
    save_db(db)

def add_signal(sig, tf):
    db = load_db()
    for s in db["signals"]:
        if s["sym"]==sig["sym"] and s["tf"]==tf and s["result"]=="OPEN":
            return None
    entry = {
        "id":       f"{sig['sym']}_{tf}_{int(time.time())}",
        "sym":      sig["sym"], "tf": tf,
        "entry":    sig["price"],
        "tp1":      sig["tp1"], "sl": sig["sl"],
        "tp1_pct":  sig["tp1_pct"],
        "ts_open":  datetime.now(timezone.utc).isoformat(),
        "ts_close": None, "result": "OPEN", "pnl_pct": 0.0,
        "features": {k: sig.get(k,False)
                     for k in ["c_vol","c_rsi","c_macd","c_ma50","c_dmi","c_mom"]},
    }
    db["signals"].append(entry)
    save_db(db)
    return entry

def close_signals(price_map: dict):
    """Açık sinyalleri kontrol et, TP1/SL'e değdiyse kapat. Kapanan sinyalleri döndür."""
    db      = load_db()
    closed  = []
    updated = False
    for sig in db["signals"]:
        if sig["result"] != "OPEN": continue
        price = price_map.get(sig["sym"])
        if price is None: continue
        if price >= sig["tp1"]:
            sig["result"]   = "WIN"
            sig["ts_close"] = datetime.now(timezone.utc).isoformat()
            sig["pnl_pct"]  = round((sig["tp1"]-sig["entry"])/sig["entry"]*100, 2)
            closed.append(sig)
            updated = True
        elif price <= sig["sl"]:
            sig["result"]   = "LOSS"
            sig["ts_close"] = datetime.now(timezone.utc).isoformat()
            sig["pnl_pct"]  = round((sig["sl"]-sig["entry"])/sig["entry"]*100, 2)
            closed.append(sig)
            updated = True
    if updated:
        save_db(db)
        _retrain(db)
    return closed

def _retrain(db):
    closed = [s for s in db["signals"] if s.get("result") in ("WIN","LOSS")]
    if len(closed) < 5: return
    w  = load_weights()
    lr = 0.05
    for sig in closed[-20:]:
        label = 1 if sig["result"]=="WIN" else -1
        for feat, active in sig.get("features",{}).items():
            if feat in w and active:
                w[feat] = round(max(0.1, min(5.0, w[feat]+lr*label)), 3)
    save_weights(w)

def get_stats():
    db     = load_db()
    closed = [s for s in db["signals"] if s.get("result") in ("WIN","LOSS")]
    open_n = sum(1 for s in db["signals"] if s.get("result")=="OPEN")
    if not closed:
        return {"total":0,"wins":0,"losses":0,"open":open_n,
                "winrate":0.0,"avg_gain":0.0,"avg_loss":0.0,"expectancy":0.0}
    wins   = [s for s in closed if s["result"]=="WIN"]
    losses = [s for s in closed if s["result"]=="LOSS"]
    avg_g  = sum(s.get("pnl_pct",0) for s in wins)   / max(len(wins),1)
    avg_l  = sum(s.get("pnl_pct",0) for s in losses) / max(len(losses),1)
    wr     = len(wins)/len(closed)*100
    exp    = (wr/100*avg_g)+((1-wr/100)*avg_l)
    return {
        "total":len(closed),"wins":len(wins),"losses":len(losses),"open":open_n,
        "winrate":round(wr,1),"avg_gain":round(avg_g,2),
        "avg_loss":round(avg_l,2),"expectancy":round(exp,2),
    }

def get_today_signals():
    """Bugün açılan sinyalleri döndür."""
    db    = load_db()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return [s for s in db["signals"] if s.get("ts_open","").startswith(today)]

# ══════════════════════════════════════════════════════════════════════════════
# TARAMA MOTORU
# ══════════════════════════════════════════════════════════════════════════════
def safe_float(v, d=0.0):
    try:    return float(v) if v is not None else d
    except: return d

def sigmoid(x):
    return 1/(1+math.exp(-max(-60,min(60,x))))

def fmt_price(v):
    if v==0: return "0"
    return f"{v:.8f}".rstrip("0").rstrip(".")

def build_columns(prefix):
    p = prefix
    return [
        "name", f"close{p}", f"change{p}", f"volume{p}", f"volume_change{p}",
        "RSI","MACD.macd","MACD.signal","Mom","SMA50",
        "ADX","ADX+DI","ADX-DI","ATR","EMA8","EMA21",
        "BB.upper","BB.lower",f"high{p}",f"low{p}","CCI20",
    ]

def compute_signal(d, weights=None):
    if weights is None: weights = load_weights()
    price=safe_float(d[1]); change=safe_float(d[2]); vol_chg=safe_float(d[4])
    rsi=safe_float(d[5]); macd=safe_float(d[6]); sig_line=safe_float(d[7])
    mom=safe_float(d[8]); ma50=safe_float(d[9]); adx=safe_float(d[10])
    di_p=safe_float(d[11]); di_m=safe_float(d[12]); atr=safe_float(d[13])
    ema8=safe_float(d[14]); ema21=safe_float(d[15])
    bb_up=safe_float(d[16]); bb_low=safe_float(d[17])
    h=safe_float(d[18]); l=safe_float(d[19]); cci=safe_float(d[20])
    if price<=0: return None

    c1=vol_chg>=5; c2=rsi>55; c3=macd>sig_line
    c4=price>ma50; c5=di_p>di_m; c6=mom>0
    all_pos=c1 and c2 and c3 and c4 and c5 and c6
    cmet=sum([c1,c2,c3,c4,c5,c6])

    if atr==0: atr=price*0.02
    pump_pct=max(3.0,(atr/price)*100*3.5)

    hi_f=max(h,price); lo_f=l if l>0 else price*0.92
    s50=hi_f-(hi_f-lo_f)*0.5

    atr_pct=(atr/price)*100 if price>0 else 0
    is_par=abs(cci)<15 and atr_pct<2.0
    rsi_div=rsi<40 and c3
    macd_div=macd<0 and c3

    vol_mag=min(1.0,vol_chg/200.0)
    rsi_pos=1.0 if 55<rsi<70 else 0.0
    adx_str=1.0 if adx>25 else 0.0
    bb_sq=1.0 if is_par else 0.0
    ml_score=(
        weights["c_vol"]*int(c1)+weights["c_rsi"]*int(c2)+
        weights["c_macd"]*int(c3)+weights["c_ma50"]*int(c4)+
        weights["c_dmi"]*int(c5)+weights["c_mom"]*int(c6)+
        weights["vol_mag"]*vol_mag+weights["rsi_pos"]*rsi_pos+
        weights["adx_str"]*adx_str+weights["bb_sq"]*bb_sq
    )
    max_s=sum(weights.values())
    ml_prob=round((ml_score/max_s)*100,1) if max_s>0 else 0.0

    sl=price-atr*1.5; tp1=price+atr*2.0; tp2=price*(1+pump_pct/100)

    if   all_pos:     raw="🟢 PUMP ONAYI"
    elif is_par:      raw="⚡ KIRILIM"
    elif rsi_div:     raw="🔄 RSI DIV"
    elif macd_div:    raw="🔄 MACD DIV"
    else:             raw="📊 İZLEMEDE"

    return dict(
        sym=str(d[0]).replace("MEXC:","").replace("USDT",""),
        price=price, change=change, vol_chg_pct=vol_chg,
        rsi=rsi, adx=adx, di_plus=di_p, di_minus=di_m,
        macd_line=macd, signal_line=sig_line, mom=mom,
        atr=atr, pump_target_pct=pump_pct,
        sl=sl, tp1=tp1, tp2=tp2,
        tp1_pct=round((tp1-price)/price*100,2),
        tp2_pct=round((tp2-price)/price*100,2),
        sl_pct=round((sl-price)/price*100,2),
        all_positive=all_pos, conditions_met=cmet,
        is_parallel=is_par, rsi_div=rsi_div, macd_div=macd_div,
        fibo_high=hi_f, fibo_50=s50, fibo_low=lo_f,
        sig_type_raw=raw, ml_prob=ml_prob,
        c_vol=c1,c_rsi=c2,c_macd=c3,c_ma50=c4,c_dmi=c5,c_mom=c6,
    )

def run_scan(settings=None):
    if settings is None: settings = load_settings()
    tf_name = settings["tf"]
    cfg     = TF_CONFIG.get(tf_name, TF_CONFIG["1h"])
    weights = load_weights()

    # ── Sütun stratejisi ──────────────────────────────────────────────────────
    # TradingView Scanner'da:
    #   - Teknik göstergeler (RSI, MACD, ATR, ADX, SMA, EMA, BB, CCI, Mom)
    #     "resolution" parametresiyle seçilen TF'te hesaplanır → prefix gerekmez
    #   - Ham veri (close, volume, change, high, low) her zaman günlük döner
    #     → doğru TF için "close|60", "volume|60" gibi prefix şart
    #   - 1D seçilince prefix yok, zaten günlük
    #
    # Prefix'li sütunlar 400 verirse: TF bazlı alternatif sütun adları dene.
    # TV bazı hesap tiplerinde farklı kabul ediyor.

    p   = cfg["prefix"]   # örn: "|60"  ya da ""
    res = cfg["res"]

    # Teknik göstergeler: resolution ile geliyor, prefix yok
    # Ham veriler: prefix ile
    cols_primary = [
        "name",
        f"close{p}",           # fiyat
        f"change{p}",          # % değişim
        f"volume{p}",          # hacim
        f"volume_change{p}",   # hacim değişim %
        "RSI",                 # RSI(14)       — resolution ile ✓
        "MACD.macd",           # MACD          — resolution ile ✓
        "MACD.signal",         # Signal        — resolution ile ✓
        "Mom",                 # Momentum      — resolution ile ✓
        "SMA50",               # SMA50         — resolution ile ✓
        "ADX",                 # ADX           — resolution ile ✓
        "ADX+DI",              # DI+           — resolution ile ✓
        "ADX-DI",              # DI-           — resolution ile ✓
        "ATR",                 # ATR(14)       — resolution ile ✓
        "EMA8",                # EMA8          — resolution ile ✓
        "EMA21",               # EMA21         — resolution ile ✓
        "BB.upper",            # BB Upper      — resolution ile ✓
        "BB.lower",            # BB Lower      — resolution ile ✓
        f"high{p}",            # yüksek
        f"low{p}",             # düşük
        "CCI20",               # CCI           — resolution ile ✓
    ]

    # Fallback: prefix olmadan, tüm göstergeler resolution ile gelir
    # (ham veri günlük olacak ama teknik göstergeler doğru TF'te)
    cols_fallback = [
        "name","close","change","volume","volume_change",
        "RSI","MACD.macd","MACD.signal","Mom","SMA50",
        "ADX","ADX+DI","ADX-DI","ATR","EMA8","EMA21",
        "BB.upper","BB.lower","high","low","CCI20",
    ]

    sess = requests.Session()
    sess.headers.update(TV_HEADERS)

    def make_payload(cols):
        sort_col = f"volume_change{p}" if p and cols == cols_primary else "volume_change"
        return {
            "filter":[
                {"left":"exchange","operation":"equal","right":"MEXC"},
                {"left":"is_primary","operation":"equal","right":True},
            ],
            "columns": cols,
            "sort":    {"sortBy": sort_col, "sortOrder":"desc"},
            "range":   [0, 500],
            "resolution": res,   # ← TÜM göstergeler bu TF'te hesaplanır
        }

    # Önce prefix'li dene
    r = sess.post(TV_SCAN_URL, json=make_payload(cols_primary), timeout=30)

    if r.status_code == 400:
        # Prefix desteklenmiyorsa prefix'siz dene
        # Teknik göstergeler yine de resolution'a göre gelir (RSI 5m, MACD 5m vs)
        # Sadece fiyat/hacim/değişim verileri günlük olacak (kaçınılmaz kısıt)
        r = sess.post(TV_SCAN_URL, json=make_payload(cols_fallback), timeout=30)

    r.raise_for_status()
    raw = r.json().get("data", [])
    signals = []
    cols_len = len(cols_primary)   # her iki listede de 21 sütun var

    for item in raw:
        d = item.get("d", [])
        while len(d) < cols_len: d.append(None)
        price = safe_float(d[1])
        if price <= 0: continue
        sig = compute_signal(d, weights)
        if sig is None: continue
        if settings.get("pine_only") and not sig["all_positive"]: continue
        if sig["conditions_met"] < settings.get("min_cond", 4): continue
        sig["_tf"]  = tf_name
        sig["_res"] = res
        signals.append(sig)

    price_map = {s["sym"]: s["price"] for s in signals}
    closed    = close_signals(price_map)
    signals.sort(key=lambda x: (x["all_positive"], x["ml_prob"]), reverse=True)
    return signals, closed
