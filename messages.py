"""
messages.py — Telegram mesaj şablonları
"""
from datetime import datetime, timezone
from core import fmt_price, get_stats, get_today_signals

# ══════════════════════════════════════════════════════════════════════════════
def signal_message(sig, tf, stats):
    """Yeni ALL_POS sinyali mesajı."""
    ts = datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M UTC")
    cond = (
        f"{'✅' if sig['c_vol'] else '❌'}Vol  "
        f"{'✅' if sig['c_rsi'] else '❌'}RSI  "
        f"{'✅' if sig['c_macd'] else '❌'}MACD  "
        f"{'✅' if sig['c_ma50'] else '❌'}MA50  "
        f"{'✅' if sig['c_dmi'] else '❌'}DMI  "
        f"{'✅' if sig['c_mom'] else '❌'}Mom"
    )
    wr = (f"Win Rate: {stats['winrate']}%  ({stats['wins']}W/{stats['losses']}L)"
          if stats["total"]>0 else "Win Rate: Henüz veri yok")
    return (
        f"🟢 <b>PUMP ONAYI — #{sig['sym']}USDT</b>\n"
        f"🕐 {tf}  |  ⏰ {ts}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>Fiyat:</b>  <code>{fmt_price(sig['price'])}</code>\n"
        f"📈 <b>Değişim:</b>  %{sig['change']:.2f}\n"
        f"📦 <b>Hacim Değ:</b>  %{sig['vol_chg_pct']:.1f}\n"
        f"🤖 <b>ML Skoru:</b>  %{sig['ml_prob']}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🎯 <b>ATR Hedef:</b>  %{sig['pump_target_pct']:.2f}\n"
        f"🛑 <b>Stop Loss:</b>  <code>{fmt_price(sig['sl'])}</code>  "
        f"<i>(%{sig['sl_pct']:.2f})</i>\n"
        f"✅ <b>TP1:</b>  <code>{fmt_price(sig['tp1'])}</code>  "
        f"<b>(+%{sig['tp1_pct']:.2f})</b>\n"
        f"🚀 <b>TP2:</b>  <code>{fmt_price(sig['tp2'])}</code>  "
        f"<b>(+%{sig['tp2_pct']:.2f})</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📐 <b>Koşullar:</b>  {cond}\n"
        f"📊 RSI:{sig['rsi']:.1f}  ADX:{sig['adx']:.1f}  "
        f"DI+:{sig['di_plus']:.1f} / DI-:{sig['di_minus']:.1f}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 {wr}\n"
        f"<i>⚡ Quantum Scan Pro</i>"
    )

# ══════════════════════════════════════════════════════════════════════════════
def win_message(closed_sig):
    """TP1'e ulaşıldığında gönderilecek kutlama mesajı."""
    stars = "⭐️" * min(5, max(1, int(closed_sig["pnl_pct"] / 2)))
    return (
        f"🏆✨ <b>TP1 HIT! — #{closed_sig['sym']}USDT</b> ✨🏆\n"
        f"{stars}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>Giriş:</b>   <code>{fmt_price(closed_sig['entry'])}</code>\n"
        f"🎯 <b>TP1:</b>     <code>{fmt_price(closed_sig['tp1'])}</code>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💵 <b>Kazanç:</b>  <b>+%{closed_sig['pnl_pct']:.2f}</b> 🚀\n"
        f"⏱ <b>TF:</b>  {closed_sig['tf']}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🎉 Tebrikler! Sinyal hedefe ulaştı.\n"
        f"<i>⚡ Quantum Scan Pro</i>"
    )

def loss_message(closed_sig):
    """Stop Loss'a ulaşıldığında gönderilecek mesaj."""
    return (
        f"🔴 <b>STOP LOSS — #{closed_sig['sym']}USDT</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>Giriş:</b>  <code>{fmt_price(closed_sig['entry'])}</code>\n"
        f"🛑 <b>SL:</b>     <code>{fmt_price(closed_sig['sl'])}</code>\n"
        f"📉 <b>Kayıp:</b>  %{closed_sig['pnl_pct']:.2f}\n"
        f"⏱ <b>TF:</b>  {closed_sig['tf']}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"<i>Risk yönetimi devrede. ⚡ Quantum Scan Pro</i>"
    )

