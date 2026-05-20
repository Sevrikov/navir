import pytesseract
import win32gui
import win32ui
import win32con
import numpy as np
import cv2
import os
import config
import os_controller

pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_CMD
os.environ["TESSDATA_PREFIX"] = config.TESSDATA_PREFIX

def get_window_image(hwnd):
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    width = right - left
    height = bottom - top

    if width == 0 or height == 0:
        raise ValueError("Window width or height is 0 (it might be minimized).")

    hwndDC = win32gui.GetWindowDC(hwnd)
    mfcDC  = win32ui.CreateDCFromHandle(hwndDC)
    saveDC = mfcDC.CreateCompatibleDC()

    saveBitMap = win32ui.CreateBitmap()
    saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
    saveDC.SelectObject(saveBitMap)

    import ctypes
    # 3 = PW_RENDERFULLCONTENT, работает лучше для окон с аппаратным ускорением в Windows 8.1+
    result = ctypes.windll.user32.PrintWindow(hwnd, saveDC.GetSafeHdc(), 3)
    
    bmpinfo = saveBitMap.GetInfo()
    bmpstr = saveBitMap.GetBitmapBits(True)
    
    img = np.frombuffer(bmpstr, dtype='uint8')
    img.shape = (bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4)

    win32gui.DeleteObject(saveBitMap.GetHandle())
    saveDC.DeleteDC()
    mfcDC.DeleteDC()
    win32gui.ReleaseDC(hwnd, hwndDC)

    img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    return img_bgr

def get_screen_ocr_data():
    hwnd = os_controller.active_hwnd
    if not hwnd:
        return {"status": "error", "message": "No window bound. Call bind_to_window first."}

    try:
        img_rgb = get_window_image(hwnd)
        
        gray = cv2.cvtColor(img_rgb, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)
        img_processed = cv2.cvtColor(thresh, cv2.COLOR_GRAY2RGB)
            
        ocr_data = pytesseract.image_to_data(
            img_processed, 
            lang=config.OCR_LANGUAGES, 
            output_type=pytesseract.Output.DICT,
            config='--psm 11'
        )
        
        elements = []
        for i in range(len(ocr_data['text'])):
            text = ocr_data['text'][i].strip()
            try:
                conf = int(ocr_data['conf'][i])
            except ValueError:
                continue
            
            if text and conf > config.OCR_MIN_CONFIDENCE:
                x = ocr_data['left'][i] + (ocr_data['width'][i] // 2)
                y = ocr_data['top'][i] + (ocr_data['height'][i] // 2)
                elements.append({"text": text, "x": x, "y": y, "conf": conf})
                
        # --- UI Element Detection via Contours ---
        edges = cv2.Canny(gray, 50, 150)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            # Filter standard button/input sizes
            if 20 < w < 400 and 15 < h < 80:
                # Add as UI element (can be a button, input, or icon)
                elements.append({"text": "[UI Element]", "x": x + w//2, "y": y + h//2, "w": w, "h": h, "conf": 100})

        return {"status": "success", "data": elements}
    except Exception as e:
        return {"status": "error", "message": f"OCR Error: {str(e)}"}
