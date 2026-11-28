#!/usr/bin/python3
"""UBUNDROID — Ubuntu desktop frontend for Android phones."""
from datetime import datetime, date
import calendar
import math
import tempfile
import json
import os
import ipaddress
import posixpath
import queue
import re
import shlex
import shutil
import subprocess
import threading
import time
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import tkinter.font as tkfont
from PIL import Image, ImageOps, ImageTk
try:  # Facoltativo: con python3-pillow-heif anche le foto HEIC/HEIF hanno l'anteprima.
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIF_SUPPORTED = True
except Exception:
    HEIF_SUPPORTED = False

VERSION = '1.0.0'

FILE_CATEGORIES = {
    'Immagini': {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif', '.heic', '.heif', '.avif', '.tif', '.tiff', '.svg', '.dng', '.raw'},
    'Musica': {'.mp3', '.m4a', '.aac', '.ogg', '.opus', '.wav', '.flac', '.wma', '.mid', '.midi', '.amr', '.aiff'},
    'Video': {'.mp4', '.mkv', '.webm', '.mov', '.avi', '.3gp', '.m4v', '.mpeg', '.mpg', '.ts'},
    'Documenti': {'.pdf', '.txt', '.doc', '.docx', '.odt', '.xls', '.xlsx', '.ods', '.ppt', '.pptx', '.odp', '.csv', '.rtf', '.epub', '.md'},
    'Archivi': {'.zip', '.rar', '.7z', '.tar', '.gz', '.bz2', '.xz'},
    'Applicazioni APK': {'.apk', '.apks', '.xapk', '.aab'},
}

def file_category(name):
    extension = posixpath.splitext(name)[1].lower()
    return next((category for category, extensions in FILE_CATEGORIES.items() if extension in extensions), 'Altri file')

MONTH_NAMES = ('Gennaio', 'Febbraio', 'Marzo', 'Aprile', 'Maggio', 'Giugno', 'Luglio', 'Agosto', 'Settembre', 'Ottobre', 'Novembre', 'Dicembre')

def shifted_month(year, month, offset):
    index = min(max((year - 1) * 12 + month - 1 + offset, 0), 9999 * 12 - 1)
    return index // 12 + 1, index % 12 + 1

def show_date_picker(parent, variable, on_change):
    try:
        chosen, _ = parse_date_range(variable.get(), '')
    except ValueError:
        chosen = None
    chosen = chosen or date.today()
    popup = tk.Toplevel(parent)
    popup.title('Scegli data di modifica')
    popup.transient(parent.winfo_toplevel())
    popup.resizable(False, False)
    box = ttk.Frame(popup, padding=12)
    box.pack(fill='both', expand=True)
    navigation = ttk.Frame(box)
    navigation.pack(fill='x')
    heading = tk.StringVar()
    days = ttk.Frame(box)
    days.pack(fill='both', expand=True, pady=8)
    view = {'year': chosen.year, 'month': chosen.month}
    def choose(value):
        variable.set(value.strftime('%d/%m/%Y') if value else '')
        on_change()
        popup.destroy()
    def draw():
        for child in days.winfo_children():
            child.destroy()
        year, month = view['year'], view['month']
        heading.set(f'{MONTH_NAMES[month - 1]} {year}')
        for col, label in enumerate(('Lu', 'Ma', 'Me', 'Gi', 'Ve', 'Sa', 'Do')):
            ttk.Label(days, text=label, anchor='center').grid(row=0, column=col, padx=2, pady=3)
        for row, week in enumerate(calendar.Calendar(firstweekday=0).monthdayscalendar(year, month), 1):
            for col, number in enumerate(week):
                if number:
                    value = date(year, month, number)
                    ttk.Button(days, text=str(number), width=3, style='Accent.TButton' if value == chosen else 'Filter.TButton', command=lambda value=value: choose(value)).grid(row=row, column=col, padx=2, pady=2)
    def move(offset):
        view['year'], view['month'] = shifted_month(view['year'], view['month'], offset)
        draw()
    for label, offset in (('«', -12), ('‹', -1)):
        ttk.Button(navigation, text=label, width=3, style='Filter.TButton', command=lambda offset=offset: move(offset)).pack(side='left')
    ttk.Label(navigation, textvariable=heading, width=20, anchor='center').pack(side='left', expand=True)
    for label, offset in (('›', 1), ('»', 12)):
        ttk.Button(navigation, text=label, width=3, style='Filter.TButton', command=lambda offset=offset: move(offset)).pack(side='left')
    actions = ttk.Frame(box)
    actions.pack(fill='x')
    for label, command in (('Oggi', lambda: choose(date.today())), ('Senza limite', lambda: choose(None)), ('Annulla', popup.destroy)):
        ttk.Button(actions, text=label, style='Filter.TButton', command=command).pack(side='left', padx=3)
    popup.bind('<Escape>', lambda _: popup.destroy())
    draw()
    popup.update_idletasks()
    x, y = parent.winfo_rootx(), parent.winfo_rooty() + parent.winfo_height()
    x = min(x, max(0, popup.winfo_screenwidth() - popup.winfo_reqwidth()))
    y = min(y, max(0, popup.winfo_screenheight() - popup.winfo_reqheight()))
    popup.geometry(f'+{max(0, x)}+{max(0, y)}')
    popup.focus_set()
    return popup

def parse_date_range(start='', end=''):
    def parse(value):
        value = value.strip()
        if not value:
            return None
        for fmt in ('%d/%m/%Y', '%Y-%m-%d'):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                pass
        raise ValueError('Data non valida: usa GG/MM/AAAA, per esempio 01/10/2026.')
    first, last = parse(start), parse(end)
    if first and last and first > last:
        raise ValueError('La data Dal deve precedere o coincidere con la data Al.')
    return first, last

def filter_file_entries(entries, category='Tutti', query='', extensions='', hidden=False, keep_folders=True, descending=False, mtimes=None, start='', end='', order=''):
    """Filter a cached directory; folders remain navigable unless explicitly excluded."""
    wanted = {'.' + part.lstrip('*.').casefold() for part in re.split(r'[,;\s]+', extensions.strip()) if part.lstrip('*.')}
    first, last = parse_date_range(start, end)
    mtimes = mtimes or {}
    query = query.strip().casefold()
    result = []
    for kind, name in entries:
        if not hidden and name.startswith('.'):
            continue
        if kind == 'd' and keep_folders:
            result.append((kind, name))
            continue
        if kind == 'd':
            continue
        if category != 'Tutti' and file_category(name) != category:
            continue
        if query and query not in name.casefold():
            continue
        if wanted and posixpath.splitext(name)[1].casefold() not in wanted:
            continue
        if first or last:
            timestamp = mtimes.get(name)
            if timestamp is None:
                continue
            day = datetime.fromtimestamp(timestamp).date()
            if first and day < first or last and day > last:
                continue
        result.append((kind, name))
    folders = sorted((e for e in result if e[0] == 'd'), key=lambda e: (e[1].casefold(), e[1]), reverse=descending)
    files = sorted((e for e in result if e[0] != 'd'), key=lambda e: (e[1].casefold(), e[1]), reverse=descending)
    if order in ('Più recenti', 'Più vecchi', 'Più recente', 'Meno recente'):
        dated = [e for e in files if e[1] in mtimes]
        unknown = [e for e in files if e[1] not in mtimes]
        dated.sort(key=lambda e: (mtimes[e[1]], e[1].casefold()), reverse=order in ('Più recenti', 'Più recente'))
        files = dated + unknown
    return folders + files

PREVIEW_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif', '.tif', '.tiff', '.ico', '.ppm', '.pgm', '.pbm'}
if HEIF_SUPPORTED:
    PREVIEW_EXTENSIONS |= {'.heic', '.heif'}

def read_phone_image(serial, path):
    path = remote_path(path)
    size = run(['adb', '-s', serial, 'shell', shlex.join(['stat', '-c', '%s', path])], timeout=10)
    if not size.isdigit() or int(size) > 40 * 1024 * 1024:
        raise RuntimeError('Immagine superiore a 40 MB o dimensione non leggibile.')
    with tempfile.TemporaryDirectory(prefix='ubundroid-gallery-') as directory:
        local = os.path.join(directory, 'image')
        run(['adb', '-s', serial, 'pull', path, local], timeout=60)
        return load_preview(local)

def file_gallery_paths(entries, folder):
    """All regular files, preserving the visible list's order and filters."""
    return [posixpath.join(folder, name) for kind, name in entries if kind == 'f']

def read_phone_file_preview(serial, path):
    if posixpath.splitext(path)[1].lower() in PREVIEW_EXTENSIONS:
        return read_phone_image(serial, path)
    return None

def delete_phone_file(serial, path):
    path = remote_path(path)
    if path == '/sdcard':
        raise ValueError('Seleziona un file, non la memoria interna.')
    quoted = shlex.quote(path)
    # Never recurse: if the item became a directory, rm must fail safely.
    command = f'if test -f {quoted}; then rm {quoted}; else echo "File assente o non regolare" >&2; exit 1; fi'
    run(['adb', '-s', serial, 'shell', command], timeout=30)
    return path

OPENED_COPIES = set()

def opened_cache_root():
    return os.path.join(os.environ.get('XDG_CACHE_HOME', os.path.expanduser('~/.cache')), 'ubundroid', 'opened')

def clean_opened_cache(older_than=None):
    """Remove PC copies made to open or play phone files.

    Without older_than only this session's copies are removed; otherwise every copy
    older than that many seconds, which also clears leftovers of a crashed session."""
    root = opened_cache_root()
    try:
        names = os.listdir(root)
    except OSError:
        return 0
    removed = 0
    now = datetime.now().timestamp()
    for name in names:
        directory = os.path.join(root, name)
        if os.path.islink(directory) or not os.path.isdir(directory):
            continue
        if older_than is None and directory not in OPENED_COPIES:
            continue
        try:
            if older_than is not None and now - os.path.getmtime(directory) < older_than:
                continue
        except OSError:
            continue
        shutil.rmtree(directory, ignore_errors=True)
        OPENED_COPIES.discard(directory)
        removed += 1
    return removed

def cache_phone_file(serial, path, cancel=None, progress=None):
    path = remote_path(path)
    name = posixpath.basename(path)
    if path == '/sdcard':
        raise ValueError('Seleziona un file.')
    size = run(['adb', '-s', serial, 'shell', shlex.join(['stat', '-c', '%s', path])], timeout=10)
    if not size.isdigit():
        raise RuntimeError('Dimensione del file non leggibile.')
    cache = opened_cache_root()
    os.makedirs(cache, mode=0o700, exist_ok=True)
    if int(size) + 10 * 1024 * 1024 > shutil.disk_usage(cache).free:
        raise RuntimeError('Spazio insufficiente sul PC per aprire una copia di questo file.')
    directory = tempfile.mkdtemp(prefix='file-', dir=cache)
    OPENED_COPIES.add(directory)
    local = os.path.join(directory, name)
    try:
        if cancel is None:
            run(['adb', '-s', serial, 'pull', path, local], timeout=3600)
        else:
            tick = (lambda: progress(progress_text('Copia sul PC', 1, 1, name, local_size(local), int(size)))) if progress else None
            run_cancellable(['adb', '-s', serial, 'pull', path, local], cancel, on_tick=tick)
    except Exception:
        shutil.rmtree(directory, ignore_errors=True)
        OPENED_COPIES.discard(directory)
        raise
    os.chmod(local, 0o600)
    return local

def open_phone_file(serial, path, cancel=None, progress=None):
    if not shutil.which('xdg-open'):
        raise RuntimeError('Manca xdg-open: installa il pacchetto xdg-utils.')
    local = cache_phone_file(serial, path, cancel, progress)
    try:
        process = subprocess.Popen(['xdg-open', local], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            code = process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            code = 0 # Some desktop applications keep xdg-open attached while viewing.
        if code:
            raise RuntimeError('Ubuntu non ha aperto il file. Installa un’applicazione per questo formato. Copia disponibile in: ' + local)
    except Exception:
        # Keep any complete copy available, including when no associated application exists.
        if not os.path.exists(local):
            shutil.rmtree(os.path.dirname(local), ignore_errors=True)
        raise
    return local

def media_kind(path):
    return file_category(path) in ('Video', 'Musica')

def clock_text(seconds):
    seconds = max(0, int(seconds or 0))
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours}:{minutes:02d}:{seconds:02d}' if hours else f'{minutes:02d}:{seconds:02d}'

class GStreamerPlayer:
    """Tk X11/XWayland video surface; all calls originate on the Tk thread."""
    def __init__(self, window_id):
        try:
            import gi
            gi.require_version('Gst', '1.0')
            gi.require_version('GstVideo', '1.0')
            from gi.repository import Gst, GstVideo
        except (ImportError, ValueError) as exc:
            raise RuntimeError('Riproduttore non disponibile. Reinstalla il pacchetto UBUNDROID con apt per installare GStreamer.') from exc
        Gst.init(None)
        self.Gst = Gst
        self.pipeline = Gst.ElementFactory.make('playbin', None)
        sink = Gst.ElementFactory.make('ximagesink', None)
        if self.pipeline is None or sink is None:
            raise RuntimeError('Manca il modulo video GStreamer ximagesink. Installa gstreamer1.0-x.')
        sink.set_property('force-aspect-ratio', True)
        self.pipeline.set_property('video-sink', sink)
        GstVideo.VideoOverlay.set_window_handle(sink, int(window_id))
        self.bus = self.pipeline.get_bus()
        self.paused = False
        self.ended = False

    def play(self, filename):
        self.pipeline.set_property('uri', __import__('pathlib').Path(filename).resolve().as_uri())
        if self.pipeline.set_state(self.Gst.State.PLAYING) == self.Gst.StateChangeReturn.FAILURE:
            self.close()
            raise RuntimeError('Impossibile avviare il file. Il formato potrebbe non essere supportato dai codec installati.')
        self.paused = self.ended = False

    def toggle(self):
        if self.ended:
            self.seek(0)
            self.ended = False
            self.paused = True
        self.paused = not self.paused
        self.pipeline.set_state(self.Gst.State.PAUSED if self.paused else self.Gst.State.PLAYING)

    def volume(self, value):
        self.pipeline.set_property('volume', max(0, min(1, float(value))))

    def seek(self, seconds):
        return self.pipeline.seek_simple(self.Gst.Format.TIME, self.Gst.SeekFlags.FLUSH | self.Gst.SeekFlags.KEY_UNIT,
                                         int(max(0, seconds) * self.Gst.SECOND))

    def status(self):
        message = self.bus.timed_pop_filtered(0, self.Gst.MessageType.ERROR | self.Gst.MessageType.EOS)
        if message is not None:
            if message.type == self.Gst.MessageType.ERROR:
                error, _ = message.parse_error()
                self.close()
                raise RuntimeError(str(error.message))
            self.ended = self.paused = True
            self.pipeline.set_state(self.Gst.State.PAUSED)
        ok_pos, position = self.pipeline.query_position(self.Gst.Format.TIME)
        ok_duration, duration = self.pipeline.query_duration(self.Gst.Format.TIME)
        return (position / self.Gst.SECOND if ok_pos and position >= 0 else 0,
                duration / self.Gst.SECOND if ok_duration and duration > 0 else 0, self.paused, self.ended)

    def close(self):
        self.pipeline.set_state(self.Gst.State.NULL)

class ImageGallery:
    """Navigation snapshot; a failed image remains navigable so it can be skipped."""
    def __init__(self, paths, current):
        self.paths = tuple(dict.fromkeys(paths))
        if current not in self.paths:
            self.paths = (current,) + self.paths
        self.index = self.paths.index(current)
        self.loading = False
        self.active = True

    @property
    def current(self):
        return self.paths[self.index] if self.paths else ''

    def available(self, direction):
        return self.active and not self.loading and 0 <= self.index + direction < len(self.paths)

    def move(self, direction):
        if not self.available(direction):
            return None
        self.index += direction
        self.loading = True
        return self.current

    def remove_current(self):
        removed = self.current
        self.paths = tuple(path for path in self.paths if path != removed)
        self.index = min(self.index, max(0, len(self.paths) - 1))
        self.loading = False
        return removed

class ImageViewer:
    BACKGROUND = '#141820'
    SURFACE = '#232a35'
    TEXT = '#edf1f7'
    MUTED = '#adb8c8'

    def __init__(self, parent, image, title, paths=None, current_path=None, loader=None, opener=None, deleter=None, on_deleted=None, task_runner=None, can_operate=None, media_loader=None):
        self.popup = popup = tk.Toplevel(parent)
        popup.title('UBUNDROID ' + VERSION + ' • Visualizzatore file')
        width = min(1180, max(640, popup.winfo_screenwidth() - 80))
        height = min(840, max(520, popup.winfo_screenheight() - 100))
        popup.geometry(f'{width}x{height}')
        popup.minsize(640, 520)
        popup.configure(background=self.BACKGROUND)
        self.gallery = ImageGallery(paths or [current_path or title], current_path or title)
        self.loader = loader
        self.source = image.copy() if image is not None else None
        self.cache = {self.gallery.current: self.source} if image is not None else {}
        self.opener, self.deleter, self.on_deleted = opener, deleter, on_deleted
        self.task_runner = task_runner
        self.can_operate = can_operate or (lambda: True)
        self.operations = queue.Queue()
        self.file_error = None
        self.operation = ''
        self.media_loader = media_loader
        self.player = None
        self.media_files = {}
        self.play_timer = self.slide_timer = None
        self.slideshow = False
        self.media_seek_dragging = False
        self.media_position = tk.DoubleVar(master=popup, value=0)
        self.media_volume = tk.DoubleVar(master=popup, value=80)
        self.media_clock = tk.StringVar(master=popup, value='00:00 / 00:00')
        self.results = queue.Queue()
        self.poll_timer = self.draw_timer = None
        self.fit_mode = True
        self.fullscreen = False
        self.dragging = False
        self.zoom = tk.DoubleVar(master=popup, value=100)
        self.caption = tk.StringVar(master=popup)
        self.counter = tk.StringVar(master=popup)
        self.details = tk.StringVar(master=popup)
        self.message = tk.StringVar(master=popup)
        self.zoom_text = tk.StringVar(master=popup)

        header = tk.Frame(popup, background='#35162e', padx=20, pady=14)
        header.pack(fill='x')
        brand = tk.Frame(header, background='#35162e')
        brand.pack(fill='x')
        tk.Label(brand, text='UBUNDROID', background='#35162e', foreground='white',
                 font=('Sans', 13, 'bold')).pack(side='left')
        tk.Label(brand, text=VERSION, background='#35162e', foreground='#d4b7ce',
                 font=('Sans', 9)).pack(side='left', padx=9)
        tk.Label(brand, text='VISUALIZZATORE FILE', background='#35162e', foreground='#d4b7ce',
                 font=('Sans', 9)).pack(side='right')
        self.title_label = tk.Label(header, textvariable=self.caption, background='#35162e', foreground='white',
                                   font=('Sans', 13, 'bold'), anchor='w', justify='left')
        self.title_label.pack(fill='x', pady=(10, 0))

        footer = tk.Frame(popup, background=self.SURFACE, padx=12, pady=8)
        footer.pack(side='bottom', fill='x')
        self.controls = footer
        navigation = tk.Frame(footer, background=self.SURFACE, pady=4)
        navigation.pack(fill='x')
        self.navigation = navigation
        self.previous = self.button(navigation, '← Precedente', lambda: self.navigate(-1))
        self.previous.pack(side='left')
        tk.Label(navigation, textvariable=self.counter, background=self.SURFACE, foreground=self.TEXT,
                 font=('Sans', 11, 'bold')).pack(side='left', padx=18)
        self.next = self.button(navigation, 'Successiva →', lambda: self.navigate(1))
        self.next.pack(side='left')
        self.play_button = self.button(navigation, 'Avvia presentazione', self.play_current)
        self.play_button.pack(side='left', padx=12)

        actions = tk.Frame(footer, background=self.SURFACE, pady=4)
        actions.pack(side='bottom', fill='x')
        self.open_button = self.button(actions, 'Apri con Ubuntu', self.open_external)
        self.open_button.pack(side='left')
        self.delete_button = self.button(actions, 'Elimina dal telefono…', self.delete_current)
        self.delete_button.configure(background='#813b4b', activebackground='#a4495e')
        self.delete_button.pack(side='left', padx=8)
        self.full_button = self.button(actions, 'Schermo intero · F11', self.toggle_fullscreen)
        self.full_button.pack(side='right')

        media_bar = self.media_bar = tk.Frame(footer, background=self.SURFACE, pady=4)
        self.stop_button = self.button(media_bar, 'Stop', self.stop_media)
        self.stop_button.pack(side='left')
        tk.Label(media_bar, textvariable=self.media_clock, background=self.SURFACE, foreground=self.TEXT,
                 font=('Sans', 9), width=19).pack(side='left', padx=8)
        self.seek_scale = ttk.Scale(media_bar, from_=0, to=1, variable=self.media_position)
        self.seek_scale.pack(side='left', fill='x', expand=True, padx=6)
        self.seek_scale.bind('<ButtonPress-1>', lambda _: setattr(self, 'media_seek_dragging', True))
        self.seek_scale.bind('<ButtonRelease-1>', self.seek_media)
        self.seek_scale.bind('<KeyRelease>', self.seek_media)
        tk.Label(media_bar, text='Volume', background=self.SURFACE, foreground=self.MUTED).pack(side='left', padx=6)
        self.volume_scale = ttk.Scale(media_bar, from_=0, to=100, variable=self.media_volume, command=self.change_volume, length=90)
        self.volume_scale.pack(side='left')
        # Media controls are shown only for audio and video.

        tk.Label(footer, textvariable=self.details, background=self.SURFACE, foreground=self.MUTED,
                 anchor='w', font=('Sans', 9)).pack(fill='x')
        bar = self.zoom_bar = tk.Frame(footer, background=self.SURFACE)
        bar.pack(fill='x', pady=(8, 0))
        self.fit_button = self.button(bar, 'Adatta', self.fit)
        self.fit_button.pack(side='left')
        self.actual_button = self.button(bar, '100% anteprima', lambda: self.set_zoom(100))
        self.actual_button.pack(side='left', padx=6)
        self.minus = self.button(bar, '−', lambda: self.set_zoom(self.zoom.get() / 1.25))
        self.minus.pack(side='left')
        self.scale = ttk.Scale(bar, from_=10, to=400, variable=self.zoom, command=self.manual_zoom)
        self.scale.pack(side='left', fill='x', expand=True, padx=8)
        self.plus = self.button(bar, '+', lambda: self.set_zoom(self.zoom.get() * 1.25))
        self.plus.pack(side='left')
        tk.Label(bar, textvariable=self.zoom_text, width=7, background=self.SURFACE, foreground=self.TEXT,
                 font=('Sans', 10, 'bold')).pack(side='left', padx=8)
        self.button(bar, 'Chiudi', self.close).pack(side='right')
        self.message_label = tk.Label(footer, textvariable=self.message, background=self.SURFACE, foreground=self.MUTED,
                                      anchor='w', font=('Sans', 9), justify='left', wraplength=700)
        self.message_label.pack(fill='x', pady=(9, 0))

        frame = self.content = tk.Frame(popup, background=self.BACKGROUND, padx=10, pady=10)
        frame.pack(fill='both', expand=True)
        self.canvas = canvas = tk.Canvas(frame, background=self.BACKGROUND, highlightthickness=0)
        canvas.grid(row=0, column=0, sticky='nsew')
        self.media_surface = tk.Frame(frame, background='black')
        self.horizontal = ttk.Scrollbar(frame, orient='horizontal', command=canvas.xview)
        self.vertical = ttk.Scrollbar(frame, orient='vertical', command=canvas.yview)
        canvas.configure(xscrollcommand=self.horizontal.set, yscrollcommand=self.vertical.set)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.horizontal.grid(row=1, column=0, sticky='ew')
        self.vertical.grid(row=0, column=1, sticky='ns')
        canvas.bind('<Configure>', self.schedule_draw)
        canvas.bind('<ButtonPress-1>', self.drag_start)
        canvas.bind('<B1-Motion>', self.drag_move)
        canvas.bind('<ButtonRelease-1>', self.drag_end)
        canvas.bind('<MouseWheel>', self.wheel)
        canvas.bind('<Button-4>', self.wheel)
        canvas.bind('<Button-5>', self.wheel)
        canvas.bind('<Double-Button-1>', lambda _: self.fit())
        popup.bind('<Left>', lambda _: self.navigate(-1))
        popup.bind('<Right>', lambda _: self.navigate(1))
        popup.bind('<Home>', lambda _: self.fit())
        popup.bind('<space>', lambda _: self.play_current())
        popup.bind('<Delete>', lambda _: self.delete_current())
        popup.bind('<Return>', lambda _: self.open_external())
        popup.bind('<plus>', lambda _: self.set_zoom(self.zoom.get() * 1.25))
        popup.bind('<minus>', lambda _: self.set_zoom(self.zoom.get() / 1.25))
        popup.bind('<F11>', lambda _: self.toggle_fullscreen())
        popup.bind('<Escape>', self.escape)
        popup.bind('<Destroy>', self.destroyed, add='+')
        popup.protocol('WM_DELETE_WINDOW', self.close)
        # Keep the controller reachable for the popup lifetime, independently of preview changes.
        popup.viewer = self
        self.update_labels()
        self.schedule_draw()
        self.poll_timer = popup.after(100, self.poll_results)
        canvas.focus_set()
        if self.source is None and self.loader and posixpath.splitext(self.gallery.current)[1].lower() in PREVIEW_EXTENSIONS:
            self.load_current()

    def button(self, parent, text, command):
        return tk.Button(parent, text=text, command=command, background='#354052', foreground=self.TEXT,
                         activebackground='#4b5970', activeforeground='white', disabledforeground='#748195',
                         relief='flat', borderwidth=0, padx=11, pady=7, cursor='hand2', font=('Sans', 10), takefocus=True)

    def update_labels(self, error=None):
        gallery = self.gallery
        self.caption.set(posixpath.basename(gallery.current) or 'Nessun file')
        self.counter.set(f'{gallery.index + 1 if gallery.paths else 0} / {len(gallery.paths)}')
        self.file_error = error
        idle = bool(gallery.current) and not gallery.loading
        self.open_button.configure(state='normal' if idle and self.opener else 'disabled')
        is_media = media_kind(gallery.current)
        is_image = posixpath.splitext(gallery.current)[1].lower() in PREVIEW_EXTENSIONS
        self.play_button.configure(text=('Pausa' if self.player and not self.player.paused else 'Riprendi' if self.player else 'Riproduci qui') if is_media else
                                   'Pausa presentazione' if self.slideshow else 'Avvia presentazione',
                                   state='normal' if idle and ((is_media and self.media_loader) or (is_image and self.source is not None)) else 'disabled')
        if is_media:
            self.media_bar.pack(fill='x', after=self.navigation)
            self.zoom_bar.pack_forget()
        else:
            self.media_bar.pack_forget()
            self.zoom_bar.pack(fill='x', pady=(8, 0), before=self.message_label)
        for control in (self.stop_button, self.seek_scale, self.volume_scale):
            control.configure(state='normal' if self.player else 'disabled')
        self.delete_button.configure(state='normal' if idle and self.deleter else 'disabled')
        self.previous.configure(state='normal' if gallery.available(-1) and self.loader else 'disabled')
        self.next.configure(state='normal' if gallery.available(1) and self.loader else 'disabled')
        available = self.source is not None and not gallery.loading
        for control in (self.fit_button, self.actual_button, self.minus, self.plus, self.scale):
            control.configure(state='normal' if available else 'disabled')
        self.details.set((self.operation or 'Caricamento dal telefono…') if gallery.loading else
                         f'Anteprima {self.source.width} × {self.source.height} px · risoluzione massima 1600 px' if self.source is not None else file_category(gallery.current) + ' · ' + (posixpath.splitext(gallery.current)[1].upper().lstrip('.') or 'Formato senza estensione') if gallery.current else 'Nessun file nella galleria')
        if not available:
            self.zoom_text.set('—')
        self.message.set(((self.operation or 'Caricamento… Attendi.') if gallery.loading else str(error).replace('\n', ' ')[:240] if error else
                          '← → Cambia file   ·   Ctrl + rotellina: zoom   ·   Canc: elimina dal telefono'))

    def navigate(self, direction):
        if not self.loader or not self.gallery.active:
            return 'break'
        path = self.gallery.move(direction)
        if path is None:
            return 'break'
        self.stop_slideshow()
        self.load_current()
        return 'break'

    def load_current(self):
        self.stop_media()
        path = self.gallery.current
        self.gallery.loading = bool(path and self.loader)
        self.operation = ''
        self.source = None
        self.fit_mode = True
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)
        self.update_labels()
        self.schedule_draw()
        if not path or not self.loader:
            return
        if path in self.cache:
            self.results.put((path, self.cache[path], None))
        else:
            def fetch():
                try:
                    result = (path, self.loader(path), None)
                except Exception as exc:
                    result = (path, None, 'Anteprima non disponibile: ' + str(exc))
                self.results.put(result)
            threading.Thread(target=fetch, daemon=True).start()

    def start_operation(self, action, work):
        if not self.gallery.current or self.gallery.loading or not self.gallery.active:
            return
        if not self.can_operate():
            self.message.set('Un’altra operazione è in corso. Attendi e riprova.')
            return
        path = self.gallery.current
        self.gallery.loading = True
        self.stop_slideshow()
        self.stop_media()
        self.operation = 'Eliminazione dal telefono… Attendi.' if action == 'delete' else 'Preparazione riproduzione: copia dal telefono… Attendi.' if action == 'play' else 'Copia del file sul PC e apertura… Attendi.'
        self.update_labels()
        def completed(result):
            # The file list must update even if the viewer was closed during deletion.
            if action == 'delete' and self.on_deleted:
                self.on_deleted(path)
            if self.gallery.active:
                self.operations.put((action, path, result, None))
        def failed(error):
            if self.gallery.active:
                self.operations.put((action, path, None, str(error)))
        if self.task_runner:
            self.task_runner('Eliminazione file' if action == 'delete' else 'Preparazione riproduzione' if action == 'play' else 'Apertura file sul PC', work, completed, on_error=failed, cancellable=action != 'delete')
        else:
            def perform():
                try:
                    result = work()
                except Exception as exc:
                    failed(exc)
                else:
                    completed(result)
            threading.Thread(target=perform, daemon=True).start()

    def play_current(self):
        if self.gallery.loading or not self.gallery.active:
            return 'break'
        path = self.gallery.current
        if media_kind(path):
            if self.player:
                try:
                    self.player.toggle()
                    self.update_labels()
                except Exception as exc:
                    self.stop_media()
                    self.message.set('Riproduzione non riuscita: ' + str(exc))
            elif self.media_loader:
                local = self.media_files.get(path)
                if local and os.path.isfile(local):
                    self.begin_playback(local)
                else:
                    self.start_operation('play', lambda: self.media_loader(path))
        elif self.source is not None:
            if self.slideshow:
                self.stop_slideshow()
            else:
                self.slideshow = True
                self.schedule_slide()
                self.update_labels()
                self.message.set('Presentazione immagini: una foto ogni 5 secondi. Premi Pausa per fermarla.')
        return 'break'

    def schedule_slide(self):
        if self.slide_timer is not None:
            self.popup.after_cancel(self.slide_timer)
        self.slide_timer = None
        if self.slideshow and self.gallery.active and not self.gallery.loading:
            self.slide_timer = self.popup.after(5000, self.advance_slide)

    def advance_slide(self):
        self.slide_timer = None
        if not self.slideshow or not self.gallery.active or self.gallery.loading:
            return
        paths = self.gallery.paths
        for offset in range(1, len(paths) + 1):
            target = (self.gallery.index + offset) % len(paths)
            if posixpath.splitext(paths[target])[1].lower() in PREVIEW_EXTENSIONS:
                if target == self.gallery.index:
                    self.schedule_slide()
                else:
                    self.gallery.move(target - self.gallery.index)
                    self.load_current()
                return
        self.stop_slideshow()

    def stop_slideshow(self):
        self.slideshow = False
        if self.slide_timer is not None:
            self.popup.after_cancel(self.slide_timer)
            self.slide_timer = None
        if self.gallery.active:
            self.update_labels()

    def begin_playback(self, local):
        if not self.gallery.active:
            return
        self.stop_media()
        try:
            self.canvas.grid_remove()
            self.horizontal.grid_remove()
            self.vertical.grid_remove()
            self.media_surface.grid(row=0, column=0, sticky='nsew')
            self.popup.update_idletasks()
            self.media_surface.focus_set()
            self.player = GStreamerPlayer(self.media_surface.winfo_id())
            self.player.volume(self.media_volume.get() / 100)
            self.player.play(local)
            self.media_position.set(0)
            self.media_clock.set('00:00 / 00:00')
            self.update_labels()
            self.message.set('Riproduzione nella finestra UBUNDROID. Il file sul telefono non viene modificato.')
            self.play_timer = self.popup.after(200, self.tick_playback)
        except Exception as exc:
            self.stop_media()
            self.message.set('Riproduzione non riuscita: ' + str(exc) + ' Puoi usare Apri con Ubuntu.')

    def tick_playback(self):
        self.play_timer = None
        if not self.player or not self.gallery.active:
            return
        try:
            position, duration, paused, ended = self.player.status()
            self.media_clock.set(clock_text(position) + ' / ' + clock_text(duration))
            if not self.media_seek_dragging:
                self.media_position.set(position)
            self.seek_scale.configure(to=max(duration, 1), state='normal' if duration > 0 else 'disabled')
            self.play_button.configure(text='Riproduci di nuovo' if ended else 'Riprendi' if paused else 'Pausa')
            if ended:
                self.message.set('Riproduzione terminata. Premi Riproduci di nuovo per ricominciare.')
            self.play_timer = self.popup.after(200, self.tick_playback)
        except Exception as exc:
            self.stop_media()
            self.message.set('Errore di riproduzione: ' + str(exc) + ' Puoi usare Apri con Ubuntu.')

    def seek_media(self, _=None):
        self.media_seek_dragging = False
        if self.player:
            try:
                if not self.player.seek(self.media_position.get()):
                    self.message.set('Questo file non consente lo spostamento nella riproduzione.')
            except Exception as exc:
                self.message.set('Spostamento non riuscito: ' + str(exc))

    def change_volume(self, _=None):
        if self.player:
            self.player.volume(self.media_volume.get() / 100)

    def stop_media(self):
        if self.play_timer is not None:
            self.popup.after_cancel(self.play_timer)
            self.play_timer = None
        if self.player:
            self.player.close()
            self.player = None
        if self.gallery.active:
            self.media_surface.grid_remove()
            self.canvas.grid(row=0, column=0, sticky='nsew')
            self.horizontal.grid(row=1, column=0, sticky='ew')
            self.vertical.grid(row=0, column=1, sticky='ns')
            self.media_position.set(0)
            self.media_clock.set('00:00 / 00:00')
            self.update_labels()
            self.schedule_draw()

    def open_external(self):
        if self.opener:
            path = self.gallery.current
            self.start_operation('open', lambda: self.opener(path))
        return 'break'

    def delete_current(self):
        if not self.deleter or not self.gallery.current or self.gallery.loading:
            return 'break'
        if not self.can_operate():
            self.message.set('Un’altra operazione è in corso. Attendi e riprova.')
            return 'break'
        path = self.gallery.current
        if messagebox.askyesno('Elimina dal telefono',
                'Eliminare definitivamente questo file dal telefono?\n\n' + path +
                '\n\nNon verrà spostato nel cestino. Eventuali copie sul PC rimarranno disponibili.',
                parent=self.popup, default='no'):
            self.start_operation('delete', lambda: self.deleter(path))
        return 'break'

    def poll_results(self):
        self.poll_timer = None
        if not self.gallery.active:
            return
        try:
            while True:
                action, path, result, error = self.operations.get_nowait()
                if path != self.gallery.current:
                    continue
                self.gallery.loading = False
                self.operation = ''
                if action == 'delete' and not error:
                    self.cache.pop(path, None)
                    self.media_files.pop(path, None)
                    self.gallery.remove_current()
                    self.load_current()
                elif action == 'play' and not error:
                    self.media_files[path] = result
                    self.begin_playback(result)
                else:
                    self.update_labels(error)
                    if not error:
                        self.message.set('Copia aperta sul PC: ' + str(result) + ' · Le modifiche non vengono inviate al telefono.')
                    self.schedule_draw()
        except queue.Empty:
            pass
        try:
            while True:
                path, image, error = self.results.get_nowait()
                if path != self.gallery.current:
                    continue
                self.gallery.loading = False
                self.source = image
                if image is not None:
                    self.cache.pop(path, None)
                    self.cache[path] = image
                    while len(self.cache) > 3:
                        del self.cache[next(iter(self.cache))]
                self.update_labels(error)
                self.schedule_draw()
                if self.slideshow:
                    if error:
                        self.stop_slideshow()
                    else:
                        self.schedule_slide()
        except queue.Empty:
            pass
        self.poll_timer = self.popup.after(100, self.poll_results)

    def schedule_draw(self, _=None):
        if self.gallery.active and self.draw_timer is None:
            self.draw_timer = self.popup.after(40, self.draw)

    def draw(self):
        self.draw_timer = None
        if not self.gallery.active:
            return
        if self.player:
            return
        canvas = self.canvas
        width, height = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
        wrap = max(300, self.popup.winfo_width() - 48)
        self.title_label.configure(wraplength=wrap)
        self.message_label.configure(wraplength=wrap)
        if self.source is None:
            canvas.delete('all')
            self.popup.image_photo = None
            canvas.configure(scrollregion=(0, 0, width, height))
            name = posixpath.basename(self.gallery.current)
            if self.gallery.loading:
                description = 'Caricamento… Attendi.'
            elif not name:
                description = 'Nessun file rimasto nella galleria.'
            else:
                hint = 'Usa «Riproduci qui» in basso.' if media_kind(name) else 'Usa «Apri con Ubuntu» in basso.'
                description = name + '\n\n' + file_category(name) + '\n\n' + ('Anteprima non disponibile.\n' if self.file_error else '') + hint
            canvas.create_text(width / 2, height / 2, text=description, width=max(100, width - 60),
                               fill=self.MUTED, font=('Sans', 14), justify='center')
            return
        if self.fit_mode:
            factor = min(max(1, width - 24) / self.source.width, max(1, height - 24) / self.source.height, 1)
            self.zoom.set(factor * 100)
        else:
            factor = max(10, min(400, self.zoom.get())) / 100
        dimensions = max(1, round(self.source.width * factor)), max(1, round(self.source.height * factor))
        self.zoom_text.set(f'{round(factor * 100)}%')
        region = max(width, dimensions[0] + 24), max(height, dimensions[1] + 24)
        # Preserve scroll position during zoom; center pictures smaller than the viewport.
        self.popup.image_photo = ImageTk.PhotoImage(self.source.resize(dimensions, Image.Resampling.BILINEAR), master=self.popup)
        canvas.delete('all')
        canvas.configure(scrollregion=(0, 0, *region))
        canvas.create_image(region[0] / 2, region[1] / 2, image=self.popup.image_photo, anchor='center')

    def manual_zoom(self, _=None):
        if self.source is not None and not self.gallery.loading:
            self.fit_mode = False
            self.schedule_draw()

    def set_zoom(self, value):
        if self.source is not None and not self.gallery.loading:
            self.zoom.set(max(10, min(400, value)))
            self.manual_zoom()
        return 'break'

    def fit(self):
        self.fit_mode = True
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)
        self.schedule_draw()
        return 'break'

    def drag_start(self, event):
        self.dragging = True
        self.canvas.scan_mark(event.x, event.y)
        self.canvas.configure(cursor='fleur')

    def drag_move(self, event):
        if self.dragging:
            self.canvas.scan_dragto(event.x, event.y, gain=1)

    def drag_end(self, _):
        self.dragging = False
        self.canvas.configure(cursor='')

    def wheel(self, event):
        direction = 1 if getattr(event, 'num', None) == 4 or getattr(event, 'delta', 0) > 0 else -1
        if event.state & 0x4:
            self.set_zoom(self.zoom.get() * (1.15 if direction > 0 else 1 / 1.15))
        else:
            (self.canvas.xview_scroll if event.state & 0x1 else self.canvas.yview_scroll)(-direction * 3, 'units')
        return 'break'

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self.popup.attributes('-fullscreen', self.fullscreen)
        self.full_button.configure(text='Esci da schermo intero · F11' if self.fullscreen else 'Schermo intero · F11')
        return 'break'

    def escape(self, _=None):
        if self.fullscreen:
            return self.toggle_fullscreen()
        self.close()
        return 'break'

    def destroyed(self, event):
        if event.widget == self.popup:
            self.stop()

    def stop(self):
        self.gallery.active = False
        self.stop_slideshow()
        self.stop_media()
        for timer in (self.poll_timer, self.draw_timer):
            if timer is not None:
                self.popup.after_cancel(timer)
        self.poll_timer = self.draw_timer = None
        self.cache.clear()
        self.media_files.clear()
        self.source = None
        self.popup.image_photo = None

    def close(self):
        self.stop()
        self.popup.destroy()

