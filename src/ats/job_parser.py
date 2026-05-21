"""
Job Parser — Extração de dados de vagas LinkedIn.

Responsável por:
- Ler descrição completa da vaga
- Extrair skills técnicas, tecnologias, senioridade, keywords ATS, requisitos obrigatórios
"""
import re
from dataclasses import dataclass, field
from typing import Optional

try:
    import spacy

    _NLP = spacy.load("pt_core_news_sm")
except Exception:
    try:
        import spacy

        _NLP = spacy.load("en_core_web_sm")
    except Exception:
        _NLP = None

# ── Dicionários de Keywords ─────────────────────────────────

TECH_STACK = [
    # Linguagens
    "python", "java", "javascript", "typescript", "go", "rust", "c++", "c#",
    "ruby", "php", "kotlin", "swift", "scala", "r", "matlab",
    # Frameworks
    "django", "fastapi", "flask", "spring", "react", "angular", "vue",
    "nextjs", "node", "express", "laravel", "rails",
    # Cloud / DevOps
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ansible",
    "jenkins", "github actions", "ci/cd",
    # Dados
    "sql", "postgresql", "mysql", "mongodb", "redis", "elasticsearch",
    "spark", "kafka", "airflow", "dbt", "snowflake",
    # AI/ML
    "machine learning", "deep learning", "tensorflow", "pytorch", "scikit-learn",
    "nlp", "computer vision", "llm", "gpt", "langchain",
    # Outros
    "git", "linux", "agile", "scrum", "rest", "graphql", "microservices",
]

SENIORITY_KEYWORDS = {
    "junior": ["junior", "júnior", "jr", "iniciante", "entry level", "0-2 anos"],
    "pleno": ["pleno", "mid", "intermediário", "2-5 anos", "3-5 anos"],
    "senior": ["senior", "sênior", "sr", "especialista", "5+ anos", "lead", "principal"],
}


@dataclass
class JobData:
    """Dados estruturados extraídos de uma vaga."""
    title: str = ""
    company: str = ""
    description: str = ""
    tech_stack: list[str] = field(default_factory=list)
    soft_skills: list[str] = field(default_factory=list)
    ats_keywords: list[str] = field(default_factory=list)
    seniority: str = "não especificado"
    mandatory_requirements: list[str] = field(default_factory=list)
    url: str = ""


class JobParser:
    """
    Extrai informações relevantes de descrições de vagas para análise ATS.
    """

    def parse(self, description: str, title: str = "", company: str = "", url: str = "") -> JobData:
        """
        Processa a descrição completa da vaga e retorna JobData estruturado.

        Args:
            description: Texto completo da descrição da vaga
            title: Título da vaga
            company: Nome da empresa
            url: URL da vaga

        Returns:
            JobData com todos os campos preenchidos
        """
        description_lower = description.lower()

        job = JobData(
            title=title,
            company=company,
            description=description,
            url=url,
        )

        job.tech_stack = self._extract_tech_stack(description_lower)
        job.seniority = self._extract_seniority(description_lower)
        job.ats_keywords = self._extract_ats_keywords(description)
        job.mandatory_requirements = self._extract_mandatory_requirements(description)
        job.soft_skills = self._extract_soft_skills(description_lower)

        return job

    def _extract_tech_stack(self, text: str) -> list[str]:
        """Extrai tecnologias mencionadas na vaga."""
        found = []
        for tech in TECH_STACK:
            pattern = r"\b" + re.escape(tech) + r"\b"
            if re.search(pattern, text, re.IGNORECASE):
                found.append(tech)
        return list(set(found))

    def _extract_seniority(self, text: str) -> str:
        """Detecta nível de senioridade exigido."""
        for level, keywords in SENIORITY_KEYWORDS.items():
            for kw in keywords:
                if kw in text:
                    return level
        return "não especificado"

    def _extract_ats_keywords(self, text: str) -> list[str]:
        """Extrai palavras-chave relevantes para ATS."""
        # Remove pontuação e split
        words = re.findall(r"\b[a-zA-ZÀ-ÿ][a-zA-ZÀ-ÿ\+\#\.]{2,}\b", text)
        # Filtra stopwords básicas
        stopwords = {
            "que", "com", "para", "uma", "dos", "das", "nos", "nas",
            "você", "seu", "sua", "the", "and", "for", "with", "our",
            "their", "will", "have", "this", "that", "from", "are",
        }
        keywords = [w.lower() for w in words if w.lower() not in stopwords and len(w) > 3]
        # Retorna top 30 mais frequentes
        from collections import Counter
        counter = Counter(keywords)
        return [kw for kw, _ in counter.most_common(30)]

    def _extract_mandatory_requirements(self, text: str) -> list[str]:
        """Extrai requisitos obrigatórios da vaga."""
        requirements = []
        # Busca padrões como "Requisitos:", "Obrigatório:", bullet points
        patterns = [
            r"requisitos?\s*obrigatórios?\s*:(.+?)(?:\n\n|\Z)",
            r"obrigatório\s*:(.+?)(?:\n\n|\Z)",
            r"requirements?\s*:(.+?)(?:\n\n|\Z)",
            r"must have\s*:(.+?)(?:\n\n|\Z)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                block = match.group(1)
                items = re.findall(r"[-•*]\s*(.+?)(?:\n|$)", block)
                requirements.extend([item.strip() for item in items if item.strip()])

        return requirements[:10] if requirements else []

    def _extract_soft_skills(self, text: str) -> list[str]:
        """Extrai soft skills mencionadas."""
        soft_skills_dict = [
            "comunicação", "liderança", "trabalho em equipe", "proatividade",
            "resolução de problemas", "criatividade", "adaptabilidade",
            "organização", "autonomia", "responsabilidade",
            "communication", "leadership", "teamwork", "problem solving",
        ]
        found = []
        for skill in soft_skills_dict:
            if skill in text:
                found.append(skill)
        return found
