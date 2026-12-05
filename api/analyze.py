"""Vercel Python function exposing auditable PDF diagnostics and chunking."""
from __future__ import annotations

import hashlib
import json
import sys
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

MAX_UPLOAD_BYTES = 4 * 1024 * 1024
MAX_PAGES = 30


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


class handler(BaseHTTPRequestHandler):
    def _send(self, status: int, payload: object) -> None:
        body = _json_bytes(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.rstrip("/") == "/api/analyze":
            try:
                import fitz
                pdf_version = getattr(fitz, "VersionBind", "unknown")
            except ImportError:
                self._send(503, {"status": "degraded", "pdf_dependency": False})
                return
            self._send(200, {
                "status": "ok",
                "service": "first-principles-ai-api",
                "pdf_dependency": True,
                "pdf_engine_version": str(pdf_version),
            })
        else:
            self._send(404, {"error": "Not found"})

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > MAX_UPLOAD_BYTES + 64 * 1024:
                self._send(413, {"error": "حجم الطلب غير صالح أو يتجاوز الحد المسموح."})
                return
            body = self.rfile.read(length)
            content_type = self.headers.get("Content-Type", "")

            if content_type.startswith("application/json"):
                self._handle_chunk(body)
            elif content_type.startswith("multipart/form-data"):
                self._handle_pdf(body, content_type)
            else:
                self._send(415, {"error": "نوع الطلب غير مدعوم."})
        except ValueError as exc:
            self._send(400, {"error": str(exc)})
        except Exception:
            self._send(500, {"error": "تعذر إكمال التحليل. راجع صيغة الملف أو أعد المحاولة."})

    def _handle_chunk(self, body: bytes) -> None:
        from first_principles_ai.chunking import chunk_document

        payload = json.loads(body.decode("utf-8"))
        text = payload.get("text", "")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("أدخل نصاً صالحاً قبل التقطيع.")
        if len(text) > 100_000:
            raise ValueError("الحد الأقصى للنص هو 100,000 حرف.")
        max_chars = int(payload.get("max_chars", 900))
        overlap_units = int(payload.get("overlap_units", 1))
        chunks = chunk_document(
            text,
            document_id="web-input",
            max_chars=max_chars,
            overlap_units=overlap_units,
        )
        self._send(200, {
            "mode": "chunk",
            "chunk_count": len(chunks),
            "chunks": [chunk.to_dict() for chunk in chunks],
            "method": "structure-aware",
            "notice": "المخرجات ناتجة عن محرك التقطيع الحالي؛ راجع حدود المقاطع قبل استخدامها بحثياً.",
        })

    def _handle_pdf(self, body: bytes, content_type: str) -> None:
        import fitz
        from first_principles_ai.pdf_quality import analyze_page

        message = BytesParser(policy=policy.default).parsebytes(
            ("Content-Type: " + content_type + "\r\nMIME-Version: 1.0\r\n\r\n").encode("ascii") + body
        )
        uploaded = None
        filename = "document.pdf"
        for part in message.iter_parts():
            if part.get_param("name", header="content-disposition") == "file":
                uploaded = part.get_payload(decode=True)
                filename = part.get_filename() or filename
                break
        if not uploaded:
            raise ValueError("لم يصل ملف PDF في حقل file.")
        if len(uploaded) > MAX_UPLOAD_BYTES:
            self._send(413, {"error": "الحد الأقصى لحجم PDF هو 4 ميغابايت."})
            return
        if not uploaded.startswith(b"%PDF-"):
            raise ValueError("الملف المرفوع ليس PDF صالحاً.")
        with fitz.open(stream=uploaded, filetype="pdf") as pdf:
            if len(pdf) < 1:
                raise ValueError("ملف PDF لا يحتوي على صفحات.")
            if len(pdf) > MAX_PAGES:
                raise ValueError(f"الحد الأقصى للتحليل هو {MAX_PAGES} صفحة في الطلب الواحد.")
            pages = []
            all_text = []
            for index, page in enumerate(pdf, start=1):
                text = page.get_text("text")
                all_text.append(text)
                report = analyze_page(text, index)
                pages.append({
                    "page": report.page,
                    "chars": report.chars,
                    "arabic_letter_ratio": report.arabic_letter_ratio,
                    "arabic_letters": report.arabic_letters,
                    "arabic_base_letters": report.arabic_base_letters,
                    "arabic_presentation_letters": report.arabic_presentation_letters,
                    "presentation_chars": report.presentation_chars,
                    "presentation_ratio": report.presentation_ratio,
                    "replacement_chars": report.replacement_chars,
                    "control_chars": report.control_chars,
                    "bidi_control_chars": report.bidi_control_chars,
                    "replacement_control_chars": report.replacement_control_chars,
                    "mojibake_signals": report.mojibake_signals,
                    "spaced_letter_runs": report.spaced_letter_runs,
                    "glued_long_tokens": report.glued_long_tokens,
                    "duplicate_line_ratio": report.duplicate_line_ratio,
                    "integrity_verdict": report.arabic_integrity_verdict,
                    "status": report.status,
                    "flags": report.flags,
                })
        full_text = "\n".join(all_text)
        warnings = sorted({flag for page in pages for flag in page["flags"]})
        warning_counts = {
            flag: sum(page["flags"].count(flag) for page in pages)
            for flag in warnings
        }
        self._send(200, {
            "mode": "pdf",
            "filename": Path(filename).name[:180],
            "sha256": hashlib.sha256(uploaded).hexdigest(),
            "page_count": len(pages),
            "total_chars": len(full_text),
            "pages": pages,
            "warnings": warnings,
            "warning_counts": warning_counts,
            "warning_types_count": len(warnings),
            "text_preview": full_text[:6000],
            "limitations": [
                "المؤشرات استدلالية وليست تسميات حقيقة أرضية مؤكدة.",
                "لا ينفذ هذا المسار OCR للصفحات المصورة.",
                "لا يصلح النص تلقائياً ولا يحسم حقوق إعادة الاستخدام.",
                "التحليل مؤقت ولا يحفظ الملف أو محتواه في قاعدة بيانات.",
                "نسبة العربية = الحروف العربية الأساسية وأشكال العرض ÷ جميع المحارف الأبجدية.",
                "نسبة أشكال العرض = حروف Presentation Forms ÷ جميع الحروف العربية؛ النسب محصورة بين 0 و100%.",
                "محارف الاستبدال ومحارف التحكم وعلامات اتجاه النص تُعرض كفئات منفصلة؛ وقد تكون بعض علامات الاتجاه مشروعة في سياق RTL.",
            ],
        })


if __name__ == "__main__":
    from http.server import HTTPServer
    HTTPServer(("127.0.0.1", 8000), handler).serve_forever()
