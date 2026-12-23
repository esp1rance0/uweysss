"""
Uweysss — загрузчик видео с YouTube и Twitch (Linux-версия).
Автоматически устанавливает зависимости (включая FFmpeg).
Настройки: тема, папка загрузки, кодек.
"""

import subprocess
import sys
import os
import json
import shutil

# ============================================================
#  АВТОУСТАНОВКА И АВТООБНОВЛЕНИЕ ЗАВИСИМОСТЕЙ (Linux)
# ============================================================

REQUIRED_PACKAGES = ["customtkinter", "yt-dlp", "imageio-ffmpeg"]

def _is_installed(pkg_name: str) -> bool:
    import importlib.util
    module_name = pkg_name.replace("-", "_")
    return importlib.util.find_spec(module_name) is not None

def _in_venv() -> bool:
    return sys.prefix != getattr(sys, "base_prefix", sys.prefix)

def _pip_install_args(pkg_name: str) -> list:
    """Подбирает аргументы pip с учётом окружения Linux."""
    base = [sys.executable, "-m", "pip", "install", "--upgrade", "--quiet", pkg_name]
    if _in_venv():
        return base
    # Вне venv — пробуем --user (обходит PEP 668 в большинстве случаев)
    return base[:4] + ["--user"] + base[4:]

def install_or_update(pkg_name: str) -> bool:
    action = "Обновляю" if _is_installed(pkg_name) else "Устанавливаю"
    print(f"{action} {pkg_name}...")
    try:
        subprocess.check_call(
            _pip_install_args(pkg_name),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
        )
        print(f"{pkg_name} — готово")
        return True
    except subprocess.CalledProcessError:
        # Последняя попытка: --break-system-packages (грубо, но работает)
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "--upgrade",
                 "--break-system-packages", "--quiet", pkg_name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
            )
            print(f"{pkg_name} — готово (break-system-packages)")
            return True
        except subprocess.CalledProcessError:
            print(f"Не удалось установить/обновить {pkg_name}")
            return False

def ensure_dependencies() -> bool:
    print("=" * 60)
    print("Проверка и обновление зависимостей...")
    print("=" * 60)

    # Проверяем tkinter (на Linux часто не установлен)
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print("\nОШИБКА: не установлен tkinter.")
        print("Установи его командой:")
        print("  Ubuntu/Debian:  sudo apt install python3-tk")
        print("  Fedora:         sudo dnf install python3-tkinter")
        print("  Arch:           sudo pacman -S tk")
        return False

    all_ok = True
    for pkg in REQUIRED_PACKAGES:
        if not install_or_update(pkg):
            all_ok = False

    if all_ok:
        print("\nВсе зависимости готовы. Запускаю...\n")
    else:
        print("\nНекоторые пакеты не удалось установить/обновить.")
    return all_ok


# ============================================================
#  НАСТРОЙКИ (XDG-совместимые)
# ============================================================

def get_settings_path() -> str:
    """Путь к файлу настроек по XDG-стандарту."""
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    folder = os.path.join(base, "uweysss")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "settings.json")

def get_default_download_folder() -> str:
    """Папка загрузок с учётом XDG."""
    xdg = os.environ.get("XDG_DOWNLOAD_DIR")
    if xdg and os.path.isdir(xdg):
        return os.path.join(xdg, "Uweysss")
    downloads = os.path.join(os.path.expanduser("~"), "Downloads")
    if not os.path.isdir(downloads):
        os.makedirs(downloads, exist_ok=True)
    return os.path.join(downloads, "Uweysss")

DEFAULT_SETTINGS = {
    "theme": "Тёмная",
    "download_folder": get_default_download_folder(),
    "codec": "H.264 (совместимый)",
}

def load_settings() -> dict:
    path = get_settings_path()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {**DEFAULT_SETTINGS, **data}
        except Exception:
            pass
    return dict(DEFAULT_SETTINGS)

def save_settings(settings: dict):
    path = get_settings_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ============================================================
#  ЗАПУСК: проверка зависимостей (только для .py)
# ============================================================

if __name__ == "__main__":
    if not getattr(sys, "frozen", False):
        if not ensure_dependencies():
            input("\nНажми Enter, чтобы выйти...")
            sys.exit(1)

# ============================================================
#  ИМПОРТЫ
# ============================================================

import customtkinter as ctk
import yt_dlp
import threading
import random
import datetime
from tkinter import messagebox, filedialog
import imageio_ffmpeg


