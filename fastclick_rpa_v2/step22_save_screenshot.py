import os_controller
import ocr_engine
import cv2

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")
    hwnd = os_controller.active_hwnd
    if not hwnd:
        print("Could not bind.")
        return

    print("Taking screenshot...")
    img = ocr_engine.get_window_image(hwnd)
    
    # Save the image
    file_path = "debug_screenshot.png"
    cv2.imwrite(file_path, img)
    print(f"Screenshot saved to {file_path}")

if __name__ == "__main__":
    main()
