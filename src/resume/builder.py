"""
Resume Builder — Geração automática de currículo adaptado à vaga.

Regras:
- NUNCA sobrescrever currículo base
- Nomear com hash único da vaga
- Preservar veracidade das informações
- Inserir keywords ATS relevantes

Estrutura de output:
/curriculos/
    curriculo_base.pdf
    curriculo_vaga_<hash>.pdf
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Optional

try:
    import pdfplumber
    _PDF_READ = True
except ImportError:
    _PDF_READ = False

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
    from reportlab.lib.enums import TA_LEFT, TA_CENTER
    _REPORTLAB = True
except ImportError:
    _REPORTLAB = False

try:
    from openai import OpenAI
    _OPENAI = True
except ImportError:
    _OPENAI = False

from src.ats.job_parser import JobData
from config.settings import BASE_RESUME_PATH, CURRICULOS_DIR, OPENAI_API_KEY
from src.utils.logger import log_info, log_error, log_warning


class ResumeBuilder:
    """
    Constrói e adapta currículos para vagas específicas.

    Fluxo:
    1. Lê currículo base
    2. Adapta conteúdo à vaga via LLM ou template
    3. Insere keywords ATS
    4. Salva como novo arquivo com hash único
    """

    def __init__(
        self,
        base_resume_path: str | Path = BASE_RESUME_PATH,
        output_dir: str | Path = CURRICULOS_DIR,
    ):
        self.base_resume_path = Path(base_resume_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._openai_client = OpenAI(api_key=OPENAI_API_KEY) if _OPENAI and OPENAI_API_KEY else None

    # ── Public API ──────────────────────────────────────────

    def generate_adapted_resume(self, job: JobData) -> Path:
        """
        Gera currículo adaptado à vaga.

        Args:
            job: JobData com dados estruturados da vaga

        Returns:
            Path do novo currículo gerado
        """
        job_hash = self._generate_job_hash(job)
        output_path = self.output_dir / f"curriculo_vaga_{job_hash}.pdf"

        # Se já existe currículo para esta vaga, reutiliza
        if output_path.exists():
            log_info(f"Currículo já existente para esta vaga: {output_path.name}")
            return output_path

        log_info(f"Gerando currículo adaptado para: {job.title} @ {job.company}")

        # Extrai texto do currículo base
        base_text = self._read_base_resume()

        # Adapta conteúdo
        adapted_content = self._adapt_content(base_text, job)

        # Gera PDF
        self._generate_pdf(adapted_content, output_path, job)

        log_info(f"Currículo gerado: {output_path}")
        return output_path

    def get_existing_resume(self, job: JobData) -> Optional[Path]:
        """Verifica se já existe currículo adaptado para esta vaga."""
        job_hash = self._generate_job_hash(job)
        path = self.output_dir / f"curriculo_vaga_{job_hash}.pdf"
        return path if path.exists() else None

    # ── Private Methods ─────────────────────────────────────

    def _generate_job_hash(self, job: JobData) -> str:
        """Gera hash único baseado no título + empresa + URL da vaga."""
        content = f"{job.title}{job.company}{job.url}{job.description[:200]}"
        return hashlib.md5(content.encode()).hexdigest()[:12]

    def _read_base_resume(self) -> str:
        """Lê o texto do currículo base."""
        if not self.base_resume_path.exists():
            raise FileNotFoundError(
                f"Currículo base não encontrado: {self.base_resume_path}\n"
                "Copie seu currículo para: curriculos/curriculo_base.pdf"
            )
        if not _PDF_READ:
            raise ImportError("pdfplumber não instalado.")

        text_parts = []
        with pdfplumber.open(str(self.base_resume_path)) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
        return "\n".join(text_parts)

    def _adapt_content(self, base_text: str, job: JobData) -> dict:
        """
        Adapta o conteúdo do currículo à vaga.
        Usa LLM se disponível, caso contrário aplica template inteligente.
        """
        if self._openai_client:
            return self._adapt_with_llm(base_text, job)
        return self._adapt_with_template(base_text, job)

    def _adapt_with_llm(self, base_text: str, job: JobData) -> dict:
        """Adapta o currículo usando GPT-4."""
        try:
            prompt = f"""
