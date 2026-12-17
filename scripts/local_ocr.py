"""Local Chinese OCR. No cloud API."""
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)


def recognize(image):
    from PIL import ImageOps
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((2800, 2800))
    import numpy as np
    rows, _ = engine()(np.array(image)[:, :, ::-1].copy())
    if not rows:
        raise ValueError("OCR empty")
    return "\n".join(("[待核]" if float(conf) < 0.85 else "") + text
                     for _, text, conf in rows)


def read_image(path):
    from PIL import Image
    with Image.open(path) as image:
        return recognize(image)


def read_page(path, index):
    import pypdfium2 as pdfium
    with pdfium.PdfDocument(str(Path(path))) as pdf:
        page = pdf[index]
        scale = min(3, 2600 / max(page.get_size()))
        bitmap = page.render(scale=scale)
        return recognize(bitmap.to_pil())
