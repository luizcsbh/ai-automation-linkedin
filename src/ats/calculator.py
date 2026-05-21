"""
ATS Calculator — Cálculo de compatibilidade currículo × vaga.

ATS_SCORE = SimilaridadeSemantica(curriculo, descricao_vaga)

Critérios:
- Similaridade semântica (sentence-transformers)
- Match de palavras-chave
- Stack tecnológica
- Experiência relevante

Regra:
≥ 60% → usar currículo atual
< 60% → gerar novo currículo adaptado
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

try:
    from sentence_transformers import SentenceTransformer, util as st_util
    import torch
    _MODEL = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    _TRANSFORMERS_AVAILABLE = True
except ImportError:
    _MODEL = None
    _TRANSFORMERS_AVAILABLE = False

try:
    import pdfplumber
    _PDF_AVAILABLE = True
except ImportError:
    _PDF_AVAILABLE = False

from src.ats.job_parser import JobData
from config.settings import ATS_THRESHOLD


class ATSCalculator:
    """
    Calcula o ATS Score entre o currículo e a descrição da vaga.

    Composição do score:
    - 50% Similaridade semântica (sentence-transformers)
    - 30% Match de keywords/tech stack
    - 20% Match de senioridade e requisitos
    """

    def __init__(self, ats_threshold: int = ATS_THRESHOLD):
        self.ats_threshold = ats_threshold

    # ── Public API ──────────────────────────────────────────

    def calculate(self, resume_text: str, job: JobData) -> float:
        """
        Calcula o ATS Score entre currículo e vaga.

        Args:
            resume_text: Texto extraído do currículo
            job: JobData com dados estruturados da vaga

        Returns:
            Score de 0.0 a 100.0
        """
        semantic_score = self._semantic_similarity(resume_text, job.description)
        keyword_score = self._keyword_match(resume_text, job.ats_keywords)
        tech_score = self._tech_stack_match(resume_text, job.tech_stack)
        seniority_score = self._seniority_match(resume_text, job.seniority)

        # Ponderação
        final_score = (
            semantic_score * 0.50
            + keyword_score * 0.30
            + tech_score * 0.10
            + seniority_score * 0.10
        )

        return round(min(final_score, 100.0), 2)

    def is_approved(self, score: float) -> bool:
        """Retorna True se o score é >= threshold configurado."""
        return score >= self.ats_threshold

    def calculate_from_pdf(self, pdf_path: str | Path, job: JobData) -> tuple[float, str]:
        """
        Extrai texto do PDF e calcula score ATS.

        Args:
            pdf_path: Caminho para o arquivo PDF do currículo
            job: JobData da vaga

        Returns:
            Tuple (score, resume_text)
        """
        resume_text = extract_text_from_pdf(pdf_path)
        score = self.calculate(resume_text, job)
        return score, resume_text

    # ── Private Methods ─────────────────────────────────────

    def _semantic_similarity(self, resume_text: str, job_description: str) -> float:
        """
        Calcula similaridade semântica usando sentence-transformers.
        Fallback para TF-IDF se o modelo não estiver disponível.
        """
        if _TRANSFORMERS_AVAILABLE and _MODEL:
            try:
                emb_resume = _MODEL.encode(resume_text[:2000], convert_to_tensor=True)
                emb_job = _MODEL.encode(job_description[:2000], convert_to_tensor=True)
                similarity = float(st_util.cos_sim(emb_resume, emb_job)[0][0])
                return max(0.0, similarity * 100)
            except Exception:
                pass

        # Fallback: Jaccard similarity
        return self._jaccard_similarity(resume_text, job_description)

    def _jaccard_similarity(self, text1: str, text2: str) -> float:
        """Similaridade Jaccard como fallback."""
        set1 = set(re.findall(r"\b\w{3,}\b", text1.lower()))
        set2 = set(re.findall(r"\b\w{3,}\b", text2.lower()))
        if not set1 or not set2:
            return 0.0
        intersection = set1 & set2
        union = set1 | set2
        return (len(intersection) / len(union)) * 100

    def _keyword_match(self, resume_text: str, keywords: list[str]) -> float:
        """Percentual de keywords da vaga presentes no currículo."""
        if not keywords:
            return 50.0
        resume_lower = resume_text.lower()
        matched = sum(1 for kw in keywords if kw.lower() in resume_lower)
        return (matched / len(keywords)) * 100

    def _tech_stack_match(self, resume_text: str, tech_stack: list[str]) -> float:
        """Percentual de tecnologias da vaga presentes no currículo."""
        if not tech_stack:
            return 50.0
        resume_lower = resume_text.lower()
        matched = sum(1 for tech in tech_stack if tech.lower() in resume_lower)
        return (matched / len(tech_stack)) * 100

    def _seniority_match(self, resume_text: str, required_seniority: str) -> float:
        """Verifica compatibilidade de senioridade."""
        if required_seniority == "não especificado":
            return 75.0
        resume_lower = resume_text.lower()
        if required_seniority in resume_lower:
            return 100.0
        # Partial match
        seniority_map = {
            "junior": ["junior", "júnior", "jr", "iniciante"],
            "pleno": ["pleno", "mid", "intermediário"],
            "senior": ["senior", "sênior", "sr", "especialista", "lead"],
        }
        keywords = seniority_map.get(required_seniority, [])
        if any(kw in resume_lower for kw in keywords):
            return 80.0
        return 30.0


def extract_text_from_pdf(pdf_path: str | Path) -> str:
    """
    Extrai texto de um arquivo PDF.

    Args:
        pdf_path: Caminho para o PDF

    Returns:
        Texto extraído como string
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF não encontrado: {pdf_path}")

    if _PDF_AVAILABLE:
        try:
            text_parts = []
            with pdfplumber.open(str(pdf_path)) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)
            return "\n".join(text_parts)
        except Exception as e:
            raise RuntimeError(f"Erro ao extrair texto do PDF: {e}") from e

    # Fallback básico (sem pdfplumber)
    raise ImportError("pdfplumber não instalado. Execute: pip install pdfplumber")
