# main.py
import sys
import os
import threading
import datetime
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QTextEdit, QLabel, QVBoxLayout,
    QHBoxLayout, QPushButton, QWidget, QCheckBox, QScrollArea, 
    QMenu
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject, QPoint
from PyQt6.QtGui import QFont, QIcon, QAction
from PyQt6.QtMultimedia import QSoundEffect
from PyQt6.QtCore import QUrl

from speech_handler import start_continuous_listening, stop_listening, get_audio_devices
from swear_detector import load_swear_words, count_swears, highlight_swears

# --- ДОБАВЛЕНО: ПОДДЕРЖКА PYINSTALLER ---
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

ENABLE_LOGS = True

def log(msg):
    if ENABLE_LOGS:
        now = datetime.datetime.now().strftime("%H:%M:%S")
        print(f"[{now}] {msg}")

class SpeechSignals(QObject):
    phrase_recognized = pyqtSignal(str)

class CustomScrollArea(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
    def apply_theme(self, colors):
        scrollbar_style = f"""
        QScrollBar:vertical {{
            background: {colors['card']};
            width: 8px;
            margin: 0px;
            border-radius: 4px;
        }}
        QScrollBar::handle:vertical {{
            background: {colors['accent']};
            min-height: 20px;
            border-radius: 4px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {colors['accent']}dd;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            border: none;
            background: none;
        }}
        QScrollBar:horizontal {{
            height: 0px;
        }}
        """
        self.setStyleSheet(scrollbar_style)

class ThemeButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(40, 40)
        self.is_dark = True
        self.update_icon()
        self.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 20px;
                font-family: "Segoe UI Symbol", "Segoe UI", sans-serif;
                font-size: 18px;
                font-weight: normal;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.1);
            }
        """)

    def update_icon(self):
        self.setText("☾" if self.is_dark else "☼")

class MicrophoneMenu(QMenu):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(280)
        
    def apply_theme(self, colors):
        menu_style = f"""
        QMenu {{
            background: {colors['bg_top']};
            border: 2px solid {colors['combo_border']};
            border-radius: 12px;
            padding: 8px 10px;
            color: {colors['text_primary']};
            font-family: "Inter", sans-serif;
            font-size: 12px;
        }}
        QMenu::item {{
            padding: 8px 10px;
            border-radius: 6px;
            background: transparent;
            margin: 2px 0px;
        }}
        QMenu::item:selected {{
            background: {colors['accent']};
            color: white;
        }}
        QMenu::separator {{
            height: 1px;
            background: {colors['combo_border']}40;
            margin: 4px 10px;
        }}
        """
        self.setStyleSheet(menu_style)

class SaZhaApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GHHS-VC")
        self.resize(600, 900)

        self.assets_dir = Path(resource_path("."))
        icon_path = self.assets_dir / "icon.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        swear_path = resource_path("swear_words.txt")
        self.swear_words = load_swear_words(swear_path)
        self.total_swears = 0
        self.is_listening = False
        self.beep_enabled = True
        self.message_history = []
        self.selected_microphone = None
        self.current_mic_name = "Микрофон по умолчанию"
        self.menu_opened = False

        self.signals = SpeechSignals()
        self.signals.phrase_recognized.connect(self.on_phrase_recognized)

        self.beep_player = QSoundEffect()
        beep_path = resource_path("beep.wav")
        if os.path.exists(beep_path):
            self.beep_player.setSource(QUrl.fromLocalFile(beep_path))
            log("✅ Звуковой файл beep.wav загружен")
        else:
            log("⚠️ Файл beep.wav не найден")

        self.dark_mode = True
        log("🎨 Запуск с тёмной темой")

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)

        top_layout = QHBoxLayout()
        self.burger_button = QPushButton("☰")
        self.burger_button.setFixedSize(40, 40)
        self.burger_button.setFont(QFont("Inter", 16))
        self.burger_button.clicked.connect(self.toggle_microphone_menu)
        top_layout.addWidget(self.burger_button)
        top_layout.addStretch()
        
        self.theme_btn = ThemeButton()
        self.theme_btn.clicked.connect(self.toggle_theme)
        top_layout.addWidget(self.theme_btn)
        top_layout.setContentsMargins(16, 16, 16, 0)

        self.content_layout = QVBoxLayout()
        self.content_layout.setContentsMargins(24, 0, 24, 24)
        self.content_layout.setSpacing(20)

        self.title_label = QLabel("GHHS-VC")
        self.title_label.setFont(QFont("Inter", 24, QFont.Weight.Bold))
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.content_layout.addWidget(self.title_label)

        self.subtitle_label = QLabel("Голосовой контроль речи")
        self.subtitle_label.setFont(QFont("Inter", 14, QFont.Weight.Normal))
        self.subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.content_layout.addWidget(self.subtitle_label)

        self.history = QTextEdit()
        self.history.setReadOnly(True)
        self.history.setFont(QFont("Inter", 18, QFont.Weight.Normal))
        self.history.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.history.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.scroll_area = CustomScrollArea()
        self.scroll_area.setWidget(self.history)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        history_card = QWidget()
        card_layout = QVBoxLayout(history_card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.addWidget(self.scroll_area)
        self.content_layout.addWidget(history_card, 1)

        counters_layout = QHBoxLayout()
        counters_layout.setSpacing(30)
        self.phrase_label = QLabel("Мат в фразе: 0")
        self.total_label = QLabel("Всего мата: 0")
        for lb in (self.phrase_label, self.total_label):
            lb.setFont(QFont("Inter", 14, QFont.Weight.Bold))
        counters_layout.addStretch()
        counters_layout.addWidget(self.phrase_label)
        counters_layout.addWidget(self.total_label)
        counters_layout.addStretch()
        self.content_layout.addLayout(counters_layout)

        self.sound_checkbox = QCheckBox("Воспроизводить звук при мате")
        self.sound_checkbox.setFont(QFont("Inter", 14, QFont.Weight.Normal))
        self.sound_checkbox.setChecked(True)
        self.sound_checkbox.stateChanged.connect(self.on_sound_toggle)
        self.content_layout.addWidget(self.sound_checkbox, alignment=Qt.AlignmentFlag.AlignCenter)

        self.listen_btn = QPushButton()
        self.listen_btn.setFixedSize(80, 80)
        self.indicator = QLabel("●")
        self.indicator.setFont(QFont("Arial", 20))
        btn_container = QVBoxLayout()
        btn_container.setSpacing(8)
        btn_container.addWidget(self.indicator, alignment=Qt.AlignmentFlag.AlignCenter)
        btn_container.addWidget(self.listen_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        btn_widget = QWidget()
        btn_widget.setLayout(btn_container)
        self.content_layout.addWidget(btn_widget, alignment=Qt.AlignmentFlag.AlignCenter)

        main_layout = QVBoxLayout(self.central_widget)
        main_layout.addLayout(top_layout)
        main_layout.addLayout(self.content_layout)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self.listen_btn.clicked.connect(self.toggle_listening)
        
        self.mic_menu = MicrophoneMenu(self)
        self.mic_menu.aboutToHide.connect(self.on_menu_closed)
        self.refresh_microphones()
        self.apply_theme()
        log("✅ Интерфейс инициализирован")

    def truncate_device_name(self, name, max_length=35):
        if len(name) <= max_length:
            return name
        return name[:max_length-3] + "..."

    def refresh_microphones(self):
        devices = get_audio_devices()
        self.mic_menu.clear()
        if not devices:
            action = QAction("Микрофоны не найдены", self)
            action.setEnabled(False)
            self.mic_menu.addAction(action)
            return
        for device_id, device_name in devices:
            truncated_name = self.truncate_device_name(device_name)
            action = QAction(truncated_name, self)
            action.setData(device_id)
            action.triggered.connect(lambda checked, dev_id=device_id, dev_name=device_name: 
                                   self.select_microphone(dev_id, dev_name))
            self.mic_menu.addAction(action)
        if devices:
            self.select_microphone(devices[0][0], devices[0][1])

    def select_microphone(self, device_id, device_name):
        self.selected_microphone = device_id
        self.current_mic_name = device_name
        log(f"🎤 Выбран микрофон: {device_name}")

    def toggle_microphone_menu(self):
        if self.menu_opened:
            self.mic_menu.close()
            self.menu_opened = False
            self.update_burger_icon()
        else:
            window_global_pos = self.mapToGlobal(QPoint(0, 0))
            menu_x = window_global_pos.x() - self.mic_menu.width() - 10
            menu_y = window_global_pos.y()
            self.mic_menu.exec(QPoint(menu_x, menu_y))
            self.menu_opened = True
            self.update_burger_icon()

    def on_menu_closed(self):
        self.menu_opened = False
        self.update_burger_icon()

    def update_burger_icon(self):
        self.burger_button.setText("☰" if self.menu_opened else "☰")

    def get_colors(self):
        if self.dark_mode:
            return {
                "bg_top": "#1a1a1e",
                "bg_bottom": "#1a1a1e", 
                "card": "#252529",
                "text_primary": "#ffffff",
                "text_secondary": "#a0a0a8",
                "accent": "#00b3a7",
                "error": "#ff4444",
                "theme_icon": "#ffffff",
                "checkbox_hover": "rgba(255, 255, 255, 0.1)",
                "combo_bg": "#1a1a1e",
                "combo_border": "#00b3a7",
                "combo_text": "#ffffff",
                "combo_dropdown": "#1a1a1e"
            }
        else:
            return {
                "bg_top": "#f0f2f5",
                "bg_bottom": "#f0f2f5",
                "card": "#ffffff",
                "text_primary": "#000000",
                "text_secondary": "#666666",
                "accent": "#1d5d6b",
                "error": "#ff4444",
                "theme_icon": "#000000",
                "checkbox_hover": "rgba(0, 0, 0, 0.05)",
                "combo_bg": "#f0f2f5",
                "combo_border": "#1d5d6b",
                "combo_text": "#000000",
                "combo_dropdown": "#f0f2f5"
            }

    def apply_theme(self):
        c = self.get_colors()
        self.central_widget.setStyleSheet(f"""
            background: qlineargradient(
                x1:0, y1:0, x2:0, y2:1,
                stop:0 {c['bg_top']},
                stop:1 {c['bg_bottom']}
            );
        """)
        self.title_label.setStyleSheet(f"color: {c['text_primary']}; margin-bottom: 4px;")
        self.subtitle_label.setStyleSheet(f"color: {c['text_secondary']}; margin-bottom: 12px;")
        history_card = self.history.parent().parent().parent()
        history_card.setStyleSheet(f"background: {c['card']}; border-radius: 16px; border: none;")
        self.history.setStyleSheet(f"""
            QTextEdit {{
                color: {c['text_primary']}; 
                background: transparent; 
                border: none;
                padding: 0px;
                margin: 0px;
                font-family: "Inter", sans-serif;
                font-size: 18px;
                line-height: 1.4;
                font-weight: normal;
                text-align: left;
            }}
        """)
        self.burger_button.setStyleSheet(f"""
            QPushButton {{
                background: {c['combo_bg']};
                color: {c['combo_text']};
                border: 2px solid {c['combo_border']};
                border-radius: 20px;
                font-family: "Inter", sans-serif;
                font-size: 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background: {c['accent']}20;
                border: 2px solid {c['combo_border']}dd;
            }}
            QPushButton:pressed {{
                background: {c['accent']};
                color: white;
            }}
        """)
        self.mic_menu.apply_theme(c)
        self.scroll_area.apply_theme(c)
        self.phrase_label.setStyleSheet(f"color: {c['error']};")
        self.total_label.setStyleSheet(f"color: {c['error']};")
        self.sound_checkbox.setStyleSheet(f"color: {c['text_primary']}; spacing: 8px;")
        self.theme_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 20px;
                font-family: "Segoe UI Symbol", "Segoe UI", sans-serif;
                font-size: 18px;
                color: {c['theme_icon']};
            }}
            QPushButton:hover {{
                background: {c['checkbox_hover']};
            }}
        """)
        listening = self.is_listening
        btn_text = "▢" if listening else "▶"
        text_color = "white" if listening else c['text_primary']
        btn_bg = c['accent'] if listening else c['card']
        self.listen_btn.setText(btn_text)
        self.listen_btn.setStyleSheet(f"""
            QPushButton {{
                background: {btn_bg};
                color: {text_color};
                border: 2px solid {c['accent']};
                border-radius: 40px;
                font-size: 28px;
                font-weight: bold;
                font-family: "Inter", sans-serif;
            }}
            QPushButton:hover {{
                background: {c['accent']}cc;
            }}
        """)
        self.indicator.setStyleSheet(f"color: {c['error']};" if listening else "color: transparent;")
        self.theme_btn.is_dark = self.dark_mode
        self.theme_btn.update_icon()
        self.redraw_history()

    def redraw_history(self):
        if not self.message_history:
            return
        c = self.get_colors()
        new_html = ""
        for text in self.message_history:
            highlighted = highlight_swears(text, self.swear_words, c['error'])
            entry = f'''
            <div style="margin-bottom: 10px; padding: 8px; text-align: left;">
                <div style="color: {c['text_primary']}; font-size: 18px; font-family: 'Inter', sans-serif; font-weight: normal; text-align: left;">
                    <b>Вы сказали:</b> {highlighted}
                </div>
            </div>
            '''
            new_html += entry
        self.history.setHtml(new_html)
        self.history.verticalScrollBar().setValue(0)

    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.apply_theme()
        log(f"🔄 Переключена тема: {'тёмная' if self.dark_mode else 'светлая'}")

    def on_sound_toggle(self, state):
        self.beep_enabled = (state == 2)
        log(f"🔊 Звук {'включён' if self.beep_enabled else 'выключен'}")

    def toggle_listening(self):
        if not self.selected_microphone:
            log("⚠️ Сначала выберите микрофон!")
            return
        self.is_listening = not self.is_listening
        if self.is_listening:
            log(f"🎤 Начало прослушивания на микрофоне: {self.current_mic_name}")
            threading.Thread(
                target=start_continuous_listening, 
                args=(self._on_phrase_final, self.selected_microphone),
                daemon=True
            ).start()
        else:
            stop_listening()
            log("⏹️ Остановка прослушивания")
        self.apply_theme()

    def _on_phrase_final(self, text):
        if not text.strip():
            return
        log(f"✅ Распознано: {text}")
        self.signals.phrase_recognized.emit(text)

    def on_phrase_recognized(self, text):
        log(f"📝 Обработка фразы в UI: {text}")
        self.message_history.insert(0, text)
        swears = count_swears(text, self.swear_words)
        log(f"🔍 Найдено матов: {swears}")
        self.total_swears += swears
        self.redraw_history()
        self.phrase_label.setText(f"Мат в фразе: {swears}")
        self.total_label.setText(f"Всего мата: {self.total_swears}")
        if swears > 0 and self.beep_enabled:
            log("🔊 Воспроизведение звука мата")
            if self.beep_player.source().isValid():
                self.beep_player.play()
            else:
                log("⚠️ Звуковой файл не доступен")
        log("✅ UI обновлен")

    def closeEvent(self, event):
        if self.is_listening:
            stop_listening()
            log("⏹️ Приложение закрыто — прослушивание остановлено")
        event.accept()

if __name__ == "__main__":
    log("🚀 Запуск приложения GHHS-VC")
    app = QApplication(sys.argv)
    app.setFont(QFont("Inter", 12))
    window = SaZhaApp()
    window.show()
    log("🖥️ Окно отображено")
    sys.exit(app.exec())