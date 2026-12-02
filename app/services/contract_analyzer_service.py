"""Contract & PDF Analyzer extraction and rule-based risk scanner for LegalEase PK.

Extracts clean plain text from uploaded PDF, DOCX, or TXT files (or pasted text)
and detects common Pakistani legal risk signals for both offline fallback and
supplementary UI risk badges.
"""

import io
import os
import re
from typing import Any, Dict, List, Optional

from docx import Document as DocxDocument
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'txt'}
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_PDF_PAGES = 50
MAX_EXTRACTED_CHARS = 30000
MIN_CONTRACT_CHARS = 30

_CONTROL_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
_MULTI_NEWLINE_RE = re.compile(r'\n{3,}')


class ContractExtractionError(ValueError):
    """Raised when an uploaded contract file or text cannot be safely extracted."""


def _clean_text(text: str) -> str:
    """Strip control characters and normalize line breaks."""
    cleaned = _CONTROL_RE.sub('', text or '')
    cleaned = cleaned.replace('\r\n', '\n').replace('\r', '\n')
    cleaned = _MULTI_NEWLINE_RE.sub('\n\n', cleaned)
    return cleaned.strip()


def _extract_pdf(raw_bytes: bytes) -> tuple[str, int]:
    """Extract text from a text-based PDF buffer. Returns (text, page_count)."""
    try:
        reader = PdfReader(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise ContractExtractionError(
            'Could not read this PDF file. Please verify it is not corrupted or password-protected.'
        ) from exc

    if getattr(reader, 'is_encrypted', False):
        raise ContractExtractionError(
            'This PDF is password-protected. Please upload an unlocked PDF or paste the contract text.'
        )

    total_pages = len(reader.pages)
    if total_pages == 0:
        raise ContractExtractionError('The uploaded PDF has no pages.')

    chunks: List[str] = []
    for page in reader.pages[:MAX_PDF_PAGES]:
        page_text = page.extract_text() or ''
        if page_text.strip():
            chunks.append(page_text.strip())

    combined = _clean_text('\n\n'.join(chunks))
    if not combined:
        raise ContractExtractionError(
            'No selectable text was found in this PDF (it may be a scanned image). '
            'Please upload a text-based PDF/DOCX or paste the contract text directly.'
        )
    return combined, total_pages


def _extract_docx(raw_bytes: bytes) -> tuple[str, int]:
    """Extract paragraphs and table text from a DOCX buffer."""
    try:
        doc = DocxDocument(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise ContractExtractionError(
            'Could not read this Word (.docx) file. Please verify the file is valid.'
        ) from exc

    parts: List[str] = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                parts.append(' | '.join(cells))

    combined = _clean_text('\n'.join(parts))
    if not combined:
        raise ContractExtractionError('The uploaded Word (.docx) file appears to be empty.')
    return combined, 1


def _extract_txt(raw_bytes: bytes) -> tuple[str, int]:
    """Decode a plain text contract file."""
    for encoding in ('utf-8-sig', 'utf-8', 'latin-1'):
        try:
            text = _clean_text(raw_bytes.decode(encoding))
            if not text:
                raise ContractExtractionError('The uploaded text file is empty.')
            return text, 1
        except UnicodeDecodeError:
            continue
    raise ContractExtractionError('Could not decode the uploaded text file as UTF-8.')


_EXTRACTORS = {
    'pdf': _extract_pdf,
    'docx': _extract_docx,
    'txt': _extract_txt,
}


def extract_contract_text(file_storage: Any = None, pasted_text: str = '') -> Dict[str, Any]:
    """Extract and validate contract text from an uploaded file or pasted text.

    Returns a metadata dict with keys: text, source, filename, file_type,
    page_count, char_count, truncated.
    """
    has_file = bool(file_storage and getattr(file_storage, 'filename', ''))
    if has_file:
        filename = os.path.basename(file_storage.filename.strip())
        ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
        if ext not in ALLOWED_EXTENSIONS:
            raise ContractExtractionError(
                'Unsupported file format. Please upload a .pdf, .docx, or .txt file.'
            )

        raw_bytes = file_storage.read()
        if not raw_bytes:
            raise ContractExtractionError('The uploaded file is empty.')
        if len(raw_bytes) > MAX_FILE_BYTES:
            raise ContractExtractionError('File exceeds the 5 MB upload limit.')

        text, page_count = _EXTRACTORS[ext](raw_bytes)
        source = 'file'
    else:
        filename = 'Pasted Contract Text'
        ext = 'text'
        page_count = 1
        text = _clean_text(pasted_text)
        source = 'paste'

    if len(text) < MIN_CONTRACT_CHARS:
        raise ContractExtractionError(
            f'Please upload a contract file or paste at least {MIN_CONTRACT_CHARS} characters of contract text.'
        )

    truncated = False
    if len(text) > MAX_EXTRACTED_CHARS or (source == 'file' and page_count > MAX_PDF_PAGES):
        text = text[:MAX_EXTRACTED_CHARS]
        truncated = True

    return {
        'text': text,
        'source': source,
        'filename': filename,
        'file_type': ext,
        'page_count': page_count,
        'char_count': len(text),
        'truncated': truncated,
    }


_RISK_RULES: List[Dict[str, Any]] = [
    {
        'id': 'unilateral_termination',
        'mode': 'present',
        'patterns': ('without prior notice', 'without any notice', 'without assigning any reason', 'sole discretion', 'بغیر کسی نوٹس'),
        'severity': 'high',
        'statute': 'Contract Act, 1872 / Natural Justice Principles',
        'title_en': 'Unilateral Termination Without Notice',
        'title_ur': 'بغیر نوٹس یکطرفہ خاتمے کی شق',
        'detail_en': 'The text contains language allowing termination without notice or reason, which creates high risk of sudden dispute.',
        'detail_ur': 'معاہدے میں بغیر پیشگی نوٹس یا وجہ بتائے معاہدہ ختم کرنے کی شق موجود ہے جو قانونی تنازع کا باعث بن سکتی ہے۔',
    },
    {
        'id': 'restraint_of_trade',
        'mode': 'present',
        'patterns': ('non-compete', 'shall not work', 'similar business', 'restraint of trade', 'competitor'),
        'severity': 'high',
        'statute': 'Section 27, Contract Act, 1872',
        'title_en': 'Possible Restraint of Trade / Non-Compete',
        'title_ur': 'کاروبار یا ملازمت پر پابندی (Section 27)',
        'detail_en': 'Post-termination non-compete restrictions are generally void in Pakistan under Section 27 of the Contract Act 1872.',
        'detail_ur': 'پاکستان میں کنٹریکٹ ایکٹ 1872 کی دفعہ 27 کے تحت ملازمت یا معاہدے کے بعد کاروبار پر پابندی کی شرائط عموماً کالعدم ہوتی ہیں۔',
    },
    {
        'id': 'heavy_penalty',
        'mode': 'present',
        'patterns': ('forfeit', 'unlimited liability', 'liquidated damages', 'penalty of', 'ضبط کر لی جائے گی'),
        'severity': 'medium',
        'statute': 'Sections 73–74, Contract Act, 1872',
        'title_en': 'Forfeiture / Penalty or Liability Clause',
        'title_ur': 'جرمانہ یا رقم ضبطی کی شق',
        'detail_en': 'Under Section 74 of the Contract Act 1872, courts only award reasonable compensation for actual loss, not arbitrary penalties.',
        'detail_ur': 'دفعہ 74 کنٹریکٹ ایکٹ کے تحت عدالت صرف معقول نقصان کا ہرجانہ دیتی ہے، غیر معمولی جرمانہ قابل نفاذ نہیں ہوتا۔',
    },
    {
        'id': 'missing_notice_period',
        'mode': 'absent',
        'patterns': ('notice', 'days', 'month', 'نوٹس', 'دن', 'ماہ'),
        'severity': 'medium',
        'statute': 'Contract Act, 1872 / Provincial Tenancy & Labor Laws',
        'title_en': 'Notice Period Not Clearly Mentioned',
        'title_ur': 'پیشگی نوٹس کی مدت واضح نہیں',
        'detail_en': 'No clear written termination notice period was detected. Pakistani contracts should state an explicit notice window (e.g., 30 days).',
        'detail_ur': 'معاہدے میں ختم کرنے کے لیے واضح پیشگی نوٹس کی مدت (مثلاً ۳۰ دن) نظر نہیں آئی۔',
    },
    {
        'id': 'missing_jurisdiction',
        'mode': 'absent',
        'patterns': ('jurisdiction', 'governing law', 'arbitration', 'court', 'pakistan', 'عدالت', 'قانون'),
        'severity': 'medium',
        'statute': 'Code of Civil Procedure, 1908',
        'title_en': 'Governing Law / Dispute Jurisdiction Missing',
        'title_ur': 'قانونی دائرہ اختیار اور عدالت کا تعین غائب',
        'detail_en': 'Specify which Pakistani province/city courts or arbitration mechanism will resolve disputes.',
        'detail_ur': 'یہ واضح کرنا ضروری ہے کہ تنازع کی صورت میں پاکستان کے کس شہر کی عدالت یا ثالثی فورم کو اختیار ہوگا۔',
    },
    {
        'id': 'missing_formalities',
        'mode': 'absent',
        'patterns': ('stamp', 'witness', 'cnic', 'signature', 'دستخط', 'گواہ', 'شناختی کارڈ', 'اسٹامپ'),
        'severity': 'info',
        'statute': 'Stamp Act, 1899 & Registration Act, 1908',
        'title_en': 'Execution Formalities (Witnesses / CNIC / Stamp)',
        'title_ur': 'گواہان، شناختی کارڈ اور اسٹامپ پیپر کی تصدیق',
        'detail_en': 'Ensure party CNICs, two witnesses, and appropriate non-judicial stamp paper are included before signing.',
        'detail_ur': 'دستخط سے قبل فریقین کے شناختی کارڈ، دو گواہان اور مناسب مالیت کے اسٹامپ پیپر کا اندراج یقینی بنائیں۔',
    },
]


def scan_contract_risks(contract_text: str, contract_type: str = 'general') -> List[Dict[str, str]]:
    """Scan contract text for Pakistani legal risk signals and missing protections."""
    lowered = (contract_text or '').lower()
    findings: List[Dict[str, str]] = []

    for rule in _RISK_RULES:
        matched = any(pat in lowered for pat in rule['patterns'])
        triggered = matched if rule['mode'] == 'present' else not matched
        if triggered:
            findings.append({
                'id': rule['id'],
                'severity': rule['severity'],
                'statute': rule['statute'],
                'title_en': rule['title_en'],
                'title_ur': rule['title_ur'],
                'detail_en': rule['detail_en'],
                'detail_ur': rule['detail_ur'],
            })

    if contract_type in ('tenancy', 'rental_agreement'):
        has_refund = any(k in lowered for k in ('refund', 'security deposit', 'سیکیورٹی', 'واپس'))
        if not has_refund:
            findings.append({
                'id': 'missing_deposit_refund',
                'severity': 'medium',
                'statute': 'Provincial Rented Premises Acts (Punjab 2009 / Sindh 1979)',
                'title_en': 'Security Deposit Refund Terms Unclear',
                'title_ur': 'سیکیورٹی ڈپازٹ واپسی کی شرائط غیر واضح',
                'detail_en': 'Rental agreements should state when and how the refundable security deposit will be returned upon handover.',
                'detail_ur': 'کرایہ نامہ میں سیکیورٹی ڈپازٹ کی واپسی کی مدت اور کٹوتی کے اصول واضح ہونے چاہئیں۔',
            })

    return findings
