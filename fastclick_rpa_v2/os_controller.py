import win32gui
import win32con
import win32api
import time

active_hwnd = None

def bind_window(title):
    global active_hwnd
    # Пытаемся найти окно по точному или частичному совпадению заголовка
    def enum_cb(hwnd, results):
        if win32gui.IsWindowVisible(hwnd):
            window_text = win32gui.GetWindowText(hwnd)
            if title.lower() in window_text.lower():
                results.append((hwnd, window_text))
    
    windows = []
    win32gui.EnumWindows(enum_cb, windows)
    
    if windows:
        # Берем первое найденное окно
        active_hwnd = windows[0][0]
        actual_title = windows[0][1]
        return {"status": "success", "message": f"Bound to window: '{actual_title}' (HWND: {active_hwnd})"}
    
    return {"status": "error", "message": f"Window containing '{title}' not found"}

def perform_background_click(x, y):
    global active_hwnd
    if not active_hwnd:
        return {"status": "error", "message": "No window bound. Call bind_to_window first."}
    try:
        lparam = win32api.MAKELONG(x, y)
        win32gui.PostMessage(active_hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lparam)
        time.sleep(0.05)
        win32gui.PostMessage(active_hwnd, win32con.WM_LBUTTONUP, 0, lparam)
        return {"status": "success", "message": f"Background click sent at {x}, {y}"}
    except Exception as e:
        return {"status": "error", "message": f"OS Error: {str(e)}"}

def perform_background_type(text):
    global active_hwnd
    if not active_hwnd:
        return {"status": "error", "message": "No window bound. Call bind_to_window first."}
    try:
        for char in text:
            win32gui.SendMessage(active_hwnd, win32con.WM_CHAR, ord(char), 0)
            time.sleep(0.01)
        return {"status": "success", "message": f"Typed '{text}' in background"}
    except Exception as e:
        return {"status": "error", "message": f"OS Error: {str(e)}"}

def perform_background_scroll(clicks, x=600, y=400):
    global active_hwnd
    if not active_hwnd:
        return {"status": "error", "message": "No window bound."}
    try:
        # clicks > 0 scrolls up, clicks < 0 scrolls down
        delta = clicks * 120
        wparam = (delta & 0xFFFF) << 16
        
        # WM_MOUSEWHEEL expects screen coordinates!
        screen_x, screen_y = win32gui.ClientToScreen(active_hwnd, (x, y))
        lparam = win32api.MAKELONG(screen_x, screen_y)
        
        win32gui.PostMessage(active_hwnd, win32con.WM_MOUSEWHEEL, wparam, lparam)
        return {"status": "success", "message": f"Scrolled {clicks} clicks at client({x},{y}) -> screen({screen_x},{screen_y})"}
    except Exception as e:
        return {"status": "error", "message": f"OS Error: {str(e)}"}
