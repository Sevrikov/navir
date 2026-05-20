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

    print("Scanning UI for input field...")
    scan_res = ocr_engine.get_screen_ocr_data()
    
    if scan_res["status"] == "success":
        data = scan_res["data"]
        
        # We look for a UI element that represents the text area. 
        # Usually it's below the text "Укажите" or it's a large UI element.
        # Alternatively, we can just look for the word "URL" or "Укажите" or "добавить"
        # Since finding the exact text field might be tricky, we can try to find the biggest UI Element in the center, 
        # or we just assume the user focused it.
        # Let's find "Укажите" or "URL" to click slightly below it.
        target_x, target_y = None, None
        
        for el in data:
            text = el['text'].lower()
            if 'url' in text or 'укажите' in text or 'добав' in text or 'строку' in text or 'ввести' in text:
                print(f"Found hint text: {el['text']} at {el['x']}, {el['y']}")
                # The text area is usually slightly below the hint
                target_x = el['x']
                target_y = el['y'] + 50
                break
                
        # If we didn't find the text, maybe look for [UI Element] that is wide
        if not target_x:
            for el in data:
                if el['text'] == '[UI Element]' and el['w'] > 200 and el['h'] > 30:
                    print(f"Found large UI element at {el['x']}, {el['y']}")
                    target_x = el['x']
                    target_y = el['y']
                    break
        
        if target_x and target_y:
            print(f"Clicking at ({target_x}, {target_y}) to focus the input field...")
            os_controller.perform_background_click(target_x, target_y)
            time.sleep(1)
            
            print("Typing mobileappcategory::69500...")
            os_controller.perform_background_type("mobileappcategory::69500")
            time.sleep(1)
            
            # Press enter (or we can just leave it for the user to click Add)
            print("Typing done!")
        else:
            print("Could not find the input field based on OCR.")
            # Fallback: just type assuming it's already focused
            print("Assuming field is focused, typing directly...")
            os_controller.perform_background_type("mobileappcategory::69500")
            
    else:
        print("OCR failed:", scan_res)

if __name__ == "__main__":
    main()
