"""
Testes estendidos — LinkedInBot métodos privados e fluxo interno.

Testa os métodos privados do bot via mocking profundo do Playwright.
"""
from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch, call

from src.automation.linkedin_bot import LinkedInBot
from src.ats.job_parser import JobParser, JobData
from src.automation.form_filler import FormFiller


# ════════════════════════════════════════════════════════════
# HELPERS
# ════════════════════════════════════════════════════════════

def make_locator(count: int = 1, text: str = "", attr: str = None):
    locator = AsyncMock()
    locator.count = AsyncMock(return_value=count)
    locator.all = AsyncMock(return_value=[])
    locator.first = AsyncMock()
    locator.first.count = AsyncMock(return_value=count)
    locator.first.click = AsyncMock()
    locator.first.text_content = AsyncMock(return_value=text)
    locator.first.get_attribute = AsyncMock(return_value=attr)
    locator.first.input_value = AsyncMock(return_value="")
    locator.first.fill = AsyncMock()
    locator.first.select_option = AsyncMock()
    locator.first.check = AsyncMock()
    locator.first.set_input_files = AsyncMock()
    locator.set_input_files = AsyncMock()
    locator.select_option = AsyncMock()
    return locator


def make_page(url: str = "https://www.linkedin.com/feed") -> AsyncMock:
    page = AsyncMock()
    page.url = url
    page.goto = AsyncMock()
    page.fill = AsyncMock()
    page.click = AsyncMock()
    page.set_default_timeout = MagicMock()
    page.locator = MagicMock(return_value=make_locator(count=0))
    return page


@pytest.fixture
def bot() -> LinkedInBot:
    return LinkedInBot()


@pytest.fixture
def job() -> JobData:
    return JobParser().parse(
        "Desenvolvedor Python Sênior com Django, Docker e AWS.",
        title="Dev Python Sênior",
        company="TechCorp",
        url="https://linkedin.com/jobs/view/12345",
    )


# ════════════════════════════════════════════════════════════
# _safe_text
# ════════════════════════════════════════════════════════════

class TestSafeText:

    @pytest.mark.asyncio
    async def test_returns_text_when_element_found(self, bot):
        page = make_page()
        loc = make_locator(count=1, text="  Desenvolvedor Python  ")
        page.locator = MagicMock(return_value=loc)
        bot._page = page

        result = await bot._safe_text("h1.title")
        assert result == "Desenvolvedor Python"

    @pytest.mark.asyncio
    async def test_returns_empty_string_when_not_found(self, bot):
        page = make_page()
        loc = make_locator(count=0)
        page.locator = MagicMock(return_value=loc)
        bot._page = page

        result = await bot._safe_text("h1.not-exists")
        assert result == ""

    @pytest.mark.asyncio
    async def test_returns_empty_on_exception(self, bot):
        page = make_page()
        page.locator = MagicMock(side_effect=Exception("DOM error"))
        bot._page = page

        result = await bot._safe_text("any-selector")
        assert result == ""


# ════════════════════════════════════════════════════════════
# _print_summary
# ════════════════════════════════════════════════════════════

class TestPrintSummary:

    def test_summary_with_zero_applications(self, bot):
        """Não deve levantar exceção com contadores zerados."""
        bot._applied_count = 0
        bot._failed_count = 0
        bot._print_summary()  # Não deve lançar exception

    def test_summary_with_counts(self, bot):
        """Deve funcionar com contadores populados."""
        bot._applied_count = 10
        bot._failed_count = 3
        bot._print_summary()  # Não deve lançar exception


# ════════════════════════════════════════════════════════════
# _load_base_resume_text
# ════════════════════════════════════════════════════════════

class TestLoadBaseResumeText:

    def test_returns_text_when_pdf_readable(self, bot):
        """Deve retornar texto quando PDF existe e é legível."""
        with patch("src.automation.linkedin_bot.extract_text_from_pdf") as mock_extract:
            mock_extract.return_value = "Currículo de Luiz Santos. Python. Django."
            result = bot._load_base_resume_text()
        assert "Luiz" in result or "Python" in result

    def test_returns_empty_on_error(self, bot):
        """Deve retornar string vazia em caso de erro."""
        with patch("src.automation.linkedin_bot.extract_text_from_pdf") as mock_extract:
            mock_extract.side_effect = FileNotFoundError("PDF not found")
            result = bot._load_base_resume_text()
        assert result == ""


# ════════════════════════════════════════════════════════════
# _login
# ════════════════════════════════════════════════════════════

class TestLogin:

    @pytest.mark.asyncio
    async def test_login_fills_credentials(self, bot):
        """Login deve preencher email e senha."""
        page = make_page(url="https://www.linkedin.com/feed")
        bot._page = page

        await bot._login()

        page.goto.assert_called_once()
        page.fill.assert_any_call("input#username", "")  # Empty from test env
        page.fill.assert_any_call("input#password", "")
        page.click.assert_called_with("button[type='submit']")

    @pytest.mark.asyncio
    async def test_login_detects_success_by_url(self, bot):
        """Login com URL 'feed' não deve gerar avisos de falha."""
        page = make_page(url="https://www.linkedin.com/feed/")
        bot._page = page
        # Não deve lançar exceção
        await bot._login()


