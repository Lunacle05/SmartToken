"""Internal one-page PDF raster worker; bounded stdin/stdout, no source files.

Called only after materials.py validates PDF resource/decompression budgets.
Exit status: 2 optional dependency missing, 3 pixel/page bounds, 4 bad PDF.
The caller enforces the wall-clock timeout and never returns worker stderr.
"""
import io
import math
import sys


def _limit_process():
    try:
        import resource
    except ImportError:  # Windows still uses parent process timeout/pixel bounds.
        return
    memory = 768 * 1024 * 1024
    for key, soft in ((resource.RLIMIT_AS, memory), (resource.RLIMIT_CPU, 15)):
        _, hard = resource.getrlimit(key)
        limit = soft if hard == resource.RLIM_INFINITY else min(soft, hard)
        resource.setrlimit(key, (limit, limit))


def main():
    _limit_process()
    try:
        import pypdfium2
        from PIL import Image  # noqa: F401; PdfBitmap.to_pil requires Pillow.
    except ImportError:
        return 2
    try:
        page_index, pixels, dimension = map(int, sys.argv[1:])
        if not 0 <= page_index < 100 or not 1 <= pixels <= 3_000_000 or not 1 <= dimension <= 3_000:
            return 3
        data = sys.stdin.buffer.read(4 * 1024 * 1024 + 1)
        if len(data) > 4 * 1024 * 1024 or not data.startswith(b'%PDF-'):
            return 4
        with pypdfium2.PdfDocument(data) as document:
            if page_index >= len(document):
                return 3
            page = document[page_index]
            try:
                width, height = page.get_size()
                if not all(math.isfinite(value) and 0 < value <= 20_000 for value in (width, height)):
                    return 3
                # ceil() is used by PDFium; leave one pixel of headroom per side.
                scale = min(2.0, (dimension - 1) / max(width, height),
                            math.sqrt(pixels / (width * height)))
                raster_width, raster_height = math.ceil(width * scale), math.ceil(height * scale)
                while raster_width * raster_height > pixels:
                    scale *= 0.99
                    raster_width, raster_height = math.ceil(width * scale), math.ceil(height * scale)
                if min(raster_width, raster_height) <= 0 or max(raster_width, raster_height) > dimension:
                    return 3
                bitmap = page.render(scale=scale, grayscale=True, may_draw_forms=False,
                                     draw_annots=False, limit_image_cache=True)
                try:
                    picture = bitmap.to_pil()
                    try:
                        if picture.width * picture.height > pixels or max(picture.size) > dimension:
                            return 3
                        output = io.BytesIO()
                        picture.save(output, format='PNG')
                        encoded = output.getvalue()
                    finally:
                        picture.close()
                finally:
                    bitmap.close()
            finally:
                page.close()
        if len(encoded) > pixels * 4 + 65_536:
            return 3
        sys.stdout.buffer.write(encoded)
        return 0
    except Exception:
        # Parser errors may contain private source text; emit no exception detail.
        return 4


if __name__ == '__main__':
    sys.exit(main())
