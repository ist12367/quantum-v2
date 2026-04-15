# ⚡ Quantum Scan Pro v2 — Kurulum

## Dosyalar
```
quantum_v2/
├── core.py        ← Tarama motoru + ML + win-rate + ayarlar
├── messages.py    ← Telegram mesaj şablonları
├── bot.py         ← Cloud bot (Render'da çalışır)
├── gui.py         ← Lokal arayüz (Mac'te çalışır)
├── requirements.txt
└── render.yaml
```

---

## Mac'te Lokal GUI
```bash
cd ~/Downloads/quantum_v2
pip3 install requests
python3 gui.py
```

---

## Render.com Cloud Deploy (7/24)

### 1. GitHub'a yükle
```bash
cd ~/Downloads/quantum_v2
git init
git add .
git commit -m "quantum v2"
git branch -M main
git remote add origin https://github.com/KULLANICI/quantum-v2.git
git push -u origin main
```

### 2. Render kurulum
1. render.com → New → Background Worker
2. GitHub repoyu bağla
3. Environment Variables ekle:
   - TELEGRAM_TOKEN  = tokenin
   - TELEGRAM_CHAT_ID = chat id'n
4. Deploy

---

## Telegram Komutları

| Komut | Açıklama |
|-------|----------|
| `/start_scan` | Taramayı başlat |
| `/stop_scan`  | Taramayı durdur |
| `/ayarlar`    | Tüm ayarları göster |
| `/set tf 1h`  | Timeframe değiştir (5m/15m/1h/4h/1D) |
| `/set interval 15` | Kaç dakikada bir tara |
| `/set minkosul 5`  | Min koşul sayısı (0-6) |
| `/set pineonly on` | Sadece 6/6 koşul |
| `/winrate`    | Win-rate raporu |
| `/durum`      | Anlık tarama durumu |
| `/rapor`      | Günlük raporu şimdi gönder |

---

## Telegram Mesaj Türleri

- 🟢 **Yeni sinyal** → ALL_POS koşulları sağlandığında
- 🏆⭐️ **TP1 HIT** → Fiyat TP1'e ulaştığında yıldızlı kutlama
- 🔴 **Stop Loss** → SL'ye değdiğinde
- 📊 **Günlük rapor** → Her gün EU 20:00'da otomatik

---

## Saat Ayarı (Günlük Rapor)
`settings.json` içinde:
```json
"report_hour": 20,
"report_tz_offset": 2
```
`report_tz_offset`: UTC farkın. Türkiye yazın UTC+3 → 3 yaz.
Rapor UTC `20-offset` saatinde gönderilir.
