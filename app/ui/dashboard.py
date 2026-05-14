import threading
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from app.config.categories import CATEGORY_QUERIES
from app.models import NewsItem
from app.services.exporter import save_to_csv
from app.services.naver_news import collect_all, collect_category, collect_custom_query
from app.ui.theme import COLORS, FONTS


TEXT = {
    "app_title": "\uc5c5\uacc4 \ub274\uc2a4 \ube0c\ub9ac\ud551",
    "all": "\uc804\uccb4 \ub274\uc2a4",
    "search_placeholder": "\ud0a4\uc6cc\ub4dc \uac80\uc0c9",
    "collect": "\ub9c1\ud06c \uc218\uc9d1",
    "refresh": "\uc218\uc9d1 \uac31\uc2e0",
    "period": "\ucd5c\uadfc 7\uc77c",
    "category": "\uce74\ud14c\uace0\ub9ac",
    "importance": "\uc911\uc694\ub3c4",
    "summary_state": "\uc694\uc57d \uc0c1\ud0dc",
    "recent": "\ucd5c\uadfc \ub274\uc2a4",
    "news_list": "\ub274\uc2a4 \ubaa9\ub85d",
    "detail": "\uc0c1\uc138 \uc815\ubcf4",
    "open": "\uc6d0\ubb38 \uc5f4\uae30",
    "save": "CSV \uc800\uc7a5",
    "ready": "\uc815\uc0c1 \uc791\ub3d9 \uc911",
    "running": "\uc218\uc9d1 \uc911",
    "done": "\uc218\uc9d1 \uc644\ub8cc",
    "input_error": "\uc785\ub825 \uc624\ub958",
    "enter_query": "\uac80\uc0c9\uc5b4\ub97c \uc785\ub825\ud574\uc8fc\uc138\uc694.",
    "partial_fail": "\uc77c\ubd80 \uc218\uc9d1 \uc2e4\ud328",
    "no_news": "\ud45c\uc2dc\ud560 \ub274\uc2a4\uac00 \uc5c6\uc2b5\ub2c8\ub2e4.",
}


