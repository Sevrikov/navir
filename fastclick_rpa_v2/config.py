import os

# Пути к Tesseract (Windows по умолчанию)
TESSERACT_CMD = os.getenv("TESSERACT_PATH", r"C:\Program Files\Tesseract-OCR\tesseract.exe")
TESSDATA_PREFIX = os.getenv("TESSDATA_PREFIX", r"C:\Program Files\Tesseract-OCR\tessdata")

# Настройки OCR
OCR_LANGUAGES = "rus+eng"
OCR_MIN_CONFIDENCE = 60

# Системные настройки
CLICK_PAUSE = 0.05
TYPE_INTERVAL = 0.01
