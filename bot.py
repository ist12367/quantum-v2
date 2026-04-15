"""
bot.py — Quantum Scan Pro Cloud Bot
Render.com'da 7/24 çalışır.
- Telegram'dan komut alır (/start_scan, /stop_scan, /set, /ayarlar...)
- ALL_POS sinyallerini gönderir
- TP1/SL kapanışlarında bildirim gönderir
- Her gün EU 20:00'da günlük rapor gönderir

Kurulum:
  TELEGRAM_TOKEN   = env var
  TELEGRAM_CHAT_ID = env var
"""
import os, time, logging, threading, requests
from datetime import datetime, timezone
from core import (
    run_scan, add_signal, get_stats, load_settings,
    update_setting, save_settings, TF_CONFIG
)
from messages import (
    signal_message, win_message, loss_message,
    daily_report, settings_message, status_message, winrate_message
)

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("QuantumBot")

# ── Telegram ayarları env'den al, yoksa settings.json'dan ────────────────────
def get_token():
    return os.environ.get("TELEGRAM_TOKEN","") or load_settings().get("tg_token","")

def get_chat_id():
    return os.environ.get("TELEGRAM_CHAT_ID","") or load_settings().get("tg_chat_id","")

# ══════════════════════════════════════════════════════════════════════════════
# TELEGRAM API
# ══════════════════════════════════════════════════════════════════════════════
_last_update_id = 0

def tg_post(method, data):
    token = get_token()
    if not token: return None
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/{method}",
            json=data, timeout=15)
        return r.json() if r.status_code==200 else None
    except Exception as e:
        log.error(f"Telegram API hatası: {e}")
        return None

