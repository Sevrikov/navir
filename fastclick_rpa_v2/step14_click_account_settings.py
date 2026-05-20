import os_controller
import ocr_engine
import json
import time

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")

    print("Clicking 'Настройки' at (149, 434)...")
    os_controller.perform_background_click(149, 434)
    time.sleep(3)
    
    print("Scanning UI after clicking Настройки...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        with open("scan_results_account_settings.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Looking for 'Исключенные места размещения' or similar in main view...")
        for el in data:
            text = el['text'].lower()
            if any(keyword in text for keyword in ['исключен', 'размещен', 'места', 'приложен', 'категор']):
                print(f"'{el['text']}' at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
