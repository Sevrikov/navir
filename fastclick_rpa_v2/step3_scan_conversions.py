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
        with open("scan_results_conversions.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        print("Found the following conversion elements:")
        for el in data:
            text = el['text'].lower()
            if any(keyword in text for keyword in ['purchase', 'покупк', 'основн', 'вспомог', 'второстепен', 'primary', 'secondary', 'действие', 'цель']):
                print(f"Found: {el['text']} at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
