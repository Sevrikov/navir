import os_controller
import ocr_engine
import time
import cv2

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")

    print("Clicking Search (Поиск) at (798, 165)...")
    os_controller.perform_background_click(798, 165)
    time.sleep(1)
    
    print("Typing 'соответствие контента'...")
    os_controller.perform_background_type("соответствие контента\n")
    time.sleep(3)
    
    print("Taking screenshot of search results...")
    hwnd = os_controller.active_hwnd
    img = ocr_engine.get_window_image(hwnd)
    
    file_path = "debug_search_suitability.png"
    cv2.imwrite(file_path, img)
    print(f"Screenshot saved to {file_path}")

if __name__ == "__main__":
    main()
