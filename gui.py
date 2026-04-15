"""
gui.py — Quantum Scan Pro Lokal Arayüz (Mac/Windows)
Çalıştır: python3 gui.py
"""
import threading
from datetime import datetime
import tkinter as tk
from tkinter import ttk, scrolledtext
from core import (
    run_scan, add_signal, get_stats, load_settings,
    update_setting, save_settings, load_weights, TF_CONFIG
)
from messages import signal_message, win_message, loss_message

try:
    import winsound
except ImportError:
    winsound = None

import requests

def send_telegram(text, token, chat_id, log_fn=None):
    if not token or not chat_id: return False
    try:
        int(chat_id)
    except:
        if log_fn: log_fn(f"❌ Chat ID hatalı: {chat_id}")
        return False
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id":chat_id,"text":text,
                  "parse_mode":"HTML","disable_web_page_preview":True},
            timeout=10)
        if r.status_code==200:
            if log_fn: log_fn(f"📱 Telegram: {text[:45]}…")
            return True
        else:
            err = r.json().get("description","")
            if log_fn: log_fn(f"❌ Telegram {r.status_code}: {err}")
            return False
    except Exception as e:
        if log_fn: log_fn(f"❌ Telegram: {e}")
        return False

def fmt(val, kind):
    if kind=="str":    return str(val)
    if kind=="float1": return f"{val:.1f}"
    if kind=="float2": return f"{val:.2f}"
    if kind=="price":
        if val==0: return "0"
        return f"{val:.8f}".rstrip("0").rstrip(".")
    if kind=="int":  return str(int(val))
    if kind=="bool": return "✅" if val else "❌"
    return str(val)

TABLE_COLS = [
    ("SEMBOL",   82, "sym",            "str"),
    ("ML%",      55, "ml_prob",        "float1"),
    ("FİYAT",   105, "price",          "price"),
    ("DEĞ%",     52, "change",         "float2"),
    ("SİNYAL",  130, "sig_type_raw",   "str"),
    ("ALL_POS",  58, "all_positive",   "bool"),
    ("KOŞUL/6",  52, "conditions_met", "int"),
    ("VOL%",     58, "vol_chg_pct",    "float1"),
    ("ATR%",     58, "pump_target_pct","float2"),
    ("STOP",    100, "sl",             "price"),
    ("SL%",      52, "sl_pct",         "float2"),
    ("TP1",     100, "tp1",            "price"),
    ("TP1%",     52, "tp1_pct",        "float2"),
    ("TP2",     100, "tp2",            "price"),
    ("TP2%",     52, "tp2_pct",        "float2"),
    ("RSI",      48, "rsi",            "float1"),
    ("ADX",      48, "adx",            "float1"),
    ("DI+",      48, "di_plus",        "float1"),
    ("DI-",      48, "di_minus",       "float1"),
    ("MOM",      50, "mom",            "float1"),
    ("KIRILIM",  58, "is_parallel",    "bool"),
]

