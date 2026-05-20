import os_controller
import ocr_engine
import json
import time

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")

    print("Clicking 'Общая библиотека' at (136, 723)...")
    os_controller.perform_background_click(136, 723)
    time.sleep(3)
    
    print("Scanning UI after clicking Shared Library...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        with open("scan_results_shared_lib_expanded.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Looking for 'исключен' (Exclusions)...")
        for el in data:
            if el['x'] < 300 and 'исключен' in el['text'].lower():
                print(f"'{el['text']}' at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
