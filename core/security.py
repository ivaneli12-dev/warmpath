"""Upload security validation & lightweight rate limiting for WarmHiring.

Defends against:
- Disguised executables / scripts / polyglot files (strict extension + magic-byte checks)
- Malicious PDF active payloads (/JavaScript, /JS, /Launch, /OpenAction, /XFA, /AA)
- DOCX macros (vbaProject.bin), zip bombs (uncompressed size & entry count caps), and XML XXE
- Binary or oversized CSV uploads
- Rapid-fire upload flooding per IP
"""

from __future__ import annotations

import io
import re
import time
import zipfile
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

MAX_RESUME_BYTES = 5 * 1024 * 1024       # 5 MB
MAX_CSV_BYTES = 10 * 1024 * 1024         # 10 MB
MAX_DOCX_UNCOMPRESSED = 15 * 1024 * 1024 # 15 MB total across zip entries
MAX_DOCX_XML_BYTES = 5 * 1024 * 1024     # 5 MB for word/document.xml
MAX_DOCX_ENTRIES = 200

ALLOWED_RESUME_EXTS = (".pdf", ".docx")
ALLOWED_CSV_EXTS = (".csv", ".tsv", ".vcf")

# Dangerous PDF dictionary tokens indicating active code/auto-execution
PDF_DANGEROUS_PATTERNS = [
    rb"/JavaScript\b",
    rb"/JS\b",
    rb"/Launch\b",
    rb"/OpenAction\b",
    rb"/AA\b",
    rb"/RichMedia\b",
    rb"/XFA\b",
    rb"/SubmitForm\b",
    rb"/ImportData\b",
]

# Dangerous files that should never appear inside a DOCX zip container
DANGEROUS_ARCHIVE_EXTS = (
    ".bin", ".exe", ".dll", ".bat", ".cmd", ".ps1", ".vbs", ".js",
    ".sh", ".scr", ".msi", ".com", ".jar", ".app", ".dmg", ".py",
)

BINARY_MAGIC_PREFIXES = (
    b"MZ",            # Windows PE / EXE / DLL
    b"\x7fELF",       # Linux ELF binary
    b"\xcf\xfa\xed\xfe",  # macOS Mach-O 64-bit
    b"\xca\xfe\xba\xbe",  # Universal Mach-O / Java class
    b"#!/",           # Shell script shebang
)


class UploadSecurityError(ValueError):
    """Raised when an uploaded file fails security validation."""


def _clean_ext(filename: str) -> str:
    name = (filename or "").strip()
    if "\x00" in name:
        raise UploadSecurityError("Invalid filename.")
    low = name.lower()
    if "." not in low:
        return ""
    return "." + low.rsplit(".", 1)[1]


def validate_resume_upload(filename: str, raw_bytes: bytes) -> None:
    """Strictly validates uploaded PDF or DOCX resumes before parsing."""
    if not raw_bytes or len(raw_bytes) < 20:
        raise UploadSecurityError("Please upload a non-empty PDF or DOCX resume.")

    if len(raw_bytes) > MAX_RESUME_BYTES:
        raise UploadSecurityError("Resume file is too large (max 5 MB).")

    ext = _clean_ext(filename)
    if ext not in ALLOWED_RESUME_EXTS:
        raise UploadSecurityError("Only PDF (.pdf) and Word (.docx) resume files are accepted.")

    for prefix in BINARY_MAGIC_PREFIXES:
        if raw_bytes.startswith(prefix):
            raise UploadSecurityError("Executable or script files are not allowed.")

    if ext == ".pdf":
        _validate_pdf_bytes(raw_bytes)
    elif ext == ".docx":
        _validate_docx_bytes(raw_bytes)


def _validate_pdf_bytes(raw_bytes: bytes) -> None:
    # Real PDFs begin with %PDF- near byte 0 (allow tiny BOM/whitespace prefix)
    if b"%PDF-" not in raw_bytes[:16]:
        raise UploadSecurityError("File does not appear to be a valid PDF document.")

    for pat in PDF_DANGEROUS_PATTERNS:
        if re.search(pat, raw_bytes):
            raise UploadSecurityError(
                "This PDF contains active scripts or launch actions and was blocked for safety. "
                "Please re-save or print to a clean PDF and try again."
            )


