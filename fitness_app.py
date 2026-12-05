"""Ритм. Приложение-компаньон для имитируемого фитнес-браслета."""
from datetime import date, datetime, timedelta
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk, messagebox
import tkinter.font as tkfont
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from fitness_core import FitnessStore

NAVY = "#263b30"
TEAL = "#486752"
BLUE = "#647888"
BG = "#f7f6f2"
TEXT = "#252b27"
MUTED = "#72796f"
ORANGE = "#9b7955"
LINE = "#d8dcd4"
FONT = "Tahoma"
NUMBER_FONT = "Consolas"
ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def pretty_date(value):
    return date.fromisoformat(value).strftime("%d.%m.%Y")


def grouped(value):
    return f"{value:,.0f}".replace(",", " ")


class FitnessApp:
    def __init__(self, root, store):
        self.root, self.store = root, store
        self.current, self.history = "home", []
        self.figure = None
        root.title("Ритм - дневник активности")
        root.geometry("1120x820")
        root.minsize(1040, 760)
        root.configure(bg=BG)
        for name in ["TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"]:
            tkfont.nametofont(name).configure(family=FONT, size=10)
        try:
            self.icon = tk.PhotoImage(file=str(ASSETS/"ritm.png"))
            root.iconphoto(True, self.icon)
            if sys.platform == "win32":
                root.iconbitmap(str(ASSETS/"ritm.ico"))
        except tk.TclError:
            pass
        self.styles()
        header = tk.Frame(root, bg="white", padx=24, pady=17)
        header.pack(fill="x")
        tk.Button(header, text="Ритм", relief="flat", bd=0, bg="white", fg=TEXT,
                  font=("Georgia", 23), activebackground="white", cursor="hand2",
                  command=lambda: self.show("home")).pack(side="left", padx=(0, 32))
        self.nav = {}
        for title, screen in [("Сегодня", "today"), ("Синхронизировать", "sync"),
                              ("Статистика", "stats"), ("Графики", "charts"),
                              ("Профиль", "profile")]:
            button = tk.Button(header, text=title, relief="flat", bd=0,
                               bg="white", fg=MUTED, activebackground="#edf0e9",
                               activeforeground=TEXT, padx=13, pady=9,
                               font=(FONT, 10), cursor="hand2",
                               command=lambda key=screen: self.show(key))
            button.pack(side="left", padx=1)
            self.nav[screen] = button
        tk.Button(header, text="Выход", relief="flat", bd=0, bg="white", fg=MUTED,
                  activebackground="#edf0e9", padx=12, pady=9, font=(FONT, 10),
                  command=self.close).pack(side="right")
        tk.Frame(root, bg=LINE, height=1).pack(fill="x")
        self.content = tk.Frame(root, bg=BG)
        self.content.pack(fill="both", expand=True)
        footer = tk.Frame(root, bg=BG, padx=28, pady=9)
        footer.pack(fill="x")
        self.label(footer, "Имитируемый браслет", 9, MUTED).pack(side="left")
        self.label(footer, "Локальное хранение данных", 9, MUTED).pack(side="right")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<MouseWheel>", self.scroll_page)
        self.show("home", remember=False)

    def styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=TEXT, font=(FONT, 10))
        style.configure("TButton", font=(FONT, 10), padding=(14, 8),
                        background="#eceee8", foreground=TEXT, borderwidth=0)
        style.map("TButton", background=[("active", "#e0e5db")])
        style.configure("Accent.TButton", background=TEAL, foreground="white")
        style.map("Accent.TButton", background=[("active", "#354f3e")])
        style.configure("TEntry", padding=7, font=(FONT, 11),
                        fieldbackground="white", bordercolor=LINE, lightcolor=LINE,
                        darkcolor=LINE, insertcolor=TEXT)
        style.configure("TCombobox", padding=6, font=(FONT, 10))
        style.configure("Treeview", rowheight=44, background=BG, fieldbackground=BG,
                        foreground=TEXT, font=(FONT, 11), borderwidth=0)
        style.configure("Treeview.Heading", background="#eceee8", foreground=MUTED,
                        font=(FONT, 10), padding=12, relief="flat")
        style.map("Treeview.Heading", background=[("active", "#eceee8")])
        style.configure("TProgressbar", background=TEAL, troughcolor="#e1e5dc",
                        borderwidth=0, thickness=6)
        style.configure("TRadiobutton", background=BG, foreground=TEXT, font=(FONT, 10))
        matplotlib.rcParams.update({"font.family": "sans-serif",
                                    "font.sans-serif": ["Tahoma", "DejaVu Sans"],
                                    "font.size": 10,
                                    "axes.labelcolor": MUTED,
                                    "text.color": TEXT})

    def label(self, parent, text, size=11, color=TEXT, bold=False, bg=BG, **kwargs):
        return tk.Label(parent, text=text, bg=bg, fg=color,
                        font=(FONT, size, "bold" if bold else "normal"), **kwargs)

    def show(self, screen, remember=True):
        if remember and screen != self.current:
            self.history.append(self.current)
        self.current = screen
        self.figure = None
        for child in self.content.winfo_children():
            child.destroy()
        for key, button in self.nav.items():
            button.configure(bg="#e8ede5" if key == screen else "white",
                             fg=TEXT if key == screen else MUTED)
        scrollbar = ttk.Scrollbar(self.content, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        self.scroller = tk.Canvas(self.content, bg=BG, highlightthickness=0,
                                  yscrollcommand=scrollbar.set)
        self.scroller.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=self.scroller.yview)
        self.page = tk.Frame(self.scroller, bg=BG, padx=28, pady=24)
        self.page_item = self.scroller.create_window(0, 0, window=self.page, anchor="nw")
        self.page.bind("<Configure>", lambda event: self.size_page())
        self.scroller.bind("<Configure>", lambda event: self.size_page())
        bar = tk.Frame(self.page, bg=BG)
        bar.pack(fill="x", pady=(0, 16))
        ttk.Button(bar, text="Назад", command=self.back,
                   state="normal" if self.history else "disabled").pack(side="left")
        self.label(bar, datetime.now().strftime("%d.%m.%Y"), color=MUTED).pack(side="right")
        getattr(self, "screen_"+screen)()

    def size_page(self):
        if self.scroller.winfo_exists():
            width = self.scroller.winfo_width()
            height = max(self.page.winfo_reqheight(), self.scroller.winfo_height())
            self.scroller.itemconfigure(self.page_item, width=width, height=height)
            self.scroller.configure(scrollregion=self.scroller.bbox("all"))

    def scroll_page(self, event):
        if self.page.winfo_reqheight() > self.scroller.winfo_height():
            self.scroller.yview_scroll(-int(event.delta/120)*3, "units")

    def back(self):
        if self.history:
            self.show(self.history.pop(), remember=False)

    def title(self, title, subtitle=""):
        tk.Label(self.page, text=title, bg=BG, fg=TEXT,
                 font=("Georgia", 24)).pack(anchor="w")
        if subtitle:
            self.label(self.page, subtitle, 10, MUTED, wraplength=950,
                       justify="left").pack(anchor="w", pady=(7, 24))

    def banner(self, text, success=False):
        row = tk.Frame(self.page, bg=BG)
        row.pack(fill="x", pady=(0, 16))
        tk.Frame(row, width=3, bg=TEAL if success else LINE).pack(side="left", fill="y")
        self.label(row, text, 10, TEAL if success else MUTED,
                   anchor="w", padx=12, pady=5, wraplength=900,
                   justify="left").pack(side="left", fill="x", expand=True)

    def screen_home(self):
        self.title("Обзор", "Активность, самочувствие и личные записи.")
        summary = self.store.today_summary()
        top = tk.Frame(self.page, bg=BG)
        top.pack(fill="x", pady=(0, 26))
        left = tk.Frame(top, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        self.label(left, "Шаги сегодня", 10, MUTED).pack(anchor="w")
        tk.Label(left, text=grouped(summary["steps"]) if summary else "0", bg=BG,
                 fg=TEXT, font=(NUMBER_FONT, 34)).pack(anchor="w", pady=(6, 8))
        goal = self.store.profile["step_goal"]
        self.label(left, f"из {grouped(goal)} шагов", 10, MUTED).pack(anchor="w")
        value = summary["percent"] if summary else 0
        ttk.Progressbar(left, maximum=100, value=min(100, value), length=310).pack(anchor="w", pady=(16, 0))
        right = tk.Frame(top, bg=BG, padx=40)
        right.pack(side="right", fill="y")
        self.label(right, "История браслета", 10, MUTED).pack(anchor="w")
        tk.Label(right, text=f"{len(self.store.data['days'])} дней", bg=BG,
                 fg=TEXT, font=(NUMBER_FONT, 22)).pack(anchor="w", pady=(9, 12))
        stamp = self.store.data.get("last_sync")
        if stamp:
            stamp = datetime.fromisoformat(stamp).strftime("%d.%m.%Y, %H:%M")
        self.label(right, "Обновлено: "+(stamp or "нет данных"), 10, MUTED).pack(anchor="w")
        tk.Frame(self.page, height=1, bg=LINE).pack(fill="x", pady=(0, 16))
        menu = [("Сегодня", "Показатели и ручные записи", "today"),
                ("Синхронизировать", "Получить новые данные", "sync"),
                ("Статистика", "Итоги за 7 и 30 дней", "stats"),
                ("Графики", "Шаги, пульс, сон и вес", "charts"),
                ("Профиль", "Личные параметры и цели", "profile"),
                ("Выход", "Закрыть приложение", None)]
        for title, description, screen in menu:
            row = tk.Frame(self.page, bg=BG)
            row.pack(fill="x", pady=5)
            action = self.close if screen is None else lambda key=screen: self.show(key)
            tk.Button(row, text=title, bg=BG, fg=TEXT, activebackground="#eceee8",
                      relief="flat", anchor="w", font=(FONT, 11), width=22,
                      padx=0, pady=7, cursor="hand2", command=action).pack(side="left")
            self.label(row, description, 10, MUTED).pack(side="left", padx=30)
        self.label(self.page, "Начальные параметры профиля можно изменить в разделе «Профиль».",
                   9, MUTED).pack(anchor="w", pady=(16, 0))

    def metric_card(self, grid, index, title, value, note, accent=TEAL):
        row, col = divmod(index, 3)
        grid.columnconfigure(col, weight=1, uniform="metrics")
        cell = tk.Frame(grid, bg=BG, padx=0, pady=12)
        cell.grid(row=row, column=col, sticky="nsew",
                  padx=(0, 28) if col < 2 else 0, pady=4)
        self.label(cell, title, 10, MUTED).pack(anchor="w")
        tk.Label(cell, text=value, bg=BG, fg=TEXT,
                 font=(NUMBER_FONT, 24)).pack(anchor="w", pady=(7, 5))
        self.label(cell, note, 9, MUTED).pack(anchor="w")
        tk.Frame(cell, height=1, bg=LINE).pack(fill="x", pady=(17, 0))

    def screen_today(self, saved=False):
        summary = self.store.today_summary()
        self.title("Сегодня", "Показатели за текущий день и сон за прошлую ночь.")
        if summary is None:
            self.banner("За сегодня нет данных. Нажмите «Синхронизировать».")
            return
        if saved:
            self.banner("Вес и вода сохранены.", True)
        goal = self.store.profile["step_goal"]
        achieved = []
        if summary["steps"] >= goal:
            achieved.append("цель по шагам выполнена")
        if summary["sleep"] >= self.store.profile["sleep_goal"]:
            achieved.append("цель по сну выполнена")
        if achieved:
            self.banner("Поздравляем! "+"; ".join(achieved)+".", True)
        grid = tk.Frame(self.page, bg=BG)
        grid.pack(fill="x")
        specs = [("Шаги", grouped(summary["steps"]), f"цель {grouped(goal)}", TEAL),
                 ("Расстояние", f"{summary['km']:.2f} км", "по росту и числу шагов", BLUE),
                 ("Активные калории", f"{summary['calories']:.0f} ккал", "приблизительная оценка", ORANGE),
                 ("Средний пульс", f"{summary['pulse']:.0f} уд/мин", "по получасовым замерам", BLUE),
                 ("Сон", f"{summary['sleep']:.1f} ч", "за прошлую ночь", TEAL),
                 ("Выпито воды", f"{summary['water']} мл", "по ручным записям", BLUE)]
        for i, spec in enumerate(specs):
            self.metric_card(grid, i, *spec)
        self.label(self.page, f"Дневная цель: {summary['percent']:.0f}%", 11, bold=True).pack(anchor="w", pady=(16, 8))
        progress = ttk.Progressbar(self.page, maximum=100, value=min(100, summary["percent"]))
        progress.pack(fill="x", pady=(0, 14))
        self.label(self.page, "Мои записи", 13, bold=True).pack(anchor="w", pady=(4, 8))
        form = tk.Frame(self.page, bg=BG)
        form.pack(fill="x")
        today = self.store.data["days"][date.today().isoformat()]
        self.weight_var = tk.StringVar(value="" if today["weight_kg"] is None else str(today["weight_kg"]))
        self.water_var = tk.StringVar(value=str(today["water_ml"]))
        for col, (text, variable) in enumerate([("Вес, кг", self.weight_var), ("Вода за день, мл", self.water_var)]):
            field = tk.Frame(form, bg=BG)
            field.grid(row=0, column=col, sticky="w", padx=(0, 14))
            self.label(field, text, 10, MUTED).pack(anchor="w", pady=(0, 4))
            ttk.Entry(field, textvariable=variable, width=17).pack()
        ttk.Button(form, text="Сохранить", style="Accent.TButton", command=self.save_manual).grid(row=0, column=2, sticky="s", padx=(4, 0))
        self.label(self.page, "Вода указывается суммарно за день. Вес можно оставить пустым.", 9, MUTED).pack(anchor="w", pady=(10, 0))
        self.label(self.page, "Километры: шаги × рост (см) × 0,415 / 100 000. Ккал: шаги × 0,04 × вес / 70. Это расчётные показатели.",
                   9, MUTED, wraplength=790, justify="left").pack(anchor="w", pady=(12, 0))

    def save_manual(self):
        try:
            self.store.save_manual(self.weight_var.get(), self.water_var.get())
            self.show("today", remember=False)
            self.banner("Записи сохранены.", True)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Проверьте данные", str(exc), parent=self.root)

    def screen_sync(self):
        self.title("Синхронизация", "Шаги, пульс и сон из имитации браслета.")
        try:
            added = self.store.sync()
        except (OSError, ValueError) as exc:
            self.banner("Синхронизация не завершена: "+str(exc))
            return
        self.banner("Данные успешно синхронизированы.", True)
        synced = datetime.fromisoformat(self.store.data["last_sync"])
        stamp = synced.strftime("%d.%m.%Y") + " в " + synced.strftime("%H:%M")
        for text in [f"Последняя синхронизация: {stamp}",
                     f"Добавлено дней: {added}", f"Дней в истории: {len(self.store.data['days'])}",
                     "Данные за сегодня обновлены. Вес и вода сохранены."]:
            self.label(self.page, text, 12).pack(anchor="w", pady=10)
        self.label(self.page, "Новые записи появляются без дубликатов. В завершившихся днях 48 замеров пульса,\n"
                   "а за сегодня отображаются только замеры до текущего времени.", 10, MUTED,
                   justify="left").pack(anchor="w", pady=20)
        ttk.Button(self.page, text="Открыть сегодня", style="Accent.TButton",
                   command=lambda: self.show("today")).pack(anchor="w")

    def screen_stats(self):
        self.title("Статистика", "Средние значения, диапазоны и достижения.")
        self.stats_period = tk.IntVar(value=7)
        controls = tk.Frame(self.page, bg=BG)
        controls.pack(fill="x", pady=(0, 14))
        for text, value in [("Последние 7 дней", 7), ("Последние 30 дней", 30)]:
            ttk.Radiobutton(controls, text=text, value=value, variable=self.stats_period,
                            command=self.render_stats).pack(side="left", padx=(0, 25))
        self.stats_body = tk.Frame(self.page, bg=BG)
        self.stats_body.pack(fill="both", expand=True)
        self.render_stats()

    def render_stats(self):
        for child in self.stats_body.winfo_children():
            child.destroy()
        result = self.store.statistics(self.stats_period.get())
        if not result:
            self.label(self.stats_body, "Нет данных за выбранный период").pack(anchor="w")
            return
        tree = ttk.Treeview(self.stats_body, columns=("metric", "mean", "min", "max"), show="headings", height=3)
        for key, title in [("metric", "Показатель"), ("mean", "Среднее"), ("min", "Минимум"), ("max", "Максимум")]:
            tree.heading(key, text=title)
            tree.column(key, width=235 if key=="metric" else 150, anchor="w")
        for key, title, digits in [("steps", "Шаги за день", 0), ("pulse", "Пульс, уд/мин", 1), ("sleep", "Сон, ч", 1)]:
            values = [f"{result[key][stat]:,.{digits}f}".replace(",", " ") for stat in ["mean", "min", "max"]]
            tree.insert("", "end", values=[title]+values)
        tree.pack(fill="x", pady=(0, 16))
        self.label(self.stats_body, f"Дней с данными: {result['count']}", 10, MUTED).pack(anchor="w")
        self.label(self.stats_body, "Лучший день", 14, bold=True).pack(anchor="w", pady=(25, 8))
        self.label(self.stats_body, f"{pretty_date(result['best_date'])}: {grouped(result['best_steps'])} шагов", 18, TEXT).pack(anchor="w")
        self.label(self.stats_body, "Серия выполненных целей", 14, bold=True).pack(anchor="w", pady=(25, 8))
        suffix = f" по {pretty_date(result['streak_end'])}" if result["streak"] else ""
        self.label(self.stats_body, f"{result['streak']} дн.{suffix}", 18, TEXT).pack(anchor="w")
        self.label(self.stats_body, "Серия считается по текущей цели шагов. Если цель за сегодня ещё не выполнена,\n"
                   "отсчёт начинается со вчерашнего дня. История не ограничивается выбранным периодом.",
                   10, MUTED, justify="left").pack(anchor="w", pady=14)
        self.label(self.stats_body, "Пульс: среднее, минимум и максимум всех получасовых измерений периода.",
                   9, MUTED, wraplength=780, justify="left").pack(anchor="w", pady=(8, 0))

    def screen_charts(self):
        self.title("Графики", "Измерения по дням и времени суток.")
        controls = tk.Frame(self.page, bg=BG)
        controls.pack(fill="x", pady=(0, 15))
        self.chart_kind = tk.StringVar(value="Шаги за неделю")
        kinds = ["Шаги за неделю", "Пульс за день", "Сон за неделю", "Вес за месяц"]
        combo = ttk.Combobox(controls, textvariable=self.chart_kind, values=kinds, state="readonly", width=24)
        combo.pack(side="left", padx=(0, 15))
        combo.bind("<<ComboboxSelected>>", lambda event: self.render_chart())
        dates = sorted(self.store.data["days"], reverse=True)
        self.chart_date = tk.StringVar(value=date.today().isoformat())
        self.date_combo = ttk.Combobox(controls, textvariable=self.chart_date,
                                     values=dates, state="disabled", width=14)
        self.date_combo.pack(side="left", padx=(0, 15))
        self.date_combo.bind("<<ComboboxSelected>>", lambda event: self.render_chart())
        ttk.Button(controls, text="Показать", command=self.render_chart).pack(side="left")
        self.plot_frame = tk.Frame(self.page, bg=BG)
        self.plot_frame.pack(fill="both", expand=True)
        self.chart_note = self.label(self.page, "", 9, MUTED, wraplength=790, justify="left")
        self.chart_note.pack(anchor="w", pady=(10, 0))
        self.render_chart()

    def render_chart(self):
        for child in self.plot_frame.winfo_children():
            child.destroy()
        kind = self.chart_kind.get()
        self.date_combo.configure(state="readonly" if kind == "Пульс за день" else "disabled")
        figure = Figure(figsize=(7.8, 4.8), dpi=100, facecolor=BG, layout="constrained")
        ax = figure.add_subplot(111)
        ax.set_facecolor(BG)
        ax.spines[["top", "right"]].set_visible(False)
        for spine in ["left", "bottom"]:
            ax.spines[spine].set_color(LINE)
        ax.tick_params(colors=MUTED, labelsize=9)
        ax.grid(axis="y", color="#e4e6df", linewidth=.8)
        ax.set_axisbelow(True)
        today = date.today()
        note = ""
        if kind == "Пульс за день":
            key = self.chart_date.get()
            day = self.store.data["days"].get(key)
            if day:
                x = [int(p["time"][:2])+int(p["time"][3:])/60 for p in day["pulse"]]
                y = [p["bpm"] for p in day["pulse"]]
                ax.plot(x, y, color=BLUE, linewidth=2, marker="o", markersize=3)
                ax.set(xlim=(0, 24), xlabel="Время суток, ч", ylabel="Пульс, уд/мин")
                ax.set_xticks(range(0, 25, 4))
                ax.set_title("Пульс · "+pretty_date(key), color=TEXT, pad=18, fontsize=12, loc="left")
                note = "Измерения каждые 30 минут. У сегодняшнего дня нет точек из будущего."
        else:
            size = 30 if kind == "Вес за месяц" else 7
            keys = [(today-timedelta(days=i)).isoformat() for i in reversed(range(size))]
            records = [self.store.data["days"].get(key) for key in keys]
            ticks = [date.fromisoformat(key).strftime("%d.%m") for key in keys]
            if kind == "Шаги за неделю":
                y = [r["steps"] if r else float("nan") for r in records]
                ax.bar(range(size), y, color=TEAL, width=.6)
                ax.axhline(self.store.profile["step_goal"], color=ORANGE, linewidth=1.8,
                           linestyle="--", label="Цель шагов")
                ax.legend(frameon=False, loc="upper left")
                ax.set_ylabel("Шаги", color=MUTED)
            elif kind == "Сон за неделю":
                y = [r["sleep_hours"] if r else float("nan") for r in records]
                ax.bar(range(size), y, color="#859584", width=.6)
                ax.axhline(self.store.profile["sleep_goal"], color=TEAL, linestyle="--", label="Цель сна")
                ax.legend(frameon=False, loc="upper left")
                ax.set_ylabel("Сон, ч", color=MUTED)
            else:
                y = [r["weight_kg"] if r and r["weight_kg"] is not None else float("nan") for r in records]
                ax.plot(range(size), y, color=TEAL, marker="o", linewidth=2, markersize=5)
                ax.set_ylabel("Вес, кг", color=MUTED)
                if not any(r and r["weight_kg"] is not None for r in records):
                    ax.text(.5, .5, "Пока нет записей веса\nДобавьте измерение на экране «Сегодня»",
                            transform=ax.transAxes, ha="center", va="center", color=MUTED, fontsize=12)
                note = "На графике только ручные измерения. Пропущенные дни не подменяются вымышленными значениями."
            ax.set_title(kind, color=TEXT, pad=18, fontsize=12, loc="left")
            step = 5 if size==30 else 1
            ax.set_xticks(list(range(0, size, step)), [ticks[i] for i in range(0, size, step)])
            ax.set_xlabel("Дата", color=MUTED)
            ax.set_xlim(-.7, size-.3)
        self.figure = figure
        self.chart_note.configure(text=note)
        canvas = FigureCanvasTkAgg(figure, master=self.plot_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self.chart_canvas = canvas

    def screen_profile(self):
        self.title("Профиль и цели", "Параметры используются для оценки расстояния, калорий и выполнения целей.")
        form = tk.Frame(self.page, bg=BG)
        form.pack(anchor="w")
        fields = [("name", "Имя"), ("age", "Возраст, лет"), ("height_cm", "Рост, см"),
                  ("weight_kg", "Вес, кг"), ("step_goal", "Цель шагов за день"), ("sleep_goal", "Цель сна, ч")]
        self.profile_vars = {}
        for row, (key, title) in enumerate(fields):
            self.label(form, title, 11).grid(row=row, column=0, sticky="w", padx=(0, 30), pady=9)
            variable = tk.StringVar(value=str(self.store.profile[key]))
            self.profile_vars[key] = variable
            ttk.Entry(form, textvariable=variable, width=28).grid(row=row, column=1, pady=9)
        ttk.Button(self.page, text="Сохранить профиль", style="Accent.TButton",
                   command=self.save_profile).pack(anchor="w", pady=22)
        self.label(self.page, "Вес из сохранённого профиля добавляется как сегодняшнее ручное измерение.\n"
                   "Цели применяются ко всей доступной истории при расчёте статистики.",
                   10, MUTED, justify="left").pack(anchor="w")

    def save_profile(self):
        try:
            self.store.update_profile({key: value.get() for key, value in self.profile_vars.items()})
            self.show("profile", remember=False)
            self.banner("Профиль и цели сохранены.", True)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Проверьте профиль", str(exc), parent=self.root)

    def close(self):
        self.root.destroy()


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--self-test":
        run_smoke_test(Path(sys.argv[2]))
        return
    root = tk.Tk()
    root.withdraw()
    try:
        store = FitnessStore(ROOT/"fitness_data.json")
        store.sync()
    except (ValueError, OSError) as exc:
        messagebox.showerror("Ритм: не удалось открыть данные", str(exc), parent=root)
        root.destroy()
        return
    FitnessApp(root, store)
    root.deiconify()
    root.mainloop()


def run_smoke_test(output):
    """Проверка собранной версии без изменения пользовательского JSON."""
    import json
    import tempfile
    result = {"success": False}
    root = None
    try:
        with tempfile.TemporaryDirectory(prefix="ritm_check_") as folder:
            store = FitnessStore(Path(folder)/"fitness_data.json")
            store.sync()
            root = tk.Tk()
            app = FitnessApp(root, store)
            failures = []
            root.report_callback_exception = lambda kind, value, tb: failures.append(str(value))
            root.update()
            screens = ["home", "today", "sync", "stats", "charts", "profile"]
            for screen in screens:
                app.show(screen)
                root.update()
            app.show("charts")
            for kind in ["Шаги за неделю", "Пульс за день", "Сон за неделю", "Вес за месяц"]:
                app.chart_kind.set(kind)
                app.render_chart()
                root.update()
                assert len(app.figure.axes) == 1
            loaded = FitnessStore(store.path)
            assert loaded.data == store.data
            assert not failures, failures
            assert (ASSETS/"ritm.png").exists() and (ASSETS/"ritm.ico").exists()
            result = dict(success=True, screens=screens, charts=4,
                          days=len(store.data["days"]), persistence=True,
                          icons=True, frozen=bool(getattr(sys, "frozen", False)))
            root.destroy()
            root = None
    except Exception as exc:
        result["error"] = str(exc)
    finally:
        if root is not None:
            root.destroy()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if not result["success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
