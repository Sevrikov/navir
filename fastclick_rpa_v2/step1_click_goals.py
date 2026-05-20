import os_controller
import ocr_engine
import json
import time

def main():
    print("Binding to Google Ads window...")
    res = os_controller.bind_window("Обзор - Електроном - Google Реклама")
    if res["status"] != "success":
        print("Could not bind.")
        return

    # Кликаем на "Цели" в самой левой панели (x=40, y=460 - вычислено по OCR и скриншоту)
    print("Clicking 'Цели' at x=40, y=460...")
    os_controller.perform_background_click(40, 460)
    
    # Ждем загрузки второго меню
    time.sleep(3)
    
    print("Scanning UI elements after clicking 'Цели'...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        with open("scan_results_step2.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Looking for 'Конверсии' or 'Сводка'...")
        for el in data:
            text = el['text'].lower()
            if 'конверс' in text or 'сводка' in text:
                print(f"Found: {el['text']} at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
