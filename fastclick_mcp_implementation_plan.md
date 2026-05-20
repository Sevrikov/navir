# FastClick MCP Server — Пошаговый план реализации

---

## Этап 0 — Окружение

**Что устанавливаем:**

```bash
# Python зависимости
pip install mcp pytesseract mss numpy opencv-python pyautogui pyperclip

# Tesseract (Windows)
# Скачать инсталлятор: https://github.com/UB-Mannheim/tesseract/wiki
# После установки добавить в PATH: C:\Program Files\Tesseract-OCR

# Языковые пакеты (если не выбраны при установке)
# Скачать rus.traineddata и eng.traineddata:
# https://github.com/tesseract-ocr/tessdata
# Положить в C:\Program Files\Tesseract-OCR\tessdata\
```

**Проверка что всё работает:**
```python
import pytesseract
print(pytesseract.get_tesseract_version())  # должно быть >= 5.0
print(pytesseract.get_languages())          # должны быть ['eng', 'rus', ...]
```

---

## Этап 1 — Скриншоты (mss)

**Готовая библиотека:** [`mss`](https://github.com/BoboTiG/python-mss) — самая быстрая на рынке, ~50ms на Full HD, работает на Windows/Linux/macOS без системных разрешений.

```python
import mss
import numpy as np

def capture_screen():
    with mss.mss() as sct:
        monitor = sct.monitors[1]          # основной монитор
        raw = sct.grab(monitor)
        return np.array(raw)               # BGRA numpy array
```

**Альтернативы если mss не подойдёт:**
- [`Pillow ImageGrab`](https://pillow.readthedocs.io/) — только Windows
- [`scrot`](https://github.com/resurrecting-open-source-projects/scrot) — только Linux, вызывать через subprocess
- [`screencapture`](https://ss64.com/osx/screencapture.html) — только macOS, через subprocess

---

## Этап 2 — OCR модуль

**Готовое решение:** [`pytesseract`](https://github.com/madmaze/pytesseract) — обёртка над Google Tesseract. Полностью оффлайн, бесплатно, точность ~95% для стандартного UI-текста.

```python
import pytesseract
import cv2

def get_screen_ocr_data(img_bgra):
    # Конвертация цветового пространства
    img_rgb = cv2.cvtColor(img_bgra, cv2.COLOR_BGRA2RGB)
    
    # OCR с полными метаданными
    data = pytesseract.image_to_data(
        img_rgb,
        lang='rus+eng',
        output_type=pytesseract.Output.DICT,
        config='--psm 11'  # разреженный текст, без предположений о блоках
    )
    
    elements = []
    for i in range(len(data['text'])):
        text = data['text'][i].strip()
        conf = int(data['conf'][i])
        if text and conf > 60:
            cx = data['left'][i] + data['width'][i] // 2   # центр X
            cy = data['top'][i] + data['height'][i] // 2   # центр Y
            elements.append({"text": text, "x": cx, "y": cy, "conf": conf})
    
    return {"status": "success", "data": elements}
```

**Параметры `--psm` которые стоит знать:**
- `--psm 11` — найти текст где угодно (лучший для UI)
- `--psm 6` — единый блок текста (быстрее, но хуже на UI)
- `--psm 3` — авто (по умолчанию)

**Готовые альтернативы Tesseract:**
- [`EasyOCR`](https://github.com/JaidedAI/EasyOCR) — лучше распознаёт нестандартные шрифты, но тяжелее (PyTorch)
- [`PaddleOCR`](https://github.com/PaddlePaddle/PaddleOCR) — лучшая точность для смешанного текста, но сложнее в установке

---

## Этап 3 — Управление ОС

**Клики — [`pyautogui`](https://github.com/asweigart/pyautogui):**

```python
import pyautogui

def perform_fast_click(x: int, y: int) -> dict:
    try:
        w, h = pyautogui.size()
        if not (0 <= x <= w and 0 <= y <= h):
            return {"status": "error", "message": f"Out of bounds: {x},{y}"}
        pyautogui.PAUSE = 0.05
        pyautogui.click(x=x, y=y)
        return {"status": "success", "message": f"Clicked at {x},{y}"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
```

**Ввод текста — [`pyperclip`](https://github.com/asweigart/pyperclip) + hotkey (единственный надёжный способ для кириллицы):**

```python
import pyperclip
import pyautogui

def perform_type(text: str) -> dict:
    try:
        pyperclip.copy(text)
        pyautogui.hotkey('ctrl', 'v')
        return {"status": "success", "message": "Typed text successfully"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
```

**Готовая альтернатива:** [`keyboard`](https://github.com/boppreh/keyboard) — поддерживает Unicode нативно через `keyboard.write(text)`, но требует прав администратора на Linux.

---

## Этап 4 — MCP сервер

**Готовый SDK:** [Официальный MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk). Ставится через `pip install mcp`.

```python
from mcp.server.fastmcp import FastMCP
import mss, numpy as np, cv2

mcp = FastMCP("FastClick_RPA")

@mcp.tool()
def scan_ui_elements() -> dict:
    """Returns all visible text elements with X,Y coordinates."""
    img = capture_screen()
    return get_screen_ocr_data(img)

@mcp.tool()
def system_click(x: int, y: int) -> dict:
    """Performs a left mouse click at X, Y."""
    return perform_fast_click(x, y)

@mcp.tool()
def system_type(text: str) -> dict:
    """Types text using clipboard (supports Cyrillic)."""
    return perform_type(text)

if __name__ == "__main__":
    mcp.run(transport='stdio')
```

**Конфиг для MCP-клиента (claude_desktop_config.json):**
```json
{
  "mcpServers": {
    "fastclick-rpa": {
      "command": "python",
      "args": ["C:/путь/к/local_rpa_mcp.py"]
    }
  }
}
```

---

## Этап 5 — Тестирование

```python
import time, unittest

class TestFastClick(unittest.TestCase):
    
    def test_scan_speed(self):
        start = time.time()
        result = scan_ui_elements()
        elapsed = time.time() - start
        self.assertEqual(result['status'], 'success')
        self.assertLess(elapsed, 3.0)          # < 3 сек на Full HD
    
    def test_click_out_of_bounds(self):
        result = perform_fast_click(-1, -1)
        self.assertEqual(result['status'], 'error')
        self.assertIn('bounds', result['message'])
    
    def test_tesseract_missing(self):
        # Временно сломать путь к Tesseract
        import pytesseract
        old = pytesseract.pytesseract.tesseract_cmd
        pytesseract.pytesseract.tesseract_cmd = 'nonexistent'
        result = get_screen_ocr_data(np.zeros((100,100,4), dtype=np.uint8))
        self.assertEqual(result['status'], 'error')  # silent fail, не краш
        pytesseract.pytesseract.tesseract_cmd = old
    
    def test_cyrillic_type(self):
        # Открыть Блокнот вручную перед тестом
        result = perform_type('Привет мир')
        self.assertEqual(result['status'], 'success')
```

---

## Этап 6 — Оптимизация (region_of_interest)

Сканировать только активное окно вместо всего экрана — ускорение в 3–5x:

```python
import pyautogui
import mss

def get_active_window_region():
    """Возвращает bbox активного окна."""
    # Windows — через win32gui
    import win32gui
    hwnd = win32gui.GetForegroundWindow()
    rect = win32gui.GetWindowRect(hwnd)
    return {"left": rect[0], "top": rect[1],
            "width": rect[2]-rect[0], "height": rect[3]-rect[1]}

@mcp.tool()
def scan_region(x: int, y: int, width: int, height: int) -> dict:
    """Scans only a specific screen region (faster than full screen)."""
    with mss.mss() as sct:
        region = {"left": x, "top": y, "width": width, "height": height}
        img = np.array(sct.grab(region))
    return get_screen_ocr_data(img)
```

**Готовые либы для работы с окнами:**
- Windows: [`pywin32`](https://github.com/mhammond/pywin32) (`win32gui.GetForegroundWindow`)
- macOS: [`pyobjc`](https://github.com/ronaldoussoren/pyobjc) (`NSWorkspace.sharedWorkspace`)
- Linux: [`ewmh`](https://github.com/parkouss/ewmh) (`ewmh.getActiveWindow`)
- Кроссплатформенно: [`pygetwindow`](https://github.com/asweigart/PyGetWindow)

---

## Этап 7 — Безопасность

```python
# Whitelist разрешённых зон (например, только браузер)
SAFE_ZONES = [
    {"name": "browser_area", "x": 0, "y": 80, "w": 1920, "h": 980}
]

def is_in_safe_zone(x, y):
    return any(
        z["x"] <= x <= z["x"]+z["w"] and z["y"] <= y <= z["y"]+z["h"]
        for z in SAFE_ZONES
    )

# Логирование всех действий
import logging
logging.basicConfig(
    filename='rpa_actions.log',
    level=logging.INFO,
    format='%(asctime)s %(message)s'
)

def perform_fast_click(x, y):
    logging.info(f"CLICK {x},{y}")
    if not is_in_safe_zone(x, y):
        logging.warning(f"BLOCKED click outside safe zone: {x},{y}")
        return {"status": "error", "message": "Outside safe zone"}
    # ... остальная логика
```

---

## Этап 8 — Деплой

Финальная структура проекта:

```
fastclick_rpa/
├── local_rpa_mcp.py      # точка входа
├── ocr_engine.py         # этап 2
├── os_controller.py      # этап 3
├── security.py           # этап 7
├── requirements.txt
└── README.md             # инструкция по Tesseract PATH
```

**requirements.txt:**
```
mcp>=1.0.0
pytesseract>=0.3.10
mss>=9.0.0
numpy>=1.24.0
opencv-python>=4.8.0
pyautogui>=0.9.54
pyperclip>=1.8.2
pywin32>=306; sys_platform=="win32"
pygetwindow>=0.0.9
```
