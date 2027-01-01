"""Spanish Tk desktop editor. Only the explicit Record command opens input."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import audio, playback, staff
from .export import write_midi, write_xml
from .score import (GRIDS, METERS, Settings, Span, above_noise, collision_notice, edit, name,
                    parse_pitch, quantize)


class Editor:
    def __init__(self, root, settings):
        self.root = root
        root.title("Aeon Pitch")
        root.minsize(880, 660)
        root.geometry("980x710")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.settings = settings
        self.events = []
        self.history = deque(maxlen=50)
        self.recorder = audio.Recorder()
        self.recording = False
        self.player = None
        self.raw = ()
        self.threshold = None
        self.edited = False
        self.noise = tk.StringVar(value="Sin filtro")
        self.level = tk.StringVar(value="RMS y pico · dBFS")
        self.duration = tk.StringVar(value="0,0 / 60 s")
        self.details = tk.StringVar(value="Sin filtro de ruido · mide el ambiente antes de tararear.")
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
        meters = ttk.Frame(body)
        meters.pack(fill="x", pady=(0, 4))
        self.volume = ttk.Progressbar(meters, length=150, maximum=72)
        self.volume.pack(side="left")
        ttk.Label(meters, textvariable=self.level).pack(side="left", padx=8)
        ttk.Label(meters, textvariable=self.duration).pack(side="right", padx=6)
        self.buffer = ttk.Progressbar(meters, length=150, maximum=audio.MAX_SECONDS)
        self.buffer.pack(side="right")
        ttk.Label(body, textvariable=self.details, foreground=staff.INK, wraplength=810).pack(anchor="w")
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
        self.listen = self.button(exports, "Oír nota", lambda: self.play(True))
        self.play_all = self.button(exports, "Reproducir todo", self.play)
        self.halt = ttk.Button(exports, text="Detener", state="disabled", command=self.stop_play)
        self.halt.pack(side="left", padx=3)
        review = ttk.Frame(body)
        review.pack(fill="x", pady=(8, 0))
        ttk.Label(review, text="Umbral RMS (dBFS)").pack(side="left")
        self.threshold_box = ttk.Combobox(
            review, textvariable=self.noise, width=10, state="readonly",
            values=("Sin filtro", *range(-75, -9, 5)))
        self.threshold_box.pack(side="left", padx=5)
        self.threshold_box.bind("<<ComboboxSelected>>", self.filter_take)
        self.controls.append(self.threshold_box)
        self.restore = self.button(review, "Toma original", self.reset_take)
        self.finer = self.button(review, "Ver en 1/16", self.fine_grid)
        self.notice = ttk.Label(review, foreground="#8a4600", wraplength=430)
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
        self.stop.state(["!disabled" if self.recording else "disabled"])
        self.halt.state(["!disabled" if self.player else "disabled"])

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
        self.recording = True
        self.lock(True)
        self.buffer.configure(value=0)
        self.volume.configure(value=0)
        self.duration.set("0,0 / 60 s")
        self.level.set("Esperando muestras…")
        self.status.set("● Grabando · pulsa Parar o espera al límite de 60 s.")
        self.details.set("Observa el RMS del ambiente para elegir un umbral por encima del ruido.")
        self.timer = self.root.after(60, self.watch)

    def watch(self):
        try:
            level = self.recorder.read()
            self.volume.configure(value=level.bar)
            self.buffer.configure(value=level.seconds)
            self.level.set(f"{level.signal} · RMS {level.rms:.1f} · pico {level.peak:.1f} dBFS")
            self.duration.set(f"{level.seconds:.1f} / 60 s · {level.frames:,} muestras")
            if self.recorder.stream.active:
                self.timer = self.root.after(60, self.watch)
            else:
                self.finish()
        except Exception as exc:
            self.recording = False
            self.recorder.close()
            self.failed(exc)

    def finish(self):
        self.root.after_cancel(self.timer)
        self.recording = False
        self.volume.configure(value=0)
        self.level.set("Finalizando captura…")

        recorder = self.recorder

        def finalize(*, timing):
            data, rate = recorder.stop()
            timing.frames = (len(data), rate)
            return audio.transcribe_capture(data, rate, timing=timing)

        self.analyze(finalize, capture=True)

    def open_audio(self):
        path = filedialog.askopenfilename(filetypes=[("Audio", "*.wav *.flac")])
        if path and self.confirm():
            self.analyze(audio.transcribe, path)

    def analyze(self, fn, *args, capture=False):
        timing = audio.Timings()
        if capture:
            timing.phase = "Captura"
        else:
            self.buffer.configure(value=0)
            self.duration.set("Archivo local")
        self.lock(True)
        self.details.set("Tiempo transcurrido · procesamiento local")
        future = self.worker.submit(fn, *args, timing=timing)

        def poll():
            if timing.frames:
                frames, rate = timing.frames
                self.buffer.configure(value=frames/rate)
                self.duration.set(f"{frames/rate:.1f} / 60 s · {frames:,} muestras")
                self.level.set("Micrófono apagado")
            if not future.done():
                self.status.set(f"{timing.phase}… {timing.elapsed():.1f} s")
                self.root.after(60, poll)
                return
            try:
                events = future.result()
                if not events:
                    raise ValueError("No se detectaron notas. Prueba con una voz más clara.")
                timing.advance("Partitura")
                self.raw = tuple(events)
                self.edited = False
                self.events = above_noise(self.raw, self.threshold)
                self.history.clear()
                self.dirty = True
                self.refresh()
                timing.advance("Listo")
                self.details.set(timing.summary())
                self.status.set(f"Notas visibles: {len(self.notes)} · selecciona una para oírla o corregirla." if self.notes
                                else "Todas las detecciones están bajo el umbral. Prueba Sin filtro.")
                self.lock(False)
            except Exception as exc:
                self.failed(exc)

        poll()

    def failed(self, exc):
        self.level.set("Micrófono apagado")
        self.details.set("")
        self.volume.configure(value=0)
        self.lock(False)
        self.status.set("Operación interrumpida. El micrófono está apagado.")
        messagebox.showerror("Aeon Pitch", str(exc))

    def refresh(self):
        self.notes = quantize(self.events, self.settings)
        self.sync_undo()
        message = collision_notice(self.events, self.notes, self.settings)
        if message:
            message += " Solo se oyen y exportan las notas visibles."
        if self.threshold is not None:
            quiet = len(self.raw) - len(above_noise(self.raw, self.threshold))
            message = f"Bajo el umbral en la toma: {quiet}. {message}"
        self.notice.configure(text=message)
        self.listing.heading("id", text=f"Nº ({len(self.notes)})")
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

    def fine_grid(self):
        self.grid.set("16")
        self.regrid()

    def reset_take(self):
        if not self.raw:
            self.status.set("Primero graba o importa una toma.")
            return
        self.noise.set("Sin filtro")
        self.filter_take(reset=True)

    def filter_take(self, event=None, *, reset=False):
        value = self.noise.get()
        threshold = None if value == "Sin filtro" else int(value)
        if threshold == self.threshold and not reset:
            return
        if not self.raw:
            self.threshold = threshold
            self.status.set("Se aplicará a la próxima toma. No cambia la sensibilidad del micrófono.")
            return
        if self.edited and not messagebox.askyesno(
                "Revisar toma", "Se recalculará desde las detecciones originales y se sustituirán "
                "las ediciones actuales. Puedes usar Deshacer. ¿Continuar?", default=messagebox.NO):
            self.show_threshold()
            return
        self.remember()
        self.threshold = threshold
        self.edited = False
        self.events = above_noise(self.raw, threshold)
        self.dirty = True
        self.refresh()
        self.status.set(f"{len(self.events)} de {len(self.raw)} detecciones sobre el umbral. "
                        "Sin filtro recupera también las débiles.")

    def remember(self):
        self.history.append((self.events, self.threshold, self.edited))

    def show_threshold(self):
        self.noise.set("Sin filtro" if self.threshold is None else str(self.threshold))

    def play(self, single=False):
        ids = self.listing.selection()
        if not self.notes or (single and not ids):
            self.status.set("Selecciona una nota." if single else "No hay notas visibles.")
            return
        selected = int(ids[0]) if single else None
        player = self.player = playback.Player()
        self.lock(True)
        self.status.set(f"Reproducción local · {self.settings.bpm} BPM")
        future = self.worker.submit(player.run, tuple(self.notes), self.settings, selected)

        def poll():
            if not future.done():
                self.root.after(40, poll)
                return
            self.player = None
            self.lock(False)
            try:
                future.result()
                self.status.set("Reproducción detenida." if player.cancel.is_set()
                                else "Reproducción terminada.")
            except Exception as exc:
                self.status.set("No se pudo reproducir. Revisa la salida de audio.")
                messagebox.showerror("Salida de audio", str(exc))

        poll()

    def stop_play(self):
        if self.player:
            self.player.stop()
            self.halt.state(["disabled"])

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
        self.remember()
        self.edited = True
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
        self.events, self.threshold, self.edited = self.history.pop()
        self.show_threshold()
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
        if self.player:
            self.stop_play()
            self.root.after(80, self.close)
            return
        if self.recording:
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
