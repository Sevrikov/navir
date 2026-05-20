import os_controller
import ocr_engine
import json

def main():
    print("Binding to Google Ads window...")
    res = os_controller.bind_window("Обзор - Електроном - Google Реклама")
    print("Bind result:", res)
    
    if res["status"] != "success":
        print("Could not bind.")
        return
        
    print("Scanning UI elements...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        print(f"Found {len(data)} elements. Saving to scan_results.json")
        with open("scan_results.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            
        # Print top 20 elements to terminal just to see
        for el in data[:20]:
            print(f"Text: {el['text']} at ({el['x']}, {el['y']})")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