def show_image_popup(parent, image, title, *, paths=None, current_path=None, loader=None, **actions):
    return ImageViewer(parent, image, title, paths, current_path, loader, **actions).popup

def workspace_sashes(width, preview=False, ratio=0.65):
    """Keep navigation and the file list visible, even with obsolete saved positions."""
    if width < 300:
        return []
    sidebar = 176 if width >= 900 else 150
    if not preview:
        return [sidebar]
    if not isinstance(ratio, (int, float)) or not math.isfinite(ratio):
        ratio = 0.65
    remaining = width - sidebar
    preview_min = min(240, remaining * 0.4)
    list_min = min(360, remaining * 0.6)
    split = max(sidebar + list_min, min(sidebar + remaining * ratio, width - preview_min))
    return [sidebar, round(split)]

def window_settings_path():
    return os.path.join(os.environ.get('XDG_CONFIG_HOME', os.path.expanduser('~/.config')), 'ubundroid', 'window.json')

def read_window_settings(path):
    try:
        with open(path, encoding='utf-8') as stream:
            data = json.load(stream)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}

def navigation_target(current, direction, back, forward):
    if direction == 'back' and back:
        forward.append(current)
        return back.pop()
    if direction == 'forward' and forward:
        back.append(current)
        return forward.pop()
    return None

