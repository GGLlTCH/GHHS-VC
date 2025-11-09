# speech_handler.py — финальная версия для сборки в .exe
import threading
import queue
import sounddevice as sd
from vosk import Model, KaldiRecognizer
import json
import sys
import os

# Поддержка PyInstaller
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

is_running = False
result_callback = None
audio_queue = queue.Queue()
model = None
recognizer = None

def get_audio_devices():
    try:
        devices = sd.query_devices()
        input_devices = []
        seen_names = set()
        skip_keywords = ['primary', 'default', 'mapper', 'driver', 'virtual', 'null', 'stereo mix', 'line in', 'output', 'playback']
        for i, device in enumerate(devices):
            if device['max_input_channels'] <= 0:
                continue
            name = device['name'].strip()
            api_name = sd.query_hostapis(device['hostapi'])['name'].lower()
            if 'wasapi' not in api_name:
                continue
            lower_name = name.lower()
            if any(kw in lower_name for kw in skip_keywords):
                continue
            if name in seen_names:
                continue
            seen_names.add(name)
            input_devices.append((i, name))
        print(f"[VOSK] ✅ Найдено {len(input_devices)} устройств через WASAPI")
        return input_devices
    except Exception as e:
        print(f"[VOSK] ❌ Ошибка: {e}")
        return []

def init_vosk():
    global model, recognizer
    try:
        model_path = resource_path("vosk-model-small-ru-0.22")
        print(f"[VOSK] 🚀 Загрузка модели из: {model_path}")
        model = Model(model_path)
        recognizer = KaldiRecognizer(model, 16000)
        recognizer.SetWords(True)
        print("[VOSK] ✅ Модель загружена успешно")
    except Exception as e:
        print(f"[VOSK] ❌ Ошибка загрузки модели: {e}")
        raise

def audio_callback(indata, frames, time, status):
    if status:
        print(f"[VOSK] 🔊 Аудио статус: {status}")
    if is_running:
        audio_queue.put(bytes(indata))

def recognition_worker(device_id=None):
    global is_running
    print(f"[VOSK] 🔄 Запуск потока распознавания (устройство: {device_id})")
    while is_running:
        try:
            chunk = audio_queue.get(timeout=0.5)
            if recognizer.AcceptWaveform(chunk):
                result = json.loads(recognizer.Result())
                text = result.get("text", "").strip()
                if text and result_callback:
                    print(f"[VOSK] ✅ Финальный результат: '{text}'")
                    try:
                        result_callback(text)
                    except Exception as e:
                        print(f"[VOSK] ❌ Ошибка в callback: {e}")
            partial_result = json.loads(recognizer.PartialResult())
            partial_text = partial_result.get("partial", "").strip()
            if partial_text:
                print(f"[VOSK] 🔄 Частично: '{partial_text}'")
        except queue.Empty:
            continue
        except Exception as e:
            print(f"[VOSK] ❌ Ошибка в потоке распознавания: {e}")
            break
    print("[VOSK] ⏹️ Поток распознавания остановлен")

def start_continuous_listening(callback, device_id=None):
    global is_running, result_callback
    if is_running:
        print("[VOSK] ⚠️ Прослушивание уже запущено")
        return
    result_callback = callback
    is_running = True
    try:
        init_vosk()
        print(f"[VOSK] 🔊 Запуск аудиопотока (устройство: {device_id})...")
        # ВАЖНО: auto_convert=True для WASAPI
        stream = sd.RawInputStream(
            samplerate=16000,
            blocksize=8000,
            channels=1,
            dtype='int16',
            callback=audio_callback,
            device=device_id,
            extra_settings=sd.WasapiSettings(auto_convert=True)
        )
        stream.start()
        print("[VOSK] ✅ Аудиопоток запущен")
        worker_thread = threading.Thread(target=recognition_worker, args=(device_id,), daemon=True)
        worker_thread.start()
        print("[VOSK] ✅ Поток распознавания запущен")
    except Exception as e:
        print(f"[VOSK] ❌ Критическая ошибка запуска: {e}")
        is_running = False
        raise

def stop_listening():
    global is_running
    if is_running:
        print("[VOSK] ⏹️ Остановка прослушивания...")
        is_running = False
    else:
        print("[VOSK] ⚠️ Прослушивание уже остановлено")