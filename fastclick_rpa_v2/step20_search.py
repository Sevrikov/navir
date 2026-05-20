import os_controller
import ocr_engine
import json
import time

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")

    print("Clicking Search (Поиск) at (798, 165)...")
    os_controller.perform_background_click(798, 165)
    time.sleep(1)
    
    print("Typing 'исключенные места'...")
    os_controller.perform_background_type("исключенные места\n")
    time.sleep(4)
    
    print("Scanning UI after search...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        with open("scan_results_search.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Important elements found in the center:")
        for el in data:
            if el['y'] > 150 and el['text'] != '[UI Element]':
                if 'исключен' in el['text'].lower() or 'списки' in el['text'].lower() or 'места' in el['text'].lower():
                    print(f"'{el['text']}' at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
