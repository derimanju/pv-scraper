# src/gui/app.py
import tkinter as tk
from tkinter import ttk

from src.gui.scheduler_bridge import SchedulerBridge
from src.gui.tab_accounts import AccountsTab
from src.gui.tab_control import ControlTab
from src.gui.tab_data import DataTab
from src.scheduler.scheduler import build_adapter, load_config


class PVScraperApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("PV 스크래퍼 관리")
        root.geometry("900x650")
        root.resizable(False, False)

        cfg = load_config()
        self.adapter = build_adapter(cfg)
        self.bridge = SchedulerBridge()

        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.control_tab  = ControlTab(notebook, self.bridge)
        self.data_tab     = DataTab(notebook, self.adapter)
        self.accounts_tab = AccountsTab(notebook, self.bridge)

        notebook.add(self.control_tab.frame,  text="  수집 제어  ")
        notebook.add(self.data_tab.frame,     text="  데이터 조회  ")
        notebook.add(self.accounts_tab.frame, text="  계정 관리  ")

        self.bridge.start_bridge()
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self) -> None:
        self.bridge.stop_bridge()
        self.root.destroy()
