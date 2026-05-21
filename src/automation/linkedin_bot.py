"""
LinkedIn Bot — Automação completa de candidaturas via Playwright.

Fluxo principal:
1. Login automático
2. Busca de vagas com filtro Easy Apply
3. Loop de vagas:
   - Lê descrição
   - Calcula ATS
   - Seleciona/faz upload de currículo
   - Preenche formulário
   - Envia candidatura
   - Registra log

Regras Absolutas:
- NUNCA enviar sem ATS ≥ 30%
- SEMPRE priorizar currículo já salvo no LinkedIn
- Falhas não interrompem execução global (retry → skip → continue)
"""
from __future__ import annotations

import asyncio
import time
import random
import re
from pathlib import Path
from typing import Optional

try:
    from playwright.async_api import (
        async_playwright,
        Browser,
        BrowserContext,
        Page,
        TimeoutError as PlaywrightTimeout,
    )
    _PLAYWRIGHT = True
except ImportError:
    _PLAYWRIGHT = False

from config.settings import (
    LINKEDIN_EMAIL,
    LINKEDIN_PASSWORD,
    LINKEDIN_LOGIN_URL,
    LINKEDIN_JOBS_URL,
    HEADLESS,
    BROWSER_TIMEOUT,
    BROWSER_TIMEOUT,
    MAX_RETRIES,
    ATS_THRESHOLD,
    BASE_RESUME_PATH,
    DEFAULT_SALARY,
)
from src.ats.job_parser import JobParser, JobData
from src.ats.calculator import ATSCalculator, extract_text_from_pdf
from src.resume.builder import ResumeBuilder
from src.automation.form_filler import FormFiller
from src.utils.logger import log_info, log_error, log_warning, log_application