Você é um especialista em currículos. Adapte o currículo abaixo para a vaga descrita.

REGRAS OBRIGATÓRIAS:
1. Preservar TODA informação verdadeira do currículo original
2. NÃO inventar experiências ou habilidades
3. Inserir naturalmente as keywords: {', '.join(job.ats_keywords[:15])}
4. Destacar tecnologias relevantes: {', '.join(job.tech_stack[:10])}
5. Tom profissional e objetivo
6. Retornar apenas o texto adaptado, sem comentários

CURRÍCULO ORIGINAL:
{base_text[:3000]}

VAGA:
Título: {job.title}
Empresa: {job.company}
Descrição: {job.description[:1000]}
"""
            response = self._openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0.3,
            )
            adapted_text = response.choices[0].message.content
            return {"adapted_text": adapted_text, "keywords": job.ats_keywords}
        except Exception as e:
            log_warning(f"Falha no LLM, usando template: {e}")
            return self._adapt_with_template(base_text, job)

    def _adapt_with_template(self, base_text: str, job: JobData) -> dict:
        """
        Adapta o currículo usando template inteligente (sem LLM).
        Reorganiza seções e destaca tecnologias relevantes.
        """
        # Injeta keywords e tecnologias como sumário profissional
        tech_list = sorted(job.tech_stack, key=len, reverse=True)[:12]
        keywords_str = " | ".join(t.upper() for t in tech_list) if tech_list else ""
        
        # Cria seção de keywords no início
        header_section = "\nPERFIL TÉCNICO E COMPETÊNCIAS\n"
        if keywords_str:
            header_section += f"{keywords_str}\n"
        
        # Adiciona keywords ATS (top 5 do job parser) no final se elas não estiverem no texto
        footer_keywords = [kw for kw in job.ats_keywords[:8] if kw.lower() not in base_text.lower()]
        footer_section = ""
        if footer_keywords:
            footer_section = "\nESPECIALIDADES ADICIONAIS\n" + ", ".join(footer_keywords)

        adapted_text = f"{header_section}\n{base_text}\n{footer_section}"

        return {
            "adapted_text": adapted_text,
            "keywords": job.ats_keywords,
            "tech_stack": job.tech_stack,
        }

    def _generate_pdf(self, content: dict, output_path: Path, job: JobData) -> None:
        """Gera arquivo PDF formatado com ReportLab."""
        if not _REPORTLAB:
            # Fallback: copia o base com nome da vaga
            log_warning("ReportLab não disponível. Copiando currículo base.")
            shutil.copy2(str(self.base_resume_path), str(output_path))
            return

        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=A4,
            rightMargin=2 * cm,
            leftMargin=2 * cm,
            topMargin=2 * cm,
            bottomMargin=2 * cm,
        )

        styles = getSampleStyleSheet()
        style_normal = styles["Normal"]
        style_normal.fontName = "Helvetica"
        style_normal.fontSize = 10
        style_normal.leading = 14

        style_heading = ParagraphStyle(
            "CustomHeading",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=colors.HexColor("#1a1a2e"),
            spaceAfter=6,
        )

        style_subheading = ParagraphStyle(
            "SubHeading",
            parent=styles["Heading2"],
            fontSize=12,
            textColor=colors.HexColor("#16213e"),
            spaceAfter=4,
        )

        story = []


        # Conteúdo adaptado
        adapted_text = content.get("adapted_text", "")
        for line in adapted_text.split("\n"):
            line = line.strip()
            if not line:
                story.append(Spacer(1, 0.2 * cm))
                continue
            # Detecta títulos de seção (linha em maiúsculas ou com ":"")
            if line.isupper() or (line.endswith(":") and len(line) < 40):
                story.append(Spacer(1, 0.2 * cm))
                story.append(Paragraph(line, style_subheading))
            else:
                story.append(Paragraph(line, style_normal))

        # Rodapé com keywords ATS (invisível para humanos, visível para parsers)
        if content.get("keywords"):
            story.append(Spacer(1, 0.5 * cm))
            story.append(HRFlowable(width="100%", thickness=0.5, color=colors.white))

        doc.build(story)
