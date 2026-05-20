import os_controller
import ocr_engine
import json

def main():
    print("Binding to Google Ads window...")
    res = os_controller.bind_window("Google Реклама")
    if res["status"] != "success":
        print("Could not bind.")
        return

    print("Scanning Conversions UI...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        with open("scan_results_dedup.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Important elements found:")
        for el in data:
            text = el['text'].lower()
            if any(keyword in text for keyword in ['purchase', 'покупк', 'распродаж', 'основн', 'вспомог', 'primary', 'secondary', 'ui element']):
                # Only print non-UI elements or specific UI elements if needed, but let's just print text matches
                if text != '[ui element]':
                    print(f"Text: '{el['text']}' at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
