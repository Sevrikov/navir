import os_controller
import ocr_engine
import json
import time

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")

    print("Scanning UI to find 'Ввод' tab...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        
        target_x, target_y = None, None
        for el in data:
            if el['text'].lower() == 'ввод':
                print(f"Found 'Ввод' at ({el['x']}, {el['y']})")
                target_x = el['x']
                target_y = el['y']
                break
                
        if target_x and target_y:
            print(f"Clicking 'Ввод' at ({target_x}, {target_y})...")
            os_controller.perform_background_click(target_x, target_y)
            time.sleep(2)
            
            print("Typing mobileappcategory::69500...")
            os_controller.perform_background_type("mobileappcategory::69500")
            time.sleep(1)
            
            # Click the blue button "Добавить X мест размещения"
            # It usually appears after typing. Let's do another scan to find it, 
            # or just leave it for the user to verify!
            print("Typed! Waiting for user to verify and click Add/Save.")
        else:
            print("Could not find 'Ввод'.")
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
