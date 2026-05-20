import os_controller
import ocr_engine
import json
import time

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")

    print("Scrolling down the sidebar to reveal more Library items...")
    os_controller.perform_background_scroll(-15, 200, 750)
    time.sleep(2)
    
    print("Scanning UI after scrolling Shared Library...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        with open("scan_results_shared_lib_scrolled.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Important elements found in the sidebar:")
        for el in data:
            if el['x'] < 300 and el['text'] != '[UI Element]':
                print(f"'{el['text']}' at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