def parse_mdns_services(output, kind):
    services = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) != 3 or parts[1].rstrip('.') != '_adb-tls-' + kind + '._tcp':
            continue
        try:
            address = endpoint(parts[2])
        except ValueError:
            continue
        if not any(item['address'] == address for item in services):
            services.append({'name': parts[0], 'address': address})
    return services

def wifi_candidates(services, host='', guid=''):
    if guid:
        matching = [item for item in services if item['name'] == guid or item['name'].startswith(guid + '-') or guid in item['name']]
        if matching:
            return matching
    return [item for item in services if not host or item['address'].rsplit(':', 1)[0] == host]

def paired_identity(output):
    match = re.search(r'\[guid=([^]\s]+)\]', output)
    return match.group(1) if match else ''

def ready_wifi_devices(output, host='', guid=''):
    transports = device_transports(output)
    return [serial for serial, status, _ in parse_devices(output) if status == 'device' and transports.get(serial) == 'Wi-Fi' and
            (not host and not guid or host and serial.startswith(host + ':') or guid and guid in serial)]

def check_connect_output(output):
    if not re.search(r'^(?:already )?connected to \S+', output.strip(), re.IGNORECASE):
        raise RuntimeError('Connessione non riuscita: ' + output)
    return output

def endpoint(value):
    host, sep, port = value.strip().rpartition(':')
    if not sep or not port.isdigit() or not 1 <= int(port) <= 65535:
        raise ValueError('Inserisci IPv4:porta, per esempio 192.168.1.10:37123.')
    ipaddress.IPv4Address(host)
    return f'{host}:{int(port)}'

def parse_devices(output):
    result = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] in ('device', 'offline', 'unauthorized', 'no'):
            result.append((parts[0], parts[1], next((p[6:] for p in parts[2:] if p.startswith('model:')), 'Android')))
    return result

def device_transports(output):
    result = {}
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 2 or parts[1] not in ('device', 'offline', 'unauthorized', 'no'):
            continue
        serial = parts[0]
        if any(part.startswith('usb:') for part in parts[2:]):
            result[serial] = 'USB'
        elif ':' in serial or '_adb-tls-connect._tcp' in serial:
            result[serial] = 'Wi-Fi'
        else:
            result[serial] = 'ADB'
    return result

def connection_state(item, transports, busy=False):
    if not item:
        return 'Nessun telefono USB / Wi-Fi. Collega il telefono e premi Aggiorna; per Bluetooth usa la sua scheda.', False, False
    serial, state = item
    transport = transports.get(serial, 'ADB')
    if state == 'unauthorized':
        return f'{transport} • Autorizzazione richiesta: sblocca il telefono e accetta il PC.', False, False
    if state != 'device':
        return f'{transport} • Telefono non disponibile ({state}). Ricollega e premi Aggiorna.', False, False
    return f'{transport} • Telefono pronto' + (' • Operazione in corso…' if busy else ' • File, informazioni e controllo schermo disponibili.'), not busy, not busy and transport == 'Wi-Fi'

def remote_path(value):
    if not (value == '/sdcard' or value.startswith('/sdcard/')) or '\x00' in value or '\n' in value or '\r' in value:
        raise ValueError('Usa un percorso nella memoria condivisa /sdcard/.')
    normalized = posixpath.normpath(value)
    if normalized != '/sdcard' and not normalized.startswith('/sdcard/'):
        raise ValueError('Il percorso deve restare nella memoria condivisa.')
    return normalized

def run(argv, timeout=45, input_text=None, raw=False):
    if not shutil.which(argv[0]):
        raise RuntimeError(f'{argv[0]} non installato. Consulta la guida nella scheda Aiuto.')
    try:
        result = subprocess.run(argv, input=input_text, text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f'Il telefono non ha risposto entro {timeout} secondi. Verifica il collegamento e riprova.') from exc
    output = (result.stdout + result.stderr).strip()
    if result.returncode:
        raise RuntimeError(output or f'Comando terminato con codice {result.returncode}')
    return result.stdout if raw else output

class Cancelled(RuntimeError):
    """The user stopped a transfer with Annulla."""

def run_cancellable(argv, cancel, timeout=3600, on_tick=None, interval=0.7):
    """Like run(), but the UI thread can stop the process by setting `cancel`."""
    if not shutil.which(argv[0]):
        raise RuntimeError(f'{argv[0]} non installato. Consulta la guida nella scheda Aiuto.')
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    deadline = time.monotonic() + timeout
    while True:
        try:
            output, _ = process.communicate(timeout=interval)
            break
        except subprocess.TimeoutExpired:
            stop = None
            if cancel.is_set():
                stop = Cancelled('Operazione annullata.')
            elif time.monotonic() > deadline:
                stop = RuntimeError(f'Il telefono non ha risposto entro {timeout} secondi. Verifica il collegamento e riprova.')
            if stop is not None:
                process.terminate()
                try:
                    process.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
                raise stop from None
            if on_tick:
                on_tick()
    output = (output or '').strip()
    if process.returncode:
        raise RuntimeError(output or f'Comando terminato con codice {process.returncode}')
    return output

def format_bytes(count):
    value = float(max(0, count))
    for unit in ('B', 'KB', 'MB', 'GB'):
        if value < 1024 or unit == 'GB':
            return (f'{value:.0f} {unit}' if unit == 'B' else f'{value:.1f} {unit}'.replace('.', ','))
        value /= 1024

def progress_text(label, position, count, name, done, total=None):
    text = f'{label} {position}/{count}: {name} — {format_bytes(done)}'
    if total:
        text += f' di {format_bytes(total)} ({min(100, int(done * 100 / total))}%)'
    return text + ' · premi Annulla per fermare'

def local_size(path):
    try:
        if os.path.isfile(path):
            return os.path.getsize(path)
        if os.path.isdir(path) and not os.path.islink(path):
            return sum(os.path.getsize(os.path.join(folder, name)) for folder, _, names in os.walk(path) for name in names
                       if os.path.isfile(os.path.join(folder, name)))
    except OSError:
        pass
    return 0

def remove_local(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path, ignore_errors=True)
    else:
        try:
            os.remove(path)
        except OSError:
            pass

def remote_file_size(serial, path):
    """Size of a regular file on the phone, or None for folders and unreadable items."""
    quoted = shlex.quote(remote_path(path))
    try:
        size = run(['adb', '-s', serial, 'shell', f'if test -f {quoted}; then stat -c %s {quoted}; fi'], timeout=10)
    except RuntimeError:
        return None
    return int(size) if size.isdigit() else None

