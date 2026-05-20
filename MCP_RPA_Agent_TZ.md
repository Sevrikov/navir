# Техническое задание (ТЗ): Background Window RPA MCP Server (Фоновый RPA)

## 1. Концепция и цель проекта
**Цель:** Разработать локальный MCP-сервер (Model Context Protocol), который позволит ИИ-агенту взаимодействовать с **конкретным окном приложения в фоновом режиме**, не перехватывая физический курсор мыши и не требуя держать окно на переднем плане.

**Проблема:** Стандартные библиотеки (`pyautogui`, `mss`) работают на уровне всего экрана и физической мыши, что блокирует компьютер для пользователя во время работы агента.
**Решение:** Использование низкоуровневых системных вызовов (Win32 API) для захвата изображения конкретного окна напрямую из буфера видеокарты/памяти ОС, и отправка сигналов кликов/нажатий клавиш непосредственно в процесс окна, минуя физическую мышь.

---

## 2. Логическая архитектура (OODA-цикл для конкретного окна)
1. **Target (Выбор окна):** Сервер получает список открытых окон и привязывается к нужному по заголовку (HWND).
2. **Observe (Скриншот окна):** Сервер через `PrintWindow` или `BitBlt` читает графический буфер только этого окна, даже если оно перекрыто другими окнами. OCR (Tesseract) сканирует текст.
3. **Orient & Decide (ИИ-Агент):** LLM анализирует интерфейс конкретного окна. Координаты теперь вычисляются относительно левого верхнего угла самого окна (а не всего экрана).
4. **Act (Фоновые Клики/Ввод):** Сервер отправляет низкоуровневые сообщения `WM_LBUTTONDOWN`/`WM_LBUTTONUP` и `WM_CHAR` (или `WM_KEYDOWN`) напрямую обработчику событий целевого окна. Физическая мышь пользователя при этом не двигается.

---

## 3. Технический стек
*   **Язык:** Python 3.10+
*   **ОС:** Обязательно Windows (так как используются Win32 API).
*   **Протокол:** `mcp` (Официальный Python SDK).
*   **Управление окнами (Window Management):** `pywin32` (библиотеки `win32gui`, `win32ui`, `win32con`, `win32api`).
*   **Распознавание (OCR):** `pytesseract` (Tesseract OCR v5.0+), пакеты `rus+eng`.
*   **Компьютерное зрение:** `opencv-python` (для конвертации скриншотов из Win32-буфера).

---

## 4. Спецификация инструментов (MCP Tools)

Все инструменты работают в контексте "целевого окна" (Target Window).

### 4.1. `bind_to_window(window_title: str)`
*   **Описание:** Находит окно по заголовку и сохраняет его идентификатор (HWND) для последующих команд.
*   **Возвращает:** `{"status": "success", "message": "Bound to HWND 12345"}`

### 4.2. `scan_window_elements()`
*   **Описание:** Делает фоновый снимок привязанного окна и извлекает текст.
*   **Возвращает:** Список элементов с локальными координатами `x` и `y` (относительно границ окна).

### 4.3. `window_click(x: int, y: int)`
*   **Описание:** Отправляет сигнал клика в конкретную точку внутри окна.
*   **Реализация:** Формирует `lparam` из локальных координат и отправляет `win32gui.PostMessage(hwnd, win32con.WM_LBUTTONDOWN, ...)`.

### 4.4. `window_type(text: str)`
*   **Описание:** Отправляет сигналы нажатия клавиш в окно для ввода текста.
*   **Реализация:** Отправка `win32con.WM_CHAR` для каждого символа в очереди.

---

## 5. Элементы кода (Примеры реализации)

### 5.1. Захват фонового окна (Скриншот без mss)
```python
import win32gui
import win32ui
import win32con
import numpy as np
import cv2

def get_window_image(hwnd):
    # Получаем размеры окна
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    width = right - left
    height = bottom - top

    # Создаем контексты устройств
    hwndDC = win32gui.GetWindowDC(hwnd)
    mfcDC  = win32ui.CreateDCFromHandle(hwndDC)
    saveDC = mfcDC.CreateCompatibleDC()

    # Создаем битмап (изображение в памяти)
    saveBitMap = win32ui.CreateBitmap()
    saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
    saveDC.SelectObject(saveBitMap)

    # Копируем пиксели окна (даже если оно скрыто другим окном)
    result = win32gui.PrintWindow(hwnd, saveDC.GetSafeHdc(), 3)

    bmpinfo = saveBitMap.GetInfo()
    bmpstr = saveBitMap.GetBitmapBits(True)
    
    img = np.frombuffer(bmpstr, dtype='uint8')
    img.shape = (bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4)

    # Освобождаем ресурсы
    win32gui.DeleteObject(saveBitMap.GetHandle())
    saveDC.DeleteDC()
    mfcDC.DeleteDC()
    win32gui.ReleaseDC(hwnd, hwndDC)

    # Конвертируем из BGRA в BGR для OpenCV
    return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
```

### 5.2. Фоновый клик и печать (Без pyautogui)
```python
import win32gui
import win32con
import win32api
import time

def background_click(hwnd, x, y):
    # Упаковываем X и Y в формат DWORD для PostMessage
    lparam = win32api.MAKELONG(x, y)
    
    # Эмулируем нажатие левой кнопки
    win32gui.PostMessage(hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lparam)
    time.sleep(0.05)
    # Эмулируем отпускание левой кнопки
    win32gui.PostMessage(hwnd, win32con.WM_LBUTTONUP, 0, lparam)
    return {"status": "success", "message": f"Background click sent at {x}, {y}"}

def background_type(hwnd, text):
    for char in text:
        # Отправляем Unicode символ напрямую в процесс
        win32gui.SendMessage(hwnd, win32con.WM_CHAR, ord(char), 0)
        time.sleep(0.01)
    return {"status": "success", "message": "Text typed in background"}
```

---

## 6. Ограничения и риски фоновой архитектуры
1. **Аппаратное ускорение браузеров (Hardware Acceleration):** Самая большая проблема `PrintWindow` — он не может сфотографировать окно Chrome/Edge, если в браузере включено аппаратное ускорение видеокарты (окно будет просто черным). **Для Google Ads потребуется отключить аппаратное ускорение в настройках браузера.**
2. **Игнорирование системных сообщений:** Некоторые современные приложения (в т.ч. браузеры на Chromium) могут игнорировать программные события мыши (`WM_LBUTTONDOWN`), требуя физического фокуса для клика.
3. **Решение (Plan B):** Если фоновые клики по браузеру не сработают из-за защиты Chromium, придётся использовать интеграцию через **Playwright/Selenium**, либо возвращаться к частичному выводу окна на передний план за доли секунды до клика.
