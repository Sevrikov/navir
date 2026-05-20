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

    # Кликаем на "Сводка" (x=418, y=229)
    print("Clicking 'Сводка' at x=418, y=229...")
    os_controller.perform_background_click(418, 229)
    
    # Ждем загрузки таблицы конверсий
    time.sleep(5)
    
    print("Scanning UI elements after clicking 'Сводка'...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        with open("scan_results_step3.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Looking for Conversion goals (Purchase, Основная, Вспомогательная)...")
        for el in data:
            text = el['text'].lower()
            if 'purchase' in text or 'покупк' in text or 'основн' in text or 'второстеп' in text or 'вспомог' in text:
                print(f"Found: {el['text']} at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