def batch_operation(paths, operation, label):
    succeeded, errors = [], []
    for path in paths:
        try:
            operation(path)
            succeeded.append(path)
        except Cancelled:
            raise Cancelled(f'{label} annullato: {len(succeeded)} elementi completati su {len(paths)}. '
                            'La copia interrotta è stata rimossa se non esisteva già.') from None
        except Exception as exc:
            errors.append(path + ': ' + str(exc))
    summary = f'{label}: {len(succeeded)} riusciti su {len(paths)}.'
    if errors:
        raise RuntimeError(summary + '\nGli elementi già elaborati non vengono annullati.\n\n' + '\n'.join(errors[:10]))
    return summary

def load_preview(path):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        return image.convert('RGB').copy()

def preview_dimensions(size, viewport, zoom):
    width, height = size
    factor = min(max(viewport[0], 1) / width, max(viewport[1], 1) / height, 1) * zoom / 100
    return max(1, round(width * factor)), max(1, round(height * factor))

def child_path(folder, name):
    if not name or name in ('.', '..') or any(ch in name for ch in ('/', '\x00', '\n', '\r')):
        raise ValueError('Inserisci un nome senza barre o caratteri di nuova riga.')
    return remote_path(posixpath.join(remote_path(folder), name))

def mutation_command(action, source, target=None):
    source = remote_path(source)
    if source == '/sdcard':
        raise ValueError('La radice della memoria interna non può essere modificata.')
    quoted = shlex.quote(source)
    if action == 'mkdir':
        return shlex.join(['mkdir', source])
    if action == 'delete':
        return shlex.join(['rm', '-r', source])
    if action == 'move':
        target = remote_path(target)
        if target == '/sdcard' or target == source or target.startswith(source + '/'):
            raise ValueError('Scegli una destinazione diversa, esterna alla cartella da spostare.')
        dest = shlex.quote(target)
        return (f'if [ -e {dest} ] || [ -L {dest} ]; then '
                "echo 'Esiste già un elemento con questo nome nella destinazione.' >&2; exit 1; fi; "
                + shlex.join(['mv', '-n', '-T', source, target])
                + f' && [ ! -e {quoted} ] && [ -e {dest} ]')
    raise ValueError('Operazione non riconosciuta.')

def listing_command(path, with_dates=False):
    path = remote_path(path)
    # One native directory scan, no per-entry shell test processes.
    args = ['find', '.', '-mindepth', '1', '-maxdepth', '1', '(',
            '-type', 'd', '-printf', 'd\\0%f\\0' + ('%T@\\0' if with_dates else ''), '-o',
            '-type', 'f', '-printf', 'f\\0%f\\0' + ('%T@\\0' if with_dates else ''), ')']
    return 'cd ' + shlex.quote(path) + ' && ' + shlex.join(args)

def parse_dated_listing(output):
    parts = output.split('\x00')
    if parts[-1] == '':
        parts.pop()
    if len(parts) % 3:
        raise RuntimeError('Il telefono non fornisce le date dei file in un formato compatibile.')
    entries, mtimes = [], {}
    for offset in range(0, len(parts), 3):
        kind, name, stamp = parts[offset:offset + 3]
        entry = parse_listing(kind + '\x00' + name + '\x00')
        try:
            timestamp = float(stamp)
            if not math.isfinite(timestamp):
                raise ValueError()
            datetime.fromtimestamp(timestamp)
        except (ValueError, OverflowError, OSError) as exc:
            raise RuntimeError('Data del file non disponibile dal telefono.') from exc
        entries.extend(entry)
        if entry:
            mtimes[name] = timestamp
    return entries, mtimes

def parse_listing(output):
    parts = output.split('\x00')
    if parts[-1] == '':
        parts.pop()
    if len(parts) % 2:
        raise RuntimeError('Risposta del telefono non valida durante la lettura delle cartelle.')
    entries = []
    for kind, name in zip(parts[::2], parts[1::2], strict=True):
        if kind not in ('d', 'f') or not name or '/' in name or name in ('.', '..'):
            raise RuntimeError('Voce non valida ricevuta dal telefono.')
        if '\n' in name or '\r' in name:
            continue
        entries.append((kind, name))
    return sorted(entries, key=lambda item: (item[0] != 'd', item[1].casefold()))

def summarize_info(output):
    """Read exact battery keys; ignore vendor properties with similar names."""
    fields = {}
    for line in output.splitlines():
        key, sep, value = line.strip().partition(':')
        if sep:
            fields.setdefault(key, value.strip())
    lines = [f'{key}: {fields.get(key) or "Non disponibile"}' for key in ('Modello', 'Produttore', 'Android')]
    percent = None
    try:
        level, scale = int(fields['level']), int(fields['scale'])
        if scale > 0 and 0 <= level <= scale:
            percent = round(level * 100 / scale)
    except (KeyError, ValueError):
        pass
    lines.append(f'Batteria: {percent}%' if percent is not None else 'Batteria: Non disponibile')
    powered = fields.get('USB powered')
    lines.append('Alimentazione USB: ' + {'true': 'Collegata', 'false': 'Non collegata'}.get(powered, 'Non disponibile'))
    return '\n\n'.join(lines), percent

HELP = '''USB: abilita Opzioni sviluppatore e Debug USB sul telefono. Collega un cavo dati, sblocca il telefono e accetta l'autorizzazione. Premi Aggiorna e seleziona il dispositivo.

Wi-Fi (Android 11+): PC e telefono sulla stessa rete. Abilita Debug wireless, scegli Associa con codice e inserisci IP:porta di associazione e codice. Poi inserisci IP:porta di connessione: le due porte sono generalmente diverse.

Bluetooth: abilita il Bluetooth sui due dispositivi. Apri Gestisci Bluetooth, associa il telefono e conferma il codice su entrambi. Invia un file apre Blueman, dove scegli il destinatario. Per ricevere, apri Servizi Bluetooth e configura il servizio Trasferimento; sul telefono usa Condividi > Bluetooth e conferma sul PC. Il telefono deve supportare OBEX. Bluetooth non abilita ADB né controllo schermo.

Schermo: installa una versione aggiornata di scrcpy dalla pagina ufficiale https://github.com/Genymobile/scrcpy/blob/master/doc/linux.md e rendi il comando scrcpy disponibile nel PATH. La versione di Ubuntu 24.04 può essere troppo vecchia per telefoni recenti. Il pacchetto non scarica eseguibili automaticamente.

File: la scheda File mostra la memoria condivisa. Scarica sul PC e Invia al telefono copiano file e cartelle, con avanzamento e pulsante Annulla (una copia interrotta viene rimossa se non esisteva già). Nuova cartella, Rinomina, Sposta in e Cancella agiscono sul telefono; la cancellazione è definitiva e include il contenuto delle cartelle, con conferma. Le copie temporanee create per aprire o riprodurre un file vengono eliminate alla chiusura di UBUNDROID.

Compatibilità prevista: Ubuntu 24.04 e 26.04, Python 3 e Tk di sistema, desktop X11/Wayland. Richiede una sessione grafica. Verifica reale sulle due versioni e con il tuo telefono ancora da eseguire.
'''

PALETTE = {
    'bg': '#F4F2F0', 'card': '#FFFFFF', 'ink': '#2B2B2B', 'muted': '#6A6663', 'line': '#D8D4D0',
    'brand': '#2C001E', 'accent': '#E95420', 'accent_dark': '#C7461B', 'ok': '#2E7D32',
    'danger': '#B3261E', 'select': '#FBE1D5', 'button': '#ECE9E6', 'button_hover': '#E0DCD8',
}
TEXT_STYLE = {'background': PALETTE['card'], 'foreground': PALETTE['ink'], 'relief': 'flat', 'borderwidth': 0,
              'highlightthickness': 1, 'highlightbackground': PALETTE['line'], 'highlightcolor': PALETTE['accent'],
              'padx': 10, 'pady': 8, 'insertbackground': PALETTE['ink'], 'selectbackground': PALETTE['select'],
              'selectforeground': PALETTE['ink']}

def pick_font(available, candidates):
    return next((name for name in candidates if name in available), candidates[-1])