class LinkedInBot:
    """
    Agente autônomo de candidaturas LinkedIn.

    Comandos disponíveis:
    - START_AUTOMATION(query) → inicia loop completo
    - ANALYZE_JOB(description) → analisa vaga
    - CALCULATE_ATS(resume, job) → calcula score
    - GENERATE_RESUME(job) → gera currículo adaptado
    - SELECT_LINKEDIN_RESUME(page) → seleciona currículo salvo
    - UPLOAD_RESUME(page, path) → faz upload de currículo
    - APPLY_JOB(page, job, resume_path) → envia candidatura
    """

    def __init__(self):
        self.parser = JobParser()
        self.ats = ATSCalculator()
        self.builder = ResumeBuilder()
        self._page: Optional[Page] = None
        self._context: Optional[BrowserContext] = None
        self._browser: Optional[Browser] = None
        self._base_resume_text: str = ""
        self._applied_count: int = 0
        self._failed_count: int = 0

    # ════════════════════════════════════════════════════════
    # PUBLIC COMMANDS
    # ════════════════════════════════════════════════════════

    async def START_AUTOMATION(self, query: str) -> None:
        """
        Inicia o sistema completo de automação.

        Args:
            query: Termo de busca da vaga (ex: "Desenvolvedor Python")
        """
        if not _PLAYWRIGHT:
            raise ImportError("Playwright não instalado. Execute: pip install playwright && playwright install")

        log_info(f"🚀 START_AUTOMATION | Busca: '{query}'")
        self._base_resume_text = self._load_base_resume_text()

        async with async_playwright() as pw:
            self._browser = await pw.chromium.launch(
                headless=HEADLESS,
                args=["--start-maximized"],
            )
            self._context = await self._browser.new_context(
                viewport={"width": 1440, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
            )
            self._page = await self._context.new_page()
            self._page.set_default_timeout(BROWSER_TIMEOUT)

            try:
                await self._login()
                jobs = await self._search_jobs(query)
                log_info(f"🔎 {len(jobs)} vagas encontradas para '{query}'")

                for job_url in jobs:
                    await self._process_job(job_url)

            except Exception as e:
                log_error("Erro fatal na automação", e)
            finally:
                await self._browser.close()
                self._print_summary()

    async def ANALYZE_JOB(self, description: str, title: str = "", company: str = "") -> JobData:
        """Analisa descrição da vaga e retorna JobData estruturado."""
        return self.parser.parse(description, title=title, company=company)

    def CALCULATE_ATS(self, resume_text: str, job: JobData) -> float:
        """Calcula ATS Score entre currículo e vaga."""
        return self.ats.calculate(resume_text, job)

    def GENERATE_RESUME(self, job: JobData) -> Path:
        """Gera currículo adaptado à vaga."""
        return self.builder.generate_adapted_resume(job)

    async def SELECT_LINKEDIN_RESUME(self, page: Page) -> bool:
        """
        Verifica e seleciona currículo já salvo no LinkedIn.

        Returns:
            True se selecionou currículo existente, False se não havia
        """
        try:
            # Detecta seção de currículo no modal
            resume_section = page.locator(
                "div[data-test-resume-section], "
                "div.jobs-document-upload-redesign-card__uploaded, "
                "label[for*='resume'], "
                "div[aria-label*='resume' i], "
                "div[aria-label*='currículo' i]"
            )

            count = await resume_section.count()
            if count > 0:
                log_info("✅ SELECT_LINKEDIN_RESUME | Currículo salvo encontrado — selecionando")
                await resume_section.first.click()
                await asyncio.sleep(1)
                return True

            log_info("📤 SELECT_LINKEDIN_RESUME | Nenhum currículo salvo encontrado")
            return False

        except PlaywrightTimeout:
            log_warning("Timeout ao verificar currículos salvos no LinkedIn")
            return False

    async def UPLOAD_RESUME(self, page: Page, resume_path: Path) -> bool:
        """
        Faz upload do currículo aprovado no LinkedIn.

        Args:
            page: Página Playwright atual
            resume_path: Caminho do PDF a ser enviado

        Returns:
            True se upload foi confirmado
        """
        try:
            # Localiza input de upload
            upload_input = page.locator(
                "input[type='file'][accept*='pdf'], "
                "input[type='file'][accept*='.pdf'], "
                "input[name*='resume' i][type='file']"
            )

            if await upload_input.count() == 0:
                log_warning("Input de upload não encontrado")
                return False

            await upload_input.set_input_files(str(resume_path))
            await asyncio.sleep(2)

            log_info(f"✅ UPLOAD_RESUME | Upload realizado: {resume_path.name}")
            return True

        except Exception as e:
            log_error("Erro no upload do currículo", e)
            return False

    async def APPLY_JOB(self, page: Page, job: JobData, resume_path: Path) -> bool:
        """
        Executa fluxo completo de candidatura para uma vaga.

        Returns:
            True se candidatura foi enviada com sucesso
        """
        try:
            filler = FormFiller(resume_text=self._base_resume_text, job_title=job.title)

            # Preenche cada página do formulário
            for attempt in range(MAX_RETRIES):
                try:
                    submitted = await self._fill_and_submit_form(page, filler, job, resume_path)
                    if submitted:
                        return True
                except PlaywrightTimeout as e:
                    log_warning(f"Timeout na tentativa {attempt + 1}: {e}")
                    await asyncio.sleep(2)

            return False

        except Exception as e:
            log_error(f"Erro em APPLY_JOB para '{job.title}'", e)
            return False

    def NEXT_JOB(self) -> None:
        """Sinaliza para avançar para próxima vaga (usado no loop)."""
        log_info("➡️ NEXT_JOB | Avançando para próxima vaga")

    # ════════════════════════════════════════════════════════
    # PRIVATE METHODS
    # ════════════════════════════════════════════════════════

    async def _login(self) -> None:
        """Realiza login automático no LinkedIn."""
        log_info("🔐 Realizando login no LinkedIn...")
        await self._page.goto(LINKEDIN_LOGIN_URL)
        await asyncio.sleep(2)

        # Preenche email
        await self._page.fill("input#username", LINKEDIN_EMAIL)
        await asyncio.sleep(0.5)

        # Preenche senha
        await self._page.fill("input#password", LINKEDIN_PASSWORD)
        await asyncio.sleep(0.5)

        # Clica em entrar
        await self._page.click("button[type='submit']")
        await asyncio.sleep(3)

        # Verifica se chegou no feed
        if "feed" in self._page.url or "dashboard" in self._page.url:
            log_info("✅ Login realizado com sucesso")
        else:
            log_warning("Login pode ter falhado — verifique credenciais ou CAPTCHA")

    async def _search_jobs(self, query: str) -> list[str]:
        """Busca vagas com filtro Easy Apply e retorna lista de URLs."""
        log_info(f"🔎 Buscando vagas: '{query}' com filtro Easy Apply")

        search_url = (
            f"{LINKEDIN_JOBS_URL}?keywords={query.replace(' ', '%20')}"
            "&f_LF=f_AL"  # Easy Apply filter
            "&sortBy=DD"  # Most recent
        )

        await self._page.goto(search_url)
        await asyncio.sleep(3)

        job_urls = []
        max_pages = 3  # Limita a 3 páginas de resultados

        for page_num in range(max_pages):
            # Coleta URLs das vagas na página atual
            job_cards = await self._page.locator(
                "div.job-card-container a.job-card-container__link, "
                "a.job-card-list__title, "
                "a[data-control-name='jobdetails_from_jd']"
            ).all()

            for card in job_cards:
                href = await card.get_attribute("href")
                if href and "/jobs/view/" in href:
                    full_url = href if href.startswith("http") else f"https://www.linkedin.com{href}"
                    if full_url not in job_urls:
                        job_urls.append(full_url)

            # Tenta ir para próxima página
            if page_num < max_pages - 1:
                next_btn = self._page.locator("button[aria-label='View next page']")
                if await next_btn.count() > 0:
                    await next_btn.click()
                    await asyncio.sleep(2)
                else:
                    break

        return job_urls[:50]  # Limita a 50 vagas por execução

    async def _process_job(self, job_url: str) -> None:
        """
        Processa uma única vaga: análise → ATS → candidatura.
        Falhas não interrompem o loop (retry → skip → continue).
        """
        job = JobData(url=job_url)

        for attempt in range(MAX_RETRIES):
            try:
                log_info(f"\n{'─'*50}")
                log_info(f"🎯 Processando vaga: {job_url}")

                # Step 3.1 — Lê descrição da vaga
                job = await self._read_job_description(job_url)

                # Step 3.2 — Calcula ATS
                ats_score = self.CALCULATE_ATS(self._base_resume_text, job)
                log_info(f"📊 ATS Score: {ats_score:.1f}% (mínimo: {ATS_THRESHOLD}%)")

                # Step 3.3 — Valida score (REGRA 1: nunca enviar sem ATS ≥ 60%)
                resume_path = None
                metodo = "Selecionado"

                if self.ats.is_approved(ats_score):
                    resume_path = Path(BASE_RESUME_PATH)
                    log_info("✅ ATS aprovado — usando currículo base")
                else:
                    log_info(f"⚠️  ATS abaixo do limite — gerando currículo adaptado")
                    resume_path = self.GENERATE_RESUME(job)

                    # Step 3.4 — Revalida com currículo novo (máx 3 tentativas)
                    new_text = extract_text_from_pdf(resume_path)
                    new_score = self.CALCULATE_ATS(new_text, job)
                    log_info(f"📊 ATS revalidado: {new_score:.1f}%")

                    if not self.ats.is_approved(new_score):
                        log_warning(f"❌ ATS ainda abaixo do limite após adaptação. Pulando vaga.")
                        log_application(
                            vaga=job.title, empresa=job.company,
                            ats_score=new_score, curriculo=resume_path.name,
                            metodo="—", status="Pulado (ATS insuficiente)"
                        )
                        return

                # Step 3.5 — Abre modal e gerencia currículo
                opened = await self._open_easy_apply(job_url)
                if not opened:
                    log_warning("Easy Apply não disponível para esta vaga")
                    log_application(
                        vaga=job.title, empresa=job.company,
                        ats_score=ats_score, curriculo="N/A",
                        metodo="N/A", status="Easy Apply OFF",
                    )
                    self._failed_count += 1
                    return

                # Verifica currículos salvos (REGRA 3)
                has_saved = await self.SELECT_LINKEDIN_RESUME(self._page)
                if not has_saved:
                    uploaded = await self.UPLOAD_RESUME(self._page, resume_path)
                    if uploaded:
                        metodo = "Upload"
                        log_info("📤 Upload de currículo realizado")
                    else:
                        log_warning("Falha no upload do currículo")

                # Step 3.6 — 3.7: Preenche e envia
                submitted = await self.APPLY_JOB(self._page, job, resume_path)

                status = "Enviado" if submitted else "Falhou"
                log_application(
                    vaga=job.title, empresa=job.company,
                    ats_score=ats_score, curriculo=resume_path.name,
                    metodo=metodo, status=status,
                )

                if submitted:
                    self._applied_count += 1
                else:
                    self._failed_count += 1

                # Step 3.8 — Próxima vaga
                self.NEXT_JOB()
                await asyncio.sleep(random.uniform(2, 5))  # Delay humano
                return

            except PlaywrightTimeout as e:
                log_warning(f"Timeout na tentativa {attempt + 1}/{MAX_RETRIES}: {e}")
                await asyncio.sleep(3)
            except Exception as e:
                log_error(f"Erro ao processar vaga (tentativa {attempt + 1})", e)
                await asyncio.sleep(3)

        log_warning(f"⛔ Vaga pulada após {MAX_RETRIES} tentativas: {job_url}")
        self._failed_count += 1

    async def _read_job_description(self, job_url: str) -> JobData:
        """Acessa a vaga e extrai descrição completa."""
        try:
            # Garante que estamos na URL correta antes de extrair
            if self._page.url != job_url:
                await self._page.goto(job_url, wait_until="domcontentloaded")
            
            # Espera o título carregar
            title_selector = "h1.jobs-unified-top-card__job-title, h1.t-24, h1.jobs-details-top-card__job-title"
            try:
                await self._page.wait_for_selector(title_selector, timeout=5000)
            except:
                pass

            await asyncio.sleep(1)

            # Expande descrição se existir botão "Ver mais"
            see_more = self._page.locator("button.jobs-description__footer-button, button[aria-label*='more' i]")
            if await see_more.count() > 0:
                await see_more.first.click()
                await asyncio.sleep(0.5)

            # Extrai dados (vários fallbacks para diferentes layouts do LinkedIn)
            title = await self._safe_text(
                "h1.jobs-unified-top-card__job-title, "
                "h1.t-24, "
                "h1.jobs-details-top-card__job-title, "
                "div.jobs-details-top-card__content-container h2, "
                ".jobs-details-top-card__job-title, "
                "h2.t-24"
            )
            company = await self._safe_text(
                "span.jobs-unified-top-card__company-name a, "
                "div.jobs-unified-top-card__company-name, "
                "div[data-test-app-aware-link] span, "
                "a.ember-view.t-black.t-normal, "
                "span.jobs-details-top-card__company-info, "
                ".jobs-details-top-card__company-url a"
            )
            description = await self._safe_text(
                "div.jobs-description-content__text, "
                "div#job-details, "
                "div.jobs-description__content, "
                "div.jobs-box__html-content, "
                ".jobs-description__container"
            )

            return self.parser.parse(description, title=title, company=company, url=job_url)
        except Exception as e:
            log_error(f"Erro ao ler descrição da vaga: {job_url}", e)
            return JobData(title="", company="", description="", tech_stack=[], seniority="", ats_keywords=[], url=job_url)

    async def _open_easy_apply(self, job_url: str) -> bool:
        """Localiza e clica no botão Easy Apply."""
        try:
            # Não recarrega se já estiver na página certa (otimização)
            if self._page.url != job_url:
                await self._page.goto(job_url, wait_until="networkidle")
            
            await asyncio.sleep(3) # Tempo extra para JS renderizar botão

            # Estratégia de busca por texto (muito mais robusta a traduções/mudanças)
            patterns = [
                r"Easy Apply", 
                r"Candidatura simplificada", 
                r"Candidatura Simplificada",
                r"Apply now", 
                r"Candidatar-se agora",
                r"Inscrição simplificada",
                r"Apply"
            ]
            
            # Tenta encontrar por texto em múltiplos seletores
            for pattern in patterns:
                # Busca em botões e links que parecem botões
                for selector in ["button", "a.jobs-apply-button", "span"]:
                    btn = self._page.locator(selector).filter(has_text=re.compile(f"^{pattern}$", re.I)).first
                    if await btn.count() > 0:
                        await btn.scroll_into_view_if_needed()
                        await asyncio.sleep(0.5)
                        try:
                            await btn.click(timeout=5000)
                            await asyncio.sleep(2)
                            log_info(f"✅ Modal Easy Apply aberto via texto: '{pattern}'")
                            return True
                        except:
                            continue

            # Fallback para seletores de atributo/classe
            selectors = [
                 "button.jobs-apply-button",
                 "button[data-control-name='jobdetails_topcard_inapply']",
                 "[data-job-id] button.jobs-apply-button",
                 ".jobs-apply-button--top-card button"
            ]
            
            for sel in selectors:
                locator = self._page.locator(sel).first
                if await locator.count() > 0:
                    await locator.scroll_into_view_if_needed()
                    await locator.click()
                    await asyncio.sleep(2)
                    log_info("✅ Modal Easy Apply aberto via seletor fallback")
                    return True

            return False

        except Exception as e:
            log_error("Erro ao abrir Easy Apply", e)
            return False

    async def _fill_and_submit_form(
        self, page: Page, filler: FormFiller, job: JobData, resume_path: Path
    ) -> bool:
        """
        Itera pelas páginas do formulário, preenchendo campos e avançando.

        Returns:
            True se submeteu com sucesso
        """
        max_pages = 10  # Segurança contra loop infinito

        for page_num in range(max_pages):
            await asyncio.sleep(1)

            # Verifica se chegou no botão de envio
            submit_btn = page.locator(
                "button[aria-label='Submit application'], "
                "button[aria-label='Enviar candidatura'], "
                "button span:text-is('Submit application')"
            )
            if await submit_btn.count() > 0:
                await submit_btn.first.click()
                await asyncio.sleep(2)
                log_info(f"✅ Candidatura enviada: {job.title} @ {job.company}")
                # Fecha modal de confirmação se existir
                await self._close_confirmation_modal(page)
                return True

            # Preenche campos da página atual
            await self._fill_page_fields(page, filler)

            # Avança para próxima página
            next_btn = page.locator(
                "button[aria-label='Continue to next step'], "
                "button[aria-label='Review your application'], "
                "button span:text-is('Next'), "
                "button span:text-is('Próximo')"
            )
            if await next_btn.count() > 0:
                await next_btn.first.click()
                await asyncio.sleep(1.5)
            else:
                log_warning(f"Botão de avanço não encontrado na página {page_num + 1}")
                break

        return False

    async def _fill_page_fields(self, page: Page, filler: FormFiller) -> None:
        """Preenche todos os campos visíveis na página atual."""

        # Text inputs e textareas
        inputs = await page.locator(
            "input[type='text']:visible, "
            "input[type='number']:visible, "
            "textarea:visible, "
            "input[type='email']:visible"
        ).all()

        for inp in inputs:
            try:
                label = await self._get_field_label(page, inp)
                current_value = await inp.input_value()
                
                # Se já tem valor, pula para o próximo (IA: inteligência de avançar)
                if current_value and len(current_value.strip()) > 0:
                    continue

                if label:
                    field_type = await inp.get_attribute("type") or "text"
                    
                    # Inteligência para Salário
                    if filler.is_salary_question(label):
                        if DEFAULT_SALARY:
                            answer = DEFAULT_SALARY
                        else:
                            print(f"\n\n{'!'*60}")
                            print(f"⚠️  CAMPO DE SALÁRIO DETECTADO: '{label}'")
                            print(f"Vaga: {filler.job_title}")
                            answer = input("👉 Por favor, digite sua pretensão salarial e aperte ENTER: ")
                            print(f"{'!'*60}\n")
                        await inp.fill(answer)
                    else:
                        answer = filler.get_answer(label, field_type=field_type)
                        await inp.fill(answer)
                    
                    await asyncio.sleep(0.3)
            except Exception:
                pass

        # Verificação de seleção de currículo no meio do formulário
        await self._handle_resume_selection_in_form(page, filler)

        # Selects / dropdowns
        selects = await page.locator("select:visible").all()
        for sel in selects:
            try:
                label = await self._get_field_label(page, sel)
                options = await sel.locator("option").all_text_contents()
                options = [o for o in options if o and o != "Select an option"]
                if options and label:
                    answer = filler.get_answer(label, field_type="dropdown", options=options)
                    await sel.select_option(label=answer)
                    await asyncio.sleep(0.3)
            except Exception:
                pass

        # Radio buttons
        radios = await page.locator("input[type='radio']:visible").all()
        for radio in radios:
            try:
                label = await self._get_field_label(page, radio)
                if label:
                    is_yes = any(w in label.lower() for w in ["sim", "yes", "autorizado", "disponível"])
                    if is_yes:
                        await radio.check()
                        await asyncio.sleep(0.3)
            except Exception:
                pass

    async def _get_field_label(self, page: Page, element) -> str:
        """Tenta obter o label de um campo de formulário."""
        try:
            input_id = await element.get_attribute("id")
            if input_id:
                label = page.locator(f"label[for='{input_id}']")
                if await label.count() > 0:
                    return (await label.first.text_content() or "").strip()

            # Tenta label ancestral
            ancestor_label = element.locator("xpath=ancestor::label[1]")
            if await ancestor_label.count() > 0:
                return (await ancestor_label.first.text_content() or "").strip()

            # Tenta placeholder
            placeholder = await element.get_attribute("placeholder")
            if placeholder:
                return placeholder

            # Tenta aria-label
            aria_label = await element.get_attribute("aria-label")
            if aria_label:
                return aria_label

        except Exception:
            pass
        return ""

    async def _close_confirmation_modal(self, page: Page) -> None:
        """Fecha modal de confirmação de envio."""
        try:
            dismiss_btn = page.locator(
                "button[aria-label='Dismiss'], "
                "button[aria-label='Fechar'], "
                "button span:text-is('Done'), "
                "button span:text-is('Feito')"
            )
            if await dismiss_btn.count() > 0:
                await dismiss_btn.first.click()
                await asyncio.sleep(1)
        except Exception:
            pass

    async def _handle_resume_selection_in_form(self, page: Page, filler: FormFiller) -> None:
        """Gerencia seleção de currículo se aparecer dentro das páginas do formulário."""
        try:
            # Busca por cards de currículo ou botões de seleção
            resume_options = page.locator(
                "div[data-test-document-card], "
                "label[for*='resume'], "
                "div.jobs-document-upload-redesign-card"
            )
            
            if await resume_options.count() > 0:
                log_info("📄 Seleção de currículo detectada no formulário")
                # Seleciona a primeira opção
                await resume_options.first.click()
                await asyncio.sleep(0.5)
        except Exception:
            pass

    async def _safe_text(self, selector: str) -> str:
        """Extrai texto de um seletor com segurança."""
        try:
            el = self._page.locator(selector).first
            if await el.count() > 0:
                text = await el.text_content()
                return (text or "").strip()
        except Exception:
            pass
        return ""

    def _load_base_resume_text(self) -> str:
        """Carrega texto do currículo base na inicialização."""
        try:
            return extract_text_from_pdf(BASE_RESUME_PATH)
        except Exception as e:
            log_warning(f"Não foi possível carregar currículo base: {e}")
            return ""

    def _print_summary(self) -> None:
        """Exibe resumo da execução."""
        total = self._applied_count + self._failed_count
        log_info(f"\n{'═'*50}")
        log_info(f"📋 RESUMO DA EXECUÇÃO")
        log_info(f"Total processadas: {total}")
        log_info(f"✅ Enviadas:        {self._applied_count}")
        log_info(f"❌ Falhas/Puladas:  {self._failed_count}")
        log_info(f"{'═'*50}\n")

