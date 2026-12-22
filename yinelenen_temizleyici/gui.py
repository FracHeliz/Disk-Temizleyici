"""Tkinter arayüzü."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import core


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Yinelenen Dosya Temizleyici")
        self.geometry("980x640")
        self.groups: list[core.DuplicateGroup] = []
        self.checked: set[Path] = set()
        self.item_path: dict[str, Path] = {}
        self.q: queue.Queue = queue.Queue()
        self.stop_flag = threading.Event()
        self._build()
        self.after(100, self._poll)

    def _build(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Klasör / Disk:").grid(row=0, column=0, sticky="w")
        self.path_var = tk.StringVar()
        self.combo = ttk.Combobox(top, textvariable=self.path_var, values=core.list_drives(), width=60)
        self.combo.grid(row=0, column=1, padx=4, sticky="we")
        ttk.Button(top, text="Gözat…", command=self._browse).grid(row=0, column=2)
        ttk.Label(top, text="Tür:").grid(row=0, column=3, padx=(12, 2))
        self.kind = tk.StringVar(value="foto+belge")
        ttk.Combobox(top, textvariable=self.kind, width=11, state="readonly",
                     values=["hepsi", "foto", "belge", "foto+belge"]).grid(row=0, column=4)
        self.scan_btn = ttk.Button(top, text="Tara", command=self._scan)
        self.scan_btn.grid(row=0, column=5, padx=6)
        top.columnconfigure(1, weight=1)

        self.status = tk.StringVar(value="Bir klasör seçip Tara'ya basın.")
        ttk.Label(self, textvariable=self.status, padding=(8, 0)).pack(fill="x")
        self.bar = ttk.Progressbar(self, mode="determinate")
        self.bar.pack(fill="x", padx=8, pady=4)

        mid = ttk.Frame(self)
        mid.pack(fill="both", expand=True, padx=8)
        self.tree = ttk.Treeview(mid, columns=("sec", "boyut", "yol"), show="tree headings")
        self.tree.heading("#0", text="Grup / Dosya")
        self.tree.heading("sec", text="Silinecek")
        self.tree.heading("boyut", text="Boyut")
        self.tree.heading("yol", text="Yol")
        self.tree.column("#0", width=200)
        self.tree.column("sec", width=80, anchor="center")
        self.tree.column("boyut", width=90, anchor="e")
        self.tree.column("yol", width=560)
        sb = ttk.Scrollbar(mid, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self._toggle)
        self.tree.bind("<space>", self._toggle)

        bot = ttk.Frame(self, padding=8)
        bot.pack(fill="x")
        self.perm = tk.BooleanVar(value=False)
        ttk.Checkbutton(bot, text="Kalıcı sil (çöp kutusunu atla)", variable=self.perm).pack(side="left")
        self.summary = tk.StringVar()
        ttk.Label(bot, textvariable=self.summary).pack(side="left", padx=16)
        ttk.Button(bot, text="Seçilenleri Sil (tek tuş)", command=self._delete).pack(side="right")
        ttk.Button(bot, text="Otomatik seç", command=self._auto).pack(side="right", padx=6)
        ttk.Label(self, text="İpucu: çift tıkla = dosyayı sil/tut. Her gruptan en az bir kopya her zaman korunur.",
                  padding=(8, 0, 8, 6)).pack(fill="x")

    def _browse(self):
        d = filedialog.askdirectory()
        if d:
            self.path_var.set(d)

    def _scan(self):
        root = self.path_var.get().strip()
        if not root or not Path(root).exists():
            messagebox.showwarning("Uyarı", "Geçerli bir klasör veya disk seçin.")
            return
        self.scan_btn.state(["disabled"])
        self.tree.delete(*self.tree.get_children())
        ext = core.category_extensions(self.kind.get())

        def work():
            g = core.find_duplicates([Path(root)], ext,
                                     progress=lambda m, d, t: self.q.put(("p", m, d, t)))
            self.q.put(("done", g))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "p":
                    _, msg, d, t = m
                    self.status.set(f"{msg}… {d}" + (f"/{t}" if t else ""))
                    self.bar.configure(maximum=max(t, 1), value=d)
                else:
                    self.groups = m[1]
                    self._fill()
                    self.scan_btn.state(["!disabled"])
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _fill(self):
        self.tree.delete(*self.tree.get_children())
        self.item_path.clear()
        self.checked.clear()
        for i, g in enumerate(self.groups, 1):
            gid = self.tree.insert("", "end", open=True,
                                   text=f"Grup {i} ({len(g.files)} kopya)",
                                   values=("", core.human_size(g.size), f"Kazanç: {core.human_size(g.wasted)}"))
            for j, f in enumerate(g.files):
                iid = self.tree.insert(gid, "end", text=f.name,
                                       values=("", core.human_size(g.size), str(f)))
                self.item_path[iid] = f
        self._auto()
        wasted = sum(g.wasted for g in self.groups)
        self.status.set(f"{len(self.groups)} yinelenen grup bulundu. Toplam kazanılabilir alan: {core.human_size(wasted)}")

    def _auto(self):
        self.checked.clear()
        for g in self.groups:
            self.checked.update(core.default_selection(g))
        self._refresh()

    def _refresh(self):
        for iid, p in self.item_path.items():
            self.tree.set(iid, "sec", "🗑 Sil" if p in self.checked else "✓ Tut")
        size = sum(g.size for g in self.groups for f in g.files if f in self.checked)
        self.summary.set(f"{len(self.checked)} dosya seçili ({core.human_size(size)})")

    def _toggle(self, _e=None):
        for iid in self.tree.selection():
            p = self.item_path.get(iid)
            if p:
                self.checked.symmetric_difference_update({p})
        self._refresh()

    def _delete(self):
        if not self.checked:
            return
        perm = self.perm.get()
        msg = (f"{len(self.checked)} dosya KALICI olarak silinecek. Geri alınamaz!" if perm
               else f"{len(self.checked)} dosya çöp kutusuna gönderilecek.")
        if not messagebox.askyesno("Onay", msg + "\nDevam edilsin mi?"):
            return
        ok, errs = core.delete_files(self.checked, permanent=perm, groups=self.groups)
        done = set(ok)
        for g in self.groups:
            g.files = [f for f in g.files if f not in done]
        self.groups = [g for g in self.groups if len(g.files) > 1]
        self._fill()
        text = f"{len(ok)} dosya silindi."
        if errs:
            text += f"\n{len(errs)} dosya silinemedi:\n" + "\n".join(f"{p}: {m}" for p, m in errs[:10])
        messagebox.showinfo("Bitti", text)


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