def send(text, chat_id=None):
    cid = chat_id or get_chat_id()
    if not cid: return False
    result = tg_post("sendMessage", {
        "chat_id": cid, "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    })
    return result and result.get("ok")

def get_updates():
    global _last_update_id
    result = tg_post("getUpdates", {
        "offset": _last_update_id+1,
        "timeout": 20,
        "allowed_updates": ["message"],
    })
    if not result or not result.get("ok"):
        return []
    updates = result.get("result",[])
    if updates:
        _last_update_id = updates[-1]["update_id"]
    return updates

# ══════════════════════════════════════════════════════════════════════════════
# KOMUT İŞLEYİCİ
# ══════════════════════════════════════════════════════════════════════════════
def handle_command(text: str):
    """Telegram komutunu işle, yanıt metni döndür."""
    text = text.strip()
    s    = load_settings()

    # /start_scan
    if text in ("/start_scan", "/start"):
        update_setting("running", True)
        return (
            "▶️ <b>Tarama başlatıldı!</b>\n"
            f"TF: {s['tf']}  |  Aralık: {s['interval']}dk  |  Min koşul: {s['min_cond']}/6"
        )

    # /stop_scan
    if text in ("/stop_scan", "/stop"):
        update_setting("running", False)
        return "⏹ <b>Tarama durduruldu.</b>"

    # /ayarlar
    if text == "/ayarlar":
        return settings_message(s)

    # /winrate
    if text == "/winrate":
        return winrate_message(get_stats())

    # /rapor
    if text == "/rapor":
        return daily_report()

    # /durum
    if text == "/durum":
        try:
            signals, _ = run_scan(s)
            return status_message(signals, s["tf"], get_stats())
        except Exception as e:
            return f"❌ Tarama hatası: {e}"

    # /set <key> <value>
    if text.startswith("/set "):
        parts = text.split()
        if len(parts) < 3:
            return "❌ Format: /set <anahtar> <değer>\nÖrnek: /set tf 1h"
        key, val = parts[1].lower(), parts[2].lower()

        if key == "tf":
            if val not in TF_CONFIG:
                return f"❌ Geçersiz TF. Seçenekler: {', '.join(TF_CONFIG.keys())}"
            update_setting("tf", val)
            return f"✅ Timeframe → <b>{val}</b>"

        if key == "interval":
            try:
                v = int(val)
                if v<1 or v>1440: raise ValueError
                update_setting("interval", v)
                return f"✅ Aralık → <b>{v} dk</b>"
            except:
                return "❌ Geçersiz değer. Örnek: /set interval 15"

        if key in ("minkosul","min_cond","minkoşul"):
            try:
                v = int(val)
                if v<0 or v>6: raise ValueError
                update_setting("min_cond", v)
                return f"✅ Min koşul → <b>{v}/6</b>"
            except:
                return "❌ 0-6 arası bir sayı gir."

        if key == "pineonly":
            v = val in ("on","true","evet","1")
            update_setting("pine_only", v)
            return f"✅ Sadece 6/6 → <b>{'Açık' if v else 'Kapalı'}</b>"

        return f"❌ Bilinmeyen anahtar: {key}\nKullanılabilir: tf, interval, minkosul, pineonly"

    # /help
    if text in ("/help", "/yardim"):
        return settings_message(s)

    return None   # bilinmeyen komut

# ══════════════════════════════════════════════════════════════════════════════
# POLLING — Telegram'dan komut dinle
# ══════════════════════════════════════════════════════════════════════════════
def polling_loop():
    log.info("Telegram polling başladı.")
    while True:
        try:
            updates = get_updates()
            for upd in updates:
                msg  = upd.get("message",{})
                text = msg.get("text","")
                cid  = msg.get("chat",{}).get("id")
                if not text or not cid: continue
                log.info(f"Komut alındı: {text}")
                reply = handle_command(text)
                if reply:
                    send(reply, str(cid))
        except Exception as e:
            log.error(f"Polling hatası: {e}")
            time.sleep(5)
        time.sleep(1)

# ══════════════════════════════════════════════════════════════════════════════
# TARAMA DÖNGÜSÜ
# ══════════════════════════════════════════════════════════════════════════════
def scan_loop():
    sent_set    = set()
    last_report = -1

    log.info("Tarama döngüsü başladı.")

    while True:
        s = load_settings()

        # Günlük rapor kontrolü (EU 20:00 = UTC 18:00)
        now_utc = datetime.now(timezone.utc)
        offset  = s.get("report_tz_offset", 2)
        local_hour = (now_utc.hour + offset) % 24
        report_hour = s.get("report_hour", 20)
        day_key = now_utc.strftime("%Y-%m-%d")

        if local_hour == report_hour and last_report != day_key:
            try:
                send(daily_report())
                last_report = day_key
                log.info("Günlük rapor gönderildi.")
            except Exception as e:
                log.error(f"Rapor hatası: {e}")

        # Tarama aktif değilse bekle
        if not s.get("running", False):
            time.sleep(30)
            continue

        try:
            log.info(f"Tarama [{s['tf']}] başlıyor...")
            signals, closed = run_scan(s)
            log.info(f"{len(signals)} sonuç, ALL_POS: {sum(1 for x in signals if x['all_positive'])}")

            # ── Kapanan sinyaller bildirimi ───────────────────────────────────
            for cs in closed:
                if cs["result"] == "WIN":
                    send(win_message(cs))
                    log.info(f"WIN bildirimi: {cs['sym']} +%{cs['pnl_pct']}")
                elif cs["result"] == "LOSS":
                    send(loss_message(cs))
                    log.info(f"LOSS bildirimi: {cs['sym']} %{cs['pnl_pct']}")

            # ── Yeni ALL_POS sinyalleri ───────────────────────────────────────
            stats = get_stats()
            for sig in signals:
                if not sig["all_positive"]: continue
                key = f"{sig['sym']}_{s['tf']}"
                if key in sent_set: continue

                entry = add_signal(sig, s["tf"])
                if entry is None: continue   # zaten açık kayıt var

                msg = signal_message(sig, s["tf"], stats)
                if send(msg):
                    sent_set.add(key)
                    log.info(f"Sinyal gönderildi: {sig['sym']} ML:{sig['ml_prob']}%")

            # Sent set'i periyodik temizle
            if len(sent_set) > 200:
                sent_set.clear()

        except Exception as e:
            log.error(f"Tarama hatası: {e}")
            import traceback; log.error(traceback.format_exc())

        interval = s.get("interval", 15)
        log.info(f"{interval} dakika bekleniyor...")
        time.sleep(interval * 60)

# ══════════════════════════════════════════════════════════════════════════════
# BAŞLAT
# ══════════════════════════════════════════════════════════════════════════════
def main():
    log.info("="*55)
    log.info("⚡ Quantum Scan Pro Cloud Bot v2 başlatıldı")
    log.info("="*55)

    token = get_token()
    if not token:
        log.error("TELEGRAM_TOKEN env değişkeni eksik!")
        return

    s = load_settings()
    # Env'den token/chat_id varsa settings'e yaz
    if os.environ.get("TELEGRAM_TOKEN"):
        s["tg_token"]   = os.environ["TELEGRAM_TOKEN"]
    if os.environ.get("TELEGRAM_CHAT_ID"):
        s["tg_chat_id"] = os.environ["TELEGRAM_CHAT_ID"]
    save_settings(s)

    # Başlangıç mesajı
    send(
        "⚡ <b>Quantum Scan Pro Bot Aktif</b>\n"
        f"TF: {s['tf']}  |  Aralık: {s['interval']}dk\n"
        f"Durum: {'▶️ Çalışıyor' if s.get('running') else '⏹ Bekliyor'}\n\n"
        "Başlatmak için: /start_scan\n"
        "Ayarlar için: /ayarlar"
    )

    # Polling ayrı thread'de
    t = threading.Thread(target=polling_loop, daemon=True)
    t.start()

    # Tarama ana thread'de
    scan_loop()

if __name__ == "__main__":
    main()
