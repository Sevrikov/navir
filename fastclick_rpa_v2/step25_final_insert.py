import os_controller
import time

def main():
    print("Binding to Google Ads window...")
    os_controller.bind_window("Google Реклама")

    print("Clicking 'Ввод' tab at (374, 353)...")
    os_controller.perform_background_click(374, 353)
    time.sleep(1)
    
    print("Clicking text area at (450, 450)...")
    os_controller.perform_background_click(450, 450)
    time.sleep(1)
    
    print("Typing mobileappcategory::69500...")
    os_controller.perform_background_type("mobileappcategory::69500")
    print("Typing complete!")

if __name__ == "__main__":
    main()
