# src/gui/tab_accounts.py
import tkinter as tk
from tkinter import messagebox

from src.gui.account_manager import add_account, delete_account, load_accounts
from src.gui.scheduler_bridge import SchedulerBridge


class AccountsTab:
    def __init__(self, parent: tk.Widget, bridge: SchedulerBridge):
        self.bridge = bridge
        self.frame = tk.Frame(parent)
        self._build()
        self._refresh()

    def _build(self) -> None:
        # 계정 목록
        list_frame = tk.LabelFrame(self.frame, text="등록된 계정")
        list_frame.pack(fill="x", padx=10, pady=10)

        self._listbox = tk.Listbox(list_frame, height=6, font=("Courier", 11))
        self._listbox.pack(fill="x", padx=5, pady=(5, 0))

        tk.Button(list_frame, text="삭제",
                  command=self._delete_account).pack(side="right", padx=5, pady=5)

        # 추가 폼
        add_frame = tk.LabelFrame(self.frame, text="계정 추가")
        add_frame.pack(fill="x", padx=10, pady=(0, 10))

        self._id_var = tk.StringVar()
        self._username_var = tk.StringVar()
        self._pw_var = tk.StringVar()

        for row, (label, var, show) in enumerate([
            ("ID",     self._id_var,       ""),
            ("아이디", self._username_var, ""),
            ("비밀번호", self._pw_var,     "●"),
        ]):
            tk.Label(add_frame, text=label, width=8, anchor="e").grid(
                row=row, column=0, padx=(10, 5), pady=6)
            tk.Entry(add_frame, textvariable=var, width=26,
                     show=show).grid(row=row, column=1, padx=5, pady=6, sticky="w")

        tk.Button(add_frame, text="+ 추가",
                  command=self._add_account).grid(row=3, column=1,
                                                   sticky="e", padx=5, pady=5)

    def _refresh(self) -> None:
        self._listbox.delete(0, "end")
        try:
            accounts = load_accounts()
        except (FileNotFoundError, KeyError, OSError):
            return
        for acc in accounts:
            self._listbox.insert("end", f"{acc['id']:<14}{acc['username']}")

    def _add_account(self) -> None:
        account_id = self._id_var.get().strip()
        username   = self._username_var.get().strip()
        password   = self._pw_var.get()

        if not account_id or not username or not password:
            messagebox.showerror("오류", "모든 필드를 입력하세요.")
            return

        if self.bridge.get_status()["running"]:
            messagebox.showwarning("경고",
                "수집이 실행 중입니다.\n정지 후 계정을 추가하세요.")
            return

        try:
            add_account(account_id, username, password)
            self._id_var.set("")
            self._username_var.set("")
            self._pw_var.set("")
            self._refresh()
            messagebox.showinfo("완료", f"계정 '{account_id}'이(가) 추가되었습니다.")
        except ValueError as e:
            messagebox.showerror("오류", str(e))

    def _delete_account(self) -> None:
        sel = self._listbox.curselection()
        if not sel:
            messagebox.showinfo("알림", "삭제할 계정을 선택하세요.")
            return

        if self.bridge.get_status()["running"]:
            messagebox.showwarning("경고",
                "수집이 실행 중입니다.\n정지 후 계정을 삭제하세요.")
            return

        account_id = self._listbox.get(sel[0]).split()[0]
        if not messagebox.askyesno("확인",
                f"계정 '{account_id}'을(를) 삭제하시겠습니까?"):
            return

        try:
            delete_account(account_id)
        except Exception as e:
            messagebox.showerror("오류", f"삭제 실패: {e}")
            return
        self._refresh()