def apply_theme(root):
    """Flat Ubuntu-flavoured ttk theme. Returns the named fonts used by the UI."""
    available = set(tkfont.families(root))
    family = pick_font(available, ('Ubuntu', 'Noto Sans', 'Cantarell', 'DejaVu Sans', 'Sans'))
    mono = pick_font(available, ('Ubuntu Mono', 'DejaVu Sans Mono', 'Liberation Mono', 'Monospace'))
    for name in ('TkDefaultFont', 'TkTextFont', 'TkMenuFont', 'TkHeadingFont'):
        tkfont.nametofont(name).configure(family=family, size=10)
    tkfont.nametofont('TkFixedFont').configure(family=mono, size=10)
    fonts = {
        'default': tkfont.Font(root, family=family, size=10),
        'bold': tkfont.Font(root, family=family, size=10, weight='bold'),
        'small': tkfont.Font(root, family=family, size=9),
        'large': tkfont.Font(root, family=family, size=12),
        'heading': tkfont.Font(root, family=family, size=13, weight='bold'),
        'title': tkfont.Font(root, family=family, size=23, weight='bold'),
        'mono': tkfont.Font(root, family=mono, size=10),
    }
    c = PALETTE
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', background=c['card'], foreground=c['ink'], bordercolor=c['line'], lightcolor=c['card'],
                    darkcolor=c['card'], troughcolor=c['line'], focuscolor=c['accent'], font=fonts['default'])
    style.configure('Page.TFrame', background=c['bg'])
    style.configure('Page.TLabel', background=c['bg'])
    style.configure('Muted.TLabel', foreground=c['muted'])
    style.configure('Badge.TLabel', background=c['bg'], foreground=c['ok'])
    style.configure('TButton', padding=(14, 7), relief='flat', background=c['button'], bordercolor=c['button'],
                    lightcolor=c['button'], darkcolor=c['button'])
    style.map('TButton', background=[('disabled', c['bg']), ('pressed', c['line']), ('active', c['button_hover'])],
              foreground=[('disabled', '#A29E9A')], bordercolor=[('focus', c['accent'])])
    style.configure('Accent.TButton', background=c['accent'], foreground='#FFFFFF', bordercolor=c['accent'],
                    lightcolor=c['accent'], darkcolor=c['accent'], font=fonts['bold'])
    style.map('Accent.TButton', background=[('disabled', '#EFC3B3'), ('pressed', c['accent_dark']), ('active', c['accent_dark'])],
              foreground=[('disabled', '#FFFFFF')])
    style.configure('Filter.TButton', padding=(5, 4))
    style.configure('Danger.TButton', foreground=c['danger'])
    style.configure('TNotebook', background=c['bg'], borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure('TNotebook.Tab', padding=(18, 9), background=c['bg'], foreground=c['muted'], borderwidth=0)
    style.map('TNotebook.Tab', background=[('selected', c['card'])], foreground=[('selected', c['accent'])])
    style.configure('TEntry', fieldbackground='#FFFFFF', padding=6, bordercolor=c['line'])
    style.map('TEntry', bordercolor=[('focus', c['accent'])])
    style.configure('TCombobox', fieldbackground='#FFFFFF', padding=6, arrowcolor=c['ink'], background=c['button'])
    style.map('TCombobox', fieldbackground=[('readonly', '#FFFFFF')], bordercolor=[('focus', c['accent'])])
    root.option_add('*TCombobox*Listbox.selectBackground', c['accent'])
    style.configure('Treeview', rowheight=28, background='#FFFFFF', fieldbackground='#FFFFFF', bordercolor=c['line'])
    style.map('Treeview', background=[('selected', c['accent'])], foreground=[('selected', '#FFFFFF')])
    style.configure('Treeview.Heading', background=c['button'], foreground=c['ink'], relief='flat', padding=6, font=fonts['bold'])
    style.map('Treeview.Heading', background=[('active', c['button_hover'])])
    style.configure('Horizontal.TProgressbar', background=c['accent'], troughcolor=c['line'], thickness=6, borderwidth=0)
    style.configure('Battery.Horizontal.TProgressbar', background=c['ok'], troughcolor=c['line'], thickness=14, borderwidth=0)
    style.configure('TScrollbar', background='#656565', troughcolor='#E5E2DF', arrowcolor='#FFFFFF', bordercolor='#656565', lightcolor='#656565', darkcolor='#656565', borderwidth=0)
    style.map('TScrollbar', background=[('active', '#444444'), ('pressed', '#333333'), ('disabled', '#929292')])
    style.configure('TScale', background='#656565', troughcolor='#E5E2DF', bordercolor='#656565', lightcolor='#656565', darkcolor='#656565')
    style.map('TScale', background=[('active', '#444444'), ('disabled', '#929292')])
    style.configure('TPanedwindow', background=c['bg'])
    style.configure('Sash', sashthickness=8, background='#858585')
    return fonts

def make_icon(size=64):
    """Use the same packaged artwork for the window and application launcher."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icons', 'ubundroid-512.png')
    try:
        with Image.open(path) as source:
            icon = source.convert('RGBA').resize((size, size), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(icon)
    except (OSError, tk.TclError):
        return None

def check_pair_output(output):
    """`adb pair` exits 0 even on a wrong code, so the text decides."""
    if 'successfully paired' not in output.lower():
        raise RuntimeError('Associazione non riuscita: ' + (output or 'nessuna risposta da adb') +
                           '\nVerifica IP, porta di associazione e codice: scadono dopo pochi minuti.')
    return output

class App(tk.Tk):
    def __init__(self):
        super().__init__(className='UBUNDROID')
        self.title(f'UBUNDROID • {VERSION}')
        self.window_settings = read_window_settings(window_settings_path())
        width = max(820, min(self.winfo_screenwidth(), int(self.window_settings.get('width', 1100)))) if isinstance(self.window_settings.get('width', 1100), int) else 1100
        height = max(600, min(self.winfo_screenheight(), int(self.window_settings.get('height', 820)))) if isinstance(self.window_settings.get('height', 820), int) else 820
        self.geometry(f'{width}x{height}')
        self.minsize(820, 600)
        self.file_browser = None
        self.file_browser_serial = None
        clean_opened_cache(older_than=24 * 3600)
        self.protocol('WM_DELETE_WINDOW', self.close_app)
        self.configure(background=PALETTE['bg'])
        self.events = queue.Queue()
        self.cancel_event = threading.Event()
        self.busy = False
        self.devices = {}
        self.transports = {}
        self.phone_buttons = []
        self.discovery_generation = 0
        self.device_probe_pending = False
        self.authorization_notified = set()
        self.fonts = apply_theme(self)
        self.window_icons = [icon for icon in (make_icon(size) for size in (16, 32, 48, 64, 128)) if icon is not None]
        self.icon = self.window_icons[-1] if self.window_icons else None
        if self.window_icons:
            self.iconphoto(True, *self.window_icons)
        header = tk.Frame(self, background=PALETTE['brand'], padx=24, pady=12)
        header.pack(fill='x')
        brand = tk.Frame(header, background=PALETTE['brand'])
        brand.pack(anchor='w')
        tk.Label(brand, text='UBUNDROID', font=self.fonts['title'], foreground='#FFFFFF', background=PALETTE['brand']).pack(side='left')
        tk.Label(brand, text=VERSION, font=self.fonts['small'], foreground='#D8B9CB', background=PALETTE['brand']).pack(side='left', padx=(10, 0), anchor='s', pady=(0, 5))
        header_bottom = tk.Frame(header, background=PALETTE['brand'])
        header_bottom.pack(fill='x')
        tk.Label(header_bottom, text='Pasqualino De Marco', font=self.fonts['small'], foreground='#E9D5E1', background=PALETTE['brand']).pack(side='right', anchor='s', padx=(16, 0))
        tk.Label(header_bottom, text='Il tuo Android, dal desktop Ubuntu  •  USB · Wi-Fi · Bluetooth', font=self.fonts['default'], foreground='#E9D5E1', background=PALETTE['brand']).pack(side='left', anchor='s')
        tk.Frame(self, background=PALETTE['accent'], height=3).pack(fill='x')
        row = ttk.Frame(self, padding=(24, 14, 24, 4), style='Page.TFrame')
        row.pack(fill='x')
        ttk.Label(row, text='Telefono USB / Wi-Fi', style='Page.TLabel', font=self.fonts['bold']).pack(side='left', padx=(0, 10))
        self.selected = ttk.Combobox(row, state='readonly', width=60)
        self.selected.pack(side='left', fill='x', expand=True)
        self.selected.bind('<<ComboboxSelected>>', self.selection_changed)
        ttk.Button(row, text='Aggiorna', command=self.refresh).pack(side='left', padx=(10, 0))
        self.device_badge = tk.StringVar(value='')
        ttk.Label(self, textvariable=self.device_badge, style='Badge.TLabel', padding=(24, 0, 24, 0), wraplength=720).pack(fill='x')
        notebook = ttk.Notebook(self)
        tabs = {}
        for name in ('Dispositivo', 'File', 'Wi-Fi', 'Bluetooth', 'Aiuto'):
            tabs[name] = ttk.Frame(notebook, padding=8 if name == 'File' else 20)
            notebook.add(tabs[name], text=name)
        self.notebook = notebook
        self.file_tab = tabs['File']
        notebook.bind('<<NotebookTabChanged>>', lambda _: self.after_idle(self.ensure_file_browser))
        d = tabs['Dispositivo']
        self.authorization_panel = ttk.Frame(d)
        ttk.Label(self.authorization_panel, text='Il PC non è ancora autorizzato. Sblocca Android e conferma «Consentire debug USB?».', wraplength=720, foreground=PALETTE['danger']).pack(anchor='w')
        ttk.Button(self.authorization_panel, text='Riprova autorizzazione USB', command=self.retry_usb_authorization).pack(anchor='w', pady=(6, 10))
        ttk.Label(d, text='Seleziona un telefono autorizzato nella barra superiore.', style='Muted.TLabel').pack(anchor='w')
        actions = ttk.Frame(d)
        actions.pack(fill='x', pady=12)
        self.info_button = ttk.Button(actions, text='Informazioni del telefono', style='Accent.TButton', command=self.info)
        self.info_button.pack(side='left')
        self.phone_buttons.append(self.info_button)
        self.screen_button = ttk.Button(actions, text='Apri e controlla lo schermo', command=self.screen)
        self.screen_button.pack(side='left', padx=8)
        self.phone_buttons.append(self.screen_button)
        self.install_scrcpy_button = ttk.Button(actions, text='Installazione scrcpy', command=self.scrcpy_install_help)
        self.screen_hint = tk.StringVar(value='' if shutil.which('scrcpy') else 'Controllo schermo: scrcpy non installato. Premi il pulsante per le istruzioni.')
        ttk.Label(d, textvariable=self.screen_hint, style='Muted.TLabel', wraplength=720).pack(anchor='w', pady=(0, 8))
        info_tabs = ttk.Notebook(d)
        info_tabs.pack(fill='both', expand=True)
        overview = ttk.Frame(info_tabs, padding=16)
        details = ttk.Frame(info_tabs)
        info_tabs.add(overview, text='Riepilogo')
        info_tabs.add(details, text='Dettagli tecnici')
        self.summary = tk.StringVar(value='Premi Informazioni del telefono per leggere i dati.')
        self.battery_bar = ttk.Progressbar(overview, maximum=100, style='Battery.Horizontal.TProgressbar')
        self.battery_bar.pack(side='bottom', fill='x')
        ttk.Label(overview, text='Livello batteria', style='Muted.TLabel').pack(side='bottom', anchor='w', pady=(8, 2))
        ttk.Label(overview, textvariable=self.summary, font=self.fonts['default'], justify='left').pack(anchor='nw')
        scrollbar = ttk.Scrollbar(details)
        scrollbar.pack(side='right', fill='y')
        self.info_result = tk.Text(details, wrap='word', height=7, state='disabled', font=self.fonts['mono'], yscrollcommand=scrollbar.set, **TEXT_STYLE)
        self.info_result.pack(fill='both', expand=True)
        scrollbar.configure(command=self.info_result.yview)
        f = tabs['File']
        # The file workspace is embedded; separate dialogs are reserved for pickers.
        self.file_workspace = ttk.Frame(f)
        self.file_workspace.pack(fill='both', expand=True)
        self.file_placeholder = ttk.Label(self.file_workspace, text='Collega e autorizza un telefono USB / Wi-Fi per gestire i file.\nIl gestore si apre automaticamente quando il telefono è pronto.', wraplength=700)
        self.file_placeholder.pack(anchor='w', pady=12)
        w = tabs['Wi-Fi']
        ttk.Label(w, text='Collega il telefono senza cavo', font=self.fonts['heading']).pack(anchor='w')
        ttk.Label(w, text='Procedura guidata per Android 11 o successivo. PC e telefono devono essere sulla stessa rete.\nSul telefono resta necessario attivare Debug Wi-Fi; UBUNDROID ti accompagna nei passaggi.', justify='left', wraplength=800).pack(anchor='w', pady=10)
        guided_actions = ttk.Frame(w)
        guided_actions.pack(anchor='w', pady=8)
        ttk.Button(guided_actions, text='Configura Wi-Fi…', style='Accent.TButton', command=self.open_wifi_wizard).pack(side='left', padx=(0,8))
        ttk.Button(guided_actions, text='Riconnetti telefono…', command=lambda: self.open_wifi_wizard(reconnect=True)).pack(side='left')
        self.disconnect_button = ttk.Button(w, text='Disconnetti il dispositivo Wi-Fi selezionato', command=self.disconnect)
        self.disconnect_button.pack(anchor='w', pady=8)
        b = tabs['Bluetooth']
        ttk.Label(b, text='Associazione e trasferimento file tramite Blueman', font=self.fonts['heading']).pack(anchor='w')
        ttk.Label(b, text='Bluetooth: associazione e invio/ricezione file tramite Blueman.\nIl destinatario si sceglie nella finestra Blueman e non nel menu superiore.\nCartelle, anteprime, informazioni e controllo schermo richiedono USB o Wi-Fi.', style='Muted.TLabel', justify='left').pack(anchor='w', pady=10)
        ttk.Button(b, text='Gestisci Bluetooth / associa telefono', style='Accent.TButton', command=lambda: self.launch(['blueman-manager'])).pack(anchor='w', pady=5)
        ttk.Button(b, text='Invia un file tramite Bluetooth', command=self.bluetooth_send).pack(anchor='w', pady=5)
        ttk.Button(b, text='Servizi Bluetooth / ricezione file', command=lambda: self.launch(['blueman-services'])).pack(anchor='w', pady=5)
        help_scroll = ttk.Scrollbar(tabs['Aiuto'])
        help_scroll.pack(side='right', fill='y')
        helpbox = tk.Text(tabs['Aiuto'], wrap='word', height=16, font=self.fonts['default'], spacing3=6, yscrollcommand=help_scroll.set, **TEXT_STYLE)
        helpbox.pack(fill='both', expand=True)
        help_scroll.configure(command=helpbox.yview)
        helpbox.insert('1.0', HELP)
        helpbox.configure(state='disabled')
        self.status = tk.StringVar(value='Pronto. Collega il telefono e premi Aggiorna.')
        # Reserve footer space BEFORE the expandable notebook (Tk pack ordering).
        footer = ttk.Frame(self, padding=(24, 6, 24, 14), style='Page.TFrame')
        footer.pack(side='bottom', fill='x')
        status_label = ttk.Label(footer, textvariable=self.status, style='Page.TLabel', font=self.fonts['bold'], wraplength=800)
        status_label.pack(fill='x')
        footer.bind('<Configure>', lambda event: status_label.configure(wraplength=max(event.width - 48, 200)))
        progress_row = ttk.Frame(footer, style='Page.TFrame')
        progress_row.pack(fill='x', pady=6)
        self.progress = ttk.Progressbar(progress_row, mode='indeterminate')
        self.progress.pack(side='left', fill='x', expand=True)
        self.cancel_button = ttk.Button(progress_row, text='Annulla', style='Danger.TButton', command=self.cancel_task)
        log_frame = ttk.Frame(footer, style='Page.TFrame')
        log_frame.pack(fill='x')
        log_scroll = ttk.Scrollbar(log_frame)
        log_scroll.pack(side='right', fill='y')
        self.log = tk.Text(log_frame, height=2, wrap='word', state='disabled', font=self.fonts['mono'], yscrollcommand=log_scroll.set, **TEXT_STYLE)
        self.log.pack(fill='x')
        log_scroll.configure(command=self.log.yview)
        notebook.pack(fill='both', expand=True, padx=24, pady=(6, 8))
        self.bind('<F5>', lambda _: self.refresh())
        self.update_connection_ui()
        self.after(100, self.poll)
        self.after(300, self.initialize_adb)
        self.after(2000, self.monitor_devices)

    def report_callback_exception(self, exc_type, exc, traceback):
        detail = 'Errore nell’interfaccia: ' + str(exc)
        self.status.set(detail)
        self.log.configure(state='normal')
        self.log.insert('end', detail + '\n')
        self.log.configure(state='disabled')
        messagebox.showerror('UBUNDROID ' + VERSION, detail)

    def task(self, label, function, callback=None, on_error=None, quiet=False, cancellable=False):
        if self.busy:
            messagebox.showinfo('Operazione in corso', 'Attendi che termini l’operazione corrente.')
            return
        self.busy = True
        self.cancel_event.clear()
        if cancellable:
            self.cancel_button.configure(state='normal')
            self.cancel_button.pack(side='right', padx=(10, 0))
        self.status.set(label + '… Attendi.')
        self.progress.start(12)
        self.info_button.configure(state='disabled')
        self.update_connection_ui()
        def worker():
            try:
                self.events.put((True, function(), callback))
            except Cancelled as exc:
                self.events.put((False, str(exc), None, on_error, 'cancelled'))
            except Exception as exc:
                self.events.put((False, str(exc), None, on_error, quiet))
        threading.Thread(target=worker, daemon=True).start()

    def report_progress(self, text):
        """Thread-safe progress line for long transfers."""
        self.events.put(('progress', text))

    def cancel_task(self):
        self.cancel_event.set()
        self.cancel_button.configure(state='disabled')
        self.status.set('Annullamento in corso… Attendi.')

    def poll(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == 'progress':
                    if self.busy:
                        self.status.set(event[1])
                    continue
                if event[0] == 'devices':
                    _, generation, ok, output = event
                    self.device_probe_pending = False
                    if generation == self.discovery_generation and not self.busy:
                        if ok:
                            self.fill_devices(output, automatic=True)
                        else:
                            self.status.set('Controllo collegamento non riuscito. Premi Aggiorna per i dettagli.')
                    continue
                if event[0] == 'external':
                    _, ok, output = event
                    self.log.configure(state='normal')
                    self.log.insert('end', output + '\n\n')
                    self.log.see('end')
                    self.log.configure(state='disabled')
                    if not ok:
                        messagebox.showerror('Programma esterno', output)
                    continue
                ok, output, callback = event[:3]
                error_callback = event[3] if len(event) > 3 else None
                quiet = len(event) > 4 and event[4]
                self.busy = False
                self.progress.stop()
                self.cancel_button.pack_forget()
                self.info_button.configure(state='normal')
                self.status.set('Operazione completata' if ok else 'Operazione non riuscita')
                self.log.configure(state='normal')
                log_text = output if isinstance(output, str) and output else 'Completato.'
                self.log.insert('end', log_text + '\n\n')
                self.log.see('end')
                self.log.configure(state='disabled')
                if callback and ok:
                    try:
                        callback(output)
                    except Exception as exc:
                        self.report_callback_exception(type(exc), exc, exc.__traceback__)
                if not ok:
                    if error_callback:
                        error_callback(output)
                    if quiet == 'cancelled':
                        self.status.set(' '.join(str(output).split())[:200])
                    elif quiet:
                        # Minor failures (preview, folder listing) stay in the status line, without a modal dialog.
                        self.status.set('Operazione non riuscita: ' + ' '.join(str(output).split())[:200])
                    else:
                        messagebox.showerror('UBUNDROID', output)
                self.update_connection_ui()
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def guarded(self, action):
        try:
            action()
        except (ValueError, RuntimeError) as exc:
            messagebox.showerror('UBUNDROID', str(exc))

    def serial(self):
        item = self.devices.get(self.selected.get())
        if not item or item[1] != 'device':
            raise RuntimeError('Seleziona un telefono autorizzato. Se appare unauthorized, accetta la richiesta sul telefono; se offline, ricollegalo.')
        return item[0]

    def initialize_adb(self):
        self.discovery_generation += 1
        def initialize():
            run(['adb', 'start-server'], timeout=10)
            return run(['adb', 'devices', '-l'], timeout=10)
        self.task('Avvio comunicazione con Android', initialize, self.fill_devices)

    def refresh(self):
        self.discovery_generation += 1
        self.task('Ricerca dispositivi', lambda: run(['adb', 'devices', '-l'], timeout=10), self.fill_devices)

    def monitor_devices(self):
        # Read-only discovery never takes the foreground task's busy state.
        self.after(2000, self.monitor_devices)
        if self.busy or self.device_probe_pending:
            return
        self.device_probe_pending = True
        generation = self.discovery_generation
        def probe():
            try:
                output = run(['adb', 'devices', '-l'], timeout=5)
                self.events.put(('devices', generation, True, output))
            except Exception as exc:
                self.events.put(('devices', generation, False, str(exc)))
        threading.Thread(target=probe, daemon=True).start()

    def fill_devices(self, output, automatic=False):
        previous = self.selected.get()
        old_item = self.devices.get(previous)
        new_devices = {f'{model} • {serial} • {state}': (serial, state) for serial, state, model in parse_devices(output)}
        new_transports = device_transports(output)
        if automatic and new_devices == self.devices and new_transports == self.transports:
            return
        self.devices = new_devices
        self.transports = new_transports
        self.selected['values'] = list(self.devices)
        # Labels change from Android/unauthorized to the actual model/device.
        same_serial = next((label for label, item in self.devices.items() if old_item and item[0] == old_item[0]), None)
        ready_label = next((label for label, item in self.devices.items() if item[1] == 'device'), '')
        self.selected.set(previous if previous in self.devices else same_serial or ready_label or next(iter(self.devices), ''))
        item = self.devices.get(self.selected.get())
        if previous != self.selected.get():
            self.show_info('Premi Informazioni del telefono per leggere i dati del dispositivo selezionato.' if self.devices else 'Nessun telefono USB / Wi-Fi disponibile.')
        self.update_connection_ui()
        if not item:
            self.status.set('Nessun telefono USB / Wi-Fi. Collega il telefono; Bluetooth è indipendente.')
        elif item[1] == 'unauthorized':
            self.status.set('In attesa del consenso sul telefono: sbloccalo e accetta «Consentire debug USB?».')
            if self.transports.get(item[0]) == 'USB' and item[0] not in self.authorization_notified:
                self.authorization_notified.add(item[0])
                self.show_authorization_help()
        elif item[1] == 'device' and old_item != item:
            self.status.set('Telefono autorizzato e pronto. Le funzioni sono disponibili.')
        present = {value[0] for value in self.devices.values() if value[1] == 'unauthorized'}
        self.authorization_notified.intersection_update(present)

    def show_authorization_help(self):
        dialog = tk.Toplevel(self)
        dialog.title('UBUNDROID ' + VERSION + ' • Consenti la comunicazione')
        dialog.transient(self)
        body = ttk.Frame(dialog, padding=20)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text='Autorizza questo PC sul telefono', font=self.fonts['heading']).pack(anchor='w')
        ttk.Label(body, text='1. Sblocca il telefono e lascia acceso lo schermo.\n2. Nella finestra «Consentire debug USB?» premi Consenti.\n3. Se vuoi ricordare il PC, seleziona «Consenti sempre da questo computer».\n\nUBUNDROID rileva automaticamente il consenso.\nSe la richiesta non appare, usa «Riprova autorizzazione USB» oppure scollega e ricollega il cavo.\n\nLa richiesta è gestita da Android: UBUNDROID non può accettarla al tuo posto.', wraplength=560, justify='left').pack(anchor='w', pady=12)
        ttk.Button(body, text='Ho capito', command=dialog.destroy).pack(anchor='e')
        dialog.bind('<Escape>', lambda _: dialog.destroy())

    def retry_usb_authorization(self):
        def start():
            item = self.devices.get(self.selected.get())
            if not item or item[1] != 'unauthorized' or self.transports.get(item[0]) != 'USB':
                raise RuntimeError('Seleziona un telefono USB in attesa di autorizzazione.')
            self.discovery_generation += 1
            def retry():
                run(['adb', '-s', item[0], 'reconnect'], timeout=10)
                return run(['adb', 'devices', '-l'], timeout=10)
            self.task('Nuovo tentativo di comunicazione USB: controlla il telefono', retry, self.fill_devices)
        self.guarded(start)

    def selection_changed(self, _=None):
        self.show_info('Premi Informazioni del telefono per leggere i dati del dispositivo selezionato.')
        self.update_connection_ui()

    def update_connection_ui(self):
        text, ready, wifi = connection_state(self.devices.get(self.selected.get()), self.transports, self.busy)
        self.device_badge.set(text)
        item = self.devices.get(self.selected.get())
        if item and item[1] == 'unauthorized' and self.transports.get(item[0]) == 'USB':
            self.authorization_panel.pack(fill='x', before=self.info_button.master, pady=(0, 8))
        else:
            self.authorization_panel.pack_forget()
        self.selected.configure(state='disabled' if self.busy else 'readonly')
        for button in self.phone_buttons:
            button.configure(state='normal' if ready else 'disabled')
        self.disconnect_button.configure(state='normal' if wifi else 'disabled')
        if self.file_browser is not None and (not item or item[1] != 'device' or item[0] != self.file_browser_serial):
            self.file_browser.destroy()
            self.file_browser = None
            self.file_browser_serial = None
            self.file_placeholder.pack(anchor='w', pady=12)
        if ready:
            self.after_idle(self.ensure_file_browser)
        if shutil.which('scrcpy'):
            self.install_scrcpy_button.pack_forget()
            self.screen_hint.set('')
        else:
            self.install_scrcpy_button.pack(side='left', padx=8)
            self.screen_hint.set('Per il controllo schermo serve scrcpy. Premi «Installazione scrcpy» per le istruzioni.')

    def ensure_file_browser(self):
        if self.busy or self.notebook.select() != str(self.file_tab):
            return
        item = self.devices.get(self.selected.get())
        if not item or item[1] != 'device':
            return
        if self.file_browser is None:
            self.browse_phone()

    def maximize_window(self):
        try:
            self.attributes('-zoomed', True)
        except tk.TclError:
            self.geometry(f'{self.winfo_screenwidth()}x{max(600, self.winfo_screenheight() - 80)}')

    def close_app(self):
        if self.busy and not messagebox.askokcancel('Operazione in corso', 'Un’operazione è ancora in corso. Chiudere comunque UBUNDROID?'):
            return
        data = {'width': self.winfo_width(), 'height': self.winfo_height(), 'wifi_host': self.window_settings.get('wifi_host', ''), 'wifi_guid': self.window_settings.get('wifi_guid', '')}
        if self.file_browser is not None and self.file_browser.winfo_exists():
            data.update(self.file_layout())
        try:
            path = window_settings_path()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as stream:
                json.dump(data, stream)
        except OSError:
            pass
        clean_opened_cache()
        self.destroy()

    def info(self):
        def start():
            serial = self.serial()
            def fetch():
                properties = [('Modello', 'ro.product.model'), ('Produttore', 'ro.product.manufacturer'), ('Android', 'ro.build.version.release')]
                lines = [f'{name}: {run(["adb", "-s", serial, "shell", "getprop", prop], timeout=10)}' for name, prop in properties]
                lines.append(run(['adb', '-s', serial, 'shell', 'dumpsys', 'battery'], timeout=10))
                return '\n'.join(lines)
            self.show_info('Lettura delle informazioni del telefono in corso… Attendi.')
            self.task('Lettura delle informazioni del telefono', fetch, self.show_phone_info)
        self.guarded(start)

    def show_phone_info(self, output):
        self.show_info(output)
        summary, percent = summarize_info(output)
        self.summary.set(summary)
        self.battery_bar.configure(value=percent if percent is not None else 0)

    def show_info(self, output):
        self.summary.set(output)
        self.battery_bar.configure(value=0)
        self.info_result.configure(state='normal')
        self.info_result.delete('1.0', 'end')
        self.info_result.insert('1.0', output)
        self.info_result.configure(state='disabled')

    def launch(self, argv):
        def start():
            if not shutil.which(argv[0]):
                raise RuntimeError(f'{argv[0]} non installato. Consulta Aiuto.')
            try:
                process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            except OSError as exc:
                raise RuntimeError(f'Impossibile avviare {argv[0]}: {exc}') from exc
            # External windows have their own lifetime, independent of ADB tasks.
            if not self.busy:
                self.status.set(f'{argv[0]} avviato. Puoi continuare a usare UBUNDROID.')
            def monitor():
                try:
                    output, _ = process.communicate()
                    ok = process.returncode == 0
                    detail = output.strip() or ('Finestra esterna chiusa.' if ok else f'Codice {process.returncode}')
                    self.events.put(('external', ok, argv[0] + ': ' + detail))
                except Exception as exc:
                    self.events.put(('external', False, argv[0] + ': ' + str(exc)))
            threading.Thread(target=monitor, daemon=True).start()
        self.guarded(start)

    def scrcpy_install_help(self):
        dialog = tk.Toplevel(self)
        dialog.title('UBUNDROID ' + VERSION + ' • Installazione scrcpy')
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)
        body = ttk.Frame(dialog, padding=20)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text='Per controllare lo schermo serve scrcpy', font=self.fonts['heading']).pack(anchor='w')
        ttk.Label(body, text='scrcpy non è installato. Apri un terminale e installalo con questo comando:', wraplength=540).pack(anchor='w', pady=(12, 8))
        ttk.Label(body, text='sudo apt install scrcpy', font=self.fonts['mono']).pack(anchor='w', pady=6)
        ttk.Label(body, text='Dopo l’installazione premi nuovamente «Apri e controlla lo schermo».\n\nSu Ubuntu 24.04 il pacchetto APT può essere troppo vecchio per Android recenti: in quel caso segui la guida ufficiale.', wraplength=540, justify='left').pack(anchor='w', pady=10)
        feedback = tk.StringVar(value='')
        ttk.Label(body, textvariable=feedback, style='Muted.TLabel').pack(anchor='w')
        def copy_command():
            self.clipboard_clear()
            self.clipboard_append('sudo apt install scrcpy')
            feedback.set('Comando copiato. Incollalo nel terminale.')
        actions = ttk.Frame(body)
        actions.pack(fill='x', pady=(12, 0))
        ttk.Button(actions, text='Copia comando', style='Accent.TButton', command=copy_command).pack(side='left')
        def open_guide():
            if not webbrowser.open('https://github.com/Genymobile/scrcpy/blob/master/doc/linux.md'):
                messagebox.showerror('Guida scrcpy', 'Impossibile aprire il browser. Consulta https://github.com/Genymobile/scrcpy/blob/master/doc/linux.md', parent=dialog)
        ttk.Button(actions, text='Guida ufficiale', command=open_guide).pack(side='left', padx=8)
        ttk.Button(actions, text='Chiudi', command=dialog.destroy).pack(side='right')
        dialog.bind('<Escape>', lambda _: dialog.destroy())

    def screen(self):
        if not shutil.which('scrcpy'):
            self.screen_hint.set('Controllo schermo: scrcpy non installato. Segui le istruzioni di installazione.')
            self.scrcpy_install_help()
            return
        self.screen_hint.set('')
        self.guarded(lambda: self.launch(['scrcpy', '-s', self.serial()]))

    def browse_phone(self, on_pick=None, picker_folders_only=False, initial_path="/sdcard"):
        def start():
            if self.busy:
                messagebox.showinfo('Operazione in corso', 'Attendi la fine dell’operazione corrente.')
                return
            serial = self.serial()
            embedded = on_pick is None and not picker_folders_only
            if embedded:
                if self.file_browser is not None:
                    self.notebook.select(self.file_tab)
                    return
                self.file_placeholder.pack_forget()
                dialog = ttk.Frame(self.file_workspace)
                dialog.pack(fill='both', expand=True)
                self.file_browser = dialog
                self.file_browser_serial = serial
            else:
                dialog = tk.Toplevel(self)
                dialog.title('UBUNDROID ' + VERSION + ' • Scegli destinazione sul telefono')
                dialog.geometry('1000x650')
                dialog.configure(background=PALETTE['card'])
                dialog.minsize(760, 480)
                dialog.transient(self)
                dialog.grab_set()
            current = tk.StringVar(value=initial_path)
            ttk.Label(dialog, textvariable=current, padding=(14, 10), font=self.fonts['bold'], wraplength=1000).pack(fill='x')
            toolbar = ttk.Frame(dialog, padding=6)
            toolbar.pack(fill='x')
            bottom = ttk.Frame(dialog)
            bottom.pack(side='bottom', fill='x')
            panes = ttk.Panedwindow(dialog, orient='horizontal')
            panes.pack(fill='both', expand=True, padx=10)
            if embedded:
                sidebar = ttk.Frame(panes, padding=8, width=176)
                panes.add(sidebar, weight=0)
                ttk.Label(sidebar, text='Telefono', font=self.fonts['bold']).pack(anchor='w', pady=(0, 8))
            treeframe = ttk.Frame(panes)
            panes.add(treeframe, weight=3)
            tree = ttk.Treeview(treeframe, columns=('kind', 'date') if embedded else ('kind',), show='tree headings', selectmode='browse' if picker_folders_only else 'extended')
            tree.heading('#0', text='Nome')
            tree.heading('kind', text='Tipo')
            tree.tag_configure('folder', font=self.fonts['bold'])
            tree.column('kind', width=130, stretch=False)
            if embedded:
                tree.heading('date', text='Modificato il')
                tree.column('date', width=155, stretch=False)
            scroll = ttk.Scrollbar(treeframe, command=tree.yview)
            tree.configure(yscrollcommand=scroll.set)
            scroll.pack(side='right', fill='y')
            tree.pack(fill='both', expand=True)
            preview_state = {'image': None, 'photo': None, 'path': None, 'timer': None, 'visible': False}
            history = {'back': [], 'forward': []}
            if not picker_folders_only:
                preview_frame = ttk.Frame(panes, padding=8)
                panes.add(preview_frame, weight=2)
                preview_state['visible'] = True
                ttk.Label(preview_frame, text='Anteprima immagine').pack(anchor='w')
                preview_note = tk.StringVar(value='Seleziona una sola foto: l’anteprima si carica automaticamente.')
                ttk.Label(preview_frame, textvariable=preview_note, wraplength=300).pack(fill='x', pady=5)
                zoom = tk.DoubleVar(value=100)
                zoom_controls = ttk.Frame(preview_frame)
                zoom_controls.pack(side='bottom', fill='x', pady=(6, 0))
                zoom_label = tk.StringVar(value='Zoom: 100% • Adatta al pannello')
                canvas_frame = ttk.Frame(preview_frame)
                canvas_frame.pack(fill='both', expand=True)
                canvas = tk.Canvas(canvas_frame, background='#2B2B2B', highlightthickness=0, width=300, height=240)
                canvas.grid(row=0, column=0, sticky='nsew')
                xscroll = ttk.Scrollbar(canvas_frame, orient='horizontal', command=canvas.xview)
                yscroll = ttk.Scrollbar(canvas_frame, orient='vertical', command=canvas.yview)
                xscroll.grid(row=1, column=0, sticky='ew')
                yscroll.grid(row=0, column=1, sticky='ns')
                canvas.configure(xscrollcommand=xscroll.set, yscrollcommand=yscroll.set)
                canvas_frame.rowconfigure(0, weight=1)
                canvas_frame.columnconfigure(0, weight=1)
                def draw_preview(_=None):
                    zoom_label.set(f'Zoom: {round(zoom.get())}% • 100% adatta al pannello')
                    image = preview_state['image']
                    if image is None or not dialog.winfo_exists():
                        return
                    dimensions = preview_dimensions(image.size, (canvas.winfo_width(), canvas.winfo_height()), zoom.get())
                    resized = image.resize(dimensions, Image.Resampling.BILINEAR)
                    preview_state['photo'] = ImageTk.PhotoImage(resized, master=dialog)
                    canvas.delete('all')
                    canvas.create_image(0, 0, image=preview_state['photo'], anchor='nw')
                    canvas.configure(scrollregion=(0, 0, *dimensions))
                ttk.Label(zoom_controls, textvariable=zoom_label).pack(anchor='w')
                zoom_slider = ttk.Scale(zoom_controls, from_=25, to=200, variable=zoom, command=draw_preview, state='disabled')
                zoom_slider.pack(fill='x')
                fit_button = ttk.Button(zoom_controls, text='Adatta al pannello', command=lambda: (zoom.set(100), draw_preview()), state='disabled')
                fit_button.pack(anchor='w')
                def viewer_deleted(path):
                    if dialog.winfo_exists() and posixpath.dirname(path) == current.get():
                        name = posixpath.basename(path)
                        state['raw'] = [entry for entry in state['raw'] if entry[1] != name]
                        state['mtimes'].pop(name, None)
                        render_entries()
                def open_image_popup():
                    path = selected_path()
                    item = selected()
                    if not path or not item or item[0] != 'f':
                        return
                    paths = file_gallery_paths([state['entries'][key] for key in tree.get_children() if key in state['entries']], current.get())
                    image = preview_state['image'] if preview_state['path'] == path else None
                    show_image_popup(self, image, posixpath.basename(path), paths=paths, current_path=path,
                                     loader=lambda path: read_phone_file_preview(serial, path),
                                     opener=lambda path: open_phone_file(serial, path, self.cancel_event, self.report_progress),
                                     deleter=lambda path: delete_phone_file(serial, path), on_deleted=viewer_deleted,
                                     task_runner=self.task, can_operate=lambda: not self.busy,
                                     media_loader=lambda path: cache_phone_file(serial, path, self.cancel_event, self.report_progress))
                popup_button = ttk.Button(zoom_controls, text='Apri file in finestra…', style='Filter.TButton', command=open_image_popup, state='disabled')
                popup_button.pack(anchor='w', pady=(4, 0))
                canvas.bind('<Configure>', draw_preview)
            panel_ratio = {'value': self.window_settings.get('file_list_ratio', 0.65)}
            def arrange_panels():
                if not embedded or not dialog.winfo_exists():
                    return
                for index, position in enumerate(workspace_sashes(panes.winfo_width(), preview_state['visible'], panel_ratio['value'])):
                    panes.sashpos(index, position)
            def schedule_layout(_=None):
                self.after(1, arrange_panels)
            def remember_layout(_=None):
                if not embedded or not dialog.winfo_exists():
                    return
                width = panes.winfo_width()
                if preview_state['visible'] and width >= 300:
                    sidebar = workspace_sashes(width)[0]
                    panel_ratio['value'] = (panes.sashpos(1) - sidebar) / (width - sidebar)
                arrange_panels()
            def toggle_preview():
                if preview_state['visible']:
                    panes.forget(preview_frame)
                    preview_state['visible'] = False
                    preview_toggle.configure(text='Mostra anteprima')
                else:
                    panes.add(preview_frame, weight=2)
                    preview_state['visible'] = True
                    preview_toggle.configure(text='Nascondi anteprima')
                if embedded:
                    schedule_layout()
            if embedded:
                def layout():
                    return {'preview_visible': preview_state['visible'], 'file_list_ratio': panel_ratio['value']}
                self.file_layout = layout
                panes.bind('<Configure>', schedule_layout)
                panes.bind('<ButtonRelease-1>', remember_layout)
                # Keep all three panels visible at startup with bounded sash positions.
                self.after(100, arrange_panels)
            note = tk.StringVar(value='Doppio clic per aprire una cartella.')
            ttk.Label(bottom, textvariable=note, padding=8).pack(fill='x')
            buttons = ttk.Frame(bottom, padding=8)
            if not embedded:
                buttons.pack(fill='x')
            state = {'entries': {}, 'loaded': False, 'generation': 0, 'raw': [], 'fetched': False, 'mtimes': {}, 'date_error': False}
            filter_type = tk.StringVar(value='Tutti')
            filter_name = tk.StringVar(value='')
            filter_ext = tk.StringVar(value='')
            filter_hidden = tk.BooleanVar(value=False)
            filter_folders = tk.BooleanVar(value=True)
            filter_order = tk.StringVar(value='Nome A–Z')
            filter_start = tk.StringVar(value='')
            filter_end = tk.StringVar(value='')
            filter_timer = {'id': None}
            def render_entries():
                if not dialog.winfo_exists() or not state['fetched']:
                    return
                try:
                    if embedded and state['date_error'] and (filter_start.get().strip() or filter_end.get().strip() or filter_order.get() in ('Più recente', 'Meno recente')):
                        raise ValueError('Date non disponibili su questo telefono. Premi Aggiorna per riprovare, oppure azzera il filtro data.')
                    visible = filter_file_entries(state['raw'], filter_type.get(), filter_name.get(), filter_ext.get(), filter_hidden.get(), filter_folders.get(), filter_order.get() == 'Nome Z–A', state['mtimes'], filter_start.get(), filter_end.get(), filter_order.get()) if embedded else state['raw']
                except ValueError as exc:
                    note.set(str(exc))
                    return
                state['generation'] += 1
                generation = state['generation']
                state['loaded'] = False
                state['entries'] = {}
                tree.delete(*tree.get_children())
                if not picker_folders_only:
                    preview_state['image'] = None
                    preview_state['photo'] = None
                    preview_state['path'] = None
                    canvas.delete('all')
                    zoom_slider.configure(state='disabled')
                    popup_button.configure(state='disabled')
                    fit_button.configure(state='disabled')
                    preview_note.set('Seleziona una sola immagine per l’anteprima.')
                def add_batch(offset=0):
                    if not dialog.winfo_exists() or state['generation'] != generation:
                        return
                    for index in range(offset, min(offset + 200, len(visible))):
                        kind, name = visible[index]
                        key = str(index)
                        state['entries'][key] = (kind, name)
                        stamp = state['mtimes'].get(name)
                        date_text = datetime.fromtimestamp(stamp).strftime('%d/%m/%Y %H:%M') if stamp is not None else '—'
                        tree.insert('', 'end', iid=key, text=('▸ ' if kind == 'd' else '   ') + name, values=(('Cartella' if kind == 'd' else file_category(name), date_text) if embedded else ('Cartella' if kind == 'd' else file_category(name),)), tags=('folder',) if kind == 'd' else ())
                    if offset + 200 < len(visible):
                        note.set(f'Visualizzazione elementi: {offset + 200} / {len(visible)}…')
                        self.after(1, lambda: add_batch(offset + 200))
                    else:
                        state['loaded'] = True
                        note.set(('Date non disponibili. ' if state['date_error'] else '') + f'{len(visible)} visibili su {len(state["raw"])} elementi nella cartella. Ctrl/Maiusc: selezione multipla.' if embedded else f'{len(visible)} elementi. Doppio clic: apri cartella.')
                add_batch()
            def apply_filters(*_):
                if filter_timer['id'] is not None:
                    self.after_cancel(filter_timer['id'])
                def apply():
                    filter_timer['id'] = None
                    if not dialog.winfo_exists():
                        return
                    if self.busy:
                        filter_timer['id'] = self.after(250, apply)
                        return
                    render_entries()
                filter_timer['id'] = self.after(200, apply)
            def reset_filters():
                filter_type.set('Tutti'); filter_name.set(''); filter_ext.set('')
                filter_hidden.set(False); filter_folders.set(True); filter_order.set('Nome A–Z')
                filter_start.set(''); filter_end.set('')
                apply_filters()
            if embedded:
                filters = ttk.Frame(dialog, padding=(10, 4))
                filters.pack(fill='x', before=panes)
                strip = tk.Canvas(filters, background=PALETTE['card'], highlightthickness=0, height=36)
                strip.pack(fill='x')
                horizontal = ttk.Scrollbar(filters, orient='horizontal', command=strip.xview)
                strip.configure(xscrollcommand=horizontal.set)
                row = ttk.Frame(strip)
                strip.create_window(0, 0, window=row, anchor='nw')
                def size_strip(_=None):
                    if not dialog.winfo_exists():
                        return
                    width, height = row.winfo_reqwidth(), row.winfo_reqheight()
                    strip.configure(height=height, scrollregion=(0, 0, width, height))
                    if width > strip.winfo_width():
                        horizontal.pack(fill='x')
                    else:
                        horizontal.pack_forget()
                        strip.xview_moveto(0)
                row.bind('<Configure>', size_strip)
                strip.bind('<Configure>', size_strip)
                strip.bind('<Shift-MouseWheel>', lambda event: strip.xview_scroll(-1 if event.delta > 0 else 1, 'units'))
                def label(text):
                    ttk.Label(row, text=text).pack(side='left', padx=(8, 3))
                label('Tipo')
                type_box = ttk.Combobox(row, textvariable=filter_type, values=['Tutti', *FILE_CATEGORIES, 'Altri file'], state='readonly', width=14)
                type_box.pack(side='left')
                type_box.bind('<<ComboboxSelected>>', apply_filters)
                label('Nome')
                ttk.Entry(row, textvariable=filter_name, width=16).pack(side='left')
                label('Estensioni')
                ttk.Entry(row, textvariable=filter_ext, width=9).pack(side='left')
                calendar_state = {'popup': None}
                def open_calendar(field, variable):
                    old = calendar_state['popup']
                    if old is not None and old.winfo_exists():
                        old.destroy()
                    calendar_state['popup'] = show_date_picker(field, variable, apply_filters)
                for title, variable in (('Dal', filter_start), ('Al', filter_end)):
                    label(title)
                    field = ttk.Entry(row, textvariable=variable, width=10)
                    field.pack(side='left')
                    field.bind('<Return>', apply_filters)
                    ttk.Button(row, text='Calendario', style='Filter.TButton', command=lambda field=field, variable=variable: open_calendar(field, variable)).pack(side='left', padx=(2, 4))
                ttk.Button(row, text='Applica', style='Filter.TButton', command=apply_filters).pack(side='left', padx=3)
                label('Ordine')
                order_box = ttk.Combobox(row, textvariable=filter_order, values=['Più recente', 'Meno recente', 'Nome A–Z', 'Nome Z–A'], state='readonly', width=12)
                order_box.pack(side='left')
                order_box.bind('<<ComboboxSelected>>', apply_filters)
                ttk.Checkbutton(row, text='Nascosti', variable=filter_hidden, command=apply_filters).pack(side='left', padx=5)
                ttk.Checkbutton(row, text='Cartelle', variable=filter_folders, command=apply_filters).pack(side='left', padx=5)
                ttk.Button(row, text='Azzera filtri', style='Filter.TButton', command=reset_filters).pack(side='left', padx=4)
                filter_name.trace_add('write', apply_filters)
                filter_ext.trace_add('write', apply_filters)
            def load(path, record=True):
                if self.busy:
                    return
                path = remote_path(path)
                if record and state['loaded'] and path != current.get():
                    history['back'].append(current.get())
                    history['forward'].clear()
                state['loaded'] = False
                state['entries'] = {}
                state['raw'] = []
                state['mtimes'] = {}
                state['date_error'] = False
                state['fetched'] = False
                state['generation'] += 1
                current.set(path)
                if not picker_folders_only:
                    preview_state['image'] = None
                    preview_state['photo'] = None
                    preview_state['path'] = None
                    zoom_slider.configure(state='disabled')
                    popup_button.configure(state='disabled')
                    fit_button.configure(state='disabled')
                    canvas.delete('all')
                    preview_note.set('Seleziona una sola foto: l’anteprima si carica automaticamente.')
                tree.delete(*tree.get_children())
                note.set('Lettura cartella in corso… Attendi.')
                entries = []
                def fetch():
                    if embedded:
                        try:
                            found, dates = parse_dated_listing(run(['adb', '-s', serial, 'shell', listing_command(path, with_dates=True)], timeout=60, raw=True))
                            state['mtimes'] = dates
                        except RuntimeError:
                            state['date_error'] = True
                            found = parse_listing(run(['adb', '-s', serial, 'shell', listing_command(path)], timeout=60, raw=True))
                    else:
                        found = parse_listing(run(['adb', '-s', serial, 'shell', listing_command(path)], timeout=60, raw=True))
                    entries.extend(item for item in found if not picker_folders_only or item[0] == 'd')
                    return f'Cartella letta: {path} — {len(entries)} elementi.'
                def filled(_):
                    if not dialog.winfo_exists():
                        return
                    current.set(path)
                    state['raw'] = entries
                    state['fetched'] = True
                    render_entries()
                def failed(error):
                    if dialog.winfo_exists():
                        state['loaded'] = False
                        note.set('Lettura non riuscita. Premi Riprova o scegli un’altra cartella.')
                self.task('Lettura cartella del telefono', fetch, filled, on_error=failed, quiet=True)
            def selected():
                keys = tree.selection()
                return state['entries'].get(keys[0]) if keys else None
            def open_folder(_=None):
                item = selected()
                if item and item[0] == 'd':
                    load(posixpath.join(current.get(), item[1]))
                elif item and item[0] == 'f' and not picker_folders_only:
                    open_image_popup()
            def choose(folder_only):
                if self.busy or not state['loaded']:
                    return
                if len(tree.selection()) > 1:
                    messagebox.showinfo('Selezione singola', 'Per scegliere un percorso seleziona un solo elemento. Per più file usa Scarica sul PC.', parent=dialog)
                    return
                item = selected()
                path = current.get()
                if item:
                    if (folder_only or picker_folders_only) and item[0] != 'd':
                        messagebox.showinfo('Scegli una cartella', 'Per inviare seleziona una cartella, oppure togli la selezione per usare quella corrente.', parent=dialog)
                        return
                    path = posixpath.join(path, item[1])
                dialog.destroy()
                on_pick(path)
            def ready():
                if self.busy or not state['loaded']:
                    note.set('Operazione in corso… Attendi il completamento e riprova.')
                    return False
                return True
            def selected_path():
                if not ready():
                    return None
                if len(tree.selection()) > 1:
                    messagebox.showinfo('Selezione singola', 'Questa funzione richiede un solo elemento.', parent=dialog)
                    return None
                item = selected()
                if not item:
                    messagebox.showinfo('Seleziona un elemento', 'Seleziona un file o una cartella nell’elenco.', parent=dialog)
                    return None
                return posixpath.join(current.get(), item[1])
            def completed(output):
                if dialog.winfo_exists():
                    messagebox.showinfo('Operazione completata', output, parent=dialog)
                    load(current.get())
            def operation_failed(error):
                if dialog.winfo_exists():
                    note.set('Operazione non riuscita. I dettagli sono mostrati nel messaggio di errore.')
            def execute(action, source, target=None):
                def begin():
                    command = mutation_command(action, source, target)
                    labels = {'mkdir': 'Creazione cartella', 'move': 'Spostamento / rinomina', 'delete': 'Cancellazione'}
                    label = labels[action]
                    def perform():
                        run(['adb', '-s', serial, 'shell', command], timeout=120)
                        return label + ' completata:\n' + (target or source)
                    note.set(label + ' in corso… Attendi.')
                    self.task(label, perform, completed, on_error=operation_failed)
                self.guarded(begin)
            def new_folder():
                if not ready():
                    return
                name = simpledialog.askstring('Nuova cartella', 'Nome della cartella:', parent=dialog)
                if name is not None:
                    self.guarded(lambda: execute('mkdir', child_path(current.get(), name)))
            def rename():
                source = selected_path()
                if not source:
                    return
                name = simpledialog.askstring('Rinomina', 'Nuovo nome:', initialvalue=posixpath.basename(source), parent=dialog)
                if name is not None:
                    self.guarded(lambda: execute('move', source, child_path(current.get(), name)))
            def selected_paths():
                if not ready():
                    return []
                paths = [posixpath.join(current.get(), state['entries'][key][1]) for key in tree.selection() if key in state['entries']]
                if not paths:
                    messagebox.showinfo('Seleziona elementi', 'Seleziona uno o più file o cartelle. Usa Ctrl o Maiusc per la selezione multipla.', parent=dialog)
                return paths
            def execute_batch(action, paths, folder=None):
                label = 'Spostamento' if action == 'move' else 'Cancellazione'
                def perform(path):
                    target = posixpath.join(folder, posixpath.basename(path)) if folder else None
                    run(['adb', '-s', serial, 'shell', mutation_command(action, path, target)], timeout=120)
                self.task(label, lambda: batch_operation(paths, perform, label), completed, on_error=operation_failed)
            def move():
                paths = selected_paths()
                if not paths:
                    return
                def picked(folder):
                    if not dialog.winfo_exists():
                        return
                    if not embedded:
                        dialog.grab_set()
                    if messagebox.askokcancel('Sposta sul telefono', f'Spostare {len(paths)} elementi in:\n{folder}\n\nLe destinazioni omonime saranno rifiutate.', parent=dialog):
                        execute_batch('move', paths, folder)
                self.browse_phone(on_pick=picked, picker_folders_only=True)
            def delete():
                paths = selected_paths()
                if not paths:
                    return
                warning = (f'Eliminare definitivamente {len(paths)} elementi dal telefono?\n\n' + '\n'.join(paths[:10])
                           + (f'\n… e altri {len(paths)-10} elementi' if len(paths) > 10 else '')
                           + '\n\nPer le cartelle verrà eliminato anche tutto il contenuto. Questa operazione non usa il cestino.')
                if messagebox.askyesno('Conferma cancellazione definitiva', warning, default='no', parent=dialog):
                    execute_batch('delete', paths)
            def download():
                paths = selected_paths()
                if not paths:
                    return
                destination = filedialog.askdirectory(title='Cartella di destinazione sul PC', parent=dialog)
                if not destination:
                    return
                if not messagebox.askokcancel('Scarica sul PC', f'Copiare {len(paths)} elementi in:\n{destination}\n\nEventuali file omonimi possono essere sovrascritti.', parent=dialog):
                    return
                def copy():
                    position = [0]
                    def pull_one(path):
                        position[0] += 1
                        name = posixpath.basename(path)
                        target = os.path.join(destination, name)
                        existed = os.path.lexists(target)
                        total = remote_file_size(serial, path)
                        count, index = len(paths), position[0]
                        def tick():
                            self.report_progress(progress_text('Download', index, count, name, local_size(target), total))
                        try:
                            run_cancellable(['adb', '-s', serial, 'pull', path, destination], self.cancel_event, on_tick=tick)
                        except Cancelled:
                            if not existed:
                                remove_local(target)
                            raise
                    result = batch_operation(paths, pull_one, 'Download')
                    return result + '\nCartella sul PC: ' + destination
                def downloaded(output):
                    if dialog.winfo_exists():
                        note.set(output.replace('\n', ' • '))
                        messagebox.showinfo('Download completato', output, parent=dialog)
                note.set('Download sul PC in corso… Attendi.')
                self.task('Download sul PC', copy, downloaded, on_error=operation_failed, cancellable=True)
            def upload():
                if not ready():
                    return
                source = filedialog.askopenfilename(title='File da inviare al telefono', parent=dialog)
                if not source:
                    return
                def picked(folder):
                    if not dialog.winfo_exists():
                        return
                    target = posixpath.join(folder, os.path.basename(source))
                    def copy():
                        run(['adb', '-s', serial, 'shell', 'test -d ' + shlex.quote(folder)], timeout=10)
                        try:
                            existed = run(['adb', '-s', serial, 'shell', f'test -e {shlex.quote(target)} && echo si || echo no'], timeout=10) == 'si'
                        except RuntimeError:
                            existed = True  # unknown: never delete anything on cancel
                        total = os.path.getsize(source)
                        name = os.path.basename(source)
                        def tick():
                            done = remote_file_size(serial, target) or 0
                            self.report_progress(progress_text('Invio', 1, 1, name, done, total))
                        try:
                            run_cancellable(['adb', '-s', serial, 'push', source, folder + '/'], self.cancel_event, on_tick=tick, interval=2)
                        except Cancelled:
                            if not existed:
                                try:
                                    run(['adb', '-s', serial, 'shell', 'rm -f ' + shlex.quote(target)], timeout=10)
                                except RuntimeError:
                                    pass
                            raise Cancelled('Invio annullato. Il file parziale sul telefono è stato rimosso se non esisteva già.') from None
                        return 'File inviato sul telefono:\n' + target
                    if messagebox.askokcancel('Invia file al telefono', 'Destinazione:\n' + target + '\n\nUn file omonimo può essere sovrascritto. Procedere?', parent=dialog):
                        self.task('Invio file', copy, completed, on_error=operation_failed, cancellable=True)
                self.browse_phone(on_pick=picked, picker_folders_only=True, initial_path=current.get())
            def preview():
                if not dialog.winfo_exists():
                    return
                if self.busy or not state['loaded']:
                    preview_note.set('Operazione in corso… L’anteprima attende il completamento.')
                    return
                path = selected_path()
                if not path:
                    return
                item = selected()
                if item[0] != 'f' or posixpath.splitext(path)[1].lower() not in PREVIEW_EXTENSIONS:
                    preview_note.set('Anteprima disponibile per JPG, PNG, WebP, BMP e GIF (primo fotogramma).')
                    return
                holder = {}
                generation = state['generation']
                def fetch_image():
                    holder['image'] = read_phone_image(serial, path)
                    return 'Anteprima pronta: ' + posixpath.basename(path)
                def shown(_):
                    if dialog.winfo_exists() and generation == state['generation'] and len(tree.selection()) == 1 and selected() is not None and posixpath.join(current.get(), selected()[1]) == path:
                        if embedded and not preview_state['visible']:
                            toggle_preview()
                        preview_state['image'] = holder['image']
                        preview_state['path'] = path
                        preview_note.set(posixpath.basename(path))
                        zoom_slider.configure(state='normal')
                        popup_button.configure(state='normal')
                        fit_button.configure(state='normal')
                        zoom.set(100)
                        draw_preview()
                def preview_failed(error):
                    if dialog.winfo_exists():
                        preview_note.set('Anteprima non riuscita. Puoi aprire il file nella finestra e usare Apri con Ubuntu.')
                        popup_button.configure(state='normal')
                preview_note.set('Caricamento anteprima… Attendi.')
                preview_state['image'] = None
                preview_state['photo'] = None
                preview_state['path'] = None
                canvas.delete('all')
                zoom_slider.configure(state='disabled')
                popup_button.configure(state='disabled')
                fit_button.configure(state='disabled')
                self.task('Caricamento anteprima', fetch_image, shown, on_error=preview_failed, quiet=True)
            def auto_preview(_=None):
                if picker_folders_only or not dialog.winfo_exists():
                    return
                if preview_state['timer'] is not None:
                    self.after_cancel(preview_state['timer'])
                    preview_state['timer'] = None
                def attempt():
                    preview_state['timer'] = None
                    if not dialog.winfo_exists():
                        return
                    keys = tree.selection()
                    item = selected()
                    if len(keys) != 1 or not item or item[0] != 'f':
                        preview_note.set('Seleziona una sola immagine per l’anteprima.')
                        return
                    path = posixpath.join(current.get(), item[1])
                    popup_button.configure(state='normal')
                    if posixpath.splitext(path)[1].lower() not in PREVIEW_EXTENSIONS:
                        preview_state['image'] = None
                        preview_state['photo'] = None
                        preview_state['path'] = None
                        canvas.delete('all')
                        zoom_slider.configure(state='disabled')
                        fit_button.configure(state='disabled')
                        preview_note.set('Usa Apri file in finestra oppure il doppio clic. Da lì puoi aprire il file con Ubuntu o eliminarlo dal telefono.')
                        return
                    if preview_state['path'] == path:
                        return
                    if self.busy or not state['loaded']:
                        preview_state['timer'] = self.after(250, attempt)
                        return
                    preview()
                preview_state['timer'] = self.after(400, attempt)
            if not picker_folders_only:
                actions = ttk.Frame(bottom, padding=6)
                actions.pack(fill='x')
                transfers = ttk.Frame(actions)
                transfers.pack(fill='x', pady=(0, 4))
                ttk.Label(transfers, text='Trasferimento', width=16, font=self.fonts['bold']).pack(side='left')
                ttk.Button(transfers, text='Invia al telefono…', style='Filter.TButton', command=upload).pack(side='left', padx=(0, 5))
                ttk.Button(transfers, text='Scarica sul PC…', style='Filter.TButton', command=download).pack(side='left', padx=(0, 5))
                ttk.Button(transfers, text='Ingrandisci finestra', style='Filter.TButton', command=self.maximize_window).pack(side='right')
                editing = ttk.Frame(actions)
                editing.pack(fill='x')
                ttk.Label(editing, text='File e cartelle', width=16, font=self.fonts['bold']).pack(side='left')
                ttk.Button(editing, text='Apri file…', command=open_image_popup, style='Filter.TButton').pack(side='left', padx=(0, 5))
                for title, command in [('Nuova cartella', new_folder), ('Rinomina', rename), ('Sposta in…', move), ('Cancella', delete)]:
                    ttk.Button(editing, text=title, command=command, style='Danger.TButton' if title == 'Cancella' else 'Filter.TButton').pack(side='left', padx=(0, 5))
            def close():
                if preview_state['timer'] is not None:
                    self.after_cancel(preview_state['timer'])
                dialog.destroy()
            if not embedded:
                dialog.protocol('WM_DELETE_WINDOW', close)
            def navigate(direction):
                if not ready():
                    return
                target = navigation_target(current.get(), direction, history['back'], history['forward'])
                if target is not None:
                    load(target, record=False)
            if embedded:
                ttk.Button(toolbar, text='Indietro', style='Filter.TButton', command=lambda: navigate('back')).pack(side='left', padx=(0, 4))
                ttk.Button(toolbar, text='Avanti', style='Filter.TButton', command=lambda: navigate('forward')).pack(side='left', padx=(0, 4))
                for label, folder in [('Memoria interna', '/sdcard'), ('Foto', '/sdcard/DCIM'), ('Immagini', '/sdcard/Pictures'), ('Video', '/sdcard/Movies'), ('Musica', '/sdcard/Music'), ('Documenti', '/sdcard/Documents'), ('Download', '/sdcard/Download')]:
                    ttk.Button(sidebar, text=label, style='Filter.TButton', command=lambda folder=folder: load(folder)).pack(fill='x', pady=3)
            ttk.Button(toolbar, text='Cartella superiore', style='Filter.TButton', command=lambda: load(posixpath.dirname(current.get()) if current.get() != '/sdcard' else '/sdcard')).pack(side='left')
            if not embedded:
                ttk.Button(toolbar, text='Memoria interna', command=lambda: load('/sdcard')).pack(side='left', padx=6)
            if not embedded:
                ttk.Button(toolbar, text='Apri cartella', command=open_folder).pack(side='left')
            ttk.Button(toolbar, text='Aggiorna cartella' if embedded else 'Riprova', style='Filter.TButton', command=lambda: load(current.get())).pack(side='left', padx=6)
            if not picker_folders_only:
                ttk.Button(toolbar, text='Seleziona tutto', style='Filter.TButton', command=lambda: tree.selection_set(tree.get_children())).pack(side='left', padx=4)
                preview_toggle = ttk.Button(toolbar, text='Nascondi anteprima', style='Filter.TButton', command=toggle_preview)
                preview_toggle.pack(side='left', padx=4)

            if not embedded:
                ttk.Button(buttons, text='Usa questa cartella' if picker_folders_only else 'Usa cartella corrente per invio', command=lambda: (tree.selection_remove(*tree.selection()), choose(True))).pack(side='left')
                ttk.Button(buttons, text='Scegli elemento', command=lambda: choose(False)).pack(side='left', padx=6)
                ttk.Button(buttons, text='Annulla', command=close).pack(side='right')
            tree.bind('<Double-1>', open_folder)
            tree.bind('<Return>', open_folder)
            tree.bind('<BackSpace>', lambda _: load(posixpath.dirname(current.get()) if current.get() != '/sdcard' else '/sdcard'))
            tree.bind('<F5>', lambda _: load(current.get()))
            if not embedded:
                dialog.bind('<Escape>', lambda _: close())
            if not picker_folders_only:
                tree.bind('<<TreeviewSelect>>', auto_preview)
            load(initial_path)
        self.guarded(start)

    def open_wifi_wizard(self, reconnect=False):
        previous = getattr(self, 'wifi_wizard', None)
        if previous is not None and previous.winfo_exists():
            previous.lift()
            return
        dialog = tk.Toplevel(self)
        self.wifi_wizard = dialog
        dialog.title('UBUNDROID ' + VERSION + ' • Connessione Wi-Fi guidata')
        dialog.geometry('760x620')
        dialog.minsize(620, 540)
        container = ttk.Frame(dialog, padding=20)
        container.pack(fill='both', expand=True)
        title = tk.StringVar()
        status = tk.StringVar(value='')
        ttk.Label(container, textvariable=title, font=self.fonts['heading']).pack(anchor='w')
        content = ttk.Frame(container)
        content.pack(fill='both', expand=True, pady=12)
        ttk.Label(container, textvariable=status, wraplength=680, font=self.fonts['bold']).pack(fill='x', pady=8)
        ttk.Button(container, text='Chiudi procedura', command=dialog.destroy).pack(anchor='e')
        values = {'host': self.window_settings.get('wifi_host', '') if reconnect else '',
                  'guid': self.window_settings.get('wifi_guid', '') if reconnect else '', 'step': 0, 'choices': {}}
        address = tk.StringVar()
        code = tk.StringVar()
        selection = tk.StringVar()
        def alive():
            return bool(dialog.winfo_exists())
        def error(text):
            if alive():
                status.set('Operazione non riuscita. ' + text + '\nCorreggi i dati o premi Cerca di nuovo.')
        def task(label, work, callback):
            if self.busy:
                status.set('Attendi il completamento dell’operazione corrente e riprova.')
                return
            status.set(label + '… Attendi.')
            step = values['step']
            self.task(label, work, lambda result: callback(result) if alive() and values['step'] == step else None, on_error=error)
        def text(message):
            ttk.Label(content, text=message, justify='left', wraplength=680).pack(anchor='w', pady=(0,12))
        def button(label, command, accent=False):
            ttk.Button(content, text=label, command=command, style='Accent.TButton' if accent else 'TButton').pack(anchor='w', pady=5)
        def show(step):
            values['step'] = step
            for child in content.winfo_children():
                child.destroy()
            titles = ['1 di 3 — Prepara il telefono', '2 di 3 — Associa il telefono', '3 di 3 — Collega il telefono', 'Telefono collegato via Wi-Fi']
            title.set(titles[step])
            if step == 0:
                text('1. Collega PC e telefono alla stessa rete Wi-Fi.\n2. Sul telefono apri Impostazioni → Sistema → Opzioni sviluppatore.\n3. Attiva Debug Wi-Fi / Debug wireless e premi Consenti.\n4. Tocca il testo della voce per aprirne i dettagli.\n5. Scegli Associa dispositivo con codice di associazione e lascia aperta la finestra del codice.')
                button('Il telefono è pronto — Cerca', lambda: (show(1), search_pair()), True)
                text('Se il telefono è già associato, puoi passare direttamente alla connessione.')
                button('Ho già associato il telefono', lambda: (show(2), search_connection()))
            elif step in (1,2):
                text('Lascia aperta sul telefono la finestra con il codice. UBUNDROID cerca automaticamente la porta di associazione.' if step == 1 else 'Torna alla schermata principale Debug Wi-Fi e lascialo attivo. UBUNDROID cerca la porta di connessione e verifica il telefono.')
                ttk.Label(content, text='Telefono trovato in rete (se sono presenti più telefoni, scegli il tuo)').pack(anchor='w')
                combo = ttk.Combobox(content, textvariable=selection, values=list(values['choices']), state='readonly', width=65)
                combo.pack(fill='x', pady=5)
                def pick(_=None):
                    item = values['choices'].get(selection.get())
                    if item:
                        address.set(item['address'])
                combo.bind('<<ComboboxSelected>>', pick)
                ttk.Label(content, text='IP:porta di associazione' if step == 1 else 'IP:porta di connessione — solo se la ricerca automatica non trova il telefono').pack(anchor='w', pady=(8,0))
                ttk.Entry(content, textvariable=address, width=32).pack(anchor='w', pady=5)
                if step == 1:
                    ttk.Label(content, text='Codice di associazione a sei cifre').pack(anchor='w', pady=(8,0))
                    ttk.Entry(content, textvariable=code, show='•', width=18).pack(anchor='w', pady=5)
                    button('Associa e collega automaticamente', pair_device, True)
                    button('Cerca di nuovo', search_pair)
                else:
                    button('Collega il telefono', connect_device, True)
                    button('Cerca di nuovo', search_connection)
                    button('Prima associazione…', lambda: show(0))
                    text('Se la ricerca non trova il telefono, copia qui Indirizzo IP e porta dalla schermata principale Debug Wi-Fi. La porta è diversa da quella della finestra del codice.')
            else:
                text('Connessione verificata e telefono selezionato. Puoi scollegare il cavo USB e usare File, informazioni e controllo schermo.\nPer le prossime volte attiva Debug Wi-Fi sul telefono e premi Riconnetti telefono: non serve un nuovo codice finché l’associazione resta valida.')
                def files():
                    self.notebook.select(self.file_tab)
                    dialog.destroy()
                    self.after_idle(self.ensure_file_browser)
                button('Apri File', files, True)
        def discovered(items, pairing=False):
            values['choices'] = {item['name'] + ' — ' + item['address']: item for item in items}
            selection.set('')
            if len(items) == 1:
                selection.set(next(iter(values['choices'])))
                address.set(items[0]['address'])
            else:
                address.set('')
            show(1 if pairing else 2)
            status.set('Telefono trovato. Inserisci il codice e premi Associa.' if pairing and len(items)==1 else 'Scegli il tuo telefono nell’elenco.' if items else 'Ricerca automatica non disponibile o nessun telefono trovato. Puoi riprovare oppure inserire IP:porta dal telefono.')
        def search_pair():
            def work():
                try:
                    return parse_mdns_services(run(['adb','mdns','services'],timeout=8), 'pairing')
                except RuntimeError:
                    return []
            task('Ricerca del telefono da associare', work, lambda items: discovered(items, True))
        def pair_device():
            if self.busy:
                status.set('Operazione in corso… Attendi.')
                return
            try:
                target = endpoint(address.get())
                secret = code.get().strip()
                if not re.fullmatch(r'\d{6}', secret):
                    raise ValueError('Inserisci il codice di sei cifre mostrato sul telefono.')
            except ValueError as exc:
                error(str(exc)); return
            code.set('')
            def paired(output):
                values['host'] = target.rsplit(':',1)[0]
                values['guid'] = paired_identity(output)
                values['choices'] = {}
                address.set('')
                show(2)
                search_connection()
            task('Associazione del telefono', lambda: check_pair_output(run(['adb','pair',target],input_text=secret+'\n',timeout=25)), paired)
        def connected(result):
            target, output = result
            self.fill_devices(output)
            label = next((label for label,item in self.devices.items() if item == (target,'device')), None)
            if label is None:
                error('Il telefono non risulta ancora pronto. Premi Cerca di nuovo.'); return
            self.selected.set(label)
            self.update_connection_ui()
            host = target.rsplit(':',1)[0] if ':' in target else values['host']
            self.window_settings['wifi_host'] = host
            self.window_settings['wifi_guid'] = values['guid']
            self.save_wifi_preferences()
            show(3)
            status.set('Wi-Fi connesso — ' + target)
        def connect_device():
            try:
                target = endpoint(address.get())
            except ValueError as exc:
                error(str(exc)); return
            def work():
                check_connect_output(run(['adb','connect',target],timeout=20))
                output = run(['adb','devices','-l'],timeout=10)
                if not any(serial==target and state=='device' for serial,state,_ in parse_devices(output)):
                    raise RuntimeError('Connessione avviata ma telefono non pronto. Verifica Debug Wi-Fi e riprova.')
                return target, output
            task('Connessione e verifica del telefono', work, connected)
        def search_connection():
            def work():
                output = run(['adb','devices','-l'],timeout=10)
                ready = ready_wifi_devices(output,values['host'],values['guid'])
                if len(ready)==1:
                    return 'ready', (ready[0],output)
                services=[]
                for attempt in range(3):
                    try:
                        services=wifi_candidates(parse_mdns_services(run(['adb','mdns','services'],timeout=8),'connect'),values['host'],values['guid'])
                    except RuntimeError:
                        break
                    if services:
                        break
                    if attempt<2:
                        threading.Event().wait(1)
                return 'services',services
            def found(result):
                kind, data = result
                if kind=='ready':
                    connected(data)
                else:
                    discovered(data)
                    if len(data)==1:
                        connect_device()
            task('Ricerca della connessione Wi-Fi',work,found)
        show(2 if reconnect else 0)
        if reconnect:
            search_connection()

    def save_wifi_preferences(self):
        try:
            path = window_settings_path()
            data = read_window_settings(path)
            for key in ('wifi_host','wifi_guid'):
                data[key] = self.window_settings.get(key, '')
            os.makedirs(os.path.dirname(path),exist_ok=True)
            with open(path,'w',encoding='utf-8') as stream:
                json.dump(data,stream)
        except OSError:
            pass

    def disconnect(self):
        def start():
            address = self.serial()
            if self.transports.get(address) != 'Wi-Fi':
                raise RuntimeError('Seleziona un telefono collegato via Wi-Fi.')
            self.task('Disconnessione Wi-Fi', lambda: run(['adb', 'disconnect', address]), lambda _: self.refresh())
        self.guarded(start)

    def bluetooth_send(self):
        source = filedialog.askopenfilename(title='File da inviare via Bluetooth')
        if source:
            self.launch(['blueman-sendto', source])

if __name__ == '__main__':
    App().mainloop()
