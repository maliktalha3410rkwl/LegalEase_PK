"""Tests for the PDF & Contract Risk Analyzer service, AI integration, and routes."""

import io
from unittest.mock import MagicMock, patch

import pytest
from docx import Document as DocxDocument
from reportlab.pdfgen import canvas
from werkzeug.datastructures import FileStorage

from app.services.ai_service import AIService
from app.services.contract_analyzer_service import (
    ContractExtractionError,
    MAX_FILE_BYTES,
    extract_contract_text,
    scan_contract_risks,
)


def _make_pdf_bytes(text: str) -> bytes:
    """Create a real in-memory text PDF using ReportLab."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 750, text)
    c.save()
    buf.seek(0)
    return buf.read()


def _make_docx_bytes(text: str) -> bytes:
    """Create a real in-memory DOCX document using python-docx."""
    buf = io.BytesIO()
    doc = DocxDocument()
    doc.add_paragraph(text)
    doc.save(buf)
    buf.seek(0)
    return buf.read()


class TestContractExtraction:
    def test_extract_pdf_bytes(self):
        sample = 'TENANCY AGREEMENT between Landlord Ali and Tenant Bilal for PKR 50000 monthly rent.'
        fs = FileStorage(stream=io.BytesIO(_make_pdf_bytes(sample)), filename='lease.pdf')
        meta = extract_contract_text(fs)
        assert meta['file_type'] == 'pdf'
        assert meta['page_count'] == 1
        assert 'TENANCY AGREEMENT' in meta['text']

    def test_extract_docx_bytes(self):
        sample = 'EMPLOYMENT CONTRACT: Probation period is 3 months with 30 days notice.'
        fs = FileStorage(stream=io.BytesIO(_make_docx_bytes(sample)), filename='offer.docx')
        meta = extract_contract_text(fs)
        assert meta['file_type'] == 'docx'
        assert 'EMPLOYMENT CONTRACT' in meta['text']

    def test_extract_txt_and_paste(self):
        sample = 'FREELANCE AGREEMENT: Deliverables due in 14 days for PKR 100,000.'
        fs = FileStorage(stream=io.BytesIO(sample.encode('utf-8')), filename='freelance.txt')
        meta = extract_contract_text(fs)
        assert meta['file_type'] == 'txt'
        assert 'FREELANCE AGREEMENT' in meta['text']

        pasted = extract_contract_text(None, sample)
        assert pasted['source'] == 'paste'
        assert pasted['file_type'] == 'text'

    def test_rejects_unsupported_extension_and_bad_inputs(self):
        bad_ext = FileStorage(stream=io.BytesIO(b'binary'), filename='malware.exe')
        with pytest.raises(ContractExtractionError, match='Unsupported file format'):
            extract_contract_text(bad_ext)

        corrupt_pdf = FileStorage(stream=io.BytesIO(b'not-a-pdf'), filename='broken.pdf')
        with pytest.raises(ContractExtractionError, match='Could not read this PDF'):
            extract_contract_text(corrupt_pdf)

        too_short = 'Too short'
        with pytest.raises(ContractExtractionError, match='at least 30 characters'):
            extract_contract_text(None, too_short)

        oversized = FileStorage(stream=io.BytesIO(b'a' * (MAX_FILE_BYTES + 1)), filename='huge.txt')
        with pytest.raises(ContractExtractionError, match='5 MB'):
            extract_contract_text(oversized)


class TestRiskScannerAndAI:
    def test_risk_scanner_flags_high_and_missing_terms(self):
        risky_contract = (
            'The Employer may terminate this contract at its sole discretion without prior notice '
            'and Employee shall not work in any similar business for 3 years and forfeit all dues.'
        )
        flags = scan_contract_risks(risky_contract, contract_type='employment')
        ids = {f['id'] for f in flags}
        assert 'unilateral_termination' in ids
        assert 'restraint_of_trade' in ids
        assert 'heavy_penalty' in ids
        assert 'missing_jurisdiction' in ids

    def test_tenancy_missing_deposit_refund_flagged(self):
        lease = 'Tenancy Agreement for House 10 Lahore. Monthly rent PKR 40000 for 11 months with 30 days notice.'
        flags = scan_contract_risks(lease, contract_type='tenancy')
        assert any(f['id'] == 'missing_deposit_refund' for f in flags)

    def test_analyze_contract_offline_mode(self):
        svc = AIService(groq_api_key='', gemini_api_key='')
        res = svc.analyze_contract(
            contract_text='Tenancy agreement in Lahore. Landlord may evict without prior notice.',
            contract_type='tenancy',
            jurisdiction='Punjab',
            language='en',
        )
        assert res['success'] is True
        assert res['is_live_ai'] is False
        assert 'Local Risk Scanner' in res['provider']
        assert len(res['risk_flags']) >= 1

    def test_analyze_contract_mocked_groq_live(self):
        svc = AIService(groq_api_key='gsk_mock_valid_key_123456789012345', groq_model='openai/gpt-oss-120b')
        mock_completion = MagicMock()
        mock_completion.choices = [
            MagicMock(message=MagicMock(content='## 1. Executive Summary\nTest lease summary.'))
        ]
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_completion

        with patch.object(svc, '_get_groq_client', return_value=mock_client):
            res = svc.analyze_contract(
                contract_text='Rental contract for house in Gulberg Lahore with 30 days notice.',
                contract_type='tenancy',
                jurisdiction='Punjab',
                language='en',
                focus_question='Is the notice period fair?',
            )

        assert res['success'] is True
        assert res['is_live_ai'] is True
        assert 'Groq AI' in res['provider']
        assert 'Executive Summary' in res['analysis']
        mock_client.chat.completions.create.assert_called_once()


class TestAnalyzerRoutes:
    def test_get_analyzer_english_and_urdu(self, client):
        resp_en = client.get('/analyzer/')
        assert resp_en.status_code == 200
        html_en = resp_en.get_data(as_text=True)
        assert 'AI PDF &amp; Contract Analyzer' in html_en
        assert 'btn-load-sample-contract' in html_en
        assert 'RESIDENTIAL TENANCY AGREEMENT (LAHORE)' in html_en

        resp_ur = client.get('/analyzer/?lang=ur')
        assert resp_ur.status_code == 200
        assert 'معاہدہ تجزیہ کار'.encode('utf-8') in resp_ur.data

    def test_post_pdf_upload_returns_analysis(self, client):
        pdf_bytes = _make_pdf_bytes(
            'RENTAL AGREEMENT: Landlord may terminate without prior notice. Rent PKR 50000 in Lahore.'
        )
        resp = client.post(
            '/analyzer/',
            data={
                'contract_type': 'tenancy',
                'jurisdiction': 'Punjab',
                'language': 'en',
                'contract_file': (io.BytesIO(pdf_bytes), 'sample_lease.pdf'),
            },
            content_type='multipart/form-data',
        )
        assert resp.status_code == 200
        assert b'sample_lease.pdf' in resp.data
        assert b'Automated Risk Pre-Scan Flags' in resp.data
        assert b'Unilateral Termination Without Notice' in resp.data

    def test_post_docx_upload_returns_analysis(self, client):
        docx_bytes = _make_docx_bytes(
            'EMPLOYMENT CONTRACT: Employee shall not work for any competitor for 2 years.'
        )
        resp = client.post(
            '/analyzer/',
            data={
                'contract_type': 'employment',
                'jurisdiction': 'Pakistan Federal',
                'language': 'en',
                'contract_file': (io.BytesIO(docx_bytes), 'employment.docx'),
            },
            content_type='multipart/form-data',
        )
        assert resp.status_code == 200
        assert b'employment.docx' in resp.data
        assert b'Section 27' in resp.data

    def test_post_invalid_file_shows_warning_gracefully(self, client):
        resp = client.post(
            '/analyzer/',
            data={
                'contract_type': 'general',
                'jurisdiction': 'Pakistan Federal',
                'language': 'en',
                'contract_file': (io.BytesIO(b'bad'), 'photo.png'),
            },
            content_type='multipart/form-data',
        )
        assert resp.status_code == 200
        assert b'Unsupported file format' in resp.data
