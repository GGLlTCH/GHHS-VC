# swear_detector.py
import os
import re

def load_swear_words(file_path="swear_words.txt"):
    """Загружает список матерных слов из файла"""
    try:
        if not os.path.exists(file_path):
            print(f"❌ Файл со словарем мата не найден: {file_path}")
            return set()
        
        with open(file_path, "r", encoding="utf-8") as f:
            words = {line.strip().lower() for line in f if line.strip()}
        
        print(f"✅ Загружено {len(words)} матерных слов из {file_path}")
        return words
        
    except Exception as e:
        print(f"❌ Ошибка загрузки словаря мата: {e}")
        return set()

def count_swears(text: str, swear_set: set) -> int:
    """Считает количество матерных слов в тексте"""
    if not text or not swear_set:
        return 0
        
    count = 0
    # Разбиваем текст на слова и очищаем от знаков препинания
    words = re.findall(r'\b\w+\b', text.lower())
    
    for word in words:
        if word in swear_set:
            count += 1
    
    return count

def highlight_swears(text: str, swear_set: set, error_color: str = "#ff4444") -> str:
    """Подсвечивает матерные слова в тексте HTML-разметкой"""
    if not text or not swear_set:
        return text
        
    # Используем более простое разбиение для сохранения пробелов
    words = text.split()
    highlighted_words = []
    
    for word in words:
        # Очищаем слово от знаков препинания для проверки
        clean_word = re.sub(r'[^\w]', '', word.lower())
        
        if clean_word in swear_set:
            # Подсвечиваем слово с сохранением знаков препинания
            highlighted_words.append(
                f'<span style="color: {error_color}; font-weight: bold; text-decoration: underline;">{word}</span>'
            )
        else:
            highlighted_words.append(word)
    
    # Собираем обратно с пробелами
    return ' '.join(highlighted_words)