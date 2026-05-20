import os_controller
import ocr_engine
import time
import cv2
import win32api
import win32con

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")

    print("Pressing Escape to close search popup...")
    hwnd = os_controller.active_hwnd
    win32api.PostMessage(hwnd, win32con.WM_KEYDOWN, win32con.VK_ESCAPE, 0)
    win32api.PostMessage(hwnd, win32con.WM_KEYUP, win32con.VK_ESCAPE, 0)
    time.sleep(1)
    
    # In the screenshot, "Исключенные места размещения" is around y=850, and x=700 is a safe clickable spot
    print("Clicking 'Исключенные места размещения' row at (700, 850)...")
    os_controller.perform_background_click(700, 850)
    time.sleep(2)
    
    print("Taking screenshot of expanded section...")
    img = ocr_engine.get_window_image(hwnd)
    
    file_path = "debug_suitability_expanded.png"
    cv2.imwrite(file_path, img)
    print(f"Screenshot saved to {file_path}")

if __name__ == "__main__":
    main()
