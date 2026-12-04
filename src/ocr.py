"""OCR 识别：用 tesseract 读取截图里的文字，判断登记状态。"""
from __future__ import annotations
from typing import List, Dict

import pytesseract
from PIL import Image


def setup(tesseract_cmd: str | None = None) -> None:
    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd


def image_to_text(image_path: str, lang: str = "chi_sim+eng") -> str:
    with Image.open(image_path) as im:
        return pytesseract.image_to_string(im, lang=lang)


def image_to_boxes(image_path: str, lang: str = "chi_sim+eng") -> List[Dict]:
    """返回每个词的 {text,left,top,width,height,conf}，供需要时按坐标点击用。"""
    with Image.open(image_path) as im:
        data = pytesseract.image_to_data(im, lang=lang, output_type=pytesseract.Output.DICT)
    boxes = []
    n = len(data["text"])
    for i in range(n):
        txt = (data["text"][i] or "").strip()
        if not txt:
            continue
        try:
            conf = float(data["conf"][i])
        except Exception:
            conf = -1
        boxes.append({
            "text": txt,
            "left": data["left"][i], "top": data["top"][i],
            "width": data["width"][i], "height": data["height"][i],
            "conf": conf,
        })
    return boxes


def parse_status(text: str) -> str:
    """把 OCR 出来的文字归类为三种状态。"""
    t = (text or "").replace(" ", "").replace("\n", "")
    if ("已提交" in t) or ("你已提交登记" in t):
        return "submitted"
    if ("登记中" in t) or ("请提交登记" in t):
        return "pending"
    return "unknown"