class NewsDashboard(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(TEXT["app_title"])
        self.geometry("1500x860")
        self.minsize(1280, 760)
        self.configure(bg=COLORS["bg"])

        self.news_items: list[NewsItem] = []
        self.selected_index: int | None = None
        self.status_var = tk.StringVar(value=TEXT["ready"])
        self.query_var = tk.StringVar()
        self.active_category = tk.StringVar(value=TEXT["all"])
        self.nav_buttons: dict[str, tk.Button] = {}
        self.action_buttons: list[tk.Button] = []

        self._configure_style()
        self._build_layout()
        self._set_active_category(TEXT["all"])

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Vertical.TScrollbar", background=COLORS["line"], troughcolor=COLORS["panel"])

    def _build_layout(self) -> None:
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        self._build_sidebar()
        main = tk.Frame(self, bg=COLORS["bg"], padx=20, pady=20)
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=1)

        self._build_topbar(main)
        self._build_metrics(main)
        self._build_workspace(main)

    def _build_sidebar(self) -> None:
        sidebar = tk.Frame(self, bg=COLORS["sidebar"], padx=16, pady=22, width=292)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)
        sidebar.columnconfigure(0, weight=1)

        logo = tk.Frame(sidebar, bg=COLORS["sidebar"])
        logo.grid(row=0, column=0, sticky="ew", pady=(0, 24))
        tk.Label(
            logo,
            text="\u25a4",
            bg=COLORS["blue"],
            fg=COLORS["text"],
            font=("Segoe UI", 20, "bold"),
            width=2,
            height=1,
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            logo,
            text=TEXT["app_title"],
            bg=COLORS["sidebar"],
            fg=COLORS["text"],
            font=("Segoe UI", 18, "bold"),
        ).grid(row=0, column=1, sticky="w", padx=(12, 0))

        self._nav_button(sidebar, TEXT["all"], lambda: self.start_category_search(None), 1)
        for row, category in enumerate(CATEGORY_QUERIES, start=2):
            self._nav_button(sidebar, category, lambda value=category: self.start_category_search(value), row)

        separator = tk.Frame(sidebar, bg=COLORS["line"], height=1)
        separator.grid(row=10, column=0, sticky="ew", pady=(22, 18))

        save_button = self._ghost_button(sidebar, TEXT["save"], self.save_results)
        save_button.grid(row=11, column=0, sticky="ew", pady=(0, 10))
        self.save_button = save_button

        open_button = self._ghost_button(sidebar, TEXT["open"], self.open_selected_link)
        open_button.grid(row=12, column=0, sticky="ew")
        self.open_button = open_button

        sidebar.rowconfigure(13, weight=1)
        tk.Label(
            sidebar,
            text="v1.0.0",
            bg=COLORS["sidebar"],
            fg=COLORS["muted_2"],
            font=FONTS["small"],
        ).grid(row=14, column=0, sticky="w", pady=(0, 8))

        status = tk.Frame(sidebar, bg=COLORS["panel"], padx=12, pady=12, highlightbackground=COLORS["line"], highlightthickness=1)
        status.grid(row=15, column=0, sticky="ew")
        tk.Label(status, text="\u25cf", bg=COLORS["panel"], fg=COLORS["green"], font=FONTS["body"]).grid(row=0, column=0, sticky="w")
        tk.Label(status, text="\uc218\uc9d1 \uc5d4\uc9c4 \uc0c1\ud0dc", bg=COLORS["panel"], fg=COLORS["muted"], font=FONTS["small"]).grid(row=0, column=1, sticky="w", padx=(8, 0))
        tk.Label(status, textvariable=self.status_var, bg=COLORS["panel"], fg=COLORS["green"], font=FONTS["body_bold"]).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))

    def _build_topbar(self, parent: tk.Frame) -> None:
        topbar = tk.Frame(parent, bg=COLORS["bg"])
        topbar.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        topbar.columnconfigure(0, weight=1)

        search_wrap = tk.Frame(topbar, bg=COLORS["panel"], highlightbackground=COLORS["line"], highlightthickness=1)
        search_wrap.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        search_wrap.columnconfigure(1, weight=1)
        tk.Label(search_wrap, text="\u2315", bg=COLORS["panel"], fg=COLORS["muted"], font=("Segoe UI", 17)).grid(row=0, column=0, padx=(14, 8))
        self.search_entry = tk.Entry(
            search_wrap,
            textvariable=self.query_var,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            relief="flat",
            font=("Segoe UI", 12),
        )
        self.search_entry.grid(row=0, column=1, sticky="ew", ipady=13)
        self.search_entry.bind("<Return>", lambda _event: self.start_custom_search())

        self._filter_pill(topbar, "\u25a3 " + TEXT["period"]).grid(row=0, column=1, sticky="e", padx=(0, 10))
        self._filter_pill(topbar, "\u25a3 " + TEXT["category"]).grid(row=0, column=2, sticky="e", padx=(0, 10))
        self._filter_pill(topbar, "\u2606 " + TEXT["importance"]).grid(row=0, column=3, sticky="e", padx=(0, 10))
        self._filter_pill(topbar, "\u25ce " + TEXT["summary_state"]).grid(row=0, column=4, sticky="e", padx=(0, 10))

        collect_button = self._top_button(topbar, "\u2381  " + TEXT["collect"], self.start_custom_search)
        collect_button.grid(row=0, column=5, sticky="e", padx=(0, 10))
        refresh_button = self._primary_button(topbar, "\u27f3  " + TEXT["refresh"], self.start_active_refresh)
        refresh_button.grid(row=0, column=6, sticky="e")

    def _build_metrics(self, parent: tk.Frame) -> None:
        metrics = tk.Frame(parent, bg=COLORS["bg"])
        metrics.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        for column in range(4):
            metrics.columnconfigure(column, weight=1, uniform="metric")

        self.total_metric = self._metric_card(metrics, "\uc624\ub298 \uc218\uc9d1", "0", COLORS["blue"], "\u21e9", 0)
        self.category_metric = self._metric_card(metrics, "\uce74\ud14c\uace0\ub9ac", "0", COLORS["orange"], "\u2606", 1)
        self.source_metric = self._metric_card(metrics, "\uc5b8\ub860\uc0ac", "0", COLORS["yellow"], "?", 2)
        self.saved_metric = self._metric_card(metrics, "\uc800\uc7a5", "0", COLORS["green"], "\u25b1", 3)

    def _build_workspace(self, parent: tk.Frame) -> None:
        workspace = tk.Frame(parent, bg=COLORS["bg"])
        workspace.grid(row=2, column=0, sticky="nsew")
        workspace.columnconfigure(0, weight=3)
        workspace.columnconfigure(1, weight=2)
        workspace.rowconfigure(0, weight=1)

        self._build_news_list(workspace)
        self._build_detail_panel(workspace)

    def _build_news_list(self, parent: tk.Frame) -> None:
        panel = self._panel(parent)
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(1, weight=1)

        header = tk.Frame(panel, bg=COLORS["panel"])
        header.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 8))
        header.columnconfigure(0, weight=1)
        tk.Label(header, text=TEXT["news_list"], bg=COLORS["panel"], fg=COLORS["text"], font=("Segoe UI", 15, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(header, text="\ucd5c\uc2e0\uc21c \u2304    \u2637  \u2502  \u25bd", bg=COLORS["panel"], fg=COLORS["muted"], font=FONTS["small"]).grid(row=0, column=1, sticky="e")

        canvas_frame = tk.Frame(panel, bg=COLORS["panel"])
        canvas_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)

        self.list_canvas = tk.Canvas(canvas_frame, bg=COLORS["panel"], highlightthickness=0)
        self.list_canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=self.list_canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.list_canvas.configure(yscrollcommand=scrollbar.set)

        self.list_body = tk.Frame(self.list_canvas, bg=COLORS["panel"])
        self.list_window = self.list_canvas.create_window((0, 0), window=self.list_body, anchor="nw")
        self.list_body.bind("<Configure>", self._sync_list_scroll)
        self.list_canvas.bind("<Configure>", self._sync_list_width)

    def _build_detail_panel(self, parent: tk.Frame) -> None:
        panel = self._panel(parent)
        panel.grid(row=0, column=1, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(3, weight=1)

        header = tk.Frame(panel, bg=COLORS["panel"])
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))
        header.columnconfigure(0, weight=1)
        tk.Label(header, text=TEXT["detail"], bg=COLORS["panel"], fg=COLORS["text"], font=("Segoe UI", 15, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(header, text="\u2303", bg=COLORS["panel"], fg=COLORS["text"], font=FONTS["section"]).grid(row=0, column=1, sticky="e")
        tk.Frame(panel, bg=COLORS["line"], height=1).grid(row=1, column=0, sticky="ew", padx=16)

        self.detail_title = tk.Label(panel, text=TEXT["no_news"], bg=COLORS["panel"], fg=COLORS["text"], font=FONTS["detail_title"], wraplength=470, justify="left")
        self.detail_title.grid(row=2, column=0, sticky="ew", padx=16, pady=(18, 8))

        detail_body = tk.Frame(panel, bg=COLORS["panel"])
        detail_body.grid(row=3, column=0, sticky="nsew", padx=16)
        detail_body.columnconfigure(0, weight=1)

        self.detail_meta = tk.Label(detail_body, text="", bg=COLORS["panel"], fg=COLORS["muted"], font=FONTS["body"], justify="left")
        self.detail_meta.grid(row=0, column=0, sticky="ew")
        self.detail_link = tk.Label(detail_body, text="", bg=COLORS["panel"], fg="#55a4ff", font=FONTS["small"], wraplength=440, justify="left")
        self.detail_link.grid(row=1, column=0, sticky="ew", pady=(8, 16))

        tk.Label(detail_body, text="\ud575\uc2ec \uc694\uc57d", bg=COLORS["panel"], fg=COLORS["text"], font=FONTS["body_bold"]).grid(row=2, column=0, sticky="w")
        self.detail_summary = tk.Label(detail_body, text="", bg=COLORS["panel"], fg=COLORS["muted"], font=FONTS["body"], wraplength=440, justify="left")
        self.detail_summary.grid(row=3, column=0, sticky="ew", pady=(8, 18))

        tk.Label(detail_body, text="\u25c7  \uad00\ub828 \ud0a4\uc6cc\ub4dc", bg=COLORS["panel"], fg=COLORS["text"], font=FONTS["body_bold"]).grid(row=4, column=0, sticky="w")
        self.keyword_frame = tk.Frame(detail_body, bg=COLORS["panel"])
        self.keyword_frame.grid(row=5, column=0, sticky="ew", pady=(8, 18))

        tk.Label(detail_body, text="\u270e  \ud65c\uc6a9 \uba54\ubaa8", bg=COLORS["panel"], fg=COLORS["text"], font=FONTS["body_bold"]).grid(row=6, column=0, sticky="w")
        memo = tk.Label(
            detail_body,
            text="\uc5c5\uacc4 \ub3d9\ud5a5 \ubcf4\uace0\uc11c, \uacbd\uc7c1\uc0ac \ubaa8\ub2c8\ud130\ub9c1, \ucea0\ud398\uc778 \uae30\ud68d \uc790\ub8cc\ub85c \ud65c\uc6a9\ud560 \uc218 \uc788\uc2b5\ub2c8\ub2e4.",
            bg="#0d332a",
            fg="#c7f6df",
            font=FONTS["body"],
            padx=12,
            pady=12,
            wraplength=420,
            justify="left",
        )
        memo.grid(row=7, column=0, sticky="ew", pady=(8, 0))

        footer = tk.Frame(panel, bg=COLORS["panel"])
        footer.grid(row=4, column=0, sticky="ew", padx=16, pady=16)
        footer.columnconfigure(0, weight=1)
        self.detail_open_button = self._top_button(footer, TEXT["open"], self.open_selected_link)
        self.detail_open_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.detail_save_button = self._primary_button(footer, TEXT["save"], self.save_results)
        self.detail_save_button.grid(row=0, column=1, sticky="ew")

    def _nav_button(self, parent: tk.Frame, text: str, command, row: int) -> None:
        icons = {
            TEXT["all"]: "\u2302",
            "\ub514\uc9c0\ud138 \uc5d0\uc774\uc804\uc2dc": "\u25a6",
            "\ub514\uc9c0\ud138 \uad11\uace0": "\u25ce",
            "IT \uc0b0\uc5c5": "\u2699",
            "AI": "\u25a3",
            "\ub514\uc9c0\ud138 \ucf58\ud150\uce20": "\u25a4",
            "\ubbf8\ub514\uc5b4": "\u25a5",
            "\ud50c\ub7ab\ud3fc \uc0b0\uc5c5": "\u25a7",
        }
        button = tk.Button(
            parent,
            text=f"{icons.get(text, '\u25aa')}   {text}",
            command=command,
            bg=COLORS["sidebar"],
            fg=COLORS["muted"],
            activebackground=COLORS["panel_2"],
            activeforeground=COLORS["text"],
            relief="flat",
            anchor="w",
            padx=14,
            pady=13,
            font=FONTS["body_bold"],
            cursor="hand2",
        )
        button.grid(row=row, column=0, sticky="ew", pady=(0, 4))
        self.nav_buttons[text] = button
        self.action_buttons.append(button)

    def _panel(self, parent: tk.Widget) -> tk.Frame:
        return tk.Frame(parent, bg=COLORS["panel"], highlightbackground=COLORS["line"], highlightthickness=1)

    def _metric_card(self, parent: tk.Frame, label: str, value: str, accent: str, icon: str, column: int) -> tk.Label:
        card = tk.Frame(parent, bg=COLORS["panel"], padx=18, pady=18, highlightbackground=COLORS["line"], highlightthickness=1)
        card.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 10, 0))
        card.columnconfigure(1, weight=1)
        icon_box = tk.Label(
            card,
            text=icon,
            bg=accent,
            fg=COLORS["text"],
            font=("Segoe UI", 18, "bold"),
            width=3,
            height=2,
        )
        icon_box.grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 16))
        tk.Label(card, text=label, bg=COLORS["panel"], fg=COLORS["muted"], font=FONTS["body"]).grid(row=0, column=1, sticky="w")
        value_label = tk.Label(card, text=value, bg=COLORS["panel"], fg=COLORS["text"], font=FONTS["metric"])
        value_label.grid(row=1, column=1, sticky="w", pady=(4, 0))
        tk.Canvas(card, bg=COLORS["panel"], highlightthickness=0, width=94, height=22).grid(row=0, column=2, rowspan=2, sticky="e")
        spark = tk.Canvas(card, bg=COLORS["panel"], highlightthickness=0, width=96, height=24)
        spark.grid(row=0, column=2, rowspan=2, sticky="e")
        points = [4, 17, 18, 15, 32, 18, 46, 20, 60, 10, 74, 19, 90, 13]
        spark.create_line(points, fill=accent, width=2, smooth=True)
        return value_label

    def _filter_pill(self, parent: tk.Widget, text: str) -> tk.Label:
        return tk.Label(
            parent,
            text=f"{text}  \u2304",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            relief="solid",
            bd=1,
            padx=16,
            pady=14,
            font=FONTS["body_bold"],
        )

    def _top_button(self, parent: tk.Widget, text: str, command) -> tk.Button:
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            activebackground=COLORS["panel_2"],
            activeforeground=COLORS["text"],
            relief="solid",
            bd=1,
            font=FONTS["body_bold"],
            padx=18,
            pady=12,
            cursor="hand2",
        )
        self.action_buttons.append(button)
        return button

    def _primary_button(self, parent: tk.Widget, text: str, command) -> tk.Button:
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=COLORS["blue"],
            fg=COLORS["text"],
            activebackground=COLORS["blue_dark"],
            activeforeground=COLORS["text"],
            relief="flat",
            font=FONTS["body_bold"],
            padx=18,
            pady=12,
            cursor="hand2",
        )
        self.action_buttons.append(button)
        return button

    def _ghost_button(self, parent: tk.Widget, text: str, command) -> tk.Button:
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=COLORS["sidebar"],
            fg=COLORS["text"],
            activebackground=COLORS["panel_2"],
            activeforeground=COLORS["text"],
            relief="solid",
            bd=1,
            font=FONTS["body_bold"],
            padx=14,
            pady=12,
            cursor="hand2",
        )
        self.action_buttons.append(button)
        return button

    def start_active_refresh(self) -> None:
        active = self.active_category.get()
        if active == TEXT["all"]:
            self.start_category_search(None)
            return
        if active in CATEGORY_QUERIES:
            self.start_category_search(active)
            return
        self.start_custom_search()

    def start_category_search(self, category: str | None) -> None:
        target = TEXT["all"] if category is None else category
        self._set_active_category(target)
        worker = self._collect_all_worker if category is None else self._collect_category_worker
        args = tuple() if category is None else (category,)
        self._start_worker(target, worker, args)

    def start_custom_search(self) -> None:
        query = self.query_var.get().strip()
        if not query:
            messagebox.showerror(TEXT["input_error"], TEXT["enter_query"])
            return
        self._set_active_category(query)
        self._start_worker(query, self._collect_custom_worker, (query,))

    def _start_worker(self, target: str, worker, args: tuple) -> None:
        self.news_items = []
        self.selected_index = None
        self._render_news_list()
        self._render_detail(None)
        self._set_running(True)
        self.status_var.set(f"{target} {TEXT['running']}")
        threading.Thread(target=worker, args=args, daemon=True).start()

    def _collect_all_worker(self) -> None:
        items, errors = collect_all(3)
        self.after(0, lambda: self._finish_search(items, errors))

    def _collect_category_worker(self, category: str) -> None:
        items, errors = collect_category(category, 5)
        self.after(0, lambda: self._finish_search(items, errors))

    def _collect_custom_worker(self, query: str) -> None:
        items, errors = collect_custom_query(query, 20)
        self.after(0, lambda: self._finish_search(items, errors))

    def _finish_search(self, items: list[NewsItem], errors: list[str]) -> None:
        self.news_items = items
        self._set_running(False)
        self.status_var.set(f"{TEXT['done']}: {len(items)}")
        self._render_news_list()
        self._update_metrics()
        if items:
            self.select_item(0)
        if errors:
            messagebox.showwarning(TEXT["partial_fail"], "\n".join(errors[:8]))

    def _render_news_list(self) -> None:
        for child in self.list_body.winfo_children():
            child.destroy()

        if not self.news_items:
            tk.Label(
                self.list_body,
                text=TEXT["no_news"],
                bg=COLORS["panel"],
                fg=COLORS["muted"],
                font=FONTS["body"],
                pady=28,
            ).grid(row=0, column=0, sticky="ew")
            self._update_metrics()
            return

        for index, item in enumerate(self.news_items):
            self._news_card(self.list_body, item, index).grid(row=index, column=0, sticky="ew", pady=(0, 8))
        self.list_body.columnconfigure(0, weight=1)

    def _news_card(self, parent: tk.Widget, item: NewsItem, index: int) -> tk.Frame:
        is_selected = index == self.selected_index
        border = COLORS["line_active"] if is_selected else COLORS["line"]
        card = tk.Frame(parent, bg=COLORS["panel_2"], padx=16, pady=14, highlightbackground=border, highlightthickness=1)
        card.columnconfigure(1, weight=1)
        card.bind("<Button-1>", lambda _event, idx=index: self.select_item(idx))

        tag_color = self._category_color(item.category)
        tag = tk.Label(card, text=item.category, bg=tag_color, fg="#d7eaff", font=FONTS["small"], padx=10, pady=6)
        tag.grid(row=0, column=0, sticky="nw", padx=(0, 12))
        title = tk.Label(card, text=item.title, bg=COLORS["panel_2"], fg=COLORS["text"], font=("Segoe UI", 11, "bold"), wraplength=650, justify="left")
        title.grid(row=0, column=1, sticky="ew")
        dot = tk.Label(card, text="\u25cf", bg=COLORS["panel_2"], fg=COLORS["blue"] if is_selected else COLORS["green"], font=FONTS["body"])
        dot.grid(row=0, column=2, sticky="ne", padx=(10, 0))
        meta = tk.Label(card, text=f"{item.source}  |  {item.published}", bg=COLORS["panel_2"], fg=COLORS["muted"], font=FONTS["small"])
        meta.grid(row=1, column=1, sticky="w", pady=(4, 0))
        summary = tk.Label(card, text=item.summary or item.link, bg=COLORS["panel_2"], fg=COLORS["muted"], font=FONTS["small"], wraplength=690, justify="left")
        summary.grid(row=2, column=1, sticky="ew", pady=(8, 0))

        chips = self._extract_keywords(item)
        chip_row = tk.Frame(card, bg=COLORS["panel_2"])
        chip_row.grid(row=3, column=1, sticky="w", pady=(10, 0))
        for column, keyword in enumerate(chips[:4]):
            tk.Label(
                chip_row,
                text="#" + keyword,
                bg=COLORS["chip"],
                fg="#86bfff",
                font=FONTS["tiny"],
                padx=8,
                pady=4,
            ).grid(row=0, column=column, padx=(0, 6))

        actions = tk.Frame(card, bg=COLORS["panel_2"])
        actions.grid(row=3, column=2, sticky="e", pady=(8, 0))
        self._mini_button(actions, "\u2197 \uc6d0\ubb38", lambda idx=index: self._open_item(idx)).grid(row=0, column=0, padx=(0, 6))
        self._mini_button(actions, "\u25b1 \uc800\uc7a5", self.save_results).grid(row=0, column=1)

        for widget in (card, tag, title, meta, summary, dot, chip_row):
            widget.bind("<Button-1>", lambda _event, idx=index: self.select_item(idx))
        return card

    def _mini_button(self, parent: tk.Widget, text: str, command) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=COLORS["panel_2"],
            fg=COLORS["text"],
            activebackground=COLORS["panel_3"],
            activeforeground=COLORS["text"],
            relief="solid",
            bd=1,
            font=FONTS["tiny"],
            padx=8,
            pady=5,
            cursor="hand2",
        )

    def _category_color(self, category: str) -> str:
        palette = {
            "\ub514\uc9c0\ud138 \uc5d0\uc774\uc804\uc2dc": COLORS["blue_soft"],
            "\ub514\uc9c0\ud138 \uad11\uace0": COLORS["orange"],
            "IT \uc0b0\uc5c5": COLORS["chip_purple"],
            "AI": COLORS["blue_soft"],
            "\ub514\uc9c0\ud138 \ucf58\ud150\uce20": COLORS["chip_green"],
            "\ubbf8\ub514\uc5b4": COLORS["purple"],
            "\ud50c\ub7ab\ud3fc \uc0b0\uc5c5": COLORS["chip"],
        }
        return palette.get(category, COLORS["chip"])

    def _extract_keywords(self, item: NewsItem) -> list[str]:
        text = f"{item.category} {item.title} {item.summary}"
        candidates = [
            "AI",
            "\ud50c\ub7ab\ud3fc",
            "\ub514\uc9c0\ud138",
            "\uad11\uace0",
            "\ubbf8\ub514\uc5b4",
            "\ucf58\ud150\uce20",
            "\uc5d0\uc774\uc804\uc2dc",
            "\uc0b0\uc5c5",
            "\uae30\uc5c5",
            "\uc11c\ube44\uc2a4",
            "\ud22c\uc790",
            "\uaddc\uc81c",
        ]
        found = [keyword for keyword in candidates if keyword.lower() in text.lower()]
        return found[:5] or [item.category]

    def select_item(self, index: int) -> None:
        self.selected_index = index
        self._render_news_list()
        self._render_detail(self.news_items[index])
        self.open_button.configure(state="normal")

    def _render_detail(self, item: NewsItem | None) -> None:
        for child in self.keyword_frame.winfo_children():
            child.destroy()
        if item is None:
            self.detail_title.configure(text=TEXT["no_news"])
            self.detail_meta.configure(text="")
            self.detail_link.configure(text="")
            self.detail_summary.configure(text="")
            return
        self.detail_title.configure(text=item.title)
        self.detail_meta.configure(text=f"{item.source}  |  {item.published}  |  {item.category}")
        self.detail_link.configure(text=item.link)
        self.detail_summary.configure(text=item.summary or "\uc694\uc57d \uc815\ubcf4\uac00 \uc81c\uacf5\ub418\uc9c0 \uc54a\uc558\uc2b5\ub2c8\ub2e4.")
        for column, keyword in enumerate(self._extract_keywords(item)[:6]):
            tk.Label(
                self.keyword_frame,
                text="#" + keyword,
                bg=COLORS["chip"],
                fg="#86bfff",
                font=FONTS["small"],
                padx=10,
                pady=6,
            ).grid(row=0, column=column, sticky="w", padx=(0, 8), pady=(0, 6))

    def _update_metrics(self) -> None:
        categories = {item.category for item in self.news_items}
        sources = {item.source for item in self.news_items if item.source}
        count = len(self.news_items)
        self.total_metric.configure(text=str(count))
        self.category_metric.configure(text=str(len(categories)))
        self.source_metric.configure(text=str(len(sources)))
        self.saved_metric.configure(text=str(count))

    def _set_active_category(self, active: str) -> None:
        self.active_category.set(active)
        for name, button in self.nav_buttons.items():
            selected = name == active
            button.configure(
                bg="#123967" if selected else COLORS["sidebar"],
                fg=COLORS["text"] if selected else COLORS["muted"],
            )

    def _set_running(self, running: bool) -> None:
        state = "disabled" if running else "normal"
        for button in self.action_buttons:
            button.configure(state=state)
        self.open_button.configure(state="disabled" if self.selected_index is None else state)

    def _sync_list_scroll(self, _event: tk.Event) -> None:
        self.list_canvas.configure(scrollregion=self.list_canvas.bbox("all"))

    def _sync_list_width(self, event: tk.Event) -> None:
        self.list_canvas.itemconfigure(self.list_window, width=event.width)

    def open_selected_link(self) -> None:
        if self.selected_index is None:
            return
        webbrowser.open(self.news_items[self.selected_index].link)

    def _open_item(self, index: int) -> None:
        webbrowser.open(self.news_items[index].link)

    def save_results(self) -> None:
        if not self.news_items:
            messagebox.showinfo(TEXT["save"], TEXT["no_news"])
            return
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = filedialog.asksaveasfilename(
            title=TEXT["save"],
            defaultextension=".csv",
            initialfile=f"industry_news_{timestamp}.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if output_path:
            save_to_csv(self.news_items, Path(output_path))
            self.status_var.set(f"{TEXT['save']}: {output_path}")
