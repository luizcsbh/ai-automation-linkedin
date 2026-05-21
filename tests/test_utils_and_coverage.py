"""
Testes — Logger, Calculator (calculate_from_pdf), e Resume Builder (_generate_pdf).
"""
from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, mock_open

from src.utils.logger import log_application, log_error, log_warning, log_info
from src.ats.calculator import ATSCalculator, extract_text_from_pdf
from src.ats.job_parser import JobParser


# ════════════════════════════════════════════════════════════
# LOGGER TESTS
# ════════════════════════════════════════════════════════════

class TestLogger:

    def test_log_application_does_not_raise(self):
        """log_application deve escrever no log sem erros."""
        log_application(
            vaga="Desenvolvedor Python",
            empresa="TechCorp",
            ats_score=78.5,
            curriculo="curriculo_base.pdf",
            metodo="Selecionado",
            status="Enviado",
        )

    def test_log_application_with_upload_method(self):
        """log_application com método Upload deve funcionar."""
        log_application(
            vaga="Engenheiro de Dados",
            empresa="DataCo",
            ats_score=65.0,
            curriculo="curriculo_vaga_abc123.pdf",
            metodo="Upload",
            status="Enviado",
        )

    def test_log_application_with_failed_status(self):
        """log_application com status Falhou deve funcionar."""
        log_application(
            vaga="Dev Backend",
            empresa="Startup",
            ats_score=45.0,
            curriculo="—",
            metodo="—",
            status="Pulado (ATS insuficiente)",
        )

    def test_log_error_without_exception(self):
        """log_error sem exception não deve lançar erro."""
        log_error("Erro de teste")

    def test_log_error_with_exception(self):
        """log_error com exception deve funcionar."""
        try:
            raise ValueError("Erro simulado")
        except ValueError as e:
            log_error("Erro capturado", e)

    def test_log_warning_does_not_raise(self):
        """log_warning deve funcionar sem erros."""
        log_warning("Aviso de teste: currículo não encontrado")

    def test_log_info_does_not_raise(self):
        """log_info deve funcionar sem erros."""
        log_info("Iniciando automação...")

    def test_log_application_ats_score_format(self):
        """ATS Score deve aceitar float com casas decimais."""
        log_application(
            vaga="Dev",
            empresa="Co",
            ats_score=99.99,
            curriculo="base.pdf",
            metodo="Selecionado",
            status="Enviado",
        )

    def test_log_application_zero_score(self):
        """ATS Score zero deve ser aceito."""
        log_application(
            vaga="Dev",
            empresa="Co",
            ats_score=0.0,
            curriculo="base.pdf",
            metodo="—",
            status="Pulado",
        )


# ════════════════════════════════════════════════════════════
# CALCULATOR — calculate_from_pdf
# ════════════════════════════════════════════════════════════

class TestCalculateFromPdf:

    def test_calculate_from_pdf_returns_tuple(self, tmp_path):
        """calculate_from_pdf deve retornar (score, text)."""
        pdf = tmp_path / "test_resume.pdf"
        pdf.write_bytes(b"%PDF-1.4 fake")

        job = JobParser().parse(
            "Python Developer with Django and Docker",
            title="Dev",
            company="Co",
        )
        calc = ATSCalculator()

        with patch("src.ats.calculator.extract_text_from_pdf") as mock_extract:
            mock_extract.return_value = "Python Django Docker developer experience"
            score, text = calc.calculate_from_pdf(str(pdf), job)

        assert isinstance(score, float)
        assert 0.0 <= score <= 100.0
        assert isinstance(text, str)
        assert len(text) > 0

    def test_calculate_from_pdf_uses_extracted_text(self, tmp_path):
        """Score deve ser calculado com base no texto extraído do PDF."""
        pdf = tmp_path / "resume.pdf"
        pdf.write_bytes(b"%PDF")
        job = JobParser().parse("Python Django Docker", title="Dev", company="Co")
        calc = ATSCalculator()

        with patch("src.ats.calculator.extract_text_from_pdf") as mock_extract:
            mock_extract.return_value = "Python Django Docker AWS"
            score, text = calc.calculate_from_pdf(str(pdf), job)

        assert score > 0


# ════════════════════════════════════════════════════════════
# extract_text_from_pdf
# ════════════════════════════════════════════════════════════