# ============================================================
#  ТЕМЫ
# ============================================================

THEMES = {
    "Тёмная": {
        "bg_dark":      "#0b1a2b",
        "bg_panel":     "#132a45",
        "accent_red":   "#c0392b",
        "accent":       "#27ae60",
        "accent_gold":  "#f1c40f",
        "text_light":   "#ecf0f1",
        "input_bg":     "#0d2137",
        "muted":        "#7f8c8d",
    },
    "Зелёная": {
        "bg_dark":      "#0a1f12",
        "bg_panel":     "#123524",
        "accent_red":   "#e67e22",
        "accent":       "#2ecc71",
        "accent_gold":  "#f1c40f",
        "text_light":   "#eafaf1",
        "input_bg":     "#0d2b1a",
        "muted":        "#7d9b88",
    },
    "Синяя": {
        "bg_dark":      "#0a1426",
        "bg_panel":     "#12233f",
        "accent_red":   "#e74c3c",
        "accent":       "#3498db",
        "accent_gold":  "#f39c12",
        "text_light":   "#eaf2fb",
        "input_bg":     "#0d1a30",
        "muted":        "#7f8fa6",
    },
}

SNOW_CHARS = ["*", ".", "+", "o"]

# Linux-шрифты (Segoe UI нет в системе — используем DejaVu Sans)
FONT_MAIN = "DejaVu Sans"


# ============================================================
#  СНЕЖИНКА
# ============================================================

class Snowflake:
    def __init__(self, parent, w, h):
        self.parent = parent
        self.w, self.h = w, h
        self.x = random.randint(0, w)
        self.y = random.randint(-h, 0)
        self.size = random.randint(10, 22)
        self.speed = random.uniform(1, 3)
        self.drift = random.uniform(-0.5, 0.5)
        self.char = random.choice(SNOW_CHARS)
        self.color = random.choice(["#ffffff", "#dfefff", "#f1c40f", "#a8dadc"])
        self.label = ctk.CTkLabel(
            parent,
            text=self.char,
            font=(FONT_MAIN, self.size),
            text_color=self.color,
            fg_color="transparent",
        )
        self.label.place(x=int(self.x), y=int(self.y))

    def move(self):
        self.y += self.speed
        self.x += self.drift
        if self.y > self.h:
            self.y = -10
            self.x = random.randint(0, self.w)
        self.label.place(x=int(self.x), y=int(self.y))


# ============================================================
#  ПРИЛОЖЕНИЕ
# ============================================================

class UweysssApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.settings = load_settings()
        self.theme = THEMES.get(self.settings["theme"], THEMES["Тёмная"])

        self.title("Uweysss")
        self.geometry("900x740")
        self.minsize(780, 660)

        self.download_folder = self.settings["download_folder"]
        os.makedirs(self.download_folder, exist_ok=True)

        self._snowflakes = []
        self._file_widgets = []
        self._log_lines = []

        self.ffmpeg_path = self._get_ffmpeg_path()

        self.configure(fg_color=self.theme["bg_dark"])

        self._build_ui()
        self.after(150, self._start_snow)
        self.refresh_file_list()

        self._log("Приложение запущено")
        self._log(f"ОС: {sys.platform}")
        self._log(f"yt-dlp: {yt_dlp.version.__version__}")
        self._log(f"FFmpeg: {self.ffmpeg_path}")
        self._log(f"Тема: {self.settings['theme']}")
        self._log(f"Папка: {self.download_folder}")

    # ---------- FFmpeg ----------
    def _get_ffmpeg_path(self) -> str:
        try:
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception as e:
            self._log(f"Ошибка FFmpeg: {e}")
            return ""

    # ---------- Открытие файлов / папок (Linux) ----------
    def _open_path(self, path: str):
        """Открывает файл или папку через xdg-open."""
        opener = shutil.which("xdg-open")
        if not opener:
            messagebox.showerror(
                "Ошибка",
                "xdg-open не найден. Установи:\n"
                "  sudo apt install xdg-utils"
            )
            return
        try:
            subprocess.Popen([opener, path],
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось открыть: {e}")

    # ---------- UI ----------
    def _build_ui(self):
        ctk.CTkLabel(
            self, text="Uweysss",
            font=(FONT_MAIN, 36, "bold"),
            text_color=self.theme["accent_gold"],
        ).pack(pady=(15, 10))

        self.tabview = ctk.CTkTabview(
            self,
            fg_color=self.theme["bg_dark"],
            segmented_button_fg_color=self.theme["bg_panel"],
            segmented_button_selected_color=self.theme["accent"],
            segmented_button_selected_hover_color=self.theme["accent"],
            text_color=self.theme["text_light"],
        )
        self.tabview.pack(fill="both", expand=True, padx=20, pady=(0, 15))

        self.tab_download = self.tabview.add("Загрузка")
        self.tab_logs = self.tabview.add("Логи")
        self.tab_settings = self.tabview.add("Настройки")

        self._build_download_tab()
        self._build_logs_tab()
        self._build_settings_tab()

    def _build_download_tab(self):
        t = self.theme

        panel = ctk.CTkFrame(self.tab_download, fg_color=t["bg_panel"], corner_radius=18,
                             border_width=2, border_color=t["accent"])
        panel.pack(fill="x", padx=10, pady=(10, 12))

        ctk.CTkLabel(
            panel, text="Вставь ссылку на видео:",
            font=(FONT_MAIN, 15, "bold"), text_color=t["text_light"],
        ).pack(anchor="w", padx=20, pady=(15, 5))

        self.url_entry = ctk.CTkEntry(
            panel,
            placeholder_text="https://www.youtube.com/watch?v=...  или  https://www.twitch.tv/videos/...",
            height=44, font=(FONT_MAIN, 14),
            fg_color=t["input_bg"], border_color=t["accent"],
            border_width=2, text_color=t["text_light"],
        )
        self.url_entry.pack(fill="x", padx=20, pady=(0, 10))
        self._enable_paste(self.url_entry)

        quality_row = ctk.CTkFrame(panel, fg_color="transparent")
        quality_row.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkLabel(quality_row, text="Качество:",
                     font=(FONT_MAIN, 14), text_color=t["text_light"]).pack(side="left")

        self.quality_var = ctk.StringVar(value="Лучшее")
        ctk.CTkOptionMenu(
            quality_row,
            values=["Лучшее", "1080p", "720p", "480p", "Только аудио (MP3)"],
            variable=self.quality_var,
            fg_color=t["accent"], button_color=t["accent_red"],
            button_hover_color=t["accent_red"], dropdown_fg_color=t["bg_panel"],
            width=220, font=(FONT_MAIN, 13), text_color=t["text_light"],
        ).pack(side="left", padx=10)

        self.download_btn = ctk.CTkButton(
            panel, text="СКАЧАТЬ",
            font=(FONT_MAIN, 18, "bold"), height=48,
            corner_radius=14, fg_color=t["accent_red"],
            hover_color=t["accent_red"], text_color=t["text_light"],
            command=self.start_download,
        )
        self.download_btn.pack(fill="x", padx=20, pady=(0, 15))

        self.progress = ctk.CTkProgressBar(
            self.tab_download, height=16, corner_radius=8,
            progress_color=t["accent"], fg_color=t["bg_panel"],
        )
        self.progress.pack(fill="x", padx=20, pady=(0, 5))
        self.progress.set(0)

        self.status_label = ctk.CTkLabel(
            self.tab_download, text="Готов к работе",
            font=(FONT_MAIN, 13), text_color=t["accent_gold"],
            wraplength=820, justify="left",
        )
        self.status_label.pack(fill="x", padx=20, pady=(0, 10))

        files_panel = ctk.CTkFrame(self.tab_download, fg_color=t["bg_panel"], corner_radius=18,
                                   border_width=2, border_color=t["accent"])
        files_panel.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        header_row = ctk.CTkFrame(files_panel, fg_color="transparent")
        header_row.pack(fill="x", padx=20, pady=(12, 8))

        ctk.CTkLabel(
            header_row, text="Скачанные файлы",
            font=(FONT_MAIN, 15, "bold"), text_color=t["text_light"],
        ).pack(side="left")

        ctk.CTkButton(
            header_row, text="Открыть папку",
            font=(FONT_MAIN, 12), height=30,
            fg_color="transparent", hover_color=t["bg_panel"],
            border_width=1, border_color=t["accent"],
            text_color=t["text_light"], command=self.open_folder,
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            header_row, text="Обновить",
            font=(FONT_MAIN, 12), height=30,
            fg_color="transparent", hover_color=t["bg_panel"],
            border_width=1, border_color=t["accent"],
            text_color=t["text_light"], command=self.refresh_file_list,
        ).pack(side="right")

        self.files_scroll = ctk.CTkScrollableFrame(
            files_panel, fg_color=t["input_bg"], corner_radius=10,
        )
        self.files_scroll.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        self.empty_label = ctk.CTkLabel(
            self.files_scroll, text="Пока ничего не скачано",
            font=(FONT_MAIN, 13, "italic"), text_color=t["muted"],
        )
        self.empty_label.pack(pady=20)

    def _build_logs_tab(self):
        t = self.theme

        panel = ctk.CTkFrame(self.tab_logs, fg_color=t["bg_panel"], corner_radius=18,
                             border_width=2, border_color=t["accent"])
        panel.pack(fill="both", expand=True, padx=10, pady=10)

        header_row = ctk.CTkFrame(panel, fg_color="transparent")
        header_row.pack(fill="x", padx=20, pady=(12, 8))

        ctk.CTkLabel(
            header_row, text="Логи",
            font=(FONT_MAIN, 15, "bold"), text_color=t["text_light"],
        ).pack(side="left")

        ctk.CTkButton(
            header_row, text="Очистить",
            font=(FONT_MAIN, 12), height=30,
            fg_color="transparent", hover_color=t["bg_panel"],
            border_width=1, border_color=t["accent"],
            text_color=t["text_light"], command=self._clear_logs,
        ).pack(side="right")

        self.log_textbox = ctk.CTkTextbox(
            panel,
            fg_color=t["input_bg"],
            text_color=t["text_light"],
            font=("DejaVu Sans Mono", 12),
            corner_radius=10,
            wrap="word",
        )
        self.log_textbox.pack(fill="both", expand=True, padx=20, pady=(0, 15))
        self.log_textbox.configure(state="disabled")

    def _build_settings_tab(self):
        t = self.theme

        panel = ctk.CTkFrame(self.tab_settings, fg_color=t["bg_panel"], corner_radius=18,
                             border_width=2, border_color=t["accent"])
        panel.pack(fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(
            panel, text="Настройки",
            font=(FONT_MAIN, 18, "bold"), text_color=t["text_light"],
        ).pack(anchor="w", padx=20, pady=(18, 12))

        # ---- Тема ----
        theme_row = ctk.CTkFrame(panel, fg_color="transparent")
        theme_row.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkLabel(
            theme_row, text="Тема оформления:",
            font=(FONT_MAIN, 14), text_color=t["text_light"], width=180, anchor="w",
        ).pack(side="left")

        self.theme_var = ctk.StringVar(value=self.settings["theme"])
        ctk.CTkOptionMenu(
            theme_row,
            values=list(THEMES.keys()),
            variable=self.theme_var,
            fg_color=t["accent"], button_color=t["accent_red"],
            button_hover_color=t["accent_red"], dropdown_fg_color=t["bg_panel"],
            width=240, font=(FONT_MAIN, 13), text_color=t["text_light"],
        ).pack(side="left", padx=10)

        ctk.CTkButton(
            theme_row, text="Применить",
            font=(FONT_MAIN, 12), height=30, width=120,
            fg_color=t["accent"], hover_color=t["accent"],
            text_color=t["text_light"],
            command=self.apply_theme,
        ).pack(side="left", padx=(10, 0))

        # ---- Кодек ----
        codec_row = ctk.CTkFrame(panel, fg_color="transparent")
        codec_row.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkLabel(
            codec_row, text="Кодек:",
            font=(FONT_MAIN, 14), text_color=t["text_light"], width=180, anchor="w",
        ).pack(side="left")

        self.codec_var = ctk.StringVar(value=self.settings["codec"])
        ctk.CTkOptionMenu(
            codec_row,
            values=["H.264 (совместимый)", "VP9 (лучшее качество)", "AV1 (малый размер)"],
            variable=self.codec_var,
            fg_color=t["accent"], button_color=t["accent_red"],
            button_hover_color=t["accent_red"], dropdown_fg_color=t["bg_panel"],
            width=240, font=(FONT_MAIN, 13), text_color=t["text_light"],
        ).pack(side="left", padx=10)

        # ---- Папка загрузки ----
        folder_row = ctk.CTkFrame(panel, fg_color="transparent")
        folder_row.pack(fill="x", padx=20, pady=(0, 12))

        ctk.CTkLabel(
            folder_row, text="Папка загрузки:",
            font=(FONT_MAIN, 14), text_color=t["text_light"], width=180, anchor="w",
        ).pack(side="left")

        self.folder_entry = ctk.CTkEntry(
            folder_row,
            height=34, font=(FONT_MAIN, 12),
            fg_color=t["input_bg"], border_color=t["accent"],
            border_width=2, text_color=t["text_light"],
        )
        self.folder_entry.pack(side="left", fill="x", expand=True, padx=10)
        self.folder_entry.insert(0, self.download_folder)
        self._enable_paste(self.folder_entry)

        ctk.CTkButton(
            folder_row, text="Выбрать...",
            font=(FONT_MAIN, 12), height=34, width=100,
            fg_color=t["accent"], hover_color=t["accent"],
            text_color=t["text_light"],
            command=self.choose_folder,
        ).pack(side="left")

        # ---- Кнопка сохранить ----
        ctk.CTkButton(
            panel, text="Сохранить настройки",
            font=(FONT_MAIN, 14, "bold"), height=44,
            corner_radius=12, fg_color=t["accent_red"],
            hover_color=t["accent_red"], text_color=t["text_light"],
            command=self.save_settings_click,
        ).pack(fill="x", padx=20, pady=(12, 18))

        ctk.CTkLabel(
            panel, text=f"Файл настроек: {get_settings_path()}",
            font=(FONT_MAIN, 10, "italic"), text_color=t["muted"],
        ).pack(anchor="w", padx=20, pady=(0, 10))

    # ---------- НАСТРОЙКИ: действия ----------
    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.download_folder)
        if folder:
            self.folder_entry.delete(0, "end")
            self.folder_entry.insert(0, folder)

    def save_settings_click(self):
        theme_name = self.theme_var.get()
        codec = self.codec_var.get()
        folder = self.folder_entry.get().strip() or self.download_folder

        try:
            os.makedirs(folder, exist_ok=True)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось создать папку: {e}")
            return

        self.settings["theme"] = theme_name
        self.settings["codec"] = codec
        self.settings["download_folder"] = folder
        save_settings(self.settings)

        self.download_folder = folder
        self.theme = THEMES.get(theme_name, THEMES["Тёмная"])

        self._log(f"Настройки сохранены: тема={theme_name}, кодек={codec}, папка={folder}")
        self.refresh_file_list()
        messagebox.showinfo("Готово", "Настройки сохранены. Перезапусти программу, чтобы применить тему.")

    def apply_theme(self):
        self.save_settings_click()

    # ---------- ЛОГИ ----------
    def _log(self, message: str):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {message}"
        self._log_lines.append(line)

        def _append():
            try:
                self.log_textbox.configure(state="normal")
                self.log_textbox.insert("end", line + "\n")
                self.log_textbox.see("end")
                self.log_textbox.configure(state="disabled")
            except Exception:
                pass

        try:
            self.after(0, _append)
        except Exception:
            pass

    def _clear_logs(self):
        self._log_lines.clear()
        self.log_textbox.configure(state="normal")
        self.log_textbox.delete("1.0", "end")
        self.log_textbox.configure(state="disabled")

    # ---------- ВСТАВКА ----------
    def _enable_paste(self, entry):
        def paste(_event=None):
            try:
                entry.insert("insert", self.clipboard_get())
            except Exception:
                pass
            return "break"

        def copy(_event=None):
            try:
                if entry.selection_present():
                    self.clipboard_clear()
                    self.clipboard_append(entry.get())
            except Exception:
                pass
            return "break"

        def cut(_event=None):
            try:
                if entry.selection_present():
                    self.clipboard_clear()
                    self.clipboard_append(entry.get())
                    entry.delete("sel.first", "sel.last")
            except Exception:
                pass
            return "break"

        def select_all(_event=None):
            entry.select_range(0, "end")
            entry.icursor("end")
            return "break"

        entry.bind("<Control-v>", paste)
        entry.bind("<Control-V>", paste)
        entry.bind("<Control-a>", select_all)
        entry.bind("<Control-A>", select_all)
        entry.bind("<Control-c>", copy)
        entry.bind("<Control-x>", cut)

        menu = ctk.CTkFrame(self, fg_color=self.theme["bg_panel"], corner_radius=8,
                            border_width=1, border_color=self.theme["accent"])
        for text, cmd in (("Вставить", paste), ("Копировать", copy),
                          ("Вырезать", cut), ("Выделить всё", select_all)):
            btn = ctk.CTkButton(menu, text=text, width=150, height=30,
                                fg_color="transparent", hover_color=self.theme["accent"],
                                text_color=self.theme["text_light"], font=(FONT_MAIN, 12),
                                anchor="w", command=lambda c=cmd: (c(), menu.place_forget()))
            btn.pack(fill="x", padx=4, pady=2)

        def show_menu(event):
            menu.place(x=event.x_root - self.winfo_rootx(),
                       y=event.y_root - self.winfo_rooty())

        entry.bind("<Button-3>", show_menu)

    # ---------- СНЕЖИНКИ ----------
    def _start_snow(self):
        w = self.winfo_width() or 900
        h = self.winfo_height() or 740
        for _ in range(30):
            sf = Snowflake(self, w, h)
            self._snowflakes.append(sf)
        for sf in self._snowflakes:
            try:
                sf.label.tk.call("lower", sf.label._w)
            except Exception:
                pass
        self._animate_snow()

    def _animate_snow(self):
        for sf in self._snowflakes:
            sf.move()
        self.after(50, self._animate_snow)

    # ---------- СПИСОК ФАЙЛОВ ----------
    def refresh_file_list(self):
        t = self.theme

        for w in self._file_widgets:
            w.destroy()
        self._file_widgets.clear()

        try:
            files = [
                f for f in os.listdir(self.download_folder)
                if os.path.isfile(os.path.join(self.download_folder, f))
            ]
            files.sort(key=lambda f: os.path.getmtime(
                os.path.join(self.download_folder, f)), reverse=True)
        except Exception:
            files = []

        if not files:
            if not self.empty_label.winfo_exists():
                self.empty_label = ctk.CTkLabel(
                    self.files_scroll, text="Пока ничего не скачано",
                    font=(FONT_MAIN, 13, "italic"), text_color=t["muted"],
                )
                self.empty_label.pack(pady=20)
            return

        if self.empty_label.winfo_exists():
            self.empty_label.pack_forget()

        for name in files:
            full_path = os.path.join(self.download_folder, name)
            size_mb = os.path.getsize(full_path) / 1024 / 1024

            row = ctk.CTkFrame(self.files_scroll, fg_color="transparent")
            row.pack(fill="x", pady=3)

            ctk.CTkLabel(
                row, text=name, font=(FONT_MAIN, 12),
                text_color=t["text_light"], anchor="w",
            ).pack(side="left", fill="x", expand=True, padx=(6, 6))

            ctk.CTkLabel(
                row, text=f"{size_mb:.1f} МБ", font=(FONT_MAIN, 11),
                text_color=t["muted"],
            ).pack(side="right", padx=(0, 6))

            ctk.CTkButton(
                row, text="Открыть", width=80, height=26,
                font=(FONT_MAIN, 11), fg_color=t["accent"],
                hover_color=t["accent"], text_color=t["text_light"],
                command=lambda p=full_path: self._open_path(p),
            ).pack(side="right", padx=4)

            self._file_widgets.append(row)

    def open_folder(self):
        self._open_path(self.download_folder)

    # ---------- ЛОГИКА ЗАГРУЗКИ ----------
    def start_download(self):
        url = self.url_entry.get().strip()
        if not url:
            self.status_label.configure(text="Вставь ссылку", text_color="#e74c3c")
            return
        if "youtube.com" not in url and "youtu.be" not in url and "twitch.tv" not in url:
            self.status_label.configure(
                text="Поддерживаются только YouTube и Twitch", text_color="#e74c3c")
            return

        self.download_btn.configure(state="disabled", text="Загрузка...")
        self.progress.set(0)
        self.status_label.configure(text="Подготовка...", text_color=self.theme["accent_gold"])
        self._log(f"Начало загрузки: {url}")
        threading.Thread(
            target=self._download,
            args=(url, self.quality_var.get()),
            daemon=True,
        ).start()

    def _progress_hook(self, d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            if total:
                pct = downloaded / total
                self.progress.set(pct)
                speed = d.get("speed")
                speed_str = f"{speed/1024/1024:.2f} МБ/с" if speed else "..."
                self.status_label.configure(
                    text=f"Скачивание: {pct*100:.1f}%  •  {speed_str}",
                    text_color=self.theme["text_light"],
                )
        elif d["status"] == "finished":
            self.progress.set(1)
            self.status_label.configure(
                text="Обработка...", text_color=self.theme["accent_gold"],
            )
            self._log("Скачивание завершено, обработка...")

    def _build_ydl_opts(self, quality: str) -> dict:
        outtmpl = os.path.join(self.download_folder, "%(title)s.%(ext)s")
        opts = {
            "outtmpl": outtmpl,
            "progress_hooks": [self._progress_hook],
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "retries": 10,
            "retry_sleep": "http:linear=2:10:2",
            "fragment_retries": 10,
            "extractor_retries": 5,
            "socket_timeout": 30,
        }

        if self.ffmpeg_path:
            opts["ffmpeg_location"] = self.ffmpeg_path

        codec = self.settings.get("codec", "H.264 (совместимый)")
        if codec.startswith("H.264"):
            opts["format_sort"] = ["vcodec:h264", "acodec:m4a", "res"]
        elif codec.startswith("VP9"):
            opts["format_sort"] = ["vcodec:vp9", "acodec:opus", "res"]
        elif codec.startswith("AV1"):
            opts["format_sort"] = ["vcodec:av01", "acodec:opus", "res"]

        if quality == "Только аудио (MP3)":
            opts.update({
                "format": "bestaudio/best",
                "postprocessors": [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }],
            })
        elif quality == "Лучшее":
            opts["format"] = "bv*[vcodec^=avc1]+ba[ext=m4a]/bv*+ba/b"
            opts["merge_output_format"] = "mp4"
        else:
            height = {"1080p": 1080, "720p": 720, "480p": 480}[quality]
            opts["format"] = (
                f"bv*[height<={height}][vcodec^=avc1]+ba[ext=m4a]/"
                f"bv*[height<={height}]+ba/b[height<={height}]/b"
            )
            opts["merge_output_format"] = "mp4"

        return opts

    def _check_file_size(self, path: str) -> bool:
        try:
            size = os.path.getsize(path)
            if size < 1024 * 10:
                self._log(f"Файл слишком маленький: {size} байт ({path})")
                return False
            return True
        except Exception:
            return False

    def _find_latest_file(self) -> str:
        try:
            files = [
                os.path.join(self.download_folder, f)
                for f in os.listdir(self.download_folder)
                if os.path.isfile(os.path.join(self.download_folder, f))
            ]
            if not files:
                return ""
            return max(files, key=os.path.getmtime)
        except Exception:
            return ""

    def _download(self, url, quality):
        try:
            self._log("Попытка 1: выбранный формат")
            with yt_dlp.YoutubeDL(self._build_ydl_opts(quality)) as ydl:
                info = ydl.extract_info(url, download=True)
                title = info.get("title", "Видео")

            latest = self._find_latest_file()
            if latest and not self._check_file_size(latest):
                raise Exception("Файл повреждён или пустой")

            self._log(f"Готово: {title}")
            self._finish(True, f"Готово: {title}")
            return
        except Exception as e:
            err = str(e)
            self._log(f"Ошибка попытки 1: {err[:250]}")

        try:
            self._log("Попытка 2: fallback на 'best'")
            opts = self._build_ydl_opts(quality)
            opts["format"] = "best"
            opts["merge_output_format"] = None
            if "postprocessors" in opts:
                opts["postprocessors"] = []
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                title = info.get("title", "Видео")

            latest = self._find_latest_file()
            if latest and not self._check_file_size(latest):
                raise Exception("Fallback-файл повреждён или пустой")

            self._log(f"Готово (fallback): {title}")
            self._finish(True, f"Готово: {title}")
            return
        except Exception as e:
            err = str(e)[:300]
            self._log(f"Ошибка попытки 2: {err}")
            self._finish(False, f"Ошибка: {err}")

    def _finish(self, success, message):
        self.progress.set(1 if success else 0)
        color = self.theme["accent"] if success else "#e74c3c"
        self.status_label.configure(text=message, text_color=color)
        self.download_btn.configure(state="normal", text="СКАЧАТЬ")
        if success:
            self.refresh_file_list()


# ============================================================
#  ЗАПУСК
# ============================================================

if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    try:
        app = UweysssApp()
        app.mainloop()
    except Exception:
        import traceback
        traceback.print_exc()
        input("\nНажми Enter, чтобы закрыть...")