def _validate_docx_bytes(raw_bytes: bytes) -> None:
    # Real DOCX files are ZIP archives starting with PK\x03\x04
    if not raw_bytes.startswith(b"PK\x03\x04"):
        raise UploadSecurityError("File does not appear to be a valid Word (.docx) document.")

    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile:
        raise UploadSecurityError("Corrupted or invalid .docx file.")

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_DOCX_ENTRIES:
            raise UploadSecurityError("DOCX archive contains too many embedded entries.")

        total_uncompressed = 0
        has_document_xml = False
        for info in infos:
            entry_low = info.filename.lower()
            if ".." in entry_low or entry_low.startswith("/"):
                raise UploadSecurityError("DOCX archive contains unsafe file paths.")
            if "vbaproject" in entry_low or "macro" in entry_low or entry_low.endswith(DANGEROUS_ARCHIVE_EXTS):
                raise UploadSecurityError("Macro-enabled or executable content inside Word documents is blocked.")
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_DOCX_UNCOMPRESSED:
                raise UploadSecurityError("DOCX uncompressed content exceeds safety limit (possible zip bomb).")
            if info.filename == "word/document.xml":
                has_document_xml = True
                if info.file_size > MAX_DOCX_XML_BYTES:
                    raise UploadSecurityError("DOCX document content exceeds safety limit.")

        if not has_document_xml:
            raise UploadSecurityError("File is missing Word document content (not a valid .docx resume).")

        xml_bytes = zf.read("word/document.xml")
        head_low = xml_bytes[:4096].lower()
        if b"<!doctype" in head_low or b"<!entity" in head_low:
            raise UploadSecurityError("Unsafe XML entity declarations detected in DOCX file.")


def validate_csv_upload(filename: str, raw_bytes: bytes) -> None:
    """Strictly validates uploaded LinkedIn Connections CSV/TSV files."""
    if not raw_bytes or len(raw_bytes) < 10:
        raise UploadSecurityError("Please upload a non-empty LinkedIn Connections CSV file.")

    if len(raw_bytes) > MAX_CSV_BYTES:
        raise UploadSecurityError("CSV file is too large (max 10 MB).")

    ext = _clean_ext(filename)
    if ext not in ALLOWED_CSV_EXTS:
        raise UploadSecurityError("Only CSV (.csv), TSV (.tsv), or Apple/Outlook vCard (.vcf) contact files are accepted.")

    for prefix in BINARY_MAGIC_PREFIXES + (b"%PDF-", b"PK\x03\x04"):
        if raw_bytes.startswith(prefix):
            raise UploadSecurityError("Binary or archive files cannot be uploaded as a CSV.")

    # Reject raw binary files containing null bytes (UTF-16 BOM is handled separately)
    is_utf16 = raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff"))
    if not is_utf16 and b"\x00" in raw_bytes[:8192]:
        raise UploadSecurityError("File appears to be binary rather than plain-text CSV.")


def sanitize_http_url(raw: str) -> str:
    """Allow only safe http(s) URLs; reject javascript:, data:, vbscript:, etc."""
    text = (raw or "").strip()
    if not text or len(text) > 2048:
        return ""
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        return ""
    low = text.lower()
    if low.startswith(("https://", "http://")):
        return text
    if low.startswith(("www.linkedin.com/", "linkedin.com/")):
        return "https://" + text
    return ""


class UploadRateLimiter:
    """In-memory per-IP sliding-window limiter for upload & scan endpoints."""

    def __init__(self, max_requests: int = 25, window_seconds: int = 300) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, client_ip: str) -> Optional[int]:
        """Returns None if allowed, or retry_after_seconds if rate-limited."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        if len(self._hits) > 2000:
            stale = [ip for ip, dq in self._hits.items() if not dq or dq[-1] < cutoff]
            for ip in stale:
                self._hits.pop(ip, None)
        q = self._hits[client_ip or "unknown"]
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (now - q[0])))
            return retry_after
        q.append(now)
        return None
