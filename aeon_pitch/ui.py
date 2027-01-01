"""Spanish Tk desktop editor. Only the explicit Record command opens input."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import audio, staff
from .export import write_midi, write_xml
from .score import (GRIDS, METERS, Settings, Span, collision_notice, edit, name,
                    parse_pitch, quantize)


class Editor:
    def __init__(self, root, settings):
        self.root = root
        root.title("Aeon Pitch")
        root.minsize(800, 600)
        root.geometry("940x680")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.settings = settings
        self.events = []
        self.history = deque(maxlen=50)
        self.recorder = audio.Recorder()
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.controls = []
        self.busy = False
        self.dirty = False
        self.status = tk.StringVar(value="Importa audio o pulsa Grabar. El micrófono está apagado.")
        self.bpm = tk.StringVar(value=str(settings.bpm))
        self.meter = tk.StringVar(value=settings.meter)
        self.grid = tk.StringVar(value=str(settings.grid))
        self.pitch = tk.StringVar(value="C4")
        self.start = tk.StringVar(value="0")
        self.length = tk.StringVar(value="2")

        body = ttk.Frame(root, padding=16)
        body.pack(fill="both", expand=True)
        header = ttk.Frame(body)
        header.pack(fill="x")
        ttk.Label(header, text="Aeon Pitch", foreground=staff.INK,
                  font=("Segoe UI", 20, "bold")).pack(side="left")
        ttk.Label(header, text="UNA VOZ    /    AUDIO LOCAL", foreground=staff.TEAL).pack(side="right")
        capture = ttk.Frame(body)
        capture.pack(fill="x", pady=(12, 5))
        self.record = self.button(capture, "Grabar", self.begin)
        self.stop = ttk.Button(capture, text="Parar", command=self.finish, state="disabled")
        self.stop.pack(side="left", padx=3)
        self.load = self.button(capture, "Importar WAV / FLAC", self.open_audio)
        for label, var, options in (("BPM", self.bpm, None), ("Compás", self.meter, METERS),
                                    ("Rejilla 1/", self.grid, GRIDS)):
            self.field(capture, label, var, options)
        self.apply = self.button(capture, "Ajustar", self.regrid)
        ttk.Label(body, textvariable=self.status, foreground=staff.TEAL).pack(anchor="w", pady=4)
        self.canvas = tk.Canvas(body, height=195, background=staff.PAPER, highlightthickness=0)
        self.canvas.pack(fill="x")
        bar = ttk.Scrollbar(body, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=bar.set)
        bar.pack(fill="x")

        section = ttk.Frame(body)
        section.pack(fill="both", expand=True, pady=12)
        self.listing = ttk.Treeview(section, columns=("id", "pitch", "start", "length"),
                                    show="headings", selectmode="browse", height=5)
        for key, title in zip(self.listing["columns"], ("Nº", "Nota", "Inicio", "Duración")):
            self.listing.column(key, width=76, anchor="center")
            self.listing.heading(key, text=title)
        self.listing.pack(side="left", fill="both", expand=True)
        self.listing.bind("<<TreeviewSelect>>", self.on_select)
        scroll = ttk.Scrollbar(section, command=self.listing.yview)
        scroll.pack(side="left", fill="y")
        self.listing.configure(yscrollcommand=scroll.set)
        panel = ttk.Frame(section, padding=(14, 0))
        panel.pack(side="left", fill="y")
        self.units = ttk.Label(panel, foreground=staff.TEAL)
        self.units.pack(anchor="w", pady=5)
        inputs = ttk.Frame(panel)
        inputs.pack(anchor="w", pady=5)
        for title, var in (("Nota", self.pitch), ("Inicio", self.start), ("Duración", self.length)):
            self.field(inputs, title, var)
        actions = ttk.Frame(panel)
        actions.pack(anchor="w", pady=6)
        self.replace = self.button(actions, "Corregir", lambda: self.change("replace"))
        self.add = self.button(actions, "Añadir", lambda: self.change("add"))
        self.remove = self.button(actions, "Silenciar", lambda: self.change("remove"))
        ttk.Label(panel, text="Usa C4, F#4 o MIDI. Los huecos son silencios.").pack(anchor="w")
        exports = ttk.Frame(body)
        exports.pack(fill="x")
        self.midi = self.button(exports, "Exportar MIDI", lambda: self.save(".mid", write_midi))
        self.xml = self.button(exports, "Exportar MusicXML",
                               lambda: self.save(".musicxml", write_xml))
        self.undo_button = self.button(exports, "Deshacer", self.undo)
        self.notice = ttk.Label(exports, foreground="#8a4600", wraplength=425)
        self.notice.pack(side="left", padx=6)
        self.refresh()

    def field(self, row, title, var, options=None):
        ttk.Label(row, text=title).pack(side="left", padx=(8, 3))
        if options:
            widget = ttk.Combobox(row, values=options, textvariable=var, width=5, state="readonly")
        else:
            widget = ttk.Entry(row, textvariable=var, width=6)
        widget.pack(side="left", padx=(0, 4))
        self.controls.append(widget)

    def button(self, row, text, command):
        button = ttk.Button(row, text=text, command=command)
        button.pack(side="left", padx=3)
        self.controls.append(button)
        return button

    def lock(self, busy):
        self.busy = busy
        for widget in self.controls:
            widget.state(["disabled" if busy else "!disabled"])
        self.sync_undo()
        self.stop.state(["!disabled" if self.recorder.stream is not None else "disabled"])

    def confirm(self):
        return not self.dirty or messagebox.askyesno("Aeon Pitch", "¿Descartar la partitura actual?")

    def begin(self):
        if not self.confirm():
            return
        try:
            self.recorder.start()
        except Exception as exc:
            messagebox.showerror(
                "Micrófono",
                "No se pudo iniciar la grabación. Revisa la entrada predeterminada y los "
                "permisos de micrófono de Windows. Puedes importar WAV o FLAC.\n\n"
                + str(exc))
            return
        self.lock(True)
        self.status.set("● Grabando · pulsa Parar antes de 60 s o se detendrá automáticamente.")
        self.timer = self.root.after(100, self.watch)

    def watch(self):
        if self.recorder.stream.active:
            self.timer = self.root.after(100, self.watch)
        else:
            self.finish()

    def finish(self):
        self.root.after_cancel(self.timer)
        try:
            data, rate = self.recorder.stop()
            self.analyze(audio.transcribe_capture, data, rate)
        except Exception as exc:
            self.failed(exc)

    def open_audio(self):
        path = filedialog.askopenfilename(filetypes=[("Audio", "*.wav *.flac")])
        if path and self.confirm():
            self.analyze(audio.transcribe, path)

    def analyze(self, fn, *args):
        self.lock(True)
        self.status.set("Analizando en este equipo… El micrófono está apagado.")
        future = self.worker.submit(fn, *args)

        def poll():
            if not future.done():
                self.root.after(80, poll)
                return
            try:
                events = future.result()
                if not events:
                    raise ValueError("No se detectaron notas. Prueba con una voz más clara.")
                self.events = events
                self.history.clear()
                self.dirty = True
                self.refresh()
                self.status.set(f"{len(self.notes)} notas · selecciona una para corregirla.")
                self.lock(False)
            except Exception as exc:
                self.failed(exc)

        poll()

    def failed(self, exc):
        self.lock(False)
        self.status.set("Operación interrumpida. El micrófono está apagado.")
        messagebox.showerror("Aeon Pitch", str(exc))

    def refresh(self):
        self.notes = quantize(self.events, self.settings)
        self.sync_undo()
        self.notice.configure(text=collision_notice(self.events, self.notes, self.settings))
        self.listing.delete(*self.listing.get_children())
        step = self.settings.step
        self.units.configure(text=f"Inicio desde 0 y duración en pasos de 1/{self.settings.grid}")
        for i, n in enumerate(self.notes):
            self.listing.insert("", "end", iid=str(i), values=(
                i+1, name(n.pitch), n.start//step, (n.end-n.start)//step))
        staff.draw(self.canvas, self.notes, self.settings, self.select)

    def select(self, index):
        self.listing.selection_set(str(index))
        self.listing.see(str(index))

    def on_select(self, _):
        ids = self.listing.selection()
        if ids:
            i = int(ids[0])
            n = self.notes[i]
            self.pitch.set(name(n.pitch))
            self.start.set(str(n.start // self.settings.step))
            self.length.set(str((n.end - n.start) // self.settings.step))
            staff.draw(self.canvas, self.notes, self.settings, self.select, i)

    def regrid(self):
        try:
            config = Settings(int(self.bpm.get()), self.meter.get(), int(self.grid.get()))
        except ValueError:
            messagebox.showerror("Tempo", "Usa un tempo entero de 30 a 240 BPM.")
            return
        self.settings = config
        self.refresh()
        self.status.set(f"{config.bpm} BPM · {config.meter} · 1/{config.grid} · {len(self.notes)} notas")

    def change(self, action):
        ids = self.listing.selection()
        if action != "add" and not ids:
            self.status.set("Selecciona la nota que deseas modificar.")
            return
        try:
            replacement = None
            if action != "remove":
                start = int(self.start.get()) * self.settings.step
                end = start + int(self.length.get()) * self.settings.step
                replacement = Span(start, end, parse_pitch(self.pitch.get()))
            index = None if action == "add" else int(ids[0])
            changed = edit(self.notes, self.settings, index, replacement)
        except (ValueError, OverflowError) as exc:
            messagebox.showerror("Edición", str(exc))
            return
        notice = collision_notice(self.events, self.notes, self.settings)
        if notice and not messagebox.askyesno(
                "Coincidencia de ataques",
                f"{notice}\nLa edición conservará solo las notas visibles. "
                "Puedes usar Deshacer para recuperar la toma anterior. ¿Continuar?",
                default=messagebox.NO):
            return
        # Edits replace the list and Event is immutable, so snapshots need no deep copy.
        self.history.append(self.events)
        self.events = changed
        self.dirty = True
        self.refresh()
        self.status.set("Edición aplicada. Exporta la partitura para conservarla.")
        if replacement:
            self.select(self.notes.index(replacement))

    def sync_undo(self):
        self.undo_button.state(["!disabled" if self.history and not self.busy else "disabled"])

    def undo(self):
        if self.busy or not self.history:
            return
        self.events = self.history.pop()
        self.dirty = True
        self.refresh()
        self.status.set("Edición deshecha. Se mantiene la rejilla actual.")

    def save(self, extension, writer):
        if not self.notes:
            self.status.set("Añade al menos una nota para exportar.")
            return
        path = filedialog.asksaveasfilename(defaultextension=extension,
                                            filetypes=[("Partitura", "*"+extension)])
        if path:
            try:
                writer(path, self.notes, self.settings)
                self.status.set(f"Se exportó la partitura en formato {extension}.")
            except Exception as exc:
                messagebox.showerror("Exportación", str(exc))

    def close(self):
        if self.recorder.stream is not None:
            self.recorder.close()
        elif self.busy:
            self.status.set("Espera a que termine el análisis para cerrar.")
            return
        elif not self.confirm():
            return
        self.worker.shutdown(wait=False)
        self.root.destroy()


def run(settings):
    root = tk.Tk()
    Editor(root, settings)
    root.mainloop()
