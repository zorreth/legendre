import math
import os
import random
import threading
import time
import multiprocessing as mp
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import matplotlib
import matplotlib.colors as mcolors
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

matplotlib.use("TkAgg")

try:
    import gmpy2
    HAS_GMPY2 = True
except ImportError:
    HAS_GMPY2 = False


def is_prime(n: int) -> bool:
    if n < 3 or n % 2 == 0:
        return n == 2
    if HAS_GMPY2:
        return bool(gmpy2.is_prime(n))
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if a >= n:
            break
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def next_prime(n: int) -> int:
    cand = n + 1 if n % 2 == 0 else n + 2
    if cand <= 2:
        return 2
    while not is_prime(cand):
        cand += 2
    return cand


def prev_prime(n: int) -> int:
    if n <= 3:
        return 2
    cand = n - 1 if n % 2 == 0 else n - 2
    while cand > 2 and not is_prime(cand):
        cand -= 2
    return max(2, cand)


def _chunk_worker(args):
    p, k, start_i, count, stride = args
    xs = []
    ys = []
    bits = bytearray() if stride == 1 else None
    cur = 0
    if HAS_GMPY2:
        leg = gmpy2.legendre
        p_mpz = gmpy2.mpz(p)
        x_val = (k + start_i) % p
        for idx in range(count):
            v = leg(x_val, p_mpz)
            if v == 1:
                cur += 1
                if bits is not None:
                    bits.append(0)
            elif v == -1:
                cur -= 1
                if bits is not None:
                    bits.append(1)
            else:
                if bits is not None:
                    bits.append(0)
            if (idx + 1) % stride == 0:
                xs.append(start_i + idx + 1)
                ys.append(cur)
            x_val += 1
            if x_val == p:
                x_val = 0
    else:
        exp = (p - 1) // 2
        p_minus_1 = p - 1
        x_val = (k + start_i) % p
        for idx in range(count):
            v = pow(x_val, exp, p)
            if v == 1:
                cur += 1
                if bits is not None:
                    bits.append(0)
            elif v == p_minus_1:
                cur -= 1
                if bits is not None:
                    bits.append(1)
            else:
                if bits is not None:
                    bits.append(0)
            if (idx + 1) % stride == 0:
                xs.append(start_i + idx + 1)
                ys.append(cur)
            x_val += 1
            if x_val == p:
                x_val = 0
    return start_i, cur, xs, ys, bytes(bits) if bits is not None else b""


def _zone_scan_worker(args):
    p, k_big, zone_start, zone_len, target_bits = args
    L = len(target_bits)
    if zone_len < L:
        return -1
    if HAS_GMPY2:
        leg = gmpy2.legendre
        p_mpz = gmpy2.mpz(p)
        buf = bytearray(zone_len)
        x_val = (k_big + zone_start) % p
        for i in range(zone_len):
            v = leg(x_val, p_mpz)
            buf[i] = 0 if v >= 0 else 1
            x_val += 1
            if x_val == p:
                x_val = 0
        idx = bytes(buf).find(target_bits)
        if idx != -1:
            return zone_start + idx
    else:
        exp = (p - 1) // 2
        buf = bytearray(zone_len)
        x_val = (k_big + zone_start) % p
        for i in range(zone_len):
            v = pow(x_val, exp, p)
            buf[i] = 0 if v <= 1 else 1
            x_val += 1
            if x_val == p:
                x_val = 0
        idx = bytes(buf).find(target_bits)
        if idx != -1:
            return zone_start + idx
    return -1


def coin_walk_and_bits(steps: int):
    xs = list(range(steps + 1))
    ys = [0] * (steps + 1)
    bits = bytearray(steps)
    cur = 0
    for i in range(steps):
        b = random.getrandbits(1)
        bits[i] = b
        cur += 1 if b == 0 else -1
        ys[i + 1] = cur
    return xs, ys, bytes(bits)


def bits_to_hex_summary(bits: bytes) -> tuple[str, str]:
    n = len(bits)
    if n == 0:
        return "—", ""
    val = 0
    for b in bits:
        val = (val << 1) | b
    hex_digits = (n + 3) // 4
    full_hex = f"0x{val:0{hex_digits}X}"
    if len(full_hex) <= 22:
        short_hex = f"{full_hex} ({n} бит)"
    else:
        short_hex = f"{full_hex[:10]}...{full_hex[-8:]} ({n} бит)"
    return short_hex, full_hex


class LegendreApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Legendre PRF Explorer")
        self.geometry("1360x820")
        self.minsize(1160, 700)
        self.configure(bg="#0f172a")

        self.presets = {
            "16777213 (24 бит, 4k+1 — оптимум)": 16777213,
            "10007 (среднее, 4k+3)": 10007,
            "100003 (100 тыс., 4k+3)": 100003,
            "1073741827 (30 бит, 4k+3)": 1073741827,
            "1099511627689 (40 бит, 2^40-87)": 1099511627689,
            "2^127 - 1 (число Мерсенна, 127 бит)": (1 << 127) - 1,
            "2^255 - 19 (Curve25519, 255 бит)": (1 << 255) - 19,
        }

        self.series_list = []
        self.selected_uid = None
        self.next_uid = 1
        self.current_full_hex = ""
        self.stop_event = threading.Event()
        self.is_running = False
        self.pool = None

        self.mouse_mode = tk.StringVar(value="pan")
        self._pan_active = False
        self._pan_start_px = None
        self._pan_xlim = None
        self._pan_ylim = None

        self._sel_active = False
        self._sel_x0 = None
        self._sel_patch = None
        self._sel_border_l = None
        self._sel_border_r = None
        self._highlight_artists = []

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        self.stop_event.set()
        if self.pool is not None:
            try:
                self.pool.terminate()
            except Exception:
                pass
        self.destroy()

    def _get_pool(self):
        if self.pool is None:
            workers = max(1, os.cpu_count() or 1)
            self.pool = mp.Pool(processes=workers)
        return self.pool

    def _build_ui(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Panel.TFrame", background="#1e293b")
        style.configure("Sub.TFrame", background="#1e293b")
        style.configure("TLabel", background="#1e293b", foreground="#cbd5e1", font=("Segoe UI", 9))
        style.configure("Title.TLabel", background="#1e293b", foreground="#f8fafc", font=("Segoe UI", 10, "bold"))
        style.configure("TCheckbutton", background="#1e293b", foreground="#cbd5e1", font=("Segoe UI", 9))
        style.map("TCheckbutton", background=[("active", "#1e293b")])
        style.configure("TRadiobutton", background="#1e293b", foreground="#cbd5e1", font=("Segoe UI", 9))
        style.map("TRadiobutton", background=[("active", "#1e293b")])
        style.configure(
            "Dark.TCombobox",
            fieldbackground="#0f172a",
            background="#334155",
            foreground="#f8fafc",
            arrowcolor="#94a3b8",
            bordercolor="#334155",
        )
        style.map("Dark.TCombobox", fieldbackground=[("readonly", "#0f172a")], foreground=[("readonly", "#f8fafc")])

        # 1. Левая панель управления
        left = ttk.Frame(self, style="Panel.TFrame", padding=12, width=340)
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)

        engine_txt = "gmpy2 (C)" if HAS_GMPY2 else "Python pow"
        cores = os.cpu_count() or 1
        tk.Label(
            left, text=f"Движок: {engine_txt} | {cores} ядер", bg="#0f172a", fg="#38bdf8",
            font=("Segoe UI", 9, "bold"), anchor="w", padx=8, pady=4
        ).pack(fill=tk.X, pady=(0, 8))

        ttk.Label(left, text="1. Модуль p и старт K", style="Title.TLabel").pack(anchor="w", pady=(0, 4))
        self.preset_var = tk.StringVar(value="16777213 (24 бит, 4k+1 — оптимум)")
        preset_box = ttk.Combobox(
            left, textvariable=self.preset_var, values=list(self.presets.keys()),
            state="readonly", style="Dark.TCombobox", font=("Segoe UI", 9)
        )
        preset_box.pack(fill=tk.X, pady=(0, 4))
        preset_box.bind("<<ComboboxSelected>>", self._on_preset_change)

        self.p_entry = self._entry(left, "16777213")
        self.p_entry.pack(fill=tk.X, ipady=3, pady=(0, 4))

        row_p = ttk.Frame(left, style="Sub.TFrame")
        row_p.pack(fill=tk.X, pady=(0, 6))
        self.bits_var = tk.StringVar(value="24")
        ttk.Combobox(
            row_p, textvariable=self.bits_var, values=["16", "20", "24", "28", "30", "32", "40", "64", "128"],
            width=4, state="readonly", style="Dark.TCombobox", font=("Segoe UI", 9)
        ).pack(side=tk.LEFT, padx=(0, 3))
        self._btn(row_p, "Случ. p", self._rand_p).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        self._btn(row_p, "<- p", self._prev_p, width=5).pack(side=tk.LEFT, padx=2)
        self._btn(row_p, "p ->", self._next_p, width=5).pack(side=tk.LEFT, padx=(2, 0))

        ttk.Label(left, text="Секретный ключ K (старт):").pack(anchor="w")
        self.k_entry = self._entry(left, str(random.randint(1000, 16777210)))
        self.k_entry.pack(fill=tk.X, ipady=3, pady=(2, 4))

        row_k = ttk.Frame(left, style="Sub.TFrame")
        row_k.pack(fill=tk.X, pady=(0, 6))
        self._btn(row_k, "Случайный K", self._rand_k).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3))
        self._btn(row_k, "K = 1 (весь круг)", lambda: self._set_entry(self.k_entry, "1")).pack(side=tk.RIGHT, expand=True, fill=tk.X, padx=(3, 0))

        ttk.Label(left, text="Число шагов N (до 2^40):").pack(anchor="w")
        self.steps_entry = self._entry(left, "16777213")
        self.steps_entry.pack(fill=tk.X, ipady=3, pady=(2, 4))

        row_n = ttk.Frame(left, style="Sub.TFrame")
        row_n.pack(fill=tk.X, pady=(0, 6))
        for lbl, val in [("1k", "1000"), ("100k", "100000"), ("2**30", str(1 << 30)), ("2**40", str(1 << 40))]:
            self._btn(row_n, lbl, lambda v=val: self._set_entry(self.steps_entry, v), width=5).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        self._btn(row_n, "N=p", self._set_n_eq_p, width=5).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(1, 0))

        self.show_coin_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(left, text="Добавить монету (для N <= 200k)", variable=self.show_coin_var).pack(anchor="w")
        self.keep_old_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(left, text="Наслаивать графики", variable=self.keep_old_var).pack(anchor="w", pady=(0, 6))

        row_run = ttk.Frame(left, style="Sub.TFrame")
        row_run.pack(fill=tk.X, pady=(0, 4))
        self.run_btn = tk.Button(
            row_run, text="Построить график", command=self.start_plot,
            bg="#2563eb", fg="#ffffff", activebackground="#1d4ed8", activeforeground="#ffffff",
            relief="flat", cursor="hand2", font=("Segoe UI", 9, "bold")
        )
        self.run_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, ipady=4, padx=(0, 3))
        self.stop_btn = tk.Button(
            row_run, text="Стоп", command=self.stop_calc,
            bg="#7f1d1d", fg="#fecaca", activebackground="#991b1b", activeforeground="#ffffff",
            relief="flat", cursor="hand2", font=("Segoe UI", 9, "bold"), width=7
        )
        self.stop_btn.pack(side=tk.RIGHT, ipady=4)

        row_util = ttk.Frame(left, style="Sub.TFrame")
        row_util.pack(fill=tk.X, pady=(0, 4))
        self._btn(row_util, "Сброс масштаба", self.reset_zoom).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3))
        self._btn(row_util, "Сохранить PNG", self.save_image).pack(side=tk.RIGHT, expand=True, fill=tk.X, padx=(3, 0))

        self.status_var = tk.StringVar(value="Готово.")
        tk.Label(left, textvariable=self.status_var, bg="#1e293b", fg="#38bdf8", font=("Segoe UI", 9), anchor="w").pack(fill=tk.X, pady=(0, 6))

        tk.Frame(left, bg="#334155", height=1).pack(fill=tk.X, pady=4)

        # 2. Сканер
        ttk.Label(left, text="2. Сканер", style="Title.TLabel").pack(anchor="w", pady=(2, 2))
        ttk.Radiobutton(left, text="ЛКМ: двигать график (панорама)", variable=self.mouse_mode, value="pan", command=self._on_mode_change).pack(anchor="w")
        ttk.Radiobutton(left, text="ЛКМ: выделить участок мышкой", variable=self.mouse_mode, value="select", command=self._on_mode_change).pack(anchor="w", pady=(0, 4))

        self.scan_btn = tk.Button(
            left, text="Найти выбранный ключ", command=self.scan_whole_curve,
            bg="#0284c7", fg="#ffffff", activebackground="#0369a1", activeforeground="#ffffff",
            relief="flat", cursor="hand2", font=("Segoe UI", 9, "bold")
        )
        self.scan_btn.pack(fill=tk.X, ipady=4, pady=(0, 4))

        row_rng = ttk.Frame(left, style="Sub.TFrame")
        row_rng.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(row_rng, text="От:").pack(side=tk.LEFT)
        self.rng_start = self._entry(row_rng, "0", width=9)
        self.rng_start.pack(side=tk.LEFT, padx=3, ipady=2)
        ttk.Label(row_rng, text="До:").pack(side=tk.LEFT)
        self.rng_end = self._entry(row_rng, "512", width=9)
        self.rng_end.pack(side=tk.LEFT, padx=3, ipady=2)
        self._btn(row_rng, "Найти", self._manual_search, bg="#0284c7").pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 2))
        self._btn(row_rng, "Сброс", self._clear_highlights).pack(side=tk.RIGHT)

        tk.Frame(left, bg="#334155", height=1).pack(fill=tk.X, pady=4)

        # 3. Сводка и HEX
        ttk.Label(left, text="3. Сводка и итоговый HEX-ключ", style="Title.TLabel").pack(anchor="w", pady=(2, 2))
        self.stats_var = tk.StringVar(value="Постройте график для отображения данных.")
        tk.Label(left, textvariable=self.stats_var, bg="#1e293b", fg="#cbd5e1", font=("Segoe UI", 9), justify=tk.LEFT, anchor="w", wraplength=310).pack(fill=tk.X, pady=(0, 4))

        row_hex = ttk.Frame(left, style="Sub.TFrame")
        row_hex.pack(fill=tk.X)
        self.hex_var = tk.StringVar(value="—")
        tk.Entry(
            row_hex, textvariable=self.hex_var, state="readonly",
            readonlybackground="#0f172a", fg="#38bdf8", relief="flat", font=("Consolas", 9)
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, ipady=3, padx=(0, 4))
        self._btn(row_hex, "Копировать", self._copy_hex).pack(side=tk.RIGHT)

        # 4. Правая колонка: список графиков и отчёт
        right = ttk.Frame(self, style="Panel.TFrame", padding=12, width=290)
        right.pack(side=tk.RIGHT, fill=tk.Y)
        right.pack_propagate(False)

        ttk.Label(right, text="Графики на полотне", style="Title.TLabel").pack(anchor="w", pady=(0, 6))
        self._btn(right, "Очистить все графики", self.clear_all).pack(fill=tk.X, pady=(0, 8))

        list_box = tk.Frame(right, bg="#0f172a", bd=1, relief="solid", highlightbackground="#334155", highlightthickness=1)
        list_box.pack(expand=True, fill=tk.BOTH)

        self.leg_canvas = tk.Canvas(list_box, bg="#0f172a", highlightthickness=0)
        leg_scroll = ttk.Scrollbar(list_box, orient="vertical", command=self.leg_canvas.yview)
        self.leg_inner = tk.Frame(self.leg_canvas, bg="#0f172a")
        self.leg_inner.bind("<Configure>", lambda e: self.leg_canvas.configure(scrollregion=self.leg_canvas.bbox("all")))
        self.leg_win = self.leg_canvas.create_window((0, 0), window=self.leg_inner, anchor="nw")
        self.leg_canvas.bind("<Configure>", lambda e: self.leg_canvas.itemconfig(self.leg_win, width=e.width))
        self.leg_canvas.configure(yscrollcommand=leg_scroll.set)
        self.leg_canvas.pack(side=tk.LEFT, expand=True, fill=tk.BOTH)
        leg_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.empty_lbl = tk.Label(self.leg_inner, text="Список пуст.", bg="#0f172a", fg="#64748b", font=("Segoe UI", 9))
        self.empty_lbl.pack(pady=16)

        ttk.Label(right, text="Отчёт поиска:", style="Title.TLabel").pack(anchor="w", pady=(8, 4))
        self.match_txt = tk.Text(
            right, height=8, bg="#0f172a", fg="#cbd5e1", relief="flat",
            font=("Consolas", 9), wrap=tk.WORD, padx=6, pady=6,
            highlightbackground="#334155", highlightthickness=1
        )
        self.match_txt.pack(fill=tk.X)
        self.match_txt.configure(state="disabled")

        # 5. Центр: полотно графика
        center = tk.Frame(self, bg="#0f172a")
        center.pack(side=tk.LEFT, expand=True, fill=tk.BOTH)

        self.fig = Figure(figsize=(8, 6), dpi=100, facecolor="#0f172a")
        self.ax = self.fig.add_subplot(111)
        self._style_axes()

        self.canvas = FigureCanvasTkAgg(self.fig, master=center)
        self.canvas.get_tk_widget().pack(expand=True, fill=tk.BOTH)

        self.canvas.mpl_connect("scroll_event", self._on_scroll)
        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("motion_notify_event", self._on_motion)
        self.canvas.mpl_connect("button_release_event", self._on_release)

    def _entry(self, parent, default="", width=None):
        kw = {"width": width} if width else {}
        e = tk.Entry(
            parent, bg="#0f172a", fg="#f8fafc", insertbackground="#f8fafc",
            relief="flat", font=("Consolas", 9),
            highlightbackground="#334155", highlightthickness=1, **kw
        )
        if default:
            e.insert(0, default)
        return e

    def _btn(self, parent, text, cmd, bg="#334155", width=None):
        kw = {"width": width} if width else {}
        return tk.Button(
            parent, text=text, command=cmd, bg=bg, fg="#f8fafc",
            activebackground="#475569", activeforeground="#ffffff",
            relief="flat", cursor="hand2", font=("Segoe UI", 9), **kw
        )

    def _set_entry(self, entry, val):
        entry.delete(0, tk.END)
        entry.insert(0, str(val))

    def _style_axes(self):
        self.ax.set_facecolor("#0b1120")
        self.ax.tick_params(colors="#94a3b8", labelsize=9)
        self.ax.xaxis.label.set_color("#e2e8f0")
        self.ax.yaxis.label.set_color("#e2e8f0")
        for s in self.ax.spines.values():
            s.set_color("#334155")
        self.ax.grid(True, linestyle="--", alpha=0.22, color="#64748b")
        self.ax.axhline(0, color="#64748b", linewidth=1)
        self.ax.set_xlabel("Номер шага (i)", fontsize=10)
        self.ax.set_ylabel("Накопленная сумма", fontsize=10)

    def _parse_int(self, text: str) -> int:
        cleaned = text.strip().replace("^", "**")
        if not cleaned or not set(cleaned).issubset(set("0123456789+-*() ")):
            raise ValueError("Некорректное число")
        return int(eval(cleaned, {"__builtins__": None}, {}))

    def _on_preset_change(self, _e=None):
        p = self.presets[self.preset_var.get()]
        self._set_entry(self.p_entry, p)
        self._set_entry(self.k_entry, random.randint(1, p - 1))
        if p <= 20_000_000:
            self._set_entry(self.steps_entry, p)

    def _rand_p(self):
        bits = int(self.bits_var.get())
        low = (1 << (bits - 1)) + 1
        high = (1 << bits) - 1
        cand = random.randrange(low, high, 2)
        while not is_prime(cand):
            cand += 2
            if cand > high:
                cand = low
        self._set_entry(self.p_entry, cand)
        self._set_entry(self.k_entry, random.randint(1, cand - 1))

    def _next_p(self):
        try:
            p = self._parse_int(self.p_entry.get())
            self._set_entry(self.p_entry, next_prime(p))
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _prev_p(self):
        try:
            p = self._parse_int(self.p_entry.get())
            self._set_entry(self.p_entry, prev_prime(p))
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _rand_k(self):
        try:
            p = self._parse_int(self.p_entry.get())
            if p > 3:
                self._set_entry(self.k_entry, random.randint(1, p - 1))
        except Exception:
            pass

    def _set_n_eq_p(self):
        try:
            p = self._parse_int(self.p_entry.get())
            self._set_entry(self.steps_entry, min(p, 1 << 40))
        except Exception:
            pass

    def stop_calc(self):
        if self.is_running:
            self.stop_event.set()
            self.status_var.set("Остановка...")

    def start_plot(self):
        if self.is_running:
            return
        try:
            p = self._parse_int(self.p_entry.get())
            if not is_prime(p):
                raise ValueError(f"Число {p} не является простым!")
            k = self._parse_int(self.k_entry.get()) % p
            if k == 0:
                k = 1
            steps = self._parse_int(self.steps_entry.get())
            if not (10 <= steps <= (1 << 40)):
                raise ValueError("N должно быть от 10 до 2^40")
        except Exception as e:
            messagebox.showerror("Ошибка параметров", str(e))
            return

        if not self.keep_old_var.get():
            self.clear_all()

        self.is_running = True
        self.stop_event.clear()
        self.run_btn.configure(state="disabled")
        self.status_var.set("Подготовка...")

        threading.Thread(target=self._worker_plot, args=(p, k, steps, self.show_coin_var.get()), daemon=True).start()

    def _worker_plot(self, p, k, steps, add_coin):
        t0 = time.time()
        max_pts = 10000
        stride = max(1, steps // max_pts)
        chunk_size = max(stride, (250_000 // stride) * stride)

        tasks = []
        pos = 0
        while pos < steps:
            cnt = min(chunk_size, steps - pos)
            tasks.append((p, k, pos, cnt, stride))
            pos += cnt

        xs = [0]
        ys = [0]
        all_bits = bytearray() if stride == 1 else None
        offset = 0
        done = 0

        try:
            pool = self._get_pool()
            for start_i, delta, c_xs, c_ys, c_bits in pool.imap(_chunk_worker, tasks, chunksize=1):
                if self.stop_event.is_set():
                    break
                xs.extend(c_xs)
                ys.extend([y + offset for y in c_ys])
                offset += delta
                if all_bits is not None:
                    all_bits.extend(c_bits)
                done += len(c_xs) * stride
                pct = min(100.0, done * 100.0 / steps)
                elapsed = max(0.01, time.time() - t0)
                spd = (done / 1e6) / elapsed
                self.after(0, lambda pc=pct, sp=spd: self.status_var.set(f"Расчёт: {pc:.1f}% ({sp:.1f} Mшаг/с)"))

            coin_res = None
            if add_coin and steps <= 200_000 and not self.stop_event.is_set():
                coin_res = coin_walk_and_bits(steps)

            elapsed = time.time() - t0
            self.after(0, lambda: self._finish_plot(p, k, xs, ys, bytes(all_bits) if all_bits is not None else b"", stride, coin_res, elapsed))
        except Exception as e:
            self.after(0, lambda err=str(e): self._abort_plot(err))

    def _abort_plot(self, err):
        self.is_running = False
        self.run_btn.configure(state="normal")
        self.status_var.set("Ошибка расчёта")
        messagebox.showerror("Ошибка", err)

    def _finish_plot(self, p, k, xs, ys, bits, stride, coin_res, elapsed):
        self.is_running = False
        self.run_btn.configure(state="normal")

        if len(xs) <= 1:
            self.status_var.set("Отменено.")
            return

        real_steps = xs[-1]
        p_str = str(p) if len(str(p)) <= 12 else f"{p.bit_length()}b"
        k_str = str(k) if len(str(k)) <= 10 else f"{str(k)[:6]}.."
        label = f"p={p_str} K={k_str} (N={real_steps:,})".replace(",", " ")

        line, = self.ax.plot(xs, ys, linewidth=1.4, label=label)
        color_hex = mcolors.to_hex(line.get_color())

        uid = self.next_uid
        self.next_uid += 1
        item = {
            "uid": uid,
            "label": label,
            "color": color_hex,
            "line": line,
            "xs": xs,
            "ys": ys,
            "bits": bits,
            "stride": stride,
            "p": p,
            "k": k,
            "steps": real_steps,
            "is_coin": False,
            "visible": True,
            "row_frame": None,
            "eye_lbl": None,
            "name_lbl": None,
        }
        self.series_list.append(item)
        self._add_legend_row(item)
        self._select_series(uid)

        if coin_res is not None:
            cxs, cys, cbits = coin_res
            cline, = self.ax.plot(cxs, cys, linewidth=1.2, linestyle="--", color="#94a3b8", alpha=0.8)
            cuid = self.next_uid
            self.next_uid += 1
            citem = {
                "uid": cuid,
                "label": f"Монета (N={real_steps})",
                "color": "#94a3b8",
                "line": cline,
                "xs": cxs,
                "ys": cys,
                "bits": cbits,
                "stride": 1,
                "p": None,
                "k": None,
                "steps": real_steps,
                "is_coin": True,
                "visible": True,
                "row_frame": None,
                "eye_lbl": None,
                "name_lbl": None,
            }
            self.series_list.append(citem)
            self._add_legend_row(citem)

        self.reset_zoom()
        self.status_var.set(f"Готово за {elapsed:.2f} с")

    # --- Легенда ---
    def _add_legend_row(self, item):
        if self.empty_lbl.winfo_ismapped():
            self.empty_lbl.pack_forget()

        row = tk.Frame(self.leg_inner, bg="#0f172a", padx=4, pady=3)
        row.pack(fill=tk.X, padx=3, pady=2)

        eye = tk.Label(row, text="●", bg="#0f172a", fg=item["color"], font=("Segoe UI", 10), cursor="hand2", width=2)
        eye.pack(side=tk.LEFT)

        name = tk.Label(row, text=item["label"], bg="#0f172a", fg="#e2e8f0", font=("Segoe UI", 9), anchor="w", cursor="hand2")
        name.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=3)

        del_btn = tk.Label(row, text="✕", bg="#0f172a", fg="#ef4444", font=("Segoe UI", 9, "bold"), cursor="hand2", width=2)
        del_btn.pack(side=tk.RIGHT)

        item["row_frame"] = row
        item["eye_lbl"] = eye
        item["name_lbl"] = name

        uid = item["uid"]
        eye.bind("<Button-1>", lambda _e, u=uid: self._toggle_vis(u))
        name.bind("<Button-1>", lambda _e, u=uid: self._select_series(u))
        row.bind("<Button-1>", lambda _e, u=uid: self._select_series(u))
        del_btn.bind("<Button-1>", lambda _e, u=uid: self._delete_series(u))

    def _select_series(self, uid):
        self.selected_uid = uid
        sel_item = None
        for it in self.series_list:
            active = it["uid"] == uid
            bg = "#1e293b" if active else "#0f172a"
            it["row_frame"].configure(bg=bg)
            it["eye_lbl"].configure(bg=bg)
            it["name_lbl"].configure(bg=bg, font=("Segoe UI", 9, "bold" if active else "normal"))
            if active:
                sel_item = it

        if sel_item:
            self._update_summary(sel_item)
            self._set_entry(self.rng_start, 0)
            self._set_entry(self.rng_end, min(sel_item["steps"], 20000))

    def _update_summary(self, item):
        ys = item["ys"]
        if item["is_coin"]:
            self.stats_var.set(f"Эталон: Монета | Шагов: {item['steps']}\nИтог: {ys[-1]:+d} | Макс/Мин: {max(ys):+d}/{min(ys):+d}")
        else:
            p = item["p"]
            mod4 = p % 4
            sym = "зерк. 4k+1" if mod4 == 1 else "антизерк. 4k+3"
            self.stats_var.set(
                f"p = {p} ({p.bit_length()} бит, {sym})\n"
                f"Старт K = {item['k']} | Шагов: {item['steps']} (каркас 1:{item['stride']})\n"
                f"Итог: {ys[-1]:+d}"
            )
        if item["bits"]:
            short_h, full_h = bits_to_hex_summary(item["bits"])
            self.hex_var.set(short_h)
            self.current_full_hex = full_h
        else:
            self.hex_var.set("Каркас без битов")
            self.current_full_hex = ""

    def _toggle_vis(self, uid):
        for it in self.series_list:
            if it["uid"] == uid:
                it["visible"] = not it["visible"]
                it["line"].set_visible(it["visible"])
                it["eye_lbl"].configure(text="●" if it["visible"] else "○", fg=it["color"] if it["visible"] else "#475569")
                it["name_lbl"].configure(fg="#e2e8f0" if it["visible"] else "#64748b")
                break
        self.canvas.draw_idle()

    def _delete_series(self, uid):
        idx_to_del = -1
        for i, it in enumerate(self.series_list):
            if it["uid"] == uid:
                it["line"].remove()
                it["row_frame"].destroy()
                idx_to_del = i
                break
        if idx_to_del != -1:
            self.series_list.pop(idx_to_del)

        if not self.series_list:
            self.selected_uid = None
            self.empty_lbl.pack(pady=16)
            self.stats_var.set("Список пуст.")
            self.hex_var.set("—")
            self.current_full_hex = ""
            self._clear_highlights()
        elif self.selected_uid == uid:
            self._select_series(self.series_list[-1]["uid"])
        self.canvas.draw_idle()

    def clear_all(self):
        for it in self.series_list:
            it["line"].remove()
            it["row_frame"].destroy()
        self.series_list.clear()
        self.selected_uid = None
        self.empty_lbl.pack(pady=16)
        self.stats_var.set("Список пуст.")
        self.hex_var.set("—")
        self.current_full_hex = ""
        self._clear_highlights()
        self.canvas.draw_idle()

    def _copy_hex(self):
        if self.current_full_hex:
            self.clipboard_clear()
            self.clipboard_append(self.current_full_hex)
            self.status_var.set("HEX-ключ скопирован!")

    def save_image(self):
        path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG", "*.png"), ("SVG", "*.svg")])
        if path:
            self.fig.savefig(path, dpi=200, facecolor="#0f172a")
            self.status_var.set("Сохранено!")

    def reset_zoom(self):
        vis = [it for it in self.series_list if it["visible"]]
        if not vis:
            self.ax.set_xlim(0, 100)
            self.ax.set_ylim(-10, 10)
        else:
            xmax = max(it["xs"][-1] for it in vis)
            ymin = min(min(it["ys"]) for it in vis)
            ymax = max(max(it["ys"]) for it in vis)
            pad_y = max(5.0, (ymax - ymin) * 0.1)
            self.ax.set_xlim(-xmax * 0.02, xmax * 1.02)
            self.ax.set_ylim(ymin - pad_y, ymax + pad_y)
        self.canvas.draw_idle()

    # --- Мышь: зум и выделение ---
    def _on_mode_change(self):
        if self.mouse_mode.get() == "pan":
            self._clear_highlights()

    def _on_scroll(self, event):
        if event.inaxes != self.ax or event.xdata is None:
            return
        scale = 0.8 if event.button == "up" else 1.25
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        nx0 = event.xdata - (event.xdata - x0) * scale
        nx1 = event.xdata + (x1 - event.xdata) * scale
        ny0 = event.ydata - (event.ydata - y0) * scale
        ny1 = event.ydata + (y1 - event.ydata) * scale
        if 1 <= (nx1 - nx0) <= 1e14 and 1 <= (ny1 - ny0) <= 1e10:
            self.ax.set_xlim(nx0, nx1)
            self.ax.set_ylim(ny0, ny1)
            self.canvas.draw_idle()

    def _on_press(self, event):
        if event.inaxes != self.ax or event.xdata is None:
            return
        if event.button == 2 or (event.button == 1 and self.mouse_mode.get() == "pan"):
            self._pan_active = True
            self._pan_start_px = (event.x, event.y)
            self._pan_xlim = self.ax.get_xlim()
            self._pan_ylim = self.ax.get_ylim()
        elif event.button == 1 and self.mouse_mode.get() == "select":
            self._clear_highlights()
            self._sel_active = True
            self._sel_x0 = event.xdata
            self._sel_patch = self.ax.axvspan(event.xdata, event.xdata, color="#38bdf8", alpha=0.22, zorder=8)
            self._sel_border_l = self.ax.axvline(event.xdata, color="#38bdf8", linestyle="--", linewidth=1.2, zorder=9)
            self._sel_border_r = self.ax.axvline(event.xdata, color="#38bdf8", linestyle="--", linewidth=1.2, zorder=9)
            self.canvas.draw_idle()

    def _on_motion(self, event):
        if self._pan_active and event.x is not None and self._pan_start_px is not None:
            bbox = self.ax.get_window_extent()
            if bbox.width > 0 and bbox.height > 0:
                dx = (event.x - self._pan_start_px[0]) / bbox.width * (self._pan_xlim[1] - self._pan_xlim[0])
                dy = (event.y - self._pan_start_px[1]) / bbox.height * (self._pan_ylim[1] - self._pan_ylim[0])
                self.ax.set_xlim(self._pan_xlim[0] - dx, self._pan_xlim[1] - dx)
                self.ax.set_ylim(self._pan_ylim[0] - dy, self._pan_ylim[1] - dy)
                self.canvas.draw_idle()
        elif self._sel_active and event.inaxes == self.ax and event.xdata is not None:
            x0, x1 = min(self._sel_x0, event.xdata), max(self._sel_x0, event.xdata)
            if self._sel_patch is not None:
                self._sel_patch.set_x(x0)
                self._sel_patch.set_width(max(1e-6, x1 - x0))
            if self._sel_border_l is not None:
                self._sel_border_l.set_xdata([x0, x0])
            if self._sel_border_r is not None:
                self._sel_border_r.set_xdata([x1, x1])
            self.canvas.draw_idle()

    def _on_release(self, event):
        if self._pan_active:
            self._pan_active = False
        if self._sel_active:
            self._sel_active = False
            x1 = event.xdata if (event.inaxes == self.ax and event.xdata is not None) else self._sel_x0
            a, b = int(round(min(self._sel_x0, x1))), int(round(max(self._sel_x0, x1)))
            if b - a >= 10:
                self._set_entry(self.rng_start, max(0, a))
                self._set_entry(self.rng_end, b)
                self._run_zonal_search(max(0, a), b)
            else:
                self._clear_highlights()

    def _clear_highlights(self):
        for art in self._highlight_artists:
            try:
                art.remove()
            except Exception:
                pass
        self._highlight_artists.clear()
        for p_art in (self._sel_patch, self._sel_border_l, self._sel_border_r):
            if p_art is not None:
                try:
                    p_art.remove()
                except Exception:
                    pass
        self._sel_patch = None
        self._sel_border_l = None
        self._sel_border_r = None
        self.canvas.draw_idle()

    def _manual_search(self):
        try:
            a = int(self.rng_start.get())
            b = int(self.rng_end.get())
            if b - a < 10:
                raise ValueError("Длина окна должна быть >= 10")
            self._clear_highlights()
            self._sel_patch = self.ax.axvspan(a, b, color="#38bdf8", alpha=0.22, zorder=8)
            self._run_zonal_search(a, b)
        except Exception as e:
            messagebox.showerror("Ошибка интервала", str(e))

    def scan_whole_curve(self):
        ref = next((it for it in self.series_list if it["uid"] == self.selected_uid), None)
        if not ref:
            messagebox.showinfo("Выбор графика", "Сначала выберите график ключа в списке справа.")
            return
        self._clear_highlights()
        self._set_entry(self.rng_start, 0)
        self._set_entry(self.rng_end, ref["steps"])
        self._run_zonal_search(0, ref["steps"])

    # --- Быстрый поиск ---
    def _run_zonal_search(self, a: int, b: int):
        if self.is_running:
            return
        ref = next((it for it in self.series_list if it["uid"] == self.selected_uid), None)
        if not ref:
            return

        targets = [it for it in self.series_list if it["uid"] != ref["uid"] and it["visible"]]
        if not targets:
            self._set_report("Добавьте второй график (например, полный круг p при K=1) для поиска.")
            return

        a = max(0, a)
        b = min(ref["steps"], b)
        L = b - a
        if L < 10:
            return

        if ref["bits"] and len(ref["bits"]) >= b:
            target_bits = ref["bits"][a:b]
        elif not ref["is_coin"]:
            _, _, _, _, target_bits = _chunk_worker((ref["p"], ref["k"], a, L, 1))
        else:
            self._set_report("Для монеты нужен точный массив битов.")
            return

        best_target = max(targets, key=lambda x: x["steps"])

        ys = ref["ys"]
        stride_ref = ref["stride"]
        idx_a = min(len(ys) - 1, a // stride_ref)
        idx_b = min(len(ys) - 1, b // stride_ref)
        ref_delta = ys[idx_b] - ys[idx_a]

        self.is_running = True
        self.stop_event.clear()
        self.scan_btn.configure(state="disabled")
        self.status_var.set("Отбор примерных зон...")

        threading.Thread(
            target=self._worker_zonal_search,
            args=(ref, best_target, a, b, target_bits, ref_delta),
            daemon=True,
        ).start()

    def _worker_zonal_search(self, ref, cand, a, b, target_bits, ref_delta):
        t0 = time.time()
        L = len(target_bits)
        c_xs = cand["xs"]
        c_ys = cand["ys"]
        c_stride = cand["stride"]
        c_steps = cand["steps"]

        span_pts = max(1, L // c_stride)
        scored_zones = []
        for i in range(0, len(c_ys) - span_pts):
            d = c_ys[i + span_pts] - c_ys[i]
            err = abs(d - ref_delta)
            scored_zones.append((err, c_xs[i]))

        scored_zones.sort(key=lambda x: x[0])

        zone_radius = max(c_stride * 2, L * 3)
        zones = []
        used = []
        for _err, center_x in scored_zones:
            if any(abs(center_x - u) < zone_radius for u in used):
                continue
            used.append(center_x)
            z_start = max(0, center_x - zone_radius)
            z_end = min(c_steps, center_x + zone_radius + L)
            if z_end - z_start >= L:
                zones.append((z_start, z_end - z_start))
            if len(zones) >= 100:
                break

        pool = self._get_pool()
        found_pos = -1

        if not cand["is_coin"]:
            z_tasks = [(cand["p"], cand["k"], zs, zl, target_bits) for zs, zl in zones]
            for res in pool.imap_unordered(_zone_scan_worker, z_tasks, chunksize=1):
                if self.stop_event.is_set():
                    break
                if res != -1:
                    found_pos = res
                    break

            if found_pos == -1 and not self.stop_event.is_set():
                self.after(0, lambda: self.status_var.set("Углубление поиска по зонам..."))
                block_sz = 1_000_000
                all_tasks = []
                pos = 0
                while pos < c_steps:
                    cnt = min(block_sz + L, c_steps - pos)
                    if cnt >= L:
                        all_tasks.append((cand["p"], cand["k"], pos, cnt, target_bits))
                    pos += block_sz

                checked = 0
                for res in pool.imap_unordered(_zone_scan_worker, all_tasks, chunksize=1):
                    if self.stop_event.is_set():
                        break
                    checked += 1
                    if checked % 20 == 0:
                        pct = min(100.0, checked * 100.0 / max(1, len(all_tasks)))
                        self.after(0, lambda pc=pct: self.status_var.set(f"Сканирование зон: {pc:.1f}%"))
                    if res != -1:
                        found_pos = res
                        break
        elif cand["bits"]:
            idx = cand["bits"].find(target_bits)
            if idx != -1:
                found_pos = idx

        elapsed = time.time() - t0
        self.after(0, lambda: self._finish_zonal_search(ref, cand, a, b, found_pos, len(zones), elapsed))

    def _finish_zonal_search(self, ref, cand, a, b, found_pos, zones_cnt, elapsed):
        self.is_running = False
        self.scan_btn.configure(state="normal")
        L = b - a

        if found_pos != -1:
            self.status_var.set(f"Найдено за {elapsed:.2f} с")
            end_pos = found_pos + L

            span = self.ax.axvspan(found_pos, end_pos, color="#facc15", alpha=0.35, zorder=10)
            l1 = self.ax.axvline(found_pos, color="#facc15", linewidth=1.8, zorder=11)
            l2 = self.ax.axvline(end_pos, color="#facc15", linewidth=1.8, zorder=11)
            self._highlight_artists.extend([span, l1, l2])

            c_ys = cand["ys"]
            c_stride = cand["stride"]
            i0 = max(0, (found_pos - L * 2) // c_stride)
            i1 = min(len(c_ys) - 1, (end_pos + L * 2) // c_stride)
            if i1 > i0:
                sub_y = c_ys[i0:i1 + 1]
                ymn, ymx = min(sub_y), max(sub_y)
                pad_y = max(10.0, (ymx - ymn) * 0.25)
                self.ax.set_xlim(max(0, found_pos - L * 2), min(cand["steps"], end_pos + L * 2))
                self.ax.set_ylim(ymn - pad_y, ymx + pad_y)

            self.canvas.draw_idle()

            rec_k = ""
            if not cand["is_coin"] and cand["p"] == ref["p"]:
                recovered_k = (cand["k"] + found_pos - a) % cand["p"]
                rec_k = f"\nВосстановленный ключ K:\n{recovered_k}"

            self._set_report(
                f"Окно: {a}..{b} | Время: {elapsed:.2f} с\n"
                f"Проверено зон: {zones_cnt}\n\n"
                f"[НАЙДЕНО СОВПАДЕНИЕ]\n"
                f"График: {cand['label']}\n"
                f"Позиция на графике: шаг {found_pos:,}{rec_k}".replace(",", " ")
            )
        else:
            self.status_var.set(f"Завершено за {elapsed:.2f} с")
            self._set_report(
                f"Окно: {a}..{b} | Время: {elapsed:.2f} с\n\n"
                f"Совпадений не найдено.\n"
                f"(Убедитесь, что модуль p одинаковый)."
            )

    def _set_report(self, text: str):
        self.match_txt.configure(state="normal")
        self.match_txt.delete("1.0", tk.END)
        self.match_txt.insert("1.0", text)
        self.match_txt.configure(state="disabled")
# === ДОБАВЛЕНИЕ МАЯКОВОГО ПОИСКА НА GPU (v33 — FAST JACOBI CUDA) ===
try:
    import cupy as cp
    HAS_GPU = cp.cuda.is_available()
except Exception:
    cp = None
    HAS_GPU = False

_CUDA_SRC = r'''
__device__ __forceinline__ unsigned long long jacobi_bit(unsigned long long a, unsigned long long n) {
    int j = 1;
    while (a != 0ULL) {
        int tz = __ffsll((long long)a) - 1;
        a >>= tz;
        if ((tz & 1) != 0) {
            unsigned long long n_mod8 = n & 7ULL;
            if (n_mod8 == 3ULL || n_mod8 == 5ULL) j = -j;
        }
        if ((a & 3ULL) == 3ULL && (n & 3ULL) == 3ULL) j = -j;
        unsigned long long tmp = a;
        a = n % tmp;
        n = tmp;
    }
    return (n == 1ULL && j == -1) ? 1ULL : 0ULL;
}

extern "C" __global__
void beacon_gpu_kernel(
    const unsigned long long* __restrict__ starts,
    int n_starts,
    unsigned long long k_big,
    unsigned long long p,
    const unsigned long long* __restrict__ beacons_sorted,
    int n_beacons,
    int* __restrict__ out_probe_idx,
    int* __restrict__ out_offset,
    unsigned long long* __restrict__ out_win,
    int* __restrict__ found_flag
) {
    int tid = blockDim.x * blockIdx.x + threadIdx.x;
    if (tid >= n_starts || *found_flag != 0) return;

    unsigned long long x = (k_big + starts[tid]) % p;
    unsigned long long win = 0ULL;

    for (int step = 0; step < 320; ++step) {
        unsigned long long bit = jacobi_bit(x, p);
        win = (win << 1) | bit;

        if (step >= 63) {
            int lo = 0;
            int hi = n_beacons - 1;
            while (lo <= hi) {
                int mid = (lo + hi) >> 1;
                unsigned long long v = beacons_sorted[mid];
                if (v == win) {
                    if (atomicCAS(found_flag, 0, 1) == 0) {
                        *out_probe_idx = tid;
                        *out_offset = step - 63;
                        *out_win = win;
                    }
                    return;
                } else if (v < win) {
                    lo = mid + 1;
                } else {
                    hi = mid - 1;
                }
            }
        }
        x += 1ULL;
        if (x == p) x = 0ULL;
    }
}
'''

_GPU_KERNEL = cp.RawKernel(_CUDA_SRC, "beacon_gpu_kernel") if HAS_GPU else None

def _leg_bit(val: int, p: int) -> int:
    if HAS_GMPY2:
        return 1 if gmpy2.legendre(val, p) < 0 else 0
    return 1 if pow(val, (p - 1) // 2, p) > 1 else 0

def _gen_bits_cpu(p: int, k_big: int, start_pos: int, length: int) -> bytes:
    x_val = (k_big + start_pos) % p
    if HAS_GMPY2:
        leg = gmpy2.legendre
        p_mpz = gmpy2.mpz(p)
        if x_val + length <= p:
            return bytes(1 if leg(x, p_mpz) < 0 else 0 for x in range(x_val, x_val + length))
        buf = bytearray(length)
        for i in range(length):
            buf[i] = 1 if leg(x_val, p_mpz) < 0 else 0
            x_val += 1
            if x_val == p:
                x_val = 0
        return bytes(buf)
    exp = (p - 1) // 2
    buf = bytearray(length)
    for i in range(length):
        buf[i] = 1 if pow(x_val, exp, p) > 1 else 0
        x_val += 1
        if x_val == p:
            x_val = 0
    return bytes(buf)

def _beacon_probe_worker(args):
    p, k_big, probe_starts, beacon_dict, target_bits = args
    L = len(target_bits)
    step_span = 256
    probe_len = 64 + step_span
    mask64 = (1 << 64) - 1

    for ps in probe_starts:
        chunk = _gen_bits_cpu(p, k_big, ps, probe_len)
        win = 0
        for i in range(64):
            win = (win << 1) | chunk[i]

        for off in range(step_span + 1):
            if win in beacon_dict:
                for m, b_off in beacon_dict[win]:
                    x_hit = (k_big + ps + off) % p
                    if m == 1:
                        cand_k = (x_hit - b_off) % p
                    else:
                        cand_k = (x_hit * m - b_off) % p
                    rel_pos = (cand_k - k_big) % p
                    if _gen_bits_cpu(p, k_big, rel_pos, L) == target_bits:
                        return rel_pos
            if off < step_span:
                win = ((win << 1) & mask64) | chunk[off + 64]
    return -1

_orig_build_ui = LegendreApp._build_ui
_orig_run_zonal_search = LegendreApp._run_zonal_search
_orig_finish_zonal_search = LegendreApp._finish_zonal_search

def _patched_build_ui(self):
    self.search_method = tk.StringVar(value="beacon")
    _orig_build_ui(self)
    if HAS_GPU:
        for w in self.scan_btn.master.winfo_children():
            if isinstance(w, tk.Label) and "Движок:" in w.cget("text"):
                w.configure(text=w.cget("text") + " + CUDA GPU", fg="#4ade80")
                break
    row_method = ttk.Frame(self.scan_btn.master, style="Sub.TFrame")
    row_method.pack(before=self.scan_btn, fill=tk.X, pady=(0, 4))
    ttk.Radiobutton(
        row_method, text="Блочный поиск", variable=self.search_method, value="block"
    ).pack(side=tk.LEFT, padx=(0, 8))
    ttk.Radiobutton(
        row_method, text="Маяковый поиск", variable=self.search_method, value="beacon"
    ).pack(side=tk.LEFT)

def _patched_run_zonal_search(self, a: int, b: int):
    if self.search_method.get() != "beacon":
        return _orig_run_zonal_search(self, a, b)

    if self.is_running:
        return
    ref = next((it for it in self.series_list if it["uid"] == self.selected_uid), None)
    if not ref:
        return

    targets = [it for it in self.series_list if it["uid"] != ref["uid"] and it["visible"]]
    if targets:
        best_target = max(targets, key=lambda x: x["steps"])
    elif not ref["is_coin"]:
        best_target = {
            "label": f"Весь модуль p ({ref['p'].bit_length()} бит)",
            "p": ref["p"],
            "k": 1,
            "steps": ref["p"],
            "is_coin": False,
            "bits": b"",
            "ys": [],
            "stride": 1,
            "virtual": True,
        }
    else:
        self._set_report("Для монеты нужен второй график в списке.")
        return

    a = max(0, a)
    b = min(ref["steps"], b)
    L = b - a
    if L < 64:
        self._set_report("Для маякового поиска выделите окно >= 64 бит.")
        return

    if ref["bits"] and len(ref["bits"]) >= b:
        target_bits = ref["bits"][a:b]
    elif not ref["is_coin"]:
        _, _, _, _, target_bits = _chunk_worker((ref["p"], ref["k"], a, L, 1))
    else:
        self._set_report("Для монеты нужен точный массив битов.")
        return

    self.is_running = True
    self.stop_event.clear()
    self.scan_btn.configure(state="disabled")
    self.status_var.set("Запуск зондов...")

    threading.Thread(
        target=self._worker_beacon_search,
        args=(ref, best_target, a, b, target_bits),
        daemon=True,
    ).start()

def _worker_beacon_search(self, ref, cand, a, b, target_bits):
    t0 = time.time()
    L = len(target_bits)
    c_steps = cand["steps"]
    found_pos = -1
    probes_checked = 0

    try:
        if cand["is_coin"]:
            if cand["bits"]:
                found_pos = cand["bits"].find(target_bits)
        else:
            p = cand["p"]
            beacon_dict = {}
            mask64 = (1 << 64) - 1
            eff_points = 0

            win = 0
            for i in range(64):
                win = (win << 1) | target_bits[i]
            beacon_dict.setdefault(win, []).append((1, 0))
            for idx in range(1, L - 63):
                win = ((win << 1) & mask64) | target_bits[idx + 63]
                beacon_dict.setdefault(win, []).append((1, idx))
            eff_points += L + 256

            max_m = min(64, (L - 1) // 63) if L <= 20000 else min(16, (L - 1) // 63)
            for m in range(2, max_m + 1):
                flip = _leg_bit(m, p)
                max_off = L - 63 * m
                for start_off in range(max_off):
                    sl = target_bits[start_off : start_off + 63 * m + 1 : m]
                    val = 0
                    for byte_v in sl:
                        val = (val << 1) | (byte_v ^ flip)
                    beacon_dict.setdefault(val, []).append((m, start_off))
                eff_points += max_off + 256

            half_p = p // 2
            use_half_sym = (p % 4 == 1) and (c_steps > half_p)
            max_start = max(0, c_steps - 320)

            if HAS_GPU and p < (1 << 63) and c_steps < (1 << 63):
                sorted_keys = sorted(beacon_dict.keys())
                d_beacons = cp.asarray(sorted_keys, dtype=cp.uint64)
                n_beacons = len(sorted_keys)
                gpu_batch = 262144
                threads = 256
                blocks = (gpu_batch + threads - 1) // threads

                d_out_idx = cp.zeros(1, dtype=cp.int32)
                d_out_off = cp.zeros(1, dtype=cp.int32)
                d_out_win = cp.zeros(1, dtype=cp.uint64)
                d_found = cp.zeros(1, dtype=cp.int32)

                while not self.stop_event.is_set() and found_pos == -1:
                    if use_half_sym:
                        half_batch = gpu_batch // 2
                        s1 = cp.random.randint(0, max_start + 1, size=half_batch, dtype=cp.uint64)
                        s2 = (s1 + half_p) % (max_start + 1)
                        d_starts = cp.concatenate([s1, s2])
                    else:
                        d_starts = cp.random.randint(0, max_start + 1, size=gpu_batch, dtype=cp.uint64)

                    n_st = int(d_starts.size)
                    _GPU_KERNEL(
                        (blocks,),
                        (threads,),
                        (
                            d_starts,
                            n_st,
                            cp.uint64(cand["k"]),
                            cp.uint64(p),
                            d_beacons,
                            n_beacons,
                            d_out_idx,
                            d_out_off,
                            d_out_win,
                            d_found,
                        ),
                    )
                    cp.cuda.Stream.null.synchronize()
                    probes_checked += n_st

                    if int(d_found) != 0:
                        hit_idx = int(d_out_idx)
                        hit_off = int(d_out_off)
                        hit_win = int(d_out_win)
                        ps = int(d_starts[hit_idx])
                        for m, b_off in beacon_dict.get(hit_win, []):
                            x_hit = (cand["k"] + ps + hit_off) % p
                            if m == 1:
                                cand_k = (x_hit - b_off) % p
                            else:
                                cand_k = (x_hit * m - b_off) % p
                            rel_pos = (cand_k - cand["k"]) % p
                            if _gen_bits_cpu(p, cand["k"], rel_pos, L) == target_bits:
                                found_pos = rel_pos
                                break
                        if found_pos == -1:
                            d_found.fill(0)

                    prob = (1.0 - math.exp(-(probes_checked * eff_points) / max(1, c_steps))) * 100.0
                    spd = (probes_checked / 1e6) / max(0.01, time.time() - t0)
                    self.after(
                        0,
                        lambda pr=prob, sp=spd, bm=len(beacon_dict): self.status_var.set(
                            f"[GPU] Маяков: {bm:,} | {sp:.2f} Mзонд/с (Шанс: {pr:.3f}%)"
                        ),
                    )
            else:
                pool = self._get_pool()
                workers = max(1, os.cpu_count() or 1)
                batch_size = 2048

                while not self.stop_event.is_set() and found_pos == -1:
                    starts = []
                    for _ in range(workers * batch_size):
                        s = random.randint(0, max_start) if max_start > 0 else 0
                        starts.append(s)
                        if use_half_sym:
                            starts.append((s + half_p) % max(1, max_start + 1))

                    per_w = max(1, len(starts) // workers)
                    tasks = [
                        (p, cand["k"], starts[i : i + per_w], beacon_dict, target_bits)
                        for i in range(0, len(starts), per_w)
                    ]
                    for res in pool.imap_unordered(_beacon_probe_worker, tasks, chunksize=1):
                        probes_checked += per_w
                        if self.stop_event.is_set():
                            break
                        if res != -1:
                            found_pos = res
                            break
                    if found_pos != -1:
                        break
                    prob = (1.0 - math.exp(-(probes_checked * eff_points) / max(1, c_steps))) * 100.0
                    spd = (probes_checked / 1e6) / max(0.01, time.time() - t0)
                    self.after(
                        0,
                        lambda pr=prob, sp=spd, bm=len(beacon_dict): self.status_var.set(
                            f"Маяков: {bm:,} | {sp:.2f} Mзонд/с (Шанс: {pr:.3f}%)"
                        ),
                    )
    except Exception as e:
        err_msg = str(e)
        self.after(0, lambda: self._set_report(f"Ошибка в маяковом поиске:\n{err_msg}"))

    elapsed = time.time() - t0
    self.after(0, lambda: self._patched_finish_search(ref, cand, a, b, found_pos, probes_checked, elapsed))

def _patched_finish_search(self, ref, cand, a, b, found_pos, zones_cnt, elapsed):
    if cand.get("virtual"):
        self.is_running = False
        self.scan_btn.configure(state="normal")
        if found_pos != -1:
            self.status_var.set(f"Найдено за {elapsed:.2f} с")
            recovered_k = (cand["k"] + found_pos - a) % cand["p"]
            self._set_report(
                f"Окно: {a}..{b} | Время: {elapsed:.2f} с\n"
                f"Проверено зондов: {zones_cnt:,}\n\n"
                f"[НАЙДЕНО СОВПАДЕНИЕ]\n"
                f"Позиция на круге p: шаг {found_pos:,}\n"
                f"Восстановленный ключ K:\n{recovered_k}".replace(",", " ")
            )
        else:
            self.status_var.set(f"Остановлено ({elapsed:.2f} с)")
            self._set_report(
                f"Окно: {a}..{b} | Время: {elapsed:.2f} с\n"
                f"Проверено зондов: {zones_cnt:,}\n\n"
                f"Поиск прерван (совпадение пока не встретилось)."
            )
    else:
        _orig_finish_zonal_search(self, ref, cand, a, b, found_pos, zones_cnt, elapsed)

LegendreApp._build_ui = _patched_build_ui
LegendreApp._run_zonal_search = _patched_run_zonal_search
LegendreApp._worker_beacon_search = _worker_beacon_search
LegendreApp._patched_finish_search = _patched_finish_search
# === КОНЕЦ ДОБАВЛЕНИЯ ===





# === ДОБАВЛЕНИЕ ВЕКТОРНОГО ПОИСКА (v34 — VECTOR FILTER) ===
#
# Идея: вместо дорогого сравнения каждого случайного ключа с длинным окном —
# заранее отсеивать плохие позиции дешёвым "вектором-отпечатком".
#
#  A) p <= V34_TABLE_MAX_P: один раз строим УПАКОВАННЫЙ битовый вектор всего
#     периода B[x] = бит символа Лежандра(x/p), x = 0..p-1 (от ключа не
#     зависит!, p/8 байт: 2^24 -> 2 МБ, 2^30 -> 128 МБ). Поток любого ключа K —
#     циклический сдвиг B. Поиск ключа по окну = точный подстрочный поиск
#     (C-memmem) по 8 битовым выравниваниям: миллисекунды, без случайности,
#     второй график не нужен. Таблица кэшируется.
#
#  B) p больше порога: каскадный маяковый поиск.
#     - Словарь маяков: все 64-битные окна цели + окна ЗЕРКАЛЬНОГО образа
#       (B[p-x] = B[x] ^ (p%4==3)) -> сканируем только половину круга.
#     - Дешёвый фильтр: битмап по младшим G битам окна отсеивает ~94-99%
#       позиций ДО дорогого поиска по словарю (на GPU — до бинарного поиска).
#     - CPU: биты считает gmpy2 (C), а упаковка 257 окон каждого зонда,
#       фильтр и сравнение со словарём идут целыми numpy-векторами.
#     - Окно и маяки идут подряд, поэтому шанс попадания одного зонда =
#       (L + 194) / half. При длинном окне случайные прыжки выгоднее сплошного
#       фронта (~L/256 раз), при коротком (L < 512) — наоборот. Режим
#       выбирается автоматически; если шанс уже ~1, а совпадения нет —
#       автопереход на сплошной перебор с доказательным "нет".
#     - Галочка "сплошной" сразу включает доказательный режим.
#
# Исправления относительно v33:
#   * Маяки m >= 2 в v33 не могли сработать: они строятся из прореженных
#     с шагом m бит цели, а зонд читает подряд идущие биты — совпадение
#     возможно только при m == 1. К тому же восстановление шло через
#     умножение на m вместо обратного элемента. Здесь m >= 2 убраны.
#   * use_half_sym (старт + p/2) не является симметрией Лежандра: настоящая
#     симметрия — зеркало B[p-x] = B[x]*leg(-1), а не сдвиг на p/2.
#     Здесь она реализована корректно (разворот окна + XOR при p = 4k+3).
#   * Вероятность в статусе считается по честной формуле
#     1 - exp(-зонды * (L + 194) / half).

try:
    import numpy as _v34_np
except Exception:
    _v34_np = None

try:
    import gmpy2 as _v34_gmpy2
    _V34_HAS_GMPY2 = True
except Exception:
    _v34_gmpy2 = None
    _V34_HAS_GMPY2 = False

try:
    import cupy as _v34_cp
    _V34_HAS_GPU = _v34_cp.cuda.is_available()
except Exception:
    _v34_cp = None
    _V34_HAS_GPU = False

# --- настройки ---
V34_TABLE_MAX_P = (1 << 30) if _v34_np is not None else (1 << 26)  # упакованная таблица: p/8 байт
V34_SPAN = 256                 # новых позиций на зонд
V34_PROBE_LEN = 320            # 64 + SPAN бит на зонд
V34_BATCH_CPU = 4096           # зондов в numpy-батче (запасной путь без gmpy2)
V34_BATCH_GPU = 262144         # зондов в GPU-батче
V34_TASK_STARTS = 512          # зондов на задачу воркера gmpy2
V34_MAX_HITS_SHOW = 6
V34_SWEEP_AFTER = 30.0         # ожидаемых попаданий до перехода на сплошной

_V34_U64 = (1 << 63)           # numpy/GPU путь работает при p < 2^63


def _v34_bit(x: int, p: int) -> int:
    if _V34_HAS_GMPY2:
        return 1 if _v34_gmpy2.legendre(x, p) < 0 else 0
    return 1 if pow(x, (p - 1) // 2, p) > 1 else 0


def _v34_gen_bits(p: int, start: int, length: int) -> bytes:
    """Биты B[start..start+length) по абсолютной позиции (с заворотом через p)."""
    x = start % p
    if _V34_HAS_GMPY2:
        leg = _v34_gmpy2.legendre
        pm = _v34_gmpy2.mpz(p)
        if x + length <= p:
            return bytes(1 if leg(v, pm) < 0 else 0 for v in range(x, x + length))
        buf = bytearray(length)
        for i in range(length):
            buf[i] = 1 if leg(x, pm) < 0 else 0
            x += 1
            if x == p:
                x = 0
        return bytes(buf)
    exp = (p - 1) // 2
    buf = bytearray(length)
    for i in range(length):
        buf[i] = 1 if pow(x, exp, p) > 1 else 0
        x += 1
        if x == p:
            x = 0
    return bytes(buf)


def _v34_verify(p: int, X: int, t: bytes) -> bool:
    """Полная проверка окна с ранним выходом при первом несовпадении."""
    L = len(t)
    step = 128
    for s in range(0, L, step):
        n = min(step, L - s)
        if _v34_gen_bits(p, X + s, n) != t[s:s + n]:
            return False
    return True


# --- векторный (numpy) алгоритм Якоби для целого батча (запасной, без gmpy2) ---
def _v34_jacobi_bits(xs, p: int):
    np = _v34_np
    one = np.uint64(1)
    a = (xs % np.uint64(p)).astype(np.uint64, copy=True)
    n = np.full(a.shape, p, dtype=np.uint64)
    j = np.ones(a.shape, dtype=np.int8)
    idx = np.flatnonzero(a)
    a, n, j = a[idx], n[idx], j[idx]
    out = np.zeros(xs.size, dtype=np.uint8)
    while a.size:
        lb = a & (~a + one)
        # число trailing zeros = экспонента float64 (lb — степень двойки)
        tz = (lb.astype(np.float64).view(np.uint64) >> np.uint64(52)) - np.uint64(1023)
        a >>= tz
        n8 = n & np.uint64(7)
        flip = ((tz & one) != 0) & ((n8 == 3) | (n8 == 5))
        j[flip] = -j[flip]
        flip2 = ((a & np.uint64(3)) == 3) & ((n & np.uint64(3)) == 3)
        j[flip2] = -j[flip2]
        new_a = n % a
        n = a.copy()
        a = new_a
        dead = a == 0
        if dead.any():
            out[idx[dead]] = ((j[dead] < 0) & (n[dead] == 1)).astype(np.uint8)
            keep = ~dead
            a, n, j, idx = a[keep], n[keep], j[keep], idx[keep]
    return out


# --- A) таблица периода (упакованная, p/8 байт) ---
def _v34_table_worker(args):
    p, start, count = args
    if _V34_HAS_GMPY2:
        leg = _v34_gmpy2.legendre
        pm = _v34_gmpy2.mpz(p)
        raw = bytes(1 if leg(x, pm) < 0 else 0 for x in range(start, start + count))
    elif _v34_np is not None and p < _V34_U64:
        raw = _v34_jacobi_bits(_v34_np.arange(start, start + count, dtype=_v34_np.uint64), p).tobytes()
    else:
        exp = (p - 1) // 2
        raw = bytes(1 if pow(x, exp, p) > 1 else 0 for x in range(start, start + count))
    if _v34_np is not None:
        return _v34_np.packbits(_v34_np.frombuffer(raw, dtype=_v34_np.uint8), bitorder="big").tobytes()
    return raw


def _v34_unpack_region(Bp: bytes, p: int, lo: int, hi: int) -> bytes:
    """Распаковать биты B[lo..hi) из упакованной таблицы (небольшой регион)."""
    np = _v34_np
    b0, b1 = lo // 8, (hi + 7) // 8
    arr = np.unpackbits(np.frombuffer(Bp[b0:b1], dtype=np.uint8), bitorder="big")
    return arr[lo - b0 * 8: hi - b0 * 8].tobytes()


def v34_table_find(Bp, p: int, a: int, t: bytes) -> list:
    """Все K, при которых окно [a, a+L) потока ключа K равно t. Точно.
    Bp — упакованная таблица (numpy-путь) или сырые 0/1 байты (запасной)."""
    L = len(t)
    hits = []
    if _v34_np is None:
        BB = Bp + Bp[:L - 1]
        start = 0
        while len(hits) < 4096:
            idx = BB.find(t, start)
            if idx == -1 or idx >= p:
                break
            hits.append((idx - a) % p)
            start = idx + 1
        return hits

    np = _v34_np
    t_full = None
    if L > p:                        # окно длиннее периода: ищем по p бит, проверяем целиком
        t_full = t
        t = t[:p]
        L = p
    if L < 8 or L > p // 2:
        # короткое окно или окно сравнимо с периодом: распакуем и ищем по 0/1
        raw = _v34_unpack_region(Bp, p, 0, p)
        BB = raw + raw[:L - 1]
        start = 0
        while len(hits) < 4096:
            idx = BB.find(t, start)
            if idx == -1 or idx >= p:
                break
            hits.append((idx - a) % p)
            start = idx + 1
        if t_full is not None:
            hits = [k for k in hits if _v34_verify(p, (k + a) % p, t_full)]
        return hits
    B = np.frombuffer(Bp, dtype=np.uint8)
    nb_full, rem = L // 8, L % 8
    needle = np.packbits(np.frombuffer(t[:nb_full * 8], dtype=np.uint8), bitorder="big").tobytes()
    last_need = 0
    if rem:
        for b in t[nb_full * 8:]:
            last_need = (last_need << 1) | b
        last_need <<= 8 - rem
    lim = p - L                      # окна целиком внутри периода
    for s in range(8):
        if s == 0:
            hay = Bp
        else:
            shifted = (B[:-1] << s) | (B[1:] >> (8 - s))
            tail = np.array([(int(B[-1]) << s) & 0xFF], dtype=np.uint8)
            hay = np.concatenate([shifted, tail]).tobytes()
        start = 0
        while len(hits) < 4096:
            idx = hay.find(needle, start)
            if idx == -1:
                break
            start = idx + 1
            X = s + 8 * idx
            if X > lim:
                continue
            if rem and (hay[idx + nb_full] & (0xFF << (8 - rem) & 0xFF)) != last_need:
                continue
            hits.append((X - a) % p)
    # окна, переходящие через край периода
    if L > 1 and len(hits) < 4096:
        border = _v34_unpack_region(Bp, p, p - L + 1, p) + _v34_unpack_region(Bp, p, 0, L - 1)
        start = 0
        while len(hits) < 4096:
            idx = border.find(t, start)
            if idx == -1 or idx >= L - 1:
                break
            hits.append((p - L + 1 + idx - a) % p)
            start = idx + 1
    if t_full is not None:
        hits = [k for k in hits if _v34_verify(p, (k + a) % p, t_full)]
    return hits


# --- B) каскадные маяки: прямое окно + зеркальное ---
def v34_build_beacons(t: bytes, p: int):
    L = len(t)
    ts = t if L <= p else t[:p]
    span = len(ts) - 63
    f = 1 if p % 4 == 3 else 0
    u = bytes(b ^ f for b in reversed(ts))      # зеркальный образ окна
    mask = (1 << 64) - 1
    beacons = {}
    for seq, kind in ((ts, 0), (u, 1)):
        w = 0
        for i in range(64):
            w = (w << 1) | seq[i]
        beacons.setdefault(w, []).append((kind, 0))
        for o in range(1, span):
            w = ((w << 1) & mask) | seq[o + 63]
            beacons.setdefault(w, []).append((kind, o))
    nb = len(beacons)
    gate_bits = min(24, max(16, nb.bit_length() + 4))
    gate = bytearray(1 << (gate_bits - 3))
    for w in beacons:
        g = w & ((1 << gate_bits) - 1)
        gate[g >> 3] |= 1 << (g & 7)
    sb = None
    if _v34_np is not None:
        sb = _v34_np.array(sorted(beacons.keys()), dtype=_v34_np.uint64)
    return beacons, sb, bytes(gate), gate_bits


def _v34_recover(p: int, y: int, kind: int, o: int, L: int, a: int, t: bytes):
    """y — абсолютная позиция совпавшего 64-битного окна. Возвращает K или -1."""
    if kind == 0:
        X = (y - o) % p
    else:
        Y0 = (y - o) % p
        X = (p - Y0 - L + 1) % p
    if _v34_verify(p, X, t):
        return (X - a) % p
    return -1


def _v34_pack_words(bits_u8):
    """uint8 (n, 320) -> uint64 (n, 257): все 64-битные окна, векторно."""
    np = _v34_np
    win = np.lib.stride_tricks.sliding_window_view(bits_u8, 64, axis=-1)
    return np.packbits(win, axis=-1, bitorder="big").view(">u8").reshape(bits_u8.shape[0], V34_SPAN + 1).astype(np.uint64)


def _v34_gate_pass(words, gate_bytes, gate_bits):
    np = _v34_np
    gate = np.frombuffer(gate_bytes, dtype=np.uint8)
    g = words & np.uint64((1 << gate_bits) - 1)
    return ((gate[g >> 3] >> (g & 7)) & 1) != 0


def _v34_cascade_batch_numpy(p, starts, sb, gate_bytes, gate_bits, beacons, t, a):
    """Запасной путь без gmpy2: биты тоже векторно (numpy-Якоби)."""
    np = _v34_np
    n = len(starts)
    L = len(t)
    xs = (starts[:, None] + np.arange(V34_PROBE_LEN, dtype=np.uint64)[None, :]) % np.uint64(p)
    bits = _v34_jacobi_bits(xs.ravel(), p).reshape(n, V34_PROBE_LEN)
    words = _v34_pack_words(bits)
    ii = np.flatnonzero(_v34_gate_pass(words, gate_bytes, gate_bits).ravel())
    if ii.size:
        wf = words.ravel()[ii]
        pos = np.searchsorted(sb, wf)
        posc = np.minimum(pos, len(sb) - 1)
        ok = (pos < len(sb)) & (sb[posc] == wf)
        for j in np.flatnonzero(ok):
            probe_i, off = divmod(int(ii[j]), V34_SPAN + 1)
            y = int(starts[probe_i]) + off
            for kind, o in beacons[int(wf[j])]:
                K = _v34_recover(p, y, kind, o, L, a, t)
                if K != -1:
                    return K
    return -1


def _v34_probe_worker(args):
    """Основной CPU-путь: биты gmpy2 (C), упаковка/фильтр/поиск — векторами."""
    p, starts, beacons, gate_bytes, gate_bits, t, a = args
    L = len(t)
    np = _v34_np
    if np is not None:
        bits = b"".join(_v34_gen_bits(p, y, V34_PROBE_LEN) for y in starts)
        arr = np.frombuffer(bits, dtype=np.uint8).reshape(len(starts), V34_PROBE_LEN)
        words = _v34_pack_words(arr)
        ii = np.flatnonzero(_v34_gate_pass(words, gate_bytes, gate_bits).ravel())
        for j in ii:
            probe_i, off = divmod(int(j), V34_SPAN + 1)
            ent = beacons.get(int(words[probe_i, off]))
            if ent:
                y = starts[probe_i] + off
                for kind, o in ent:
                    K = _v34_recover(p, y, kind, o, L, a, t)
                    if K != -1:
                        return K
    else:
        mask = (1 << 64) - 1
        gm = (1 << gate_bits) - 1
        for y in starts:
            chunk = _v34_gen_bits(p, y, V34_PROBE_LEN)
            w = 0
            for i in range(64):
                w = (w << 1) | chunk[i]
            for off in range(V34_SPAN + 1):
                g = w & gm
                if gate_bytes[g >> 3] & (1 << (g & 7)):
                    ent = beacons.get(w)
                    if ent:
                        for kind, o in ent:
                            K = _v34_recover(p, y + off, kind, o, L, a, t)
                            if K != -1:
                                return K
                if off < V34_SPAN:
                    w = ((w << 1) & mask) | chunk[off + 64]
    return -1


# --- GPU: отпечаток-битмап проверяется ДО бинарного поиска по словарю ---
_V34_CUDA_SRC = r'''
__device__ __forceinline__ unsigned long long v34_jacobi_bit(unsigned long long a, unsigned long long n) {
    int j = 1;
    while (a != 0ULL) {
        int tz = __ffsll((long long)a) - 1;
        a >>= tz;
        if ((tz & 1) != 0) {
            unsigned long long n_mod8 = n & 7ULL;
            if (n_mod8 == 3ULL || n_mod8 == 5ULL) j = -j;
        }
        if ((a & 3ULL) == 3ULL && (n & 3ULL) == 3ULL) j = -j;
        unsigned long long tmp = a;
        a = n % tmp;
        n = tmp;
    }
    return (n == 1ULL && j == -1) ? 1ULL : 0ULL;
}

extern "C" __global__
void v34_vector_kernel(
    const unsigned long long* __restrict__ starts,
    int n_starts,
    unsigned long long p,
    const unsigned long long* __restrict__ beacons_sorted,
    int n_beacons,
    const unsigned int* __restrict__ gate,
    int gate_bits,
    int* __restrict__ out_probe_idx,
    int* __restrict__ out_offset,
    unsigned long long* __restrict__ out_win,
    int* __restrict__ found_flag
) {
    int tid = blockDim.x * blockIdx.x + threadIdx.x;
    if (tid >= n_starts || *found_flag != 0) return;

    unsigned long long x = starts[tid] % p;
    unsigned long long win = 0ULL;
    unsigned long long gmask = (1ULL << gate_bits) - 1ULL;

    for (int step = 0; step < 320; ++step) {
        win = (win << 1) | v34_jacobi_bit(x, p);
        if (step >= 63) {
            unsigned long long g = win & gmask;
            if ((gate[g >> 5] >> (g & 31ULL)) & 1u) {   // дешёвый отсев
                int lo = 0, hi = n_beacons - 1;
                while (lo <= hi) {
                    int mid = (lo + hi) >> 1;
                    unsigned long long v = beacons_sorted[mid];
                    if (v == win) {
                        if (atomicCAS(found_flag, 0, 1) == 0) {
                            *out_probe_idx = tid;
                            *out_offset = step - 63;
                            *out_win = win;
                        }
                        return;
                    } else if (v < win) lo = mid + 1;
                    else hi = mid - 1;
                }
            }
        }
        x += 1ULL;
        if (x == p) x = 0ULL;
    }
}
'''

_v34_kernel_cache = None


def _v34_get_kernel():
    global _v34_kernel_cache
    if _v34_kernel_cache is None and _V34_HAS_GPU:
        _v34_kernel_cache = _v34_cp.RawKernel(_V34_CUDA_SRC, "v34_vector_kernel")
    return _v34_kernel_cache


# --- интеграция в UI (только если патч вставлен в основной скрипт) ---
if "LegendreApp" in globals():

    _v34_prev_build_ui = LegendreApp._build_ui
    _v34_prev_run_zonal = LegendreApp._run_zonal_search

    def _v34_build_ui(self):
        _v34_prev_build_ui(self)
        self._v34_tables = {}
        self._v34_sweep = tk.BooleanVar(value=False)
        if not hasattr(self, "search_method"):
            self.search_method = tk.StringVar(value="vector")
        row_v = ttk.Frame(self.scan_btn.master, style="Sub.TFrame")
        row_v.pack(before=self.scan_btn, fill=tk.X, pady=(0, 4))
        ttk.Radiobutton(
            row_v, text="Векторный поиск (v34)", variable=self.search_method, value="vector"
        ).pack(side=tk.LEFT)
        ttk.Checkbutton(row_v, text="сплошной", variable=self._v34_sweep).pack(side=tk.LEFT, padx=(6, 0))
        if _V34_HAS_GPU:
            ttk.Label(row_v, text="GPU", foreground="#4ade80").pack(side=tk.LEFT, padx=(6, 0))
        elif _V34_HAS_GMPY2:
            ttk.Label(row_v, text="gmpy2+vec", foreground="#38bdf8").pack(side=tk.LEFT, padx=(6, 0))
        elif _v34_np is not None:
            ttk.Label(row_v, text="numpy", foreground="#38bdf8").pack(side=tk.LEFT, padx=(6, 0))

    def _v34_run_zonal_search(self, a: int, b: int):
        if getattr(self, "search_method", None) is None or self.search_method.get() != "vector":
            return _v34_prev_run_zonal(self, a, b)

        if self.is_running:
            return
        ref = next((it for it in self.series_list if it["uid"] == self.selected_uid), None)
        if not ref:
            self._set_report("Сначала выберите график ключа в списке справа.")
            return
        if ref["is_coin"]:
            self._set_report("Векторный поиск работает только с графиком Лежандра (не монета).")
            return

        p = ref["p"]
        a = max(0, a)
        b = min(ref["steps"], b)
        L = b - a
        if L < 8:
            self._set_report("Выделите окно >= 8 бит.")
            return
        if p > V34_TABLE_MAX_P and L < 64:
            self._set_report(f"Для p > 2^{V34_TABLE_MAX_P.bit_length() - 1} нужно окно >= 64 бит.")
            return

        t = _v34_gen_bits(p, (ref["k"] + a) % p, L)

        self.is_running = True
        self.stop_event.clear()
        self.scan_btn.configure(state="disabled")
        self.status_var.set("Векторный поиск: подготовка...")
        threading.Thread(
            target=self._v34_worker, args=(ref, a, b, t, self._v34_sweep.get()), daemon=True
        ).start()

    def _v34_worker(self, ref, a, b, t, sweep):
        t0 = time.time()
        p = ref["p"]
        L = len(t)
        res = None
        try:
            if p <= V34_TABLE_MAX_P:
                # --- A) полный битовый вектор периода + точный поиск ---
                B = self._v34_tables.get(p)
                built = False
                if B is None:
                    pool = self._get_pool()
                    chunk = 1 << 20
                    tasks = [(p, s, min(chunk, p - s)) for s in range(0, p, chunk)]
                    parts = []
                    done = 0
                    for part in pool.imap(_v34_table_worker, tasks, chunksize=1):
                        if self.stop_event.is_set():
                            raise InterruptedError()
                        parts.append(part)
                        done += len(part) * (8 if _v34_np is not None else 1)
                        pc = min(100.0, done * 100.0 / p)
                        self.after(0, lambda v=pc: self.status_var.set(f"Вектор периода p: {v:.1f}%"))
                    B = b"".join(parts)
                    self._v34_tables = {p: B}      # кэш только для последнего p
                    built = True
                self.after(0, lambda: self.status_var.set("Вектор готов, точный поиск..."))
                hits = v34_table_find(B, p, a, t)
                res = {"mode": "table", "hits": hits, "built": built, "elapsed": time.time() - t0}
            else:
                # --- B) каскадный маяковый поиск по половине круга ---
                beacons, sb, gate, gate_bits = v34_build_beacons(t, p)
                half = (p + 1) // 2
                # окно и маяки идут подряд: шанс зонда = ширина зоны / half
                lam = (min(L, p) - 63 + V34_SPAN + 1) / half
                cursor = 0
                probes = 0
                found = -1
                sweeping = sweep or L < 2 * V34_SPAN
                use_gpu = _V34_HAS_GPU and p < _V34_U64
                use_np = (not use_gpu) and (not _V34_HAS_GMPY2) and _v34_np is not None and p < _V34_U64
                engine = "GPU" if use_gpu else ("gmpy2+vec" if _V34_HAS_GMPY2 else ("numpy" if use_np else "CPU"))
                workers = max(1, os.cpu_count() or 1)

                if use_gpu:
                    cp = _v34_cp
                    kern = _v34_get_kernel()
                    d_beacons = cp.asarray(sorted(beacons.keys()), dtype=cp.uint64)
                    d_gate = cp.asarray(_v34_np.frombuffer(gate, dtype=_v34_np.uint32))
                    d_idx = cp.zeros(1, dtype=cp.int32)
                    d_off = cp.zeros(1, dtype=cp.int32)
                    d_win = cp.zeros(1, dtype=cp.uint64)
                    d_found = cp.zeros(1, dtype=cp.int32)
                    threads = 256

                while not self.stop_event.is_set() and found == -1:
                    if sweeping and cursor >= half:
                        break
                    if use_gpu:
                        batch = V34_BATCH_GPU
                    elif use_np:
                        batch = V34_BATCH_CPU
                    else:
                        batch = workers * V34_TASK_STARTS
                    if sweeping:
                        cnt = min(batch, (half - cursor + V34_SPAN - 1) // V34_SPAN)
                        if cnt <= 0:
                            break
                        starts_list = [cursor + V34_SPAN * i for i in range(cnt)]
                        cursor += cnt * V34_SPAN
                    else:
                        cnt = batch
                        starts_list = [random.randrange(half) for _ in range(cnt)]

                    if use_gpu:
                        starts_np = _v34_np.array(starts_list, dtype=_v34_np.uint64)
                        d_starts = cp.asarray(starts_np)
                        blocks = (cnt + threads - 1) // threads
                        kern((blocks,), (threads,), (
                            d_starts, cnt, cp.uint64(p), d_beacons, len(d_beacons),
                            d_gate, gate_bits, d_idx, d_off, d_win, d_found,
                        ))
                        cp.cuda.Stream.null.synchronize()
                        if int(d_found) != 0:
                            y = int(starts_np[int(d_idx)]) + int(d_off)
                            for kind, o in beacons.get(int(d_win), []):
                                found = _v34_recover(p, y, kind, o, L, a, t)
                                if found != -1:
                                    break
                            if found == -1:
                                d_found.fill(0)
                    elif use_np:
                        starts_np = _v34_np.array(starts_list, dtype=_v34_np.uint64)
                        found = _v34_cascade_batch_numpy(p, starts_np, sb, gate, gate_bits, beacons, t, a)
                    else:
                        per = V34_TASK_STARTS
                        tasks = [(p, starts_list[i:i + per], beacons, gate, gate_bits, t, a)
                                 for i in range(0, cnt, per)]
                        for r in self._get_pool().imap_unordered(_v34_probe_worker, tasks, chunksize=1):
                            if self.stop_event.is_set():
                                break
                            if r != -1:
                                found = r
                                break

                    probes += cnt
                    dt = max(0.01, time.time() - t0)
                    spd = probes / dt
                    if sweeping:
                        pc = min(100.0, cursor * 100.0 / half)
                        self.after(0, lambda v=pc, s=spd, e=engine: self.status_var.set(
                            f"[{e}] Сплошной: {v:.2f}% полукруга | {s / 1e6:.2f} Mзонд/с"))
                    else:
                        prob = (1.0 - math.exp(-probes * lam)) * 100.0
                        self.after(0, lambda pr=prob, s=spd, e=engine: self.status_var.set(
                            f"[{e}] Каскад: {s / 1e6:.2f} Mзонд/с | шанс {pr:.3f}%"))
                        if probes * lam > V34_SWEEP_AFTER:
                            sweeping = True
                            cursor = 0
                            self.after(0, lambda: self.status_var.set(
                                "Шанс исчерпан — сплошной перебор для доказательства..."))

                res = {
                    "mode": "cascade", "hits": [found] if found != -1 else [],
                    "engine": engine, "probes": probes,
                    "scanned": min(100.0, cursor * 100.0 / half),
                    "exhaustive": sweeping and cursor >= half and found == -1,
                    "beacons": len(beacons), "elapsed": time.time() - t0,
                }
        except InterruptedError:
            res = None
        except Exception as e:
            msg = str(e)
            self.after(0, lambda m=msg: self._set_report(f"Ошибка векторного поиска:\n{m}"))
            res = None
        self.after(0, lambda: self._v34_finish(ref, a, b, res))

    def _v34_finish(self, ref, a, b, res):
        self.is_running = False
        self.scan_btn.configure(state="normal")
        L = b - a
        if res is None:
            self.status_var.set("Остановлено.")
            self._set_report(f"Окно: {a}..{b}\nПоиск остановлен.")
            return

        elapsed = res["elapsed"]
        hits = res["hits"]
        if res["mode"] == "table":
            head = (f"Режим: точный вектор периода (p = {ref['p']})\n"
                    f"Таблица: {'построена' if res['built'] else 'из кэша'} | Окно: {a}..{b} ({L} бит)\n"
                    f"Время: {elapsed:.2f} с\n\n")
        else:
            head = (f"Режим: каскад [{res['engine']}] | Маяков: {res['beacons']:,}\n"
                    f"Зондов: {res['probes']:,} | Полукруг: {res['scanned']:.2f}%\n"
                    f"Окно: {a}..{b} ({L} бит) | Время: {elapsed:.2f} с\n\n").replace(",", " ")

        if hits:
            self.status_var.set(f"Ключ найден за {elapsed:.2f} с")
            span = self.ax.axvspan(a, b, color="#facc15", alpha=0.30, zorder=10)
            l1 = self.ax.axvline(a, color="#facc15", linewidth=1.5, zorder=11)
            l2 = self.ax.axvline(b, color="#facc15", linewidth=1.5, zorder=11)
            self._highlight_artists.extend([span, l1, l2])
            self.canvas.draw_idle()
            if len(hits) == 1:
                body = f"[КЛЮЧ ВОССТАНОВЛЕН]\nK = {hits[0]}\n\nПроверка: окно перегенерировано из K и совпадает."
            else:
                shown = "\n".join(str(k) for k in hits[:V34_MAX_HITS_SHOW])
                more = f"\n... и ещё {len(hits) - V34_MAX_HITS_SHOW}" if len(hits) > V34_MAX_HITS_SHOW else ""
                body = (f"[НАЙДЕНО {len(hits)} КАНДИДАТОВ]\nОкно короткое — ключ неоднозначен:\n{shown}{more}\n"
                        f"Увеличьте окно (>= 64 бит) для единственного ответа.")
            self._set_report(head + body)
        else:
            self.status_var.set(f"Завершено за {elapsed:.2f} с")
            if res.get("exhaustive"):
                body = ("[СОВПАДЕНИЙ НЕТ — ПОЛНЫЙ ПЕРЕБОР]\nПолукруг пройден целиком (с зеркальной симметрией\n"
                        "это весь период). Такого окна в потоке нет.")
            elif res["mode"] == "cascade":
                body = "Поиск остановлен до полного покрытия."
            else:
                body = "Совпадений нет."
            self._set_report(head + body)

    LegendreApp._build_ui = _v34_build_ui
    LegendreApp._run_zonal_search = _v34_run_zonal_search
    LegendreApp._v34_worker = _v34_worker
    LegendreApp._v34_finish = _v34_finish
# === КОНЕЦ ДОБАВЛЕНИЯ v34 ===


if __name__ == "__main__":
    mp.freeze_support()
    app = LegendreApp()
    app.mainloop()
