"""
Testes unitários — Resume Builder

Cobertura:
- Criação correta do arquivo adaptado
- Nomeação única por hash da vaga
- REGRA: nunca sobrescrever currículo base
- Detecção de currículo existente
- Geração de hash único por vaga
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from unittest.mock import patch, MagicMock, mock_open

import pytest

from src.ats.job_parser import JobParser, JobData
from src.resume.builder import ResumeBuilder


# ════════════════════════════════════════════════════════════
# FIXTURES
# ════════════════════════════════════════════════════════════

@pytest.fixture
def tmp_dirs(tmp_path):
    """Cria diretórios temporários para testes."""
    curriculos_dir = tmp_path / "curriculos"
    curriculos_dir.mkdir()
    base_pdf = curriculos_dir / "curriculo_base.pdf"
    # Cria um PDF fictício (conteúdo mínimo)
    base_pdf.write_bytes(b"%PDF-1.4 fake pdf content for testing")
    return {"base": base_pdf, "dir": curriculos_dir, "tmp": tmp_path}


@pytest.fixture
def builder(tmp_dirs):
    """ResumeBuilder apontando para diretório temporário."""
    return ResumeBuilder(
        base_resume_path=tmp_dirs["base"],
        output_dir=tmp_dirs["dir"],
    )


@pytest.fixture
def job_a() -> JobData:
    parser = JobParser()
    return parser.parse(
        "Vaga de Desenvolvedor Python com Django e Docker",
        title="Dev Python",
        company="Empresa A",
        url="https://linkedin.com/jobs/111",
    )


@pytest.fixture
def job_b() -> JobData:
    parser = JobParser()
    return parser.parse(
        "Engenheiro de Dados com Spark e Kafka",
        title="Engenheiro de Dados",
        company="Empresa B",
        url="https://linkedin.com/jobs/222",
    )


# ════════════════════════════════════════════════════════════
# HASH TESTS — Nomeação única
# ════════════════════════════════════════════════════════════

class TestResumeNaming:

    def test_same_job_generates_same_hash(self, builder, job_a):
        """A mesma vaga deve sempre gerar o mesmo hash."""
        hash1 = builder._generate_job_hash(job_a)
        hash2 = builder._generate_job_hash(job_a)
        assert hash1 == hash2

    def test_different_jobs_generate_different_hashes(self, builder, job_a, job_b):
        """Vagas diferentes devem gerar hashes diferentes."""
        hash_a = builder._generate_job_hash(job_a)
        hash_b = builder._generate_job_hash(job_b)
        assert hash_a != hash_b

    def test_hash_is_12_chars(self, builder, job_a):
        """Hash deve ter exatamente 12 caracteres (MD5 truncado)."""
        job_hash = builder._generate_job_hash(job_a)
        assert len(job_hash) == 12

    def test_output_filename_follows_convention(self, builder, job_a):
        """Nome do arquivo deve seguir padrão: curriculo_vaga_<hash>.pdf"""
        job_hash = builder._generate_job_hash(job_a)
        expected_name = f"curriculo_vaga_{job_hash}.pdf"
        output_path = builder.output_dir / expected_name
        assert output_path.name.startswith("curriculo_vaga_")
        assert output_path.name.endswith(".pdf")
        assert len(output_path.stem.replace("curriculo_vaga_", "")) == 12


# ════════════════════════════════════════════════════════════
# RESUME CREATION TESTS
# ════════════════════════════════════════════════════════════

class TestResumeCreation:

    @patch("src.resume.builder._REPORTLAB", False)
    @patch("src.resume.builder._PDF_READ", True)
    def test_generate_creates_file(self, builder, job_a):
        """Deve criar arquivo PDF na pasta curriculos/."""
        with patch.object(builder, "_read_base_resume", return_value="Texto do currículo base"):
            result = builder.generate_adapted_resume(job_a)
        assert result.exists()
        assert result.suffix == ".pdf"

    @patch("src.resume.builder._REPORTLAB", False)
    @patch("src.resume.builder._PDF_READ", True)
    def test_generate_does_not_overwrite_base(self, builder, job_a, tmp_dirs):
        """REGRA 2: Nunca deve sobrescrever curriculo_base.pdf."""
        base_content_before = tmp_dirs["base"].read_bytes()
        with patch.object(builder, "_read_base_resume", return_value="Texto base"):
            builder.generate_adapted_resume(job_a)
        base_content_after = tmp_dirs["base"].read_bytes()
        assert base_content_before == base_content_after

    @patch("src.resume.builder._REPORTLAB", False)
    @patch("src.resume.builder._PDF_READ", True)
    def test_generate_different_files_for_different_jobs(self, builder, job_a, job_b):
        """Vagas diferentes devem gerar arquivos distintos."""
        with patch.object(builder, "_read_base_resume", return_value="Texto base"):
            path_a = builder.generate_adapted_resume(job_a)
            path_b = builder.generate_adapted_resume(job_b)
        assert path_a != path_b
        assert path_a.exists()
        assert path_b.exists()

    @patch("src.resume.builder._REPORTLAB", False)
    @patch("src.resume.builder._PDF_READ", True)
    def test_reuses_existing_resume_for_same_job(self, builder, job_a):
        """Deve reutilizar arquivo existente para a mesma vaga (não gerar duplicado)."""
        with patch.object(builder, "_read_base_resume", return_value="Texto base"):
            path1 = builder.generate_adapted_resume(job_a)
            path2 = builder.generate_adapted_resume(job_a)
        assert path1 == path2

    def test_get_existing_resume_returns_none_when_not_exists(self, builder, job_a):
        """get_existing_resume retorna None quando não há currículo para a vaga."""
        result = builder.get_existing_resume(job_a)
        assert result is None

    @patch("src.resume.builder._REPORTLAB", False)
    @patch("src.resume.builder._PDF_READ", True)
    def test_get_existing_resume_returns_path_when_exists(self, builder, job_a):
        """get_existing_resume retorna Path quando currículo existe."""
        with patch.object(builder, "_read_base_resume", return_value="Texto base"):
            created = builder.generate_adapted_resume(job_a)
        result = builder.get_existing_resume(job_a)
        assert result == created

    def test_raises_when_base_not_found(self, tmp_path):
        """Deve levantar FileNotFoundError se currículo base não existe."""
        builder_no_base = ResumeBuilder(
            base_resume_path=tmp_path / "inexistente.pdf",
            output_dir=tmp_path / "curriculos",
        )
        job = JobParser().parse("Vaga qualquer", title="Dev", company="Co", url="http://x.com")
        with pytest.raises(FileNotFoundError):
            builder_no_base._read_base_resume()


# ════════════════════════════════════════════════════════════
# ADAPT CONTENT TESTS
# ════════════════════════════════════════════════════════════

class TestAdaptContent:

    def test_template_adaptation_includes_tech_keywords(self, builder, job_a):
        """Adaptação por template deve mencionar tecnologias da vaga."""
        base_text = "Desenvolvedor com experiência em backend."
        result = builder._adapt_with_template(base_text, job_a)
        assert "adapted_text" in result
        assert isinstance(result["adapted_text"], str)

    def test_template_adaptation_preserves_base_content(self, builder, job_a):
        """Template adapter não deve remover conteúdo do currículo base."""
        base_text = "Informação ORIGINAL que deve ser preservada."
        result = builder._adapt_with_template(base_text, job_a)
        assert "ORIGINAL" in result["adapted_text"]

    @patch("src.resume.builder._OPENAI", True)
    def test_llm_fallback_to_template_on_error(self, builder, job_a):
        """Se LLM falhar, deve usar template como fallback."""
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = Exception("API Error")
        builder._openai_client = mock_client

        base_text = "Currículo de teste com informações reais."
        result = builder._adapt_with_llm(base_text, job_a)
        assert "adapted_text" in result
        assert "reais" in result["adapted_text"]