# ══════════════════════════════════════════════════════════════════════════════
def daily_report():
    """Her gün EU 20:00'da gönderilecek günlük rapor."""
    stats   = get_stats()
    today   = get_today_signals()
    ts      = datetime.now(timezone.utc).strftime("%d.%m.%Y")

    today_wins   = [s for s in today if s.get("result")=="WIN"]
    today_losses = [s for s in today if s.get("result")=="LOSS"]
    today_open   = [s for s in today if s.get("result")=="OPEN"]

    # Bugünün win rate'i
    today_closed = today_wins + today_losses
    today_wr = round(len(today_wins)/len(today_closed)*100,1) if today_closed else 0

    # Performans yıldızı
    if stats["winrate"] >= 70:   perf = "🌟🌟🌟 Mükemmel"
    elif stats["winrate"] >= 55: perf = "⭐️⭐️ İyi"
    elif stats["winrate"] >= 40: perf = "⭐️ Orta"
    else:                        perf = "📊 Gelişiyor"

    # Beklenti yorumu
    if stats["expectancy"] > 0:  exp_txt = f"+%{stats['expectancy']} 📈 Pozitif"
    else:                         exp_txt = f"%{stats['expectancy']} 📉 Negatif"

    today_lines = ""
    for s in today[:8]:   # max 8 sinyal listele
        icon = "✅" if s.get("result")=="WIN" else ("❌" if s.get("result")=="LOSS" else "🔵")
        pnl  = f"+%{s['pnl_pct']:.2f}" if s.get("result")=="WIN" else (
               f"%{s['pnl_pct']:.2f}" if s.get("result")=="LOSS" else "Açık")
        today_lines += f"  {icon} #{s['sym']}  {pnl}\n"
    if not today_lines:
        today_lines = "  Bugün sinyal yok\n"

    return (
        f"📊 <b>GÜNLÜK RAPOR — {ts}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🏆 <b>Genel Performans</b>\n"
        f"  Win Rate:    <b>{stats['winrate']}%</b>  {perf}\n"
        f"  Toplam:      {stats['total']} sinyal\n"
        f"  ✅ Kazanan:  {stats['wins']}\n"
        f"  ❌ Kaybeden: {stats['losses']}\n"
        f"  🔵 Açık:     {stats['open']}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💹 <b>Bugün</b>\n"
        f"  Win Rate:    <b>{today_wr}%</b>\n"
        f"  ✅ Kazanan:  {len(today_wins)}\n"
        f"  ❌ Kaybeden: {len(today_losses)}\n"
        f"  🔵 Açık:     {len(today_open)}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📈 <b>Kazanç Analizi</b>\n"
        f"  Ort. Kazanç:  +%{stats['avg_gain']}\n"
        f"  Ort. Kayıp:   %{stats['avg_loss']}\n"
        f"  Beklenti:     {exp_txt}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📋 <b>Bugünün Sinyalleri</b>\n"
        f"{today_lines}"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"<i>⚡ Quantum Scan Pro — Gece iyi çalışmalar!</i>"
    )

# ══════════════════════════════════════════════════════════════════════════════
def settings_message(s):
    """Mevcut ayarları göster."""
    status = "▶️ Çalışıyor" if s.get("running") else "⏹ Durduruldu"
    return (
        f"⚙️ <b>MEVCUT AYARLAR</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📡 Durum:       <b>{status}</b>\n"
        f"🕐 Timeframe:   <b>{s['tf']}</b>\n"
        f"🔄 Aralık:      <b>{s['interval']} dk</b>\n"
        f"🎯 Min Koşul:   <b>{s['min_cond']}/6</b>\n"
        f"🔒 Sadece 6/6:  <b>{'Evet' if s['pine_only'] else 'Hayır'}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Komutlar:</b>\n"
        f"/start_scan — taramayı başlat\n"
        f"/stop_scan  — taramayı durdur\n"
        f"/set tf 1h  — timeframe değiştir\n"
        f"&nbsp;&nbsp;<i>(5m / 15m / 30m / 1h / 4h / 1D)</i>\n"
        f"/set interval 15 — aralık (dk)\n"
        f"/set minkosul 5  — min koşul (0-6)\n"
        f"/set pineonly on — sadece 6/6\n"
        f"/winrate  — istatistikler\n"
        f"/durum    — anlık durum\n"
        f"/rapor    — günlük rapor\n"
        f"/ayarlar  — bu menü\n"
    )

def status_message(signals, tf, stats):
    """Anlık durum mesajı."""
    all_pos = [s for s in signals if s["all_positive"]]
    top3    = all_pos[:3]
    lines   = ""
    for s in top3:
        lines += (f"  🟢 #{s['sym']}  ML:%{s['ml_prob']}  "
                  f"TP1:+%{s['tp1_pct']:.2f}\n")
    if not lines:
        lines = "  Şu an ALL_POS sinyal yok\n"
    return (
        f"📡 <b>ANLIK DURUM</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🕐 TF: {tf}  |  Toplam: {len(signals)} sinyal\n"
        f"🟢 ALL_POS: {len(all_pos)}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Top 3 Sinyal:</b>\n{lines}"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 Win Rate: {stats['winrate']}%  "
        f"({stats['wins']}W/{stats['losses']}L)\n"
        f"<i>⚡ Quantum Scan Pro</i>"
    )

def winrate_message(stats):
    if stats["total"]==0:
        return "📊 <b>Win Rate</b>\nHenüz kapatılmış sinyal yok."
    if stats["winrate"]>=70:   bar="🟩🟩🟩🟩🟩"
    elif stats["winrate"]>=55: bar="🟩🟩🟩🟩⬜️"
    elif stats["winrate"]>=40: bar="🟩🟩🟩⬜️⬜️"
    else:                      bar="🟩🟩⬜️⬜️⬜️"
    return (
        f"📊 <b>WIN RATE RAPORU</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"{bar}  <b>{stats['winrate']}%</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"✅ Kazanan:   {stats['wins']}\n"
        f"❌ Kaybeden:  {stats['losses']}\n"
        f"🔵 Açık:      {stats['open']}\n"
        f"📋 Toplam:    {stats['total']}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📈 Ort. Kazanç:  +%{stats['avg_gain']}\n"
        f"📉 Ort. Kayıp:   %{stats['avg_loss']}\n"
        f"💡 Beklenti:     %{stats['expectancy']}\n"
        f"<i>⚡ Quantum Scan Pro</i>"
    )
