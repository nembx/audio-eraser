from __future__ import annotations

import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from audio_engine import DEFAULT_STEM_LEVELS, STEM_NAMES, check_dependencies, process_media


BACKGROUND = "#101315"
PANEL = "#1a1f21"
PANEL_LIGHT = "#22292b"
TEXT = "#edf2ef"
MUTED = "#97a39f"
ACCENT = "#c4f15b"


class AudioEraserApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Audio Eraser · Desktop")
        self.geometry("980x900")
        self.minsize(820, 780)
        self.configure(background=BACKGROUND)
        self.source_path: Path | None = None
        self.output_path: Path | None = None
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.processing = False
        self.stem_values = {
            name: tk.DoubleVar(value=level)
            for name, level in zip(STEM_NAMES, DEFAULT_STEM_LEVELS)
        }
        self.export_stems_value = tk.BooleanVar(value=True)
        self.slider_scales: dict[str, tk.Scale] = {}
        self.slider_labels: dict[str, tk.Label] = {}
        self._configure_styles()
        self._build_ui()
        self.after(100, self._drain_events)

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TProgressbar", troughcolor=PANEL_LIGHT, background=ACCENT, bordercolor=PANEL_LIGHT)
        style.configure("TCheckbutton", background=PANEL, foreground=TEXT, font=("Arial", 11))
        style.map("TCheckbutton", background=[("active", PANEL)])

    def _build_ui(self) -> None:
        outer = tk.Frame(self, bg=BACKGROUND)
        outer.pack(fill="both", expand=True, padx=42, pady=32)
        header = tk.Frame(outer, bg=BACKGROUND)
        header.pack(fill="x", pady=(0, 26))
        tk.Label(header, text="AUDIO ERASER", bg=BACKGROUND, fg=ACCENT, font=("Arial", 10, "bold")).pack(anchor="w")
        tk.Label(header, text="逐类调节声音", bg=BACKGROUND, fg=TEXT, font=("Arial", 28, "bold")).pack(anchor="w", pady=(8, 4))
        tk.Label(header, text="本地分离人声、鼓、低音和其他声音，再分别调节并导出。", bg=BACKGROUND, fg=MUTED, font=("Arial", 12)).pack(anchor="w")

        input_card = self._card(outer, "01  ·  选择媒体")
        input_card.pack(fill="x", pady=(0, 16))
        input_row = tk.Frame(input_card, bg=PANEL)
        input_row.pack(fill="x", padx=20, pady=(2, 18))
        self.file_label = tk.Label(input_row, text="选择一个音频或视频文件", bg=PANEL, fg=MUTED, font=("Arial", 12), anchor="w")
        self.file_label.pack(side="left", fill="x", expand=True, padx=(0, 18))
        self._button(input_row, "浏览文件", self._choose_file, primary=True).pack(side="right")

        settings = self._card(outer, "02  ·  调整声音类别")
        settings.pack(fill="x", pady=(0, 16))
        presets = tk.Frame(settings, bg=PANEL)
        presets.pack(fill="x", padx=20, pady=(0, 16))
        self._button(presets, "去除人声", lambda: self._set_levels((0.0, 1.0, 1.0, 1.0))).pack(side="left", padx=(0, 8))
        self._button(presets, "仅保留人声", lambda: self._set_levels((1.0, 0.0, 0.0, 0.0))).pack(side="left", padx=8)
        self._button(presets, "完整混合", lambda: self._set_levels((1.0, 1.0, 1.0, 1.0))).pack(side="left", padx=8)
        stem_labels = {
            "vocals": "人声",
            "drums": "鼓与打击乐",
            "bass": "低音",
            "other": "其他声音",
        }
        for name in STEM_NAMES:
            self._slider(settings, stem_labels[name], "静音", "完整", name, self.stem_values[name])
        check = ttk.Checkbutton(settings, text="同时导出四条分离音轨", variable=self.export_stems_value)
        check.pack(anchor="w", padx=20, pady=(4, 18))

        output_card = self._card(outer, "03  ·  输出位置")
        output_card.pack(fill="x", pady=(0, 16))
        output_row = tk.Frame(output_card, bg=PANEL)
        output_row.pack(fill="x", padx=20, pady=(2, 18))
        self.output_label = tk.Label(output_row, text="与源文件保存在同一目录", bg=PANEL, fg=MUTED, font=("Arial", 11), anchor="w")
        self.output_label.pack(side="left", fill="x", expand=True, padx=(0, 18))
        self._button(output_row, "更改目录", self._choose_output).pack(side="right")

        footer = tk.Frame(outer, bg=BACKGROUND)
        footer.pack(fill="x", pady=(4, 0))
        self.status_label = tk.Label(footer, text="等待选择文件", bg=BACKGROUND, fg=MUTED, font=("Arial", 10), anchor="w")
        self.status_label.pack(fill="x", pady=(0, 10))
        self.progress = ttk.Progressbar(footer, mode="indeterminate")
        self.progress.pack(fill="x", pady=(0, 14))
        action_row = tk.Frame(footer, bg=BACKGROUND)
        action_row.pack(fill="x")
        self.process_button = self._button(action_row, "开始处理", self._start_processing, primary=True)
        self.process_button.pack(side="left")
        self.result_button = self._button(action_row, "播放结果", self._play_result)
        self.result_button.pack(side="left", padx=10)
        self.folder_button = self._button(action_row, "打开输出目录", self._open_output_folder)
        self.folder_button.pack(side="left")
        self.result_button.configure(state="disabled")
        self.folder_button.configure(state="disabled")

    def _card(self, parent: tk.Widget, title: str) -> tk.Frame:
        card = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground="#293032")
        tk.Label(card, text=title, bg=PANEL, fg=TEXT, font=("Arial", 12, "bold")).pack(anchor="w", padx=20, pady=(17, 13))
        return card

    def _button(self, parent: tk.Widget, text: str, command: object, primary: bool = False) -> tk.Button:
        background = ACCENT if primary else PANEL_LIGHT
        foreground = "#111512" if primary else TEXT
        return tk.Button(
            parent, text=text, command=command, bg=background, fg=foreground, activebackground=ACCENT,
            activeforeground="#111512", relief="flat", bd=0, padx=17, pady=10,
            font=("Arial", 10, "bold" if primary else "normal"), cursor="hand2",
        )

    def _slider(self, parent: tk.Widget, title: str, low: str, high: str, key: str, variable: tk.DoubleVar) -> None:
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", padx=20, pady=(0, 12))
        heading = tk.Frame(row, bg=PANEL)
        heading.pack(fill="x")
        tk.Label(heading, text=title, bg=PANEL, fg=TEXT, font=("Arial", 11, "bold")).pack(side="left")
        value_label = tk.Label(heading, text=f"{round(variable.get() * 100)}%", bg=PANEL, fg=ACCENT, font=("Arial", 10, "bold"))
        value_label.pack(side="right")
        scale = tk.Scale(
            row, from_=0, to=100, orient="horizontal", showvalue=False, resolution=1,
            variable=tk.DoubleVar(value=variable.get() * 100), bg=PANEL, fg=TEXT,
            troughcolor=PANEL_LIGHT, activebackground=ACCENT, highlightthickness=0, bd=0,
            command=lambda number: self._update_slider(variable, value_label, number),
        )
        scale.pack(fill="x", pady=(4, 0))
        labels = tk.Frame(row, bg=PANEL)
        labels.pack(fill="x")
        tk.Label(labels, text=low, bg=PANEL, fg=MUTED, font=("Arial", 9)).pack(side="left")
        tk.Label(labels, text=high, bg=PANEL, fg=MUTED, font=("Arial", 9)).pack(side="right")
        self.slider_scales[key] = scale
        self.slider_labels[key] = value_label

    @staticmethod
    def _update_slider(variable: tk.DoubleVar, value_label: tk.Label, number: str) -> None:
        value = max(0.0, min(1.0, float(number) / 100.0))
        variable.set(value)
        value_label.configure(text=f"{round(value * 100)}%")

    def _set_levels(self, levels: tuple[float, float, float, float]) -> None:
        for key, value in zip(STEM_NAMES, levels):
            self.stem_values[key].set(value)
            self.slider_scales[key].set(value * 100)
            self.slider_labels[key].configure(text=f"{round(value * 100)}%")

    def _choose_file(self) -> None:
        selected = filedialog.askopenfilename(
            title="选择音频或视频",
            filetypes=[("音频和视频", "*.wav *.mp3 *.m4a *.aac *.flac *.ogg *.mp4 *.mov *.mkv *.avi *.webm"), ("所有文件", "*.*")],
        )
        if not selected:
            return
        self.source_path = Path(selected)
        self.output_path = None
        self.file_label.configure(text=self.source_path.name, fg=TEXT)
        self.output_label.configure(text=str(self.source_path.parent))
        self.result_button.configure(state="disabled")
        self.folder_button.configure(state="disabled")
        self.status_label.configure(text="文件已就绪。分离模型首次运行时会下载模型权重。")

    def _choose_output(self) -> None:
        initial = self.source_path.parent if self.source_path else Path.home()
        selected = filedialog.askdirectory(title="选择输出目录", initialdir=str(initial))
        if selected:
            self.output_label.configure(text=selected)

    def _start_processing(self) -> None:
        if self.processing:
            return
        if self.source_path is None:
            messagebox.showinfo("先选择文件", "请选择要处理的音频或视频文件。")
            return
        problems = check_dependencies()
        if problems:
            messagebox.showerror("运行依赖未就绪", "\n".join(problems) + "\n\n请查看项目 README 中的安装步骤。")
            return
        output_directory = Path(self.output_label.cget("text"))
        if not output_directory.is_dir():
            output_directory = self.source_path.parent
        self.processing = True
        self.process_button.configure(state="disabled")
        self.result_button.configure(state="disabled")
        self.folder_button.configure(state="disabled")
        self.progress.start(12)
        worker = threading.Thread(
            target=self._process_worker,
            args=(
                self.source_path,
                output_directory,
                tuple(self.stem_values[name].get() for name in STEM_NAMES),
                self.export_stems_value.get(),
            ),
            daemon=True,
        )
        worker.start()

    def _process_worker(
        self,
        source: Path,
        output: Path,
        stem_levels: tuple[float, float, float, float],
        export_stems: bool,
    ) -> None:
        try:
            result = process_media(
                source=source,
                output_directory=output,
                vocals_level=1.0,
                accompaniment_level=1.0,
                export_stems=export_stems,
                status=lambda text: self.events.put(("status", text)),
                stem_levels=stem_levels,
            )
            self.events.put(("success", result.output_path))
        except Exception as error:
            self.events.put(("error", str(error)))

    def _drain_events(self) -> None:
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "status":
                    self.status_label.configure(text=str(value)[:140])
                elif kind == "success":
                    self._processing_finished()
                    self.output_path = Path(value)
                    self.status_label.configure(text=f"处理完成 · {self.output_path.name}")
                    self.result_button.configure(state="normal")
                    self.folder_button.configure(state="normal")
                else:
                    self._processing_finished()
                    self.status_label.configure(text="处理失败")
                    messagebox.showerror("处理失败", str(value))
        except queue.Empty:
            pass
        self.after(100, self._drain_events)

    def _processing_finished(self) -> None:
        self.processing = False
        self.progress.stop()
        self.process_button.configure(state="normal")

    def _play_result(self) -> None:
        if self.output_path is None or not self.output_path.exists():
            return
        if sys.platform == "darwin":
            command = ["open", str(self.output_path)]
        elif sys.platform == "win32":
            import os

            os.startfile(str(self.output_path))
            return
        else:
            command = ["xdg-open", str(self.output_path)]
        subprocess.Popen(command)

    def _open_output_folder(self) -> None:
        if self.output_path is None:
            return
        if sys.platform == "darwin":
            command = ["open", "-R", str(self.output_path)]
        elif sys.platform == "win32":
            command = ["explorer", "/select,", str(self.output_path)]
        else:
            command = ["xdg-open", str(self.output_path.parent)]
        subprocess.Popen(command)


if __name__ == "__main__":
    AudioEraserApp().mainloop()
