"""
Testes unitários — LinkedIn Automation (LinkedInBot + FormFiller)

Cobertura:
- Seleção de currículo salvo no LinkedIn (REGRA 3)
- Upload quando não há currículo salvo
- Confirmação visual de seleção
- FormFiller: respostas padrão e fallback
- Comandos principais do bot
"""
from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

from src.automation.form_filler import FormFiller
from src.ats.job_parser import JobParser, JobData


# ════════════════════════════════════════════════════════════
# FIXTURES
# ════════════════════════════════════════════════════════════

@pytest.fixture
def job() -> JobData:
    return JobParser().parse(
        "Desenvolvedor Python Sênior com Django, FastAPI, Docker",
        title="Dev Python Sênior",
        company="StartupX",
        url="https://linkedin.com/jobs/view/999",
    )


@pytest.fixture
def filler(job) -> FormFiller:
    return FormFiller(
        resume_text="Desenvolvedor Python com 5 anos de experiência. Django, FastAPI, Docker.",
        job_title=job.title,
    )


@pytest.fixture
def mock_page():
    """Página Playwright mockada."""
    page = AsyncMock()
    page.url = "https://www.linkedin.com/jobs/view/999"
    return page


def make_locator(count: int = 1, text: str = ""):
    """Helper para criar locator mockado."""
    locator = AsyncMock()
    locator.count = AsyncMock(return_value=count)
    locator.first = AsyncMock()
    locator.first.click = AsyncMock()
    locator.first.text_content = AsyncMock(return_value=text)
    locator.first.get_attribute = AsyncMock(return_value=None)
    locator.first.input_value = AsyncMock(return_value="")
    locator.first.set_input_files = AsyncMock()
    return locator


# ════════════════════════════════════════════════════════════
# LINKEDIN BOT — RESUME SELECTION TESTS
# ════════════════════════════════════════════════════════════

class TestSelectLinkedInResume:

    @pytest.mark.asyncio
    async def test_selects_saved_resume_when_exists(self, mock_page):
        """REGRA 3: Deve selecionar primeiro currículo salvo quando existir."""
        from src.automation.linkedin_bot import LinkedInBot
        bot = LinkedInBot()

        # Simula currículo salvo existente
        saved_locator = make_locator(count=1)
        mock_page.locator = MagicMock(return_value=saved_locator)

        result = await bot.SELECT_LINKEDIN_RESUME(mock_page)

        assert result is True
        saved_locator.first.click.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_false_when_no_saved_resume(self, mock_page):
        """Deve retornar False quando não há currículos salvos."""
        from src.automation.linkedin_bot import LinkedInBot
        bot = LinkedInBot()

        # Simula nenhum currículo salvo
        empty_locator = make_locator(count=0)
        mock_page.locator = MagicMock(return_value=empty_locator)

        result = await bot.SELECT_LINKEDIN_RESUME(mock_page)

        assert result is False

    @pytest.mark.asyncio
    async def test_no_click_when_no_resume_found(self, mock_page):
        """Não deve clicar quando não há currículo disponível."""
        from src.automation.linkedin_bot import LinkedInBot
        bot = LinkedInBot()

        empty_locator = make_locator(count=0)
        mock_page.locator = MagicMock(return_value=empty_locator)

        await bot.SELECT_LINKEDIN_RESUME(mock_page)

        empty_locator.first.click.assert_not_called()


# ════════════════════════════════════════════════════════════
# LINKEDIN BOT — UPLOAD TESTS
# ════════════════════════════════════════════════════════════

class TestUploadResume:

    @pytest.mark.asyncio
    async def test_upload_when_input_found(self, mock_page, tmp_path):
        """Deve realizar upload quando input de arquivo encontrado."""
        from src.automation.linkedin_bot import LinkedInBot
        bot = LinkedInBot()

        # Cria PDF temporário
        pdf = tmp_path / "curriculo_vaga_abc123.pdf"
        pdf.write_bytes(b"%PDF-1.4 content")

        upload_locator = make_locator(count=1)
        mock_page.locator = MagicMock(return_value=upload_locator)

        result = await bot.UPLOAD_RESUME(mock_page, pdf)

        assert result is True
        upload_locator.set_input_files.assert_called_once_with(str(pdf))

    @pytest.mark.asyncio
    async def test_returns_false_when_input_not_found(self, mock_page, tmp_path):
        """Deve retornar False quando input de upload não existe."""
        from src.automation.linkedin_bot import LinkedInBot
        bot = LinkedInBot()

        pdf = tmp_path / "curriculo.pdf"
        pdf.write_bytes(b"%PDF content")

        empty_locator = make_locator(count=0)
        mock_page.locator = MagicMock(return_value=empty_locator)

        result = await bot.UPLOAD_RESUME(mock_page, pdf)

        assert result is False

    @pytest.mark.asyncio
    async def test_upload_uses_correct_file_path(self, mock_page, tmp_path):
        """Upload deve usar exatamente o path do currículo aprovado."""
        from src.automation.linkedin_bot import LinkedInBot
        bot = LinkedInBot()

        pdf = tmp_path / "curriculo_vaga_xyz789.pdf"
        pdf.write_bytes(b"%PDF content")

        upload_locator = make_locator(count=1)
        mock_page.locator = MagicMock(return_value=upload_locator)

        await bot.UPLOAD_RESUME(mock_page, pdf)

        call_args = upload_locator.set_input_files.call_args
        assert str(pdf) in str(call_args)


