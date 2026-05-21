"""
Testes unitários — ATS Calculator e Job Parser

Cobertura:
- Cálculo correto do ATS Score
- Validação do limiar de 60%
- Extração de tecnologias e keywords
- Similaridade semântica e Jaccard fallback
"""
from __future__ import annotations

import pytest
from unittest.mock import patch, MagicMock

from src.ats.calculator import ATSCalculator
from src.ats.job_parser import JobParser, JobData


# ════════════════════════════════════════════════════════════
# FIXTURES
# ════════════════════════════════════════════════════════════

@pytest.fixture
def calculator() -> ATSCalculator:
    return ATSCalculator(ats_threshold=60)


@pytest.fixture
def parser() -> JobParser:
    return JobParser()


@pytest.fixture
def strong_resume() -> str:
    return """
    Desenvolvedor Python Sênior com 5 anos de experiência.
    Stack: Python, Django, FastAPI, PostgreSQL, Docker, Kubernetes, AWS, Redis.
    Experiência com microservices, REST APIs, CI/CD, Git.
    Machine Learning com scikit-learn e TensorFlow.
    Trabalho em equipe, comunicação, liderança técnica.
    """


@pytest.fixture
def weak_resume() -> str:
    return """
    Profissional de marketing com experiência em campanhas digitais.
    Excel, PowerPoint, Photoshop.
    """


@pytest.fixture
def python_job() -> JobData:
    parser = JobParser()
    return parser.parse(
        description="""
        Buscamos Desenvolvedor Python Sênior para atuar com:
        - Python, Django, FastAPI
        - PostgreSQL, Redis, Docker
        - AWS, Kubernetes
        - Microservices e REST APIs
        - 5+ anos de experiência
        Requisitos obrigatórios:
        - Python avançado
        - SQL
        - Docker
        """,
        title="Desenvolvedor Python Sênior",
        company="TechCorp",
        url="https://linkedin.com/jobs/view/123456",
    )


# ════════════════════════════════════════════════════════════
# ATS CALCULATOR TESTS
# ════════════════════════════════════════════════════════════

class TestATSCalculator:

    def test_score_is_float_between_0_and_100(self, calculator, strong_resume, python_job):
        """Score deve ser float entre 0 e 100."""
        score = calculator.calculate(strong_resume, python_job)
        assert isinstance(score, float)
        assert 0.0 <= score <= 100.0

    def test_strong_resume_above_threshold(self, calculator, strong_resume, python_job):
        """Currículo compatível deve ter score >= 60."""
        score = calculator.calculate(strong_resume, python_job)
        assert score >= 60.0, f"Esperava score >= 60, obteve {score}"

    def test_weak_resume_below_threshold(self, calculator, weak_resume, python_job):
        """Currículo incompatível deve ter score < 60."""
        score = calculator.calculate(weak_resume, python_job)
        assert score < 60.0, f"Esperava score < 60, obteve {score}"

    def test_is_approved_true_above_threshold(self, calculator):
        """is_approved retorna True quando score >= threshold."""
        assert calculator.is_approved(60.0) is True
        assert calculator.is_approved(75.0) is True
        assert calculator.is_approved(100.0) is True

    def test_is_approved_false_below_threshold(self, calculator):
        """is_approved retorna False quando score < threshold."""
        assert calculator.is_approved(59.9) is False
        assert calculator.is_approved(0.0) is False
        assert calculator.is_approved(30.0) is False

    def test_threshold_boundary_exactly_60(self, calculator, strong_resume, python_job):
        """Exatamente 60% deve ser aprovado (≥ 60)."""
        calculator.ats_threshold = 60
        assert calculator.is_approved(60.0) is True

    def test_custom_threshold(self):
        """Threshold customizado deve ser respeitado."""
        calc = ATSCalculator(ats_threshold=80)
        assert calc.is_approved(79.9) is False
        assert calc.is_approved(80.0) is True

    def test_keyword_match_100_percent(self, calculator):
        """Match perfeito de keywords deve retornar ~100."""
        keywords = ["python", "django", "docker"]
        resume = "python django docker aws kubernetes"
        score = calculator._keyword_match(resume, keywords)
        assert score == 100.0

    def test_keyword_match_0_percent(self, calculator):
        """Nenhuma keyword encontrada deve retornar 0."""
        keywords = ["python", "django", "docker"]
        resume = "marketing excel powerpoint"
        score = calculator._keyword_match(resume, keywords)
        assert score == 0.0

    def test_keyword_match_empty_keywords(self, calculator):
        """Lista vazia de keywords retorna 50 (neutro)."""
        score = calculator._keyword_match("qualquer texto", [])
        assert score == 50.0

    def test_tech_stack_match(self, calculator):
        """Match de tech stack deve ser calculado corretamente."""
        tech_stack = ["python", "docker", "aws"]
        resume = "Experiência com Python e Docker em produção."
        score = calculator._tech_stack_match(resume, tech_stack)
        assert score == pytest.approx(66.67, abs=1)

    def test_seniority_match_exact(self, calculator):
        """Senioridade exata deve retornar 100."""
        score = calculator._seniority_match("desenvolvedor senior com experiência", "senior")
        assert score == 100.0

    def test_seniority_not_specified(self, calculator):
        """Senioridade não especificada retorna 75 (neutro)."""
        score = calculator._seniority_match("qualquer currículo", "não especificado")
        assert score == 75.0

    def test_jaccard_similarity_identical_texts(self, calculator):
        """Textos idênticos devem ter similaridade alta."""
        text = "python django fastapi docker kubernetes"
        score = calculator._jaccard_similarity(text, text)
        assert score == 100.0

    def test_jaccard_similarity_no_overlap(self, calculator):
        """Textos sem palavras em comum devem ter similaridade baixa."""
        text1 = "python django fastapi"
        text2 = "marketing vendas comunicação"
        score = calculator._jaccard_similarity(text1, text2)
        assert score == 0.0

    def test_jaccard_similarity_partial_overlap(self, calculator):
        """Sobreposição parcial deve resultar em score intermediário."""
        text1 = "python django fastapi docker"
        text2 = "python react nodejs docker redis"
        score = calculator._jaccard_similarity(text1, text2)
        assert 0.0 < score < 100.0

    @patch("src.ats.calculator._TRANSFORMERS_AVAILABLE", False)
    def test_falls_back_to_jaccard_without_transformers(self, calculator, strong_resume, python_job):
        """Deve usar Jaccard como fallback sem sentence-transformers."""
        score = calculator._semantic_similarity(strong_resume, python_job.description)
        assert isinstance(score, float)
        assert 0.0 <= score <= 100.0