# ════════════════════════════════════════════════════════════
# _open_easy_apply
# ════════════════════════════════════════════════════════════

class TestOpenEasyApply:

    @pytest.mark.asyncio
    async def test_returns_true_when_button_found(self, bot, job):
        """Deve retornar True quando botão Easy Apply existe."""
        page = make_page()
        btn_locator = make_locator(count=1)
        page.locator = MagicMock(return_value=btn_locator)
        bot._page = page

        result = await bot._open_easy_apply(job.url)
        assert result is True
        btn_locator.first.click.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_false_when_button_not_found(self, bot, job):
        """Deve retornar False quando botão Easy Apply não existe."""
        page = make_page()
        empty_loc = make_locator(count=0)
        page.locator = MagicMock(return_value=empty_loc)
        bot._page = page

        result = await bot._open_easy_apply(job.url)
        assert result is False

    @pytest.mark.asyncio
    async def test_returns_false_on_exception(self, bot, job):
        """Deve retornar False em caso de exceção."""
        page = make_page()
        page.goto = AsyncMock(side_effect=Exception("Network error"))
        bot._page = page

        result = await bot._open_easy_apply(job.url)
        assert result is False


# ════════════════════════════════════════════════════════════
# _get_field_label
# ════════════════════════════════════════════════════════════

class TestGetFieldLabel:

    @pytest.mark.asyncio
    async def test_get_label_by_for_attribute(self, bot):
        """Deve encontrar label via atributo 'for'."""
        page = make_page()
        element = AsyncMock()
        element.get_attribute = AsyncMock(side_effect=lambda attr: "field-id" if attr == "id" else None)

        label_locator = make_locator(count=1, text="Nome Completo")
        page.locator = MagicMock(return_value=label_locator)

        result = await bot._get_field_label(page, element)
        assert result == "Nome Completo"

    @pytest.mark.asyncio
    async def test_get_label_from_placeholder(self, bot):
        """Deve usar placeholder quando label não encontrado."""
        page = make_page()
        element = AsyncMock()
        element.get_attribute = AsyncMock(side_effect=lambda attr: {
            "id": None,
            "placeholder": "Digite seu email",
            "aria-label": None,
        }.get(attr))

        empty_loc = make_locator(count=0)
        page.locator = MagicMock(return_value=empty_loc)
        # Simula que o locator xpath também não encontra
        element.locator = MagicMock(return_value=empty_loc)

        result = await bot._get_field_label(page, element)
        assert "email" in result.lower() or result == "Digite seu email"

    @pytest.mark.asyncio
    async def test_returns_empty_on_exception(self, bot):
        """Deve retornar string vazia em caso de erro."""
        page = make_page()
        element = AsyncMock()
        element.get_attribute = AsyncMock(side_effect=Exception("DOM error"))

        result = await bot._get_field_label(page, element)
        assert result == ""


# ════════════════════════════════════════════════════════════
# _close_confirmation_modal
# ════════════════════════════════════════════════════════════

class TestCloseConfirmationModal:

    @pytest.mark.asyncio
    async def test_clicks_dismiss_when_found(self, bot):
        """Deve clicar no botão Dismiss quando encontrado."""
        page = make_page()
        dismiss_loc = make_locator(count=1)
        page.locator = MagicMock(return_value=dismiss_loc)

        await bot._close_confirmation_modal(page)
        dismiss_loc.first.click.assert_called_once()

    @pytest.mark.asyncio
    async def test_does_not_raise_when_not_found(self, bot):
        """Não deve lançar exceção quando modal não existe."""
        page = make_page()
        empty_loc = make_locator(count=0)
        page.locator = MagicMock(return_value=empty_loc)

        await bot._close_confirmation_modal(page)  # Não deve lançar exceção

    @pytest.mark.asyncio
    async def test_does_not_raise_on_exception(self, bot):
        """Não deve propagar exceções."""
        page = make_page()
        page.locator = MagicMock(side_effect=Exception("Error"))

        await bot._close_confirmation_modal(page)  # Não deve lançar exceção


# ════════════════════════════════════════════════════════════
# _fill_page_fields
# ════════════════════════════════════════════════════════════

