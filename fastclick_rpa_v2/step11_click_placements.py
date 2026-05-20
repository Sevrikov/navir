import os_controller
import ocr_engine
import json
import time

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")

    print("Clicking 'Контент' at (156, 547)...")
    os_controller.perform_background_click(156, 547)
    time.sleep(3)
    
    print("Scanning UI after clicking Контент...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        with open("scan_results_placements.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Looking for 'Исключения', 'Места', 'размещения', 'Категории'...")
        for el in data:
            text = el['text'].lower()
            if any(keyword in text for keyword in ['исключ', 'размещ', 'места', 'категор']):
                print(f"'{el['text']}' at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
