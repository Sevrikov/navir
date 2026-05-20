import ocr_engine
import json
import cv2

def main():
    img = cv2.imread("debug_screenshot.png")
    
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)
    img_processed = cv2.cvtColor(thresh, cv2.COLOR_GRAY2RGB)
    
    import pytesseract
    import config
    ocr_data = pytesseract.image_to_data(
        img_processed, 
        lang=config.OCR_LANGUAGES, 
        output_type=pytesseract.Output.DICT,
        config='--psm 11'
    )
    
    for i in range(len(ocr_data['text'])):
        text = ocr_data['text'][i].strip()
        conf = int(ocr_data['conf'][i]) if ocr_data['conf'][i] != '-1' else 0
        if text and conf > 40:
            x = ocr_data['left'][i] + (ocr_data['width'][i] // 2)
            y = ocr_data['top'][i] + (ocr_data['height'][i] // 2)
            if 330 < y < 380 and 280 < x < 450:
                print(f"'{text}' at {x}, {y} (conf: {conf})")

if __name__ == "__main__":
    main()