# ════════════════════════════════════════════════════════════
# JOB PARSER TESTS
# ════════════════════════════════════════════════════════════

class TestJobParser:

    def test_parse_returns_job_data(self, parser):
        """parse() deve retornar instância de JobData."""
        result = parser.parse("Vaga de Python Developer", title="Dev Python")
        assert isinstance(result, JobData)

    def test_extracts_tech_stack(self, parser):
        """Deve extrair tecnologias corretamente."""
        desc = "Precisamos de alguém com Python, Django, Docker e AWS."
        job = parser.parse(desc)
        assert "python" in job.tech_stack
        assert "django" in job.tech_stack
        assert "docker" in job.tech_stack
        assert "aws" in job.tech_stack

    def test_extracts_seniority_senior(self, parser):
        """Deve detectar nível sênior."""
        desc = "Procuramos desenvolvedor sênior com 5+ anos de experiência."
        job = parser.parse(desc)
        assert job.seniority == "senior"

    def test_extracts_seniority_junior(self, parser):
        """Deve detectar nível júnior."""
        desc = "Oportunidade para desenvolvedor júnior ou iniciante."
        job = parser.parse(desc)
        assert job.seniority == "junior"

    def test_seniority_not_specified(self, parser):
        """Deve retornar 'não especificado' quando ausente."""
        desc = "Desenvolvedor para trabalhar com Python."
        job = parser.parse(desc)
        assert job.seniority == "não especificado"

    def test_extracts_ats_keywords(self, parser):
        """Deve extrair keywords ATS da descrição."""
        desc = "Experiência com microservices, REST APIs e integração contínua usando Docker."
        job = parser.parse(desc)
        assert len(job.ats_keywords) > 0

    def test_stores_title_company_url(self, parser):
        """Deve armazenar título, empresa e URL corretamente."""
        job = parser.parse(
            "Descrição",
            title="Dev Sênior",
            company="Google",
            url="https://linkedin.com/jobs/123",
        )
        assert job.title == "Dev Sênior"
        assert job.company == "Google"
        assert job.url == "https://linkedin.com/jobs/123"

    def test_extracts_soft_skills(self, parser):
        """Deve extrair soft skills."""
        desc = "Buscamos profissional com comunicação, liderança e trabalho em equipe."
        job = parser.parse(desc)
        assert len(job.soft_skills) > 0

    def test_empty_description(self, parser):
        """Descrição vazia não deve levantar exceção."""
        job = parser.parse("")
        assert isinstance(job, JobData)
        assert job.tech_stack == []
