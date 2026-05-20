import os_controller
import ocr_engine
import time
import win32gui

def run_tests():
    print("=== STARTING BACKGROUND RPA (V2) TESTS ===")
    
    # Чтобы протестировать, нам нужно найти любое видимое окно.
    # Попробуем привязаться к вашему редактору кода (т.к. у вас открыт файл MCP_RPA_Agent_TZ.md).
    target_title_keyword = "MCP_RPA_Agent_TZ"
    
    print(f"\n[Test 1] Binding to window containing '{target_title_keyword}'...")
    bind_res = os_controller.bind_window(target_title_keyword)
    
    if bind_res.get("status") == "success":
        print(f"✅ {bind_res.get('message')}")
        
        # Печатаем реальные размеры найденного окна
        hwnd = os_controller.active_hwnd
        rect = win32gui.GetWindowRect(hwnd)
        print(f"Window Coordinates (Screen): Left={rect[0]}, Top={rect[1]}, Right={rect[2]}, Bottom={rect[3]}")
        print(f"Window Size: {rect[2]-rect[0]}x{rect[3]-rect[1]}")
    else:
        print(f"❌ Bind Failed: {bind_res.get('message')}")
        print("Fallback: Let's try to bind to 'Explorer' or 'Program Manager' just for test.")
        bind_res = os_controller.bind_window("Program Manager")
        if bind_res.get("status") != "success":
            print("❌ Completely failed to bind to any window. Exiting.")
            return

    # 2. OCR Test
    print("\n[Test 2] Testing Background OCR Engine (PrintWindow)...")
    start_time = time.time()
    ocr_result = ocr_engine.get_screen_ocr_data()
    duration = time.time() - start_time
    
    if ocr_result.get("status") == "success":
        data = ocr_result.get("data", [])
        print(f"✅ OCR Success! Found {len(data)} text elements in {duration:.2f} seconds.")
        if data:
            print("First 3 elements found:")
            for item in data[:3]:
                print(f"  - '{item['text']}' at local coords (X:{item['x']}, Y:{item['y']}) conf:{item['conf']}")
    else:
        print(f"❌ OCR Failed: {ocr_result.get('message')}")

    # 3. Background Click Test (We will click safely at 10, 10 relative to window)
    print("\n[Test 3] Testing Background Click...")
    click_res = os_controller.perform_background_click(10, 10)
    if click_res.get("status") == "success":
         print(f"✅ {click_res.get('message')}")
    else:
         print(f"❌ Click Failed: {click_res.get('message')}")
         
    # 4. Background Type Test
    print("\n[Test 4] Testing Background Typing...")
    type_res = os_controller.perform_background_type("Test")
    if type_res.get("status") == "success":
         print(f"✅ {type_res.get('message')}")
    else:
         print(f"❌ Type Failed: {type_res.get('message')}")

    print("\n=== TESTS COMPLETED ===")

if __name__ == "__main__":
    run_tests()
