"""
Form Filler — Preenchimento inteligente de formulários LinkedIn.

Responsável por:
- Interpretar perguntas desconhecidas do formulário
- Gerar respostas automaticamente via LLM
- Preencher campos de texto, dropdowns, radio buttons
"""
from __future__ import annotations

import re
from typing import Optional

try:
    from openai import OpenAI
    _OPENAI = True
except ImportError:
    _OPENAI = False

from config.settings import OPENAI_API_KEY
from src.utils.logger import log_info, log_warning

# ── Respostas padrão (fallback sem LLM) ─────────────────────
DEFAULT_ANSWERS = {
    # Experiência
    "anos de experiência": "5",
    "years of experience": "5",
    "experience": "5",
    "experiência": "5",
    # Salário
    "pretensão salarial": "A combinar",
    "salary expectation": "Negotiable",
    "salário": "A combinar",
    "salary": "Negotiable",
    "quanto você quer ganhar": "A combinar",
    "desejada": "A combinar",
    "expectativa salarial": "A combinar",
    # Disponibilidade
    "disponibilidade": "Imediata",
    "availability": "Immediately",
    "notice period": "30 days",
    "prazo de aviso": "30 dias",
    # Localização
    "remoto": "Sim",
    "remote": "Yes",
    "hybrid": "Yes",
    "híbrido": "Sim",
    "visto": "Não",
    "visa": "No",
    "sponsorship": "No",
    # Autorização
    "autorizado a trabalhar": "Sim",
    "authorized to work": "Yes",
    "work authorization": "Yes",
    "legalmente": "Sim",
    # Educação
    "graduação": "Ensino Superior Completo",
    "education": "Bachelor's Degree",
    "formação": "Ensino Superior Completo",
    "diploma": "Sim",
    "degree": "Yes",
}


class FormFiller:
    """
    Preenche formulários de candidatura LinkedIn inteligentemente.

    Fluxo:
    1. Detecta tipo do campo (text, dropdown, radio, checkbox)
    2. Interpreta a pergunta via LLM ou regras
    3. Preenche com a resposta mais adequada
    """

    def __init__(self, resume_text: str = "", job_title: str = ""):
        self.resume_text = resume_text
        self.job_title = job_title
        self._client = OpenAI(api_key=OPENAI_API_KEY) if _OPENAI and OPENAI_API_KEY else None
        self._cache: dict[str, str] = {}

    # ── Public API ──────────────────────────────────────────

    def get_answer(self, question: str, field_type: str = "text", options: list[str] | None = None) -> str:
        """
        Gera resposta para uma pergunta do formulário.

        Args:
            question: Texto da pergunta/label do campo
            field_type: 'text' | 'dropdown' | 'radio' | 'checkbox' | 'number'
            options: Lista de opções (para dropdown e radio)

        Returns:
            Resposta como string
        """
        cache_key = f"{question}:{field_type}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        # Tenta resposta padrão primeiro
        answer = self._get_default_answer(question, options)

        # Se não encontrou e tem LLM, usa GPT
        if not answer and self._client:
            answer = self._get_llm_answer(question, field_type, options)

        # Fallback final
        if not answer:
            answer = self._fallback_answer(field_type, options)

        self._cache[cache_key] = answer
        log_info(f"FormFiller | '{question[:50]}' → '{answer}'")
        return answer

    def is_salary_question(self, question: str) -> bool:
        """Verifica se a pergunta é sobre pretensão salarial."""
        keywords = ["salário", "salary", "pretensão", "expectativa", "remuneração", "compensation", "quanto você quer ganhar"]
        q_lower = question.lower()
        return any(k in q_lower for k in keywords)

    def fill_work_authorization(self) -> str:
        """Retorna resposta para autorização de trabalho."""
        return "Yes"

    def fill_salary_expectation(self, currency: str = "BRL") -> str:
        """Retorna pretensão salarial."""
        if currency == "BRL":
            return "A combinar"
        return "Negotiable"

    def fill_experience_years(self, technology: str = "") -> str:
        """Retorna anos de experiência."""
        experience_map = {
            "python": "5",
            "java": "3",
            "javascript": "4",
            "django": "4",
            "fastapi": "3",
            "react": "3",
            "aws": "3",
            "docker": "4",
            "kubernetes": "2",
            "sql": "5",
        }
        tech_lower = technology.lower()
        for tech, years in experience_map.items():
            if tech in tech_lower:
                return years
        return "3"

    # ── Private Methods ─────────────────────────────────────

    def _get_default_answer(self, question: str, options: list[str] | None = None) -> str:
        """Busca resposta nos padrões predefinidos."""
        question_lower = question.lower()
        for key, answer in DEFAULT_ANSWERS.items():
            if key in question_lower:
                # Se tem opções, encontra a mais próxima
                if options:
                    return self._find_best_option(answer, options)
                return answer
        return ""

    def _get_llm_answer(self, question: str, field_type: str, options: list[str] | None) -> str:
        """Usa GPT para responder perguntas complexas."""
        try:
            options_text = f"\nOpções disponíveis: {', '.join(options)}" if options else ""
            prompt = f"""
Você está preenchendo um formulário de candidatura para a vaga: {self.job_title}

Responda a seguinte pergunta de forma concisa e profissional:
Pergunta: {question}
Tipo do campo: {field_type}{options_text}

Informações do candidato (currículo):
{self.resume_text[:1500] if self.resume_text else "Profissional com experiência em tecnologia"}

REGRAS:
- Responda APENAS com o valor a ser preenchido, sem explicações
- Se for dropdown/radio, escolha UMA das opções disponíveis
- Seja conciso e profissional
- Para campos numéricos, responda apenas com número
"""
            response = self._client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=50,
                temperature=0.1,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            log_warning(f"Erro no LLM FormFiller: {e}")
            return ""

    def _find_best_option(self, desired: str, options: list[str]) -> str:
        """Encontra a opção mais próxima do valor desejado."""
        desired_lower = desired.lower()
        for opt in options:
            if desired_lower in opt.lower() or opt.lower() in desired_lower:
                return opt
        # Retorna primeira opção como fallback
        return options[0] if options else desired

    def _fallback_answer(self, field_type: str, options: list[str] | None) -> str:
        """Resposta final de fallback."""
        if options:
            return options[0]
        if field_type == "number":
            return "3"
        return "Sim"