# ════════════════════════════════════════════════════════════
# LINKEDIN BOT — ATS INTEGRATION
# ════════════════════════════════════════════════════════════

class TestBotATSIntegration:

    def test_calculate_ats_returns_float(self, job):
        """CALCULATE_ATS deve retornar float."""
        from src.automation.linkedin_bot import LinkedInBot
        bot = LinkedInBot()
        resume = "Python Django Docker AWS experiência sênior 5 anos"
        score = bot.CALCULATE_ATS(resume, job)
        assert isinstance(score, float)

    def test_calculate_ats_range(self, job):
        """CALCULATE_ATS deve retornar valor entre 0 e 100."""
        from src.automation.linkedin_bot import LinkedInBot
        bot = LinkedInBot()
        score = bot.CALCULATE_ATS("Python developer", job)
        assert 0.0 <= score <= 100.0

    @pytest.mark.asyncio
    async def test_analyze_job_returns_job_data(self):
        """ANALYZE_JOB deve retornar JobData."""
        from src.automation.linkedin_bot import LinkedInBot
        bot = LinkedInBot()
        desc = "Desenvolvedor Python com Django e FastAPI."
        result = await bot.ANALYZE_JOB(desc, title="Dev Python", company="Acme")
        assert isinstance(result, JobData)
        assert result.title == "Dev Python"
        assert result.company == "Acme"


# ════════════════════════════════════════════════════════════
# FORM FILLER TESTS
# ════════════════════════════════════════════════════════════

class TestFormFiller:

    def test_answers_experience_question(self, filler):
        """Deve responder perguntas sobre experiência."""
        answer = filler.get_answer("anos de experiência", field_type="number")
        assert answer.isdigit() or answer.isnumeric()

    def test_answers_salary_question(self, filler):
        """Deve responder perguntas sobre pretensão salarial."""
        answer = filler.get_answer("pretensão salarial", field_type="text")
        assert len(answer) > 0

    def test_answers_remote_question(self, filler):
        """Deve responder perguntas sobre trabalho remoto."""
        answer = filler.get_answer("trabalho remoto", field_type="text")
        assert answer in ["Sim", "Yes", "sim", "yes"]

    def test_answers_availability_question(self, filler):
        """Deve responder perguntas sobre disponibilidade."""
        answer = filler.get_answer("disponibilidade", field_type="text")
        assert len(answer) > 0

    def test_dropdown_returns_valid_option(self, filler):
        """Para dropdown, deve retornar uma das opções disponíveis."""
        options = ["Yes", "No", "Prefer not to say"]
        answer = filler.get_answer("authorized to work", field_type="dropdown", options=options)
        assert answer in options

    def test_caches_same_question(self, filler):
        """Deve usar cache para a mesma pergunta."""
        answer1 = filler.get_answer("disponibilidade", field_type="text")
        answer2 = filler.get_answer("disponibilidade", field_type="text")
        assert answer1 == answer2

    def test_fallback_for_unknown_question(self, filler):
        """Deve retornar resposta de fallback para pergunta desconhecida."""
        answer = filler.get_answer("pergunta completamente aleatória xyz", field_type="text")
        assert isinstance(answer, str)
        assert len(answer) > 0

    def test_experience_per_technology(self, filler):
        """Deve retornar anos para tecnologia específica."""
        answer = filler.fill_experience_years("python")
        assert answer.isdigit()

    def test_salary_brl(self, filler):
        """Pretensão salarial em BRL deve ser 'A combinar'."""
        answer = filler.fill_salary_expectation("BRL")
        assert answer == "A combinar"

    def test_salary_usd(self, filler):
        """Pretensão salarial em USD deve ser 'Negotiable'."""
        answer = filler.fill_salary_expectation("USD")
        assert answer == "Negotiable"

    def test_work_authorization(self, filler):
        """Autorização de trabalho deve retornar 'Yes'."""
        assert filler.fill_work_authorization() == "Yes"

    def test_find_best_option_exact_match(self, filler):
        """Deve encontrar opção com match exato."""
        options = ["Yes", "No", "Maybe"]
        result = filler._find_best_option("Yes", options)
        assert result == "Yes"

    def test_find_best_option_fallback_to_first(self, filler):
        """Sem match, deve retornar primeira opção."""
        options = ["Option A", "Option B"]
        result = filler._find_best_option("Não existe essa opção", options)
        assert result == "Option A"