class TelegramSettingsWin:
    def __init__(self, parent, s, on_save):
        self.win = tk.Toplevel(parent)
        self.win.title("📱 Telegram Ayarları")
        self.win.geometry("540x220")
        self.win.configure(bg="#010d12")
        self.win.attributes("-topmost", True)

        tok_var  = tk.StringVar(value=s.get("tg_token",""))
        chat_var = tk.StringVar(value=s.get("tg_chat_id",""))

        frm = tk.Frame(self.win, bg="#010d12")
        frm.pack(padx=20, pady=15, fill="x")

        def lbl(t,r):
            tk.Label(frm,text=t,bg="#010d12",fg="#446688",
                     font=("Courier",8),width=11,anchor="e").grid(row=r,column=0,pady=5)

        lbl("TOKEN:",0)
        tk.Entry(frm,textvariable=tok_var,width=48,bg="#011520",fg="#00ffcc",
                 insertbackground="#00ffcc",font=("Courier",8),
                 relief="flat").grid(row=0,column=1,padx=6)

        lbl("CHAT ID:",1)
        tk.Entry(frm,textvariable=chat_var,width=48,bg="#011520",fg="#00ffcc",
                 insertbackground="#00ffcc",font=("Courier",8),
                 relief="flat").grid(row=1,column=1,padx=6)

        self.status = tk.Label(self.win,text="",bg="#010d12",font=("Courier",8))
        self.status.pack()

        def test():
            ok = send_telegram("⚡ Quantum Scan Pro test mesajı ✅",
                               tok_var.get().strip(), chat_var.get().strip())
            self.status.config(text="✅ Başarılı!" if ok else "❌ Hata — token/chat_id kontrol et",
                               fg="#00ff88" if ok else "#ff5555")

        def save():
            s["tg_token"]   = tok_var.get().strip()
            s["tg_chat_id"] = chat_var.get().strip()
            save_settings(s)
            on_save(s)
            self.win.destroy()

        row = tk.Frame(self.win,bg="#010d12")
        row.pack(pady=6)
        tk.Button(row,text="🔌 Test",command=test,
                  bg="#002233",fg="#00ffcc",font=("Courier",8),
                  relief="flat",padx=10).pack(side="left",padx=6)
        tk.Button(row,text="💾 Kaydet",command=save,
                  bg="#002200",fg="#00ff88",font=("Courier",8),
                  relief="flat",padx=10).pack(side="left",padx=6)

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("QUANTUM SCAN PRO v2 — MEXC")
        self.root.configure(bg="#010d12")
        self.root.state("zoomed")

        self.s = load_settings()

        self.monitoring        = False
        self.scan_in_progress  = False
        self.initial_scan_done = False
        self.all_signals       = []
        self.sort_col          = "ml_prob"
        self.sort_asc          = False
        self.cooldown_set      = set()
        self.sent_tg_set       = set()
        self._scan_count       = 0

        self.tf_var        = tk.StringVar(value=self.s.get("tf","1h"))
        self.refresh_var   = tk.IntVar(value=self.s.get("interval",15))
        self.threshold_min = tk.IntVar(value=self.s.get("min_cond",4))
        self.pine_only_var = tk.BooleanVar(value=self.s.get("pine_only",False))
        self.tg_enabled    = tk.BooleanVar(value=bool(self.s.get("tg_token","")))

        self.f_sym    = tk.StringVar()
        self.f_sig    = tk.StringVar(value="TÜMÜ")
        self.f_allpos = tk.StringVar(value="TÜMÜ")
        self.f_minrsi = tk.StringVar(value="0")
        self.f_maxrsi = tk.StringVar(value="100")
        self.f_minvol = tk.StringVar(value="-9999")

        for v in (self.f_sym,self.f_sig,self.f_allpos,
                  self.f_minrsi,self.f_maxrsi,self.f_minvol):
            v.trace_add("write",lambda *_: self.root.after(50,self.apply_filter))

        self._build_ui()
        self._refresh_wr()
        self.log("⚡ Quantum Scan Pro v2 başlatıldı.")

    # ── UI ────────────────────────────────────────────────────────────────────
    def _build_ui(self):
        top = tk.Frame(self.root,bg="#010d12",pady=2)
        top.pack(fill="x",padx=6)

        tk.Label(top,text="⚡ QUANTUM SCAN PRO v2",
                 bg="#010d12",fg="#00d4ff",
                 font=("Courier",13,"bold")).pack(side="left",padx=4)
        self.tf_lbl = tk.Label(top,text=f"[{self.s.get('tf','1h')}]",
                                bg="#010d12",fg="#ffaa00",
                                font=("Courier",11,"bold"))
        self.tf_lbl.pack(side="left",padx=2)

        rc = tk.Frame(top,bg="#010d12")
        rc.pack(side="right")

        def lbl(t): return tk.Label(rc,text=t,bg="#010d12",fg="#446688",
                                    font=("Courier",8))

        lbl(" TF:").pack(side="left")
        tf_cb = ttk.Combobox(rc,textvariable=self.tf_var,
                              values=list(TF_CONFIG.keys()),
                              width=5,state="readonly")
        tf_cb.pack(side="left",padx=2)
        self.tf_var.trace_add("write",lambda *_: self.tf_lbl.config(
            text=f"[{self.tf_var.get()}]"))

        lbl(" ARALIK(dk):").pack(side="left")
        ttk.Spinbox(rc,from_=1,to=60,textvariable=self.refresh_var,
                    width=4).pack(side="left",padx=2)

        lbl(" MİN KOŞUL:").pack(side="left")
        ttk.Spinbox(rc,from_=0,to=6,textvariable=self.threshold_min,
                    width=3).pack(side="left",padx=2)

        tk.Checkbutton(rc,text=" Sadece ALL_POS",
                       variable=self.pine_only_var,
                       bg="#010d12",fg="#ffff44",
                       selectcolor="#1a1a00",
                       font=("Courier",8)).pack(side="left",padx=4)

        tk.Checkbutton(rc,text=" 📱",
                       variable=self.tg_enabled,
                       bg="#010d12",fg="#44aaff",
                       selectcolor="#001a33",
                       font=("Courier",8)).pack(side="left")

        tk.Button(rc,text="📱 Ayar",command=self._tg_settings,
                  bg="#001a33",fg="#44aaff",font=("Courier",8),
                  relief="flat",padx=5).pack(side="left",padx=2)

        tk.Button(rc,text="🔍 TARA",command=self.manual_scan,
                  bg="#002233",fg="#00ffcc",font=("Courier",8,"bold"),
                  relief="flat",padx=7).pack(side="left",padx=3)
        tk.Button(rc,text="▶ AUTO",command=self.start_monitor,
                  bg="#002200",fg="#00ff88",font=("Courier",8,"bold"),
                  relief="flat",padx=7).pack(side="left",padx=2)
        tk.Button(rc,text="⏹ DUR",command=self.stop_monitor,
                  bg="#220000",fg="#ff5555",font=("Courier",8,"bold"),
                  relief="flat",padx=7).pack(side="left",padx=2)

        # WIN-RATE
        wr = tk.Frame(self.root,bg="#00070d",pady=2)
        wr.pack(fill="x",padx=6)
        tk.Label(wr,text=" 📊 WIN RATE:",bg="#00070d",fg="#ffaa00",
                 font=("Courier",8,"bold")).pack(side="left")
        self.wr_vars={}
        for key,label,color in [
            ("winrate","Win%","#00ff88"),("wins","W","#00dd66"),
            ("losses","L","#ff5555"),("open","Açık","#aaaaaa"),
            ("total","Toplam","#888888"),("avg_gain","Ort.K+","#00cc99"),
            ("avg_loss","Ort.K-","#ff7755"),("expectancy","Beklenti","#88aaff"),
        ]:
            tk.Label(wr,text=f" {label}:",bg="#00070d",fg="#446688",
                     font=("Courier",8)).pack(side="left")
            v=tk.StringVar(value="—"); self.wr_vars[key]=v
            tk.Label(wr,textvariable=v,bg="#00070d",fg=color,
                     font=("Courier",8,"bold")).pack(side="left")
        tk.Button(wr,text=" 🔄",command=self._refresh_wr,
                  bg="#00070d",fg="#557799",font=("Courier",8),
                  relief="flat").pack(side="left",padx=3)
        self.ml_lbl=tk.Label(wr,text="",bg="#00070d",fg="#6677cc",
                              font=("Courier",7))
        self.ml_lbl.pack(side="right",padx=6)

        # FİLTRE
        fbar=tk.Frame(self.root,bg="#00050a",pady=2)
        fbar.pack(fill="x",padx=6)

        def flbl(t): return tk.Label(fbar,text=t,bg="#00050a",fg="#335566",
                                     font=("Courier",8))

        flbl(" SEM:").pack(side="left")
        tk.Entry(fbar,textvariable=self.f_sym,bg="#011520",fg="#00ffcc",
                 insertbackground="#00ffcc",font=("Courier",8),
                 width=9,relief="flat").pack(side="left",padx=2)

        flbl(" SİNYAL:").pack(side="left")
        ttk.Combobox(fbar,textvariable=self.f_sig,
                     values=["TÜMÜ","🟢 PUMP ONAYI","⚡ KIRILIM",
                             "🔄 RSI DIV","🔄 MACD DIV","📊 İZLEMEDE"],
                     width=18,state="readonly").pack(side="left",padx=2)

        flbl(" ALL_POS:").pack(side="left")
        ttk.Combobox(fbar,textvariable=self.f_allpos,
                     values=["TÜMÜ","EVET","HAYIR"],
                     width=7,state="readonly").pack(side="left",padx=2)

        flbl(" RSI≥").pack(side="left")
        tk.Entry(fbar,textvariable=self.f_minrsi,bg="#011520",fg="#00ffcc",
                 insertbackground="#00ffcc",font=("Courier",8),
                 width=4,relief="flat").pack(side="left")
        flbl("≤").pack(side="left")
        tk.Entry(fbar,textvariable=self.f_maxrsi,bg="#011520",fg="#00ffcc",
                 insertbackground="#00ffcc",font=("Courier",8),
                 width=4,relief="flat").pack(side="left",padx=(0,3))

        flbl(" VOL%≥").pack(side="left")
        tk.Entry(fbar,textvariable=self.f_minvol,bg="#011520",fg="#00ffcc",
                 insertbackground="#00ffcc",font=("Courier",8),
                 width=7,relief="flat").pack(side="left",padx=2)

        tk.Button(fbar,text="✖ Sıfırla",command=self.reset_filters,
                  bg="#111",fg="#778",font=("Courier",8),
                  relief="flat",padx=4).pack(side="left",padx=6)
        self.cond_lbl=tk.Label(fbar,text="",bg="#00050a",fg="#ffaa00",
                                font=("Courier",7))
        self.cond_lbl.pack(side="right",padx=6)

        # TABLO
        tf_f=tk.Frame(self.root,bg="#010d12")
        tf_f.pack(fill="both",expand=True,padx=4,pady=2)
        self.tree=ttk.Treeview(tf_f,columns=[c[0] for c in TABLE_COLS],
                                show="headings",selectmode="browse")
        sty=ttk.Style(); sty.theme_use("clam")
        sty.configure("Treeview",background="#010d12",foreground="#aacccc",
                       fieldbackground="#010d12",rowheight=17,font=("Courier",8))
        sty.configure("Treeview.Heading",background="#011a22",foreground="#00bbdd",
                       font=("Courier",8,"bold"),relief="flat")
        sty.map("Treeview",background=[("selected","#002233")],
                foreground=[("selected","#00ffcc")])
        for hdr,w,key,_ in TABLE_COLS:
            self.tree.heading(hdr,text=hdr,
                              command=lambda k=key,h=hdr: self.sort_by(k,h))
            self.tree.column(hdr,width=w,minwidth=35,anchor="center")
        self.tree.tag_configure("all_pos", background="#001a06",foreground="#00ff77")
        self.tree.tag_configure("elite",   background="#00081a",foreground="#00ccff")
        self.tree.tag_configure("diverge", background="#1a0e00",foreground="#ffaa33")
        self.tree.tag_configure("standard",background="#010d12",foreground="#7799aa")
        vsb=ttk.Scrollbar(tf_f,orient="vertical",command=self.tree.yview)
        hsb=ttk.Scrollbar(tf_f,orient="horizontal",command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set,xscrollcommand=hsb.set)
        hsb.pack(side="bottom",fill="x"); vsb.pack(side="right",fill="y")
        self.tree.pack(fill="both",expand=True)

        # DURUM + LOG
        bot=tk.Frame(self.root,bg="#010d12")
        bot.pack(fill="x",padx=4,pady=1)
        self.status_var=tk.StringVar(value="Hazır.")
        tk.Label(bot,textvariable=self.status_var,bg="#011520",fg="#00ff9d",
                 anchor="w",font=("Courier",8),padx=6).pack(
                 side="left",fill="x",expand=True)
        self.log_box=tk.Text(bot,height=3,bg="#000814",fg="#00cc88",
                              font=("Courier",8),relief="flat",
                              state="disabled",width=65)
        self.log_box.pack(side="right",padx=(4,0))

    # ──────────────────────────────────────────────────────────────────────────
    def _tg_settings(self):
        def on_save(new_s):
            self.s = new_s
            self.tg_enabled.set(bool(new_s.get("tg_token","")))
        TelegramSettingsWin(self.root, self.s, on_save)

    def _refresh_wr(self):
        st=get_stats()
        if st["total"]==0:
            for k in self.wr_vars: self.wr_vars[k].set("—")
        else:
            self.wr_vars["winrate"].set(f"{st['winrate']}%")
            self.wr_vars["wins"].set(str(st["wins"]))
            self.wr_vars["losses"].set(str(st["losses"]))
            self.wr_vars["open"].set(str(st["open"]))
            self.wr_vars["total"].set(str(st["total"]))
            self.wr_vars["avg_gain"].set(f"%{st['avg_gain']}")
            self.wr_vars["avg_loss"].set(f"%{st['avg_loss']}")
            self.wr_vars["expectancy"].set(f"%{st['expectancy']}")
        w=load_weights()
        self.ml_lbl.config(text="ML→ "+"  ".join(
            f"{k.replace('c_','')}:{v:.2f}" for k,v in list(w.items())[:6]))
        self.root.after(30000,self._refresh_wr)

    def log(self,msg):
        ts=datetime.now().strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert(tk.END,f"[{ts}] {msg}\n")
        self.log_box.see(tk.END)
        lines=int(self.log_box.index("end-1c").split(".")[0])
        if lines>80: self.log_box.delete("1.0",f"{lines-80}.0")
        self.log_box.configure(state="disabled")

    def manual_scan(self):
        if not self.scan_in_progress:
            threading.Thread(target=self.perform_scan,daemon=True).start()

    def start_monitor(self):
        self.monitoring=True; self.log("▶ Oto-Pilot aktif."); self.manual_scan()

    def stop_monitor(self):
        self.monitoring=False; self.log("⏹ Durduruldu.")

    def reset_filters(self):
        self.f_sym.set(""); self.f_sig.set("TÜMÜ"); self.f_allpos.set("TÜMÜ")
        self.f_minrsi.set("0"); self.f_maxrsi.set("100"); self.f_minvol.set("-9999")

    def perform_scan(self):
        self.scan_in_progress=True
        tf=self.tf_var.get()
        self.s["tf"]=tf
        self.s["min_cond"]=self.threshold_min.get()
        self.s["pine_only"]=self.pine_only_var.get()
        self.root.after(0,lambda: self.status_var.set(f"⏳ Taranıyor [{tf}]…"))
        try:
            signals, closed = run_scan(self.s)

            # Kapanan sinyalleri bildir
            for cs in closed:
                if cs["result"]=="WIN":
                    msg=win_message(cs)
                    self.root.after(0,lambda m=msg: self._popup_win(m))
                    if self.tg_enabled.get():
                        threading.Thread(
                            target=lambda m=msg: send_telegram(
                                m,self.s.get("tg_token",""),
                                self.s.get("tg_chat_id",""),self.log),
                            daemon=True).start()
                elif cs["result"]=="LOSS":
                    msg=loss_message(cs)
                    if self.tg_enabled.get():
                        threading.Thread(
                            target=lambda m=msg: send_telegram(
                                m,self.s.get("tg_token",""),
                                self.s.get("tg_chat_id",""),self.log),
                            daemon=True).start()

            for sig in signals:
                sk=f"{sig['sym']}_{sig['_res']}"
                sig["_sym_key"]=sk
                sig["_cooldown"]=sk in self.cooldown_set
                if sig["all_positive"]: self.cooldown_set.add(sk)

            self.all_signals=signals
            self.log(f"[{tf}] tarama tamamlandı: {len(signals)} sonuç")
            self.root.after(0,self.apply_filter)
            self.root.after(0,self._refresh_wr)
        except Exception as e:
            self.log(f"❌ {e}")
            import traceback; self.log(traceback.format_exc()[:300])
        finally:
            self.scan_in_progress=False
            if self.monitoring:
                self.root.after(self.refresh_var.get()*60000,self.manual_scan)

    def _popup_win(self, msg):
        pop=tk.Toplevel(self.root)
        pop.title("🏆 TP1 HIT!")
        pop.geometry("460x320")
        pop.attributes("-topmost",True)
        pop.configure(bg="#001a00")
        tk.Label(pop,text="🏆 TP1 HIT! 🏆",bg="#001a00",fg="#00ff88",
                 font=("Courier",16,"bold")).pack(pady=10)
        txt=scrolledtext.ScrolledText(pop,height=10,bg="#000814",
                                       fg="#00ff88",font=("Courier",10))
        txt.pack(fill="both",padx=10,pady=5)
        # HTML taglarını temizle
        clean=msg.replace("<b>","").replace("</b>","").replace(
            "<i>","").replace("</i>","").replace("<code>","").replace("</code>","")
        txt.insert(tk.END,clean)
        ttk.Button(pop,text="Kapat",command=pop.destroy).pack(pady=5)

    def apply_filter(self,*_):
        sym_q=self.f_sym.get().upper().strip()
        sig_q=self.f_sig.get(); apos_q=self.f_allpos.get()
        try: minrsi=float(self.f_minrsi.get())
        except: minrsi=0
        try: maxrsi=float(self.f_maxrsi.get())
        except: maxrsi=100
        try: minvol=float(self.f_minvol.get())
        except: minvol=-9999

        filtered=[]
        for s in self.all_signals:
            if sym_q and sym_q not in s["sym"]: continue
            if sig_q!="TÜMÜ" and s["sig_type_raw"]!=sig_q: continue
            if apos_q=="EVET"  and not s["all_positive"]: continue
            if apos_q=="HAYIR" and s["all_positive"]:     continue
            if not (minrsi<=s["rsi"]<=maxrsi): continue
            if s["vol_chg_pct"]<minvol: continue
            filtered.append(s)

        try:
            filtered.sort(
                key=lambda x:(x.get(self.sort_col) is None,
                               x.get(self.sort_col,0)),
                reverse=not self.sort_asc)
        except: pass
        self._render(filtered)

    def sort_by(self,key,hdr):
        if self.sort_col==key: self.sort_asc=not self.sort_asc
        else: self.sort_col=key; self.sort_asc=False
        for h,_,_,_ in TABLE_COLS: self.tree.heading(h,text=h)
        self.tree.heading(hdr,text=hdr+(" ▲" if self.sort_asc else " ▼"))
        self.apply_filter()

    def _render(self,signals):
        self.tree.delete(*self.tree.get_children())
        new_hits=[]; pine_n=0

        for s in signals:
            if s["all_positive"]: pine_n+=1
            row=tuple(fmt(s[key],kind) for _,_,key,kind in TABLE_COLS)
            if   s["all_positive"]:              tag="all_pos"
            elif s["is_parallel"]:               tag="elite"
            elif s["rsi_div"] or s["macd_div"]:  tag="diverge"
            else:                                tag="standard"
            self.tree.insert("",tk.END,values=row,tags=(tag,))

            if (self.initial_scan_done and s["all_positive"]
                    and not s.get("_cooldown",False)):
                new_hits.append(s)
                add_signal(s,self.tf_var.get())

                # Telegram
                tg_key=f"{s['sym']}_{self.tf_var.get()}"
                if self.tg_enabled.get() and tg_key not in self.sent_tg_set:
                    stats=get_stats()
                    msg=signal_message(s,self.tf_var.get(),stats)
                    threading.Thread(
                        target=lambda m=msg: send_telegram(
                            m,self.s.get("tg_token",""),
                            self.s.get("tg_chat_id",""),self.log),
                        daemon=True).start()
                    self.sent_tg_set.add(tg_key)

        self.initial_scan_done=True
        self._scan_count+=1
        if self._scan_count%100==0:
            self.cooldown_set.clear(); self.sent_tg_set.clear()

        cc={}
        for s in self.all_signals:
            n=s["conditions_met"]; cc[n]=cc.get(n,0)+1
        self.cond_lbl.config(text="Dağılım→"+"  ".join(
            f"{k}/6:{v}" for k,v in sorted(cc.items(),reverse=True)))

        arrow="▲" if self.sort_asc else "▼"
        self.status_var.set(
            f"[{self.tf_var.get()}]  ✅{len(signals)}/{len(self.all_signals)}  "
            f"|🟢ALL_POS:{pine_n}  |Sıra:{self.sort_col}{arrow}  "
            f"|{datetime.now().strftime('%H:%M:%S')}")

        if new_hits:
            self.root.after(0,self.trigger_alert,new_hits)

    def trigger_alert(self,hits):
        if winsound:
            threading.Thread(
                target=lambda: winsound.PlaySound("SystemExclamation",
                                                   winsound.SND_ALIAS),
                daemon=True).start()
        pop=tk.Toplevel(self.root)
        pop.title(f"⚡ YENİ SİNYAL [{self.tf_var.get()}]")
        pop.geometry("860x520")
        pop.attributes("-topmost",True)
        pop.configure(bg="#000b1a")
        tk.Label(pop,text=f"⚡ PUMP ONAYI  [{self.tf_var.get()}]",
                 bg="#000b1a",fg="#00d4ff",
                 font=("Courier",13,"bold")).pack(pady=6)
        st=get_stats()
        wr_txt=(f"📊 Win Rate: {st['winrate']}%  ({st['wins']}W/{st['losses']}L)"
                if st["total"]>0 else "📊 Win Rate: Henüz veri yok")
        tk.Label(pop,text=wr_txt,bg="#000b1a",fg="#ffaa00",
                 font=("Courier",9)).pack()
        txt=scrolledtext.ScrolledText(pop,height=20,bg="#000814",
                                       fg="#00ff9d",font=("Courier",9))
        txt.pack(fill="both",expand=True,padx=10,pady=4)
        for s in hits:
            txt.insert(tk.END,f"{'─'*54}\n")
            txt.insert(tk.END,f"{s['sig_type_raw']}  ►  {s['sym']}\n")
            txt.insert(tk.END,f"  🤖 ML      : %{s['ml_prob']}\n")
            txt.insert(tk.END,f"  💰 Fiyat   : {fmt(s['price'],'price')}\n")
            txt.insert(tk.END,f"  📈 Değişim : %{s['change']:.2f}\n")
            txt.insert(tk.END,f"  📦 Hacim   : %{s['vol_chg_pct']:.1f}\n")
            txt.insert(tk.END,
                f"  🛑 SL      : {fmt(s['sl'],'price')}  (%{s['sl_pct']:.2f})\n")
            txt.insert(tk.END,
                f"  ✅ TP1     : {fmt(s['tp1'],'price')}  (+%{s['tp1_pct']:.2f})\n")
            txt.insert(tk.END,
                f"  🚀 TP2     : {fmt(s['tp2'],'price')}  (+%{s['tp2_pct']:.2f})\n")
            txt.insert(tk.END,
                f"  📊 RSI:{s['rsi']:.1f}  ADX:{s['adx']:.1f}  "
                f"DI+:{s['di_plus']:.1f}/DI-:{s['di_minus']:.1f}\n")
        ttk.Button(pop,text="Kapat",command=pop.destroy).pack(pady=5)

if __name__=="__main__":
    root=tk.Tk()
    App(root)
    root.mainloop()