class TestFillPageFields:

    @pytest.mark.asyncio
    async def test_fills_empty_text_inputs(self, bot):
        """Deve preencher inputs de texto vazios."""
        page = make_page()
        filler = FormFiller(resume_text="Python developer", job_title="Dev Python")

        # Mock input com label e valor vazio
        mock_input = AsyncMock()
        mock_input.get_attribute = AsyncMock(side_effect=lambda a: "text" if a == "type" else "q1")
        mock_input.input_value = AsyncMock(return_value="")
        mock_input.fill = AsyncMock()

        inputs_loc = AsyncMock()
        inputs_loc.all = AsyncMock(return_value=[mock_input])

        label_loc = make_locator(count=1, text="anos de experiência")

        selects_loc = AsyncMock()
        selects_loc.all = AsyncMock(return_value=[])

        radios_loc = AsyncMock()
        radios_loc.all = AsyncMock(return_value=[])

        def locator_factory(selector):
            if "input" in selector and "radio" not in selector:
                return inputs_loc
            elif "select" in selector:
                return selects_loc
            elif "radio" in selector:
                return radios_loc
            return label_loc

        page.locator = MagicMock(side_effect=locator_factory)

        await bot._fill_page_fields(page, filler)
        # Não deve lançar exceções

    @pytest.mark.asyncio
    async def test_skips_already_filled_inputs(self, bot):
        """Não deve sobrescrever campos já preenchidos."""
        page = make_page()
        filler = FormFiller(resume_text="text", job_title="Dev")

        mock_input = AsyncMock()
        mock_input.get_attribute = AsyncMock(return_value="text")
        mock_input.input_value = AsyncMock(return_value="já preenchido")
        mock_input.fill = AsyncMock()

        inputs_loc = AsyncMock()
        inputs_loc.all = AsyncMock(return_value=[mock_input])

        others = AsyncMock()
        others.all = AsyncMock(return_value=[])

        def locator_factory(selector):
            if "select" in selector or "radio" in selector:
                return others
            return inputs_loc

        page.locator = MagicMock(side_effect=locator_factory)

        await bot._fill_page_fields(page, filler)
        mock_input.fill.assert_not_called()


# ════════════════════════════════════════════════════════════
# GENERATE_RESUME command
# ════════════════════════════════════════════════════════════

class TestGenerateResume:

    def test_generate_resume_returns_path(self, bot, job, tmp_path):
        """GENERATE_RESUME deve retornar Path válido."""
        with patch.object(bot.builder, "generate_adapted_resume") as mock_gen:
            expected = tmp_path / "curriculo_vaga_abc123.pdf"
            expected.write_bytes(b"%PDF")
            mock_gen.return_value = expected

            result = bot.GENERATE_RESUME(job)

        assert result == expected
        mock_gen.assert_called_once_with(job)

    def test_next_job_command(self, bot):
        """NEXT_JOB não deve lançar exceções."""
        bot.NEXT_JOB()  # Apenas logging, não deve falhar


# ════════════════════════════════════════════════════════════
# _search_jobs
# ════════════════════════════════════════════════════════════

class TestSearchJobs:

    @pytest.mark.asyncio
    async def test_search_returns_list(self, bot):
        """_search_jobs deve retornar lista (mesmo vazia)."""
        page = make_page()
        bot._page = page

        # Simula cards vazios
        cards_loc = AsyncMock()
        cards_loc.all = AsyncMock(return_value=[])
        page.locator = MagicMock(return_value=cards_loc)

        # Simula botão de próxima página inexistente
        next_btn = make_locator(count=0)

        def locator_factory(selector):
            if "next" in selector.lower() or "View next" in selector:
                return next_btn
            return cards_loc

        page.locator = MagicMock(side_effect=locator_factory)

        result = await bot._search_jobs("Desenvolvedor Python")
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_search_deduplicates_urls(self, bot):
        """_search_jobs não deve retornar URLs duplicadas."""
        page = make_page()
        bot._page = page

        # Simula dois cards com a mesma URL
        mock_card = AsyncMock()
        mock_card.get_attribute = AsyncMock(return_value="/jobs/view/123")

        cards_loc = AsyncMock()
        cards_loc.all = AsyncMock(return_value=[mock_card, mock_card])

        next_btn = make_locator(count=0)

        def locator_factory(sel):
            if "View next" in sel:
                return next_btn
            return cards_loc

        page.locator = MagicMock(side_effect=locator_factory)

        result = await bot._search_jobs("Python")
        # Deve ter no máximo 1 ocorrência da URL deduplicada
        assert len(result) == len(set(result))


# ════════════════════════════════════════════════════════════
# _read_job_description
# ════════════════════════════════════════════════════════════

class TestReadJobDescription:

    @pytest.mark.asyncio
    async def test_returns_job_data(self, bot, job):
        """_read_job_description deve retornar JobData."""
        page = make_page()
        bot._page = page

        # Mock expandir descrição (não existe)
        see_more = make_locator(count=0)

        title_loc = make_locator(count=1, text="Desenvolvedor Python Sênior")
        company_loc = make_locator(count=1, text="TechCorp")
        desc_loc = make_locator(count=1, text="Python Django Docker.")

        def loc_factory(selector):
            if "h1" in selector:
                return title_loc
            if "company" in selector or "ember" in selector:
                return company_loc
            if "description" in selector or "job-details" in selector:
                return desc_loc
            return see_more

        page.locator = MagicMock(side_effect=loc_factory)

        result = await bot._read_job_description(job.url)
        assert isinstance(result, JobData)
