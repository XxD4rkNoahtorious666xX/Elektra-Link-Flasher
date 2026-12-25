from __future__ import annotations
import queue
import threading
import tempfile
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import serial
from serial.tools import list_ports
import flasher as fw
import theme
from config import CATALOG_URL, VERSION

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.return_to_simple = False
        self.title("Elektra Firmware Flasher")
        self.geometry("1050x790")
        self.minsize(880, 680)
        theme.apply(self)
        self.events = queue.Queue()
        self.busy = False
        self.monitor_stop = None
        self.parts = []
        self.releases = []
        self.ports = {}
        self.port = tk.StringVar()
        self.chip = tk.StringVar(value="auto")
        self.baud = tk.StringVar(value="460800")
        self.source = tk.StringVar(value="local")
        self.catalog = tk.StringVar(value=CATALOG_URL)
        self.release = tk.StringVar()
        self.erase = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Klar")
        self.progress = tk.DoubleVar(value=0)
        self.monitor_baud = tk.StringVar(value="115200")
        self.monitor_status = tk.StringVar(value="Frakoblet")
        self.controls = []
        self._build()
        self.refresh_ports()
        self._source_changed()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(75, self.poll)

    def label(self, parent, text, **kwargs):
        return ttk.Label(parent, text=text, **kwargs)

    def button(self, parent, text, command, style=None, register=True):
        b = ttk.Button(parent, text=text, command=command, style=style or "TButton")
        if register:
            self.controls.append((b, "normal"))
        return b

    def combo(self, parent, variable, values, width=None):
        c = ttk.Combobox(parent, textvariable=variable, values=values, state="readonly", width=width)
        self.controls.append((c, "readonly"))
        return c

    def _build(self):
        shell = ttk.Frame(self, padding=(22, 16))
        shell.pack(fill="both", expand=True)
        header = ttk.Frame(shell)
        header.pack(fill="x", pady=(0, 14))
        self.label(header, "Elektra Firmware Flasher", style="Title.TLabel").pack(side="left")
        self.label(header, "ESP32  /  USB", style="Muted.TLabel").pack(side="right")
        device = ttk.Frame(shell, padding=(0, 0, 0, 8))
        device.pack(fill="x")
        device.columnconfigure(0, weight=1)
        self.label(device, "Seriell port").grid(row=0, column=0, sticky="w")
        self.label(device, "Brikke").grid(row=0, column=2, sticky="w", padx=(16, 0))
        self.label(device, "Flash-hastighet").grid(row=0, column=3, sticky="w", padx=(12, 0))
        self.port_combo = self.combo(device, self.port, [], 32)
        self.port_combo.grid(row=1, column=0, sticky="ew", pady=4)
        self.button(device, "Oppdater porter", self.refresh_ports).grid(row=1, column=1, padx=(8, 0))
        self.chip_combo = self.combo(device, self.chip, fw.CHIPS, 13)
        self.chip_combo.grid(row=1, column=2, padx=(16, 0))
        self.baud_combo = self.combo(device, self.baud, fw.BAUDS, 11)
        self.baud_combo.grid(row=1, column=3, padx=(12, 0))
        self.button(device, "Les enhetsinfo", self.identify).grid(row=1, column=4, padx=(12, 0))
        tabs = ttk.Notebook(shell)
        tabs.pack(fill="both", expand=True, pady=(8, 0))
        page = ttk.Frame(tabs, padding=14)
        monitor = ttk.Frame(tabs, padding=14)
        tabs.add(page, text="Flashing")
        tabs.add(monitor, text="Seriell monitor")
        source_row = ttk.Frame(page)
        source_row.pack(fill="x", pady=(0, 8))
        self.label(source_row, "Firmwarekilde", style="Section.TLabel").pack(side="left", padx=(0, 20))
        for name, val in [("Lokale BIN-filer", "local"), ("GitHub Releases", "github")]:
            b = ttk.Radiobutton(source_row, text=name, value=val, variable=self.source, command=self._source_changed)
            self.controls.append((b, "normal"))
            b.pack(side="left", padx=(0, 14))
        self.body = ttk.Frame(page)
        self.body.pack(fill="both", expand=True)
        self.local_frame = ttk.Frame(self.body)
        self.github_frame = ttk.Frame(self.body)
        self.label(self.local_frame, "Legg til filene med adressene fra firmwarebygget.").pack(anchor="w")
        table = ttk.Frame(self.local_frame)
        table.pack(fill="both", expand=True, pady=6)
        self.tree = ttk.Treeview(table, columns=("offset", "file"), show="headings", height=4, selectmode="extended")
        self.tree.heading("offset", text="Flashadresse")
        self.tree.heading("file", text="BIN-fil")
        self.tree.column("offset", width=110, stretch=False)
        self.tree.column("file", width=500)
        scrollbar = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        lr = ttk.Frame(self.local_frame)
        lr.pack(fill="x")
        self.button(lr, "Legg til BIN", self.add_bin, "Accent.TButton").pack(side="left")
        self.button(lr, "Endre adresse", self.edit_offset).pack(side="left", padx=6)
        self.button(lr, "Fjern valgte", self.remove_bin).pack(side="left")
        self.label(self.github_frame, "Firmwarekatalog (HTTPS-adresse eller lokal JSON-fil)").pack(anchor="w")
        gr = ttk.Frame(self.github_frame)
        gr.pack(fill="x", pady=6)
        self.catalog_entry = ttk.Entry(gr, textvariable=self.catalog)
        self.catalog_entry.pack(side="left", fill="x", expand=True)
        self.controls.append((self.catalog_entry, "normal"))
        self.button(gr, "Velg JSON", self.browse_catalog).pack(side="left", padx=6)
        self.button(gr, "Hent katalog", self.fetch_catalog, "Accent.TButton").pack(side="left")
        self.label(self.github_frame, "Produkt og versjon").pack(anchor="w", pady=(8, 2))
        self.release_combo = self.combo(self.github_frame, self.release, [])
        self.release_combo.pack(fill="x")
        self.release_combo.bind("<<ComboboxSelected>>", self.select_release)
        self.release_info = tk.StringVar(value="Ingen firmwarekatalog lastet inn.")
        self.label(self.github_frame, "", textvariable=self.release_info, wraplength=760).pack(anchor="w", pady=8)
        bottom = ttk.Frame(page)
        bottom.pack(fill="x", pady=(12, 0))
        check = ttk.Checkbutton(bottom, text="Slett hele flashminnet før installasjon (fabrikkreset)", variable=self.erase)
        check.pack(anchor="w", pady=(0, 8))
        self.controls.append((check, "normal"))
        actions = ttk.Frame(bottom)
        actions.pack(fill="x")
        self.button(actions, "Installer firmware", self.flash, "Accent.TButton").pack(side="left")
        self.button(actions, "Slett flashminne", self.erase_flash, "Danger.TButton").pack(side="left", padx=8)
        self.label(actions, "Ikke koble fra USB under flashing.", style="Muted.TLabel").pack(side="right")
        self.label(bottom, "", textvariable=self.status).pack(anchor="w", pady=(8, 3))
        ttk.Progressbar(bottom, variable=self.progress, maximum=100).pack(fill="x")
        # Seriell monitor
        bar = ttk.Frame(monitor)
        bar.pack(fill="x", pady=(0, 8))
        self.label(bar, "Monitor-hastighet").pack(side="left")
        self.combo(bar, self.monitor_baud, [9600, 19200, 38400, 57600, 74880, 115200, 230400, 460800, 921600], 10).pack(side="left", padx=8)
        self.button(bar, "Koble til", self.start_monitor, "Accent.TButton").pack(side="left")
        self.stop_button = self.button(bar, "Koble fra", self.stop_monitor, register=False)
        self.stop_button.pack(side="left", padx=8)
        self.stop_button.configure(state="disabled")
        self.label(bar, "", textvariable=self.monitor_status).pack(side="right")
        self.monitor_text = self.make_text(monitor, 12)
        self.button(monitor, "Tøm monitor", lambda: self.clear_text(self.monitor_text), register=False).pack(anchor="e", pady=(8, 0))
        self.label(shell, "Installasjonslogg", style="Section.TLabel").pack(anchor="w", pady=(12, 5))
        self.log_text = self.make_text(shell, 7, expand=False)
        logbar = ttk.Frame(shell)
        logbar.pack(fill="x", pady=(5, 0))
        self.label(logbar, f"v{VERSION}  •  esptool 4.x", style="Muted.TLabel").pack(side="left")
        self.button(logbar, "Tilbake til enkel modus", self.back_to_simple).pack(side="left", padx=10)
        self.button(logbar, "Lagre logg", self.save_log, register=False).pack(side="right")
        self.button(logbar, "Tøm", lambda: self.clear_text(self.log_text), register=False).pack(side="right", padx=6)

    def make_text(self, parent, height, expand=True):
        box = ttk.Frame(parent)
        box.pack(fill="both" if expand else "x", expand=expand)
        txt = tk.Text(box, height=height, bg=theme.PANEL, fg=theme.TEXT, insertbackground=theme.TEXT,
                      font=("Consolas", 10), relief="flat", state="disabled", wrap="word", padx=8, pady=5)
        scroll = ttk.Scrollbar(box, command=txt.yview)
        txt.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        return txt

    def append(self, widget, text):
        widget.configure(state="normal")
        widget.insert("end", text)
        if int(widget.index("end-1c").split(".")[0]) > 5000:
            widget.delete("1.0", "1000.0")
        widget.see("end")
        widget.configure(state="disabled")

    def clear_text(self, widget):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.configure(state="disabled")

    def save_log(self):
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Tekst", "*.txt")])
        if path:
            try:
                Path(path).write_text(self.log_text.get("1.0", "end-1c"), encoding="utf-8")
            except OSError as e:
                messagebox.showerror("Kunne ikke lagre", str(e))

    def refresh_ports(self):
        old = self.ports.get(self.port.get())
        self.ports = {f"{p.device} — {p.description}": p.device for p in list_ports.comports()}
        labels = list(self.ports)
        self.port_combo.configure(values=labels)
        self.port.set(next((k for k, v in self.ports.items() if v == old), labels[0] if labels else ""))

    def selected_port(self):
        port = self.ports.get(self.port.get())
        if not port:
            raise ValueError("Ingen COM-port valgt. Koble til enheten og trykk Oppdater porter.")
        return port

    def _source_changed(self):
        self.local_frame.pack_forget()
        self.github_frame.pack_forget()
        (self.local_frame if self.source.get() == "local" else self.github_frame).pack(fill="both", expand=True)
        if self.source.get() == "github":
            self.select_release()
        self.update_controls()

    def update_controls(self):
        locked = self.busy or self.monitor_stop is not None
        for widget, normal in self.controls:
            widget.configure(state="disabled" if locked else normal)
        if not locked and self.source.get() == "github":
            self.chip_combo.configure(state="disabled")
            self.baud_combo.configure(state="disabled")
        self.stop_button.configure(state="normal" if self.monitor_stop and not self.monitor_stop.is_set() else "disabled")

    def refresh_parts(self):
        self.tree.delete(*self.tree.get_children())
        for i, p in enumerate(self.parts):
            self.tree.insert("", "end", iid=str(i), values=(hex(p.offset), str(p.path)))

    def ask_offset(self, initial=""):
        value = simpledialog.askstring("Flashadresse", "Skriv riktig adresse fra bygget (f.eks. 0x0 eller 0x10000):",
                                       initialvalue=initial, parent=self)
        return None if value is None else fw.parse_offset(value)

    def add_bin(self):
        path = filedialog.askopenfilename(filetypes=[("Firmware BIN", "*.bin")])
        if not path:
            return
        try:
            offset = self.ask_offset()
            if offset is None:
                return
            new = self.parts + [fw.Part(offset, Path(path))]
            fw.validate_parts(new)
            self.parts = new
            self.refresh_parts()
        except (ValueError, OSError) as e:
            messagebox.showerror("Ugyldig fil eller adresse", str(e))

    def edit_offset(self):
        sel = self.tree.selection()
        if len(sel) != 1:
            return
        i = int(sel[0])
        old = self.parts[i]
        try:
            offset = self.ask_offset(hex(old.offset))
            if offset is not None:
                new = self.parts.copy()
                new[i] = fw.Part(offset, old.path)
                fw.validate_parts(new)
                self.parts = new
                self.refresh_parts()
        except (ValueError, OSError) as e:
            messagebox.showerror("Ugyldig adresse", str(e))

    def remove_bin(self):
        indices = {int(i) for i in self.tree.selection()}
        self.parts = [p for i, p in enumerate(self.parts) if i not in indices]
        self.refresh_parts()

    def browse_catalog(self):
        p = filedialog.askopenfilename(filetypes=[("Firmwarekatalog", "*.json")])
        if p:
            self.catalog.set(p)
            self.fetch_catalog()

    def log(self, text):
        self.events.put(("log", text))

    def report(self, value):
        self.events.put(("progress", value))

    def start_task(self, status, fn, result_kind="done"):
        if self.busy or self.monitor_stop:
            return
        self.busy = True
        self.status.set(status)
        self.progress.set(0)
        self.update_controls()
        def run():
            try:
                result = fn()
                self.events.put((result_kind, result))
            except Exception as e:
                self.events.put(("error", str(e)))
        threading.Thread(target=run, daemon=True).start()

    def fetch_catalog(self):
        source = self.catalog.get().strip()
        if not source:
            messagebox.showinfo("Firmwarekatalog", "Velg en JSON-fil eller skriv inn en HTTPS-adresse.")
            return
        self.releases = []
        self.release_combo.configure(values=[])
        self.release.set("")
        self.release_info.set("Henter katalog …")
        self.start_task("Henter firmwarekatalog …", lambda: fw.load_manifest(source), "catalog")

    def select_release(self, _event=None):
        i = self.release_combo.current()
        if i < 0 or i >= len(self.releases):
            return
        release = self.releases[i]
        self.chip.set(release["chip"])
        self.baud.set(str(release["baud"]))
        addresses = ", ".join(f'{f["asset"]} @ {hex(f["offset"])}' for f in release["files"])
        self.release_info.set(f'{release["repo"]} / {release["tag"]} | {addresses} | SHA256 påkrevd')

    def identify(self):
        try:
            args = fw.base_args(self.selected_port(), "auto", 115200) + ["flash_id"]
            self.start_task("Identifiserer ESP-enhet …", lambda: fw.run_esptool(args, self.log, self.report))
        except ValueError as e:
            messagebox.showerror("Enhet", str(e))

    def flash(self):
        try:
            port = self.selected_port()
            chip, baud, erase = self.chip.get(), int(self.baud.get()), self.erase.get()
            release = None
            parts = self.parts.copy()
            if self.source.get() == "github":
                i = self.release_combo.current()
                if i < 0:
                    raise ValueError("Velg en tilgjengelig firmwareversjon.")
                release = self.releases[i]
                chip, baud = release["chip"], release["baud"]
                details = "\n".join(f'{hex(f["offset"])}: {f["asset"]}' for f in release["files"])
            else:
                fw.validate_parts(parts)
                details = "\n".join(f"{hex(p.offset)}: {p.path.name}" for p in parts)
            warning = "\n\nHELE flashminnet, inkludert konfigurasjon, slettes." if erase else "\n\nOmrådene som skrives overskrives; konfigurasjon kan gå tapt."
            if not messagebox.askyesno("Bekreft installasjon", f"Port: {port}\nBrikke: {chip}\n\n{details}{warning}\n\nFortsette?"):
                return
            def task():
                with tempfile.TemporaryDirectory(prefix="elektra_fw_") as tmp:
                    if release:
                        selected = fw.download_release(release, tmp, self.log, self.report)
                    else:
                        selected = []
                        for i, part in enumerate(parts):
                            # Flash samme bytes som vi hasher; unngå endring i originalen under flashing.
                            import shutil
                            dest = Path(tmp) / f"{i}_{part.path.name}"
                            shutil.copyfile(part.path, dest)
                            digest = fw.sha256_file(dest)
                            self.log(f"{part.path.name} SHA256 (lokal): {digest}")
                            selected.append(fw.Part(part.offset, dest, digest))
                    self.events.put(("status", "Skriver firmware (fremdrift per fil) …"))
                    self.report(0)
                    fw.run_esptool(fw.flash_args(port, chip, baud, selected, erase), self.log, self.report)
            self.start_task("Forbereder firmware …", task)
        except (ValueError, OSError) as e:
            messagebox.showerror("Kan ikke installere", str(e))

    def erase_flash(self):
        try:
            port = self.selected_port()
            if not messagebox.askyesno("Slett hele flashminnet?", f"Dette sletter ALL firmware og lagrede innstillinger på {port}. Enheten må flashes på nytt. Fortsette?", icon="warning"):
                return
            args = fw.base_args(port, "auto", 115200) + ["erase_flash"]
            self.start_task("Sletter flashminnet …", lambda: fw.run_esptool(args, self.log, self.report))
        except ValueError as e:
            messagebox.showerror("Enhet", str(e))

    def start_monitor(self):
        try:
            port, baud = self.selected_port(), int(self.monitor_baud.get())
        except ValueError as e:
            messagebox.showerror("Seriell monitor", str(e))
            return
        if self.busy or self.monitor_stop:
            return
        stop = threading.Event()
        self.monitor_stop = stop
        self.update_controls()
        self.monitor_status.set("Kobler til …")
        def listen():
            import codecs
            dec = codecs.getincrementaldecoder("utf-8")("replace")
            try:
                with serial.Serial() as ser:
                    ser.port, ser.baudrate, ser.timeout = port, baud, 0.15
                    ser.dtr = False
                    ser.rts = False
                    ser.open()
                    self.events.put(("monitor_status", f"Tilkoblet {port} · {baud}"))
                    while not stop.is_set():
                        raw = ser.read(min(4096, max(1, ser.in_waiting)))
                        if raw:
                            self.events.put(("monitor_text", dec.decode(raw)))
                    self.events.put(("monitor_text", dec.decode(b"", final=True)))
            except Exception as e:
                self.events.put(("monitor_text", f"\n[FEIL] {e}\n"))
            finally:
                self.events.put(("monitor_done", None))
        threading.Thread(target=listen, daemon=True).start()

    def stop_monitor(self):
        if self.monitor_stop:
            self.monitor_stop.set()
            self.monitor_status.set("Kobler fra …")
            self.update_controls()

    def poll(self):
        for _ in range(300):
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self.append(self.log_text, value + "\n")
            elif kind == "progress":
                self.progress.set(value)
            elif kind == "status":
                self.status.set(value)
            elif kind == "catalog":
                self.releases = value
                self.release_combo.configure(values=[f'{e["name"]} — {e["version"]} ({e["chip"]}) [{e["tag"]}]' for e in value])
                if value:
                    self.release_combo.current(0)
                    self.select_release()
                else:
                    self.release_info.set("Katalogen har ingen aktiverte firmwareversjoner.")
                self.status.set(f"Katalog lastet: {len(value)} versjoner")
                self.progress.set(100)
                self.busy = False
                self.update_controls()
            elif kind in ("done", "error"):
                self.busy = False
                self.update_controls()
                if kind == "error":
                    self.status.set("Operasjonen mislyktes")
                    self.append(self.log_text, "FEIL: " + value + "\n")
                    messagebox.showerror("Operasjonen mislyktes", value)
                else:
                    self.status.set("Fullført")
                    self.progress.set(100)
                    self.append(self.log_text, "Operasjonen fullført.\n")
            elif kind == "monitor_status":
                self.monitor_status.set(value)
            elif kind == "monitor_text":
                self.append(self.monitor_text, value)
            elif kind == "monitor_done":
                self.monitor_stop = None
                self.monitor_status.set("Frakoblet")
                self.update_controls()
        self.after(75, self.poll)

    def back_to_simple(self):
        if not self.busy and not self.monitor_stop:
            self.return_to_simple = True
            self.destroy()

    def close(self):
        if self.busy:
            messagebox.showinfo("Operasjon pågår", "Vent til operasjonen er ferdig før du avslutter.")
            return
        if self.monitor_stop:
            self.stop_monitor()
            self.after(200, self.close)
            return
        self.destroy()

if __name__ == "__main__":
    App().mainloop()
