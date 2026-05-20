import os_controller
import ocr_engine
import json
import time

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")

    print("Scrolling down sidebar (x=200, y=500)...")
    os_controller.perform_background_scroll(-10, 200, 500)
    time.sleep(2)
    
    print("Scanning UI after scrolling sidebar...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        with open("scan_results_sidebar.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Important elements found in sidebar:")
        for el in data:
            if el['x'] < 300 and el['text'] != '[UI Element]':
                print(f"'{el['text']}' at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