class TestExtractTextFromPdf:

    def test_raises_file_not_found(self, tmp_path):
        """Deve lançar FileNotFoundError para PDF inexistente."""
        with pytest.raises(FileNotFoundError):
            extract_text_from_pdf(tmp_path / "inexistente.pdf")

    def test_extracts_text_with_pdfplumber(self, tmp_path):
        """Deve extrair texto via pdfplumber quando disponível."""
        pdf = tmp_path / "test.pdf"
        pdf.write_bytes(b"%PDF-1.4")

        mock_page = MagicMock()
        mock_page.extract_text.return_value = "Texto extraído do PDF"

        mock_pdf_ctx = MagicMock()
        mock_pdf_ctx.__enter__ = MagicMock(return_value=MagicMock(pages=[mock_page]))
        mock_pdf_ctx.__exit__ = MagicMock(return_value=False)

        with patch("src.ats.calculator._PDF_AVAILABLE", True):
            with patch("src.ats.calculator.pdfplumber") as mock_pdfplumber:
                mock_pdfplumber.open.return_value = mock_pdf_ctx
                result = extract_text_from_pdf(pdf)

        assert isinstance(result, str)

    def test_raises_import_error_without_pdfplumber(self, tmp_path):
        """Deve lançar ImportError quando pdfplumber não disponível."""
        pdf = tmp_path / "test.pdf"
        pdf.write_bytes(b"%PDF")

        with patch("src.ats.calculator._PDF_AVAILABLE", False):
            with pytest.raises(ImportError):
                extract_text_from_pdf(pdf)


# ════════════════════════════════════════════════════════════
# ResumeBuilder — _generate_pdf com ReportLab
# ════════════════════════════════════════════════════════════

class TestGeneratePdf:

    def test_generate_pdf_with_reportlab(self, tmp_path):
        """Deve gerar PDF com ReportLab quando disponível."""
        from src.resume.builder import ResumeBuilder
        from src.ats.job_parser import JobParser

        builder = ResumeBuilder(
            base_resume_path=tmp_path / "base.pdf",
            output_dir=tmp_path,
        )
        job = JobParser().parse(
            "Python Developer",
            title="Dev Python",
            company="TechCorp",
            url="http://x.com/1",
        )
        content = {
            "adapted_text": "Desenvolvedor Python\nExperiência: 5 anos\nDjango, FastAPI, Docker.",
            "keywords": ["python", "django"],
        }
        output = tmp_path / "curriculo_test.pdf"

        builder._generate_pdf(content, output, job)
        assert output.exists()
        assert output.stat().st_size > 0

    def test_generate_pdf_fallback_copies_base(self, tmp_path):
        """Sem ReportLab, deve copiar currículo base."""
        from src.resume.builder import ResumeBuilder
        from src.ats.job_parser import JobParser

        base = tmp_path / "curriculo_base.pdf"
        base.write_bytes(b"%PDF base content")

        builder = ResumeBuilder(base_resume_path=base, output_dir=tmp_path)
        job = JobParser().parse("Vaga", title="Dev", company="Co", url="http://x.com")
        content = {"adapted_text": "texto", "keywords": []}
        output = tmp_path / "curriculo_out.pdf"

        with patch("src.resume.builder._REPORTLAB", False):
            builder._generate_pdf(content, output, job)

        assert output.exists()
        assert output.read_bytes() == base.read_bytes()

    def test_generate_pdf_with_multiline_content(self, tmp_path):
        """Deve processar conteúdo com múltiplas linhas e títulos."""
        from src.resume.builder import ResumeBuilder
        from src.ats.job_parser import JobParser

        builder = ResumeBuilder(
            base_resume_path=tmp_path / "base.pdf",
            output_dir=tmp_path,
        )
        job = JobParser().parse("Vaga Python", title="Dev", company="Co", url="http://x.com")
        content = {
            "adapted_text": (
                "EXPERÊNCIAS PROFISSIONAIS:\n"
                "Empresa XYZ — 2020 a 2024\n"
                "Desenvolvimento com Python e Django.\n\n"
                "FORMAÇÃO:\n"
                "Ciência da Computação — UFRJ\n"
            ),
            "keywords": ["python", "django"],
        }
        output = tmp_path / "multi_line.pdf"
        builder._generate_pdf(content, output, job)
        assert output.exists()
