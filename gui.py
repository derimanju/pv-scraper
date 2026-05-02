# gui.py
import tkinter as tk
from src.gui.app import PVScraperApp

if __name__ == "__main__":
    root = tk.Tk()
    PVScraperApp(root)
    root.mainloop()
