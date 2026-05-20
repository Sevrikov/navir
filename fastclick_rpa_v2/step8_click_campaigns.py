import os_controller
import ocr_engine
import json
import time

def main():
    print("Binding to Google Ads window...")
    res = os_controller.bind_window("Google Реклама")
    if res["status"] != "success":
        print("Could not bind.")
        return

    print("Clicking 'Кампании' at (40, 348)...")
    os_controller.perform_background_click(40, 348)
    
    time.sleep(3)
    
    print("Scanning UI after clicking Кампании...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        with open("scan_results_campaigns.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Looking for 'Настройки' (Settings)...")
        for el in data:
            text = el['text'].lower()
            if 'настройк' in text or 'настройк' in text or 'settings' in text:
                print(f"Found: '{el['text']}' at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
