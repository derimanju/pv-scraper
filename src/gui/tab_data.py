# src/gui/tab_data.py
import csv
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.gui.account_manager import load_accounts
from src.output.sqlite import SQLiteAdapter


class DataTab:
    def __init__(self, parent: tk.Widget, adapter: SQLiteAdapter):
        self.adapter = adapter
        self.frame = tk.Frame(parent)
        self._records: list = []
        self._build()
        self._refresh_accounts()

    def _build(self) -> None:
        # 필터 행
        flt = tk.Frame(self.frame)
        flt.pack(fill="x", padx=10, pady=10)

        tk.Label(flt, text="계정:").pack(side="left")
        self._account_var = tk.StringVar()
        self._account_cb = ttk.Combobox(flt, textvariable=self._account_var,
                                         width=12, state="readonly")
        self._account_cb.pack(side="left", padx=(5, 15))

        tk.Label(flt, text="타입:").pack(side="left")
        self._type_var = tk.StringVar(value="yearly")
        ttk.Combobox(flt, textvariable=self._type_var,
                     values=["hourly", "daily", "monthly", "yearly"],
                     width=10, state="readonly").pack(side="left", padx=(5, 15))

        tk.Button(flt, text="조회", command=self._load_data).pack(side="left")
        tk.Button(flt, text="CSV 내보내기", command=self._export_csv).pack(side="right")

        # Canvas 차트
        self._canvas = tk.Canvas(self.frame, height=400, bg="white",
                                  highlightthickness=1, highlightbackground="#ccc")
        self._canvas.pack(fill="x", padx=10, pady=(0, 5))
        self._canvas.bind("<Configure>", lambda e: self._draw_chart())

        # Treeview
        tree_frame = tk.Frame(self.frame)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=5)

        cols = ("period", "kwh", "hours", "score", "status")
        self._tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=10)
        for col, hdr, w in [
            ("period", "기간", 200), ("kwh", "kWh", 120),
            ("hours", "발전시간(h)", 100), ("score", "완전성(%)", 80),
            ("status", "상태", 70),
        ]:
            self._tree.heading(col, text=hdr)
            self._tree.column(col, width=w, anchor="center")

        sb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")

    def _refresh_accounts(self) -> None:
        try:
            values = [a["id"] for a in load_accounts()]
        except (FileNotFoundError, KeyError):
            values = []
        self._account_cb["values"] = values
        if values:
            self._account_var.set(values[0])

    def _load_data(self) -> None:
        account_id = self._account_var.get()
        if not account_id:
            return
        try:
            self._records = sorted(
                self.adapter.query(account_id, self._type_var.get()),
                key=lambda r: r.period,
            )
        except Exception as e:
            messagebox.showerror("오류", f"데이터 조회 실패: {e}")
            return
        self._draw_chart()
        self._populate_table()

    def _draw_chart(self) -> None:
        self._canvas.delete("all")
        records = [r for r in self._records if r.kwh is not None]
        if not records:
            return

        w = self._canvas.winfo_width() or 860
        h = 400
        pl, pr, pt, pb = 65, 20, 20, 40
        chart_w = w - pl - pr
        chart_h = h - pt - pb
        max_kwh = max(r.kwh for r in records) or 1
        n = len(records)
        slot = max(1, chart_w // n)
        bar_w = max(4, slot - 4)

        for i, r in enumerate(records):
            x = pl + i * slot
            bh = int((r.kwh / max_kwh) * chart_h)
            y0, y1 = h - pb - bh, h - pb
            self._canvas.create_rectangle(x, y0, x + bar_w, y1,
                                           fill="#4a90d9", outline="")
            if bh > 14:
                self._canvas.create_text(x + bar_w // 2, y0 - 4,
                                          text=f"{r.kwh:,.0f}", font=("", 7), anchor="s")
            lbl = r.period[-7:] if len(r.period) > 7 else r.period
            self._canvas.create_text(x + bar_w // 2, h - pb + 4,
                                      text=lbl, font=("", 7), anchor="n")

        # 축
        self._canvas.create_line(pl, pt, pl, h - pb, fill="#aaa")
        self._canvas.create_line(pl, h - pb, w - pr, h - pb, fill="#aaa")
        self._canvas.create_text(pl - 5, pt, text=f"{max_kwh:,.0f}",
                                  font=("", 7), anchor="e")
        self._canvas.create_text(pl - 5, h - pb, text="0",
                                  font=("", 7), anchor="e")

    def _populate_table(self) -> None:
        for row in self._tree.get_children():
            self._tree.delete(row)
        status_map = {"passed": "✓", "partial": "△", "failed": "✗"}
        for r in self._records:
            self._tree.insert("", "end", values=(
                r.period,
                f"{r.kwh:,.1f}" if r.kwh is not None else "-",
                f"{r.generation_hours:.1f}" if r.generation_hours is not None else "-",
                f"{r.completeness_score:.0f}%" if r.completeness_score is not None else "-",
                status_map.get(r.validation_status, r.validation_status),
            ))

    def _export_csv(self) -> None:
        if not self._records:
            messagebox.showinfo("알림", "먼저 데이터를 조회하세요.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV 파일", "*.csv")],
            initialfile=f"{self._account_var.get()}_{self._type_var.get()}.csv",
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["기간", "kWh", "발전시간(h)", "완전성(%)", "상태"])
                for r in self._records:
                    writer.writerow([
                        r.period,
                        r.kwh if r.kwh is not None else "",
                        r.generation_hours if r.generation_hours is not None else "",
                        r.completeness_score,
                        r.validation_status,
                    ])
            messagebox.showinfo("완료", f"저장 완료:\n{path}")
        except Exception as e:
            messagebox.showerror("오류", f"저장 실패: {e}")
