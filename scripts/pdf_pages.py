"""Keep native text and inspect the area occupied by scanned images."""
from contextlib import ExitStack
import re


def pages(path, issues, ocr):
    from pypdf import PdfReader
    with ExitStack() as stack:
        reader = PdfReader(stack.enter_context(path.open("rb")))
        try:
            import pypdfium2 as pdf
            doc = stack.enter_context(pdf.PdfDocument(str(path)))
        except Exception:
            doc = None
        for i, page in enumerate(reader.pages, 1):
            loc = f"p{i}"
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            if text.strip():
                yield loc, text
            view = None
            try:
                need = not text.strip()
                if not need:
                    try:
                        if doc is None:
                            raise ValueError("no renderer")
                        view = doc[i-1]
                        area = max(1, view.get_width()*view.get_height())
                        boxes = [obj.get_bounds() for obj in view.get_objects(
                            filter=[pdf.raw.FPDF_PAGEOBJ_IMAGE], max_depth=8)]
                        ratio = sum(abs((r-l)*(t-b)) for l,b,r,t in boxes)/area
                        need = bool(boxes) and (ratio >= .25 or len("".join(text.split())) < 32)
                    except Exception:
                        try:
                            need = bool(page.images)
                        except Exception:
                            need = True
                if not need:
                    continue
                if not ocr:
                    issues.append(loc+" image content not checked (--no-ocr)")
                    continue
                if doc is None:
                    raise RuntimeError("PDF renderer unavailable")
                if view is None:
                    view = doc[i-1]
                from local_ocr import recognize
                scale = min(3, 2600/max(view.get_size()))
                bitmap = view.render(scale=scale)
                try:
                    found = recognize(bitmap.to_pil())
                finally:
                    bitmap.close()
                known = re.sub(r"\s+", "", text)
                extra = [line for line in found.splitlines()
                         if re.sub(r"\s+", "", line.removeprefix("[待核]")) not in known]
                if extra:
                    yield loc + "-OCR", "\n".join(extra)
                elif not text.strip():
                    issues.append(loc+" no text")
            except Exception as exc:
                issues.append(f"{loc} OCR failed: {str(exc)[:120]}")
            finally:
                if view is not None:
                    view.close()
