# 🤖 AI Automation LinkedIn

Sistema inteligente de automação de candidaturas no LinkedIn com IA — Python + Playwright + NLP.

---

## ⚡ Execução Rápida

```bash
# 1. Clonar e entrar no projeto
cd ai-automation-linkedin

# 2. Criar ambiente virtual
python -m venv .venv && source .venv/bin/activate

# 3. Instalar dependências
pip install -r requirements.txt

# 4. Instalar browsers Playwright
playwright install chromium

# 5. Configurar credenciais
cp .env.example .env
# Edite .env com: LINKEDIN_EMAIL, LINKEDIN_PASSWORD, OPENAI_API_KEY

# 6. Rodar o sistema
python main.py
```

---

## 🗂️ Estrutura do Projeto

```
ai-automation-linkedin/
├── main.py                        # Entry point
├── requirements.txt
├── setup.cfg                      # Config pytest + coverage
├── .env.example                   # Template de variáveis
├── config/
│   └── settings.py                # Configurações globais
├── curriculos/
│   ├── curriculo_base.pdf         # Seu currículo base (não modificado)
│   └── curriculo_vaga_<hash>.pdf  # Currículos adaptados (gerados)
├── logs/
│   └── applications.log           # Log estruturado de candidaturas
├── src/
│   ├── ats/
│   │   ├── calculator.py          # Cálculo ATS Score (≥60% para candidatar)
│   │   └── job_parser.py          # Extração de dados da vaga (NLP)
│   ├── resume/
│   │   └── builder.py             # Geração automática de currículo
│   ├── automation/
│   │   ├── linkedin_bot.py        # Bot principal Playwright
│   │   └── form_filler.py         # Preenchimento inteligente de formulários
│   └── utils/
│       └── logger.py              # Logger estruturado
└── tests/
    ├── test_ats.py
    ├── test_resume_builder.py
    └── test_linkedin_automation.py
```

---

## ⚙️ Configuração do `.env`

Copie `.env.example` para `.env` e preencha:

```env
LINKEDIN_EMAIL=seu@email.com
LINKEDIN_PASSWORD=suasenha

# Opcional — para preenchimento inteligente de formulários
OPENAI_API_KEY=sk-...

# Configurações (padrões já funcionam)
ATS_THRESHOLD=60
HEADLESS=false
MAX_RETRIES=3
```

---

## 🚀 Como Usar

### Modo Interativo
```bash
python main.py
# Sistema pergunta: "Digite a vaga > "
```

### Modo Direto (CLI)
```bash
python main.py "Desenvolvedor Python"
python main.py "Engenheiro de Dados Sênior"
python main.py "Backend Engineer Django"
```

---

## 🧠 Fluxo do Sistema

```
Digite a vaga
     ↓
Login LinkedIn
     ↓
Busca vagas (filtro Easy Apply)
     ↓
┌─── Para cada vaga ───────────────────────────────────┐
│  1. Lê descrição completa                            │
│  2. Calcula ATS Score (currículo × vaga)             │
│     ├── ≥ 60% → usa currículo base                   │
│     └──  < 60% → gera currículo adaptado (IA)        │
│  3. Abre modal Easy Apply                            │
│  4. Verifica currículos salvos no LinkedIn           │
│     ├── Existe → seleciona o primeiro                │
│     └── Não existe → faz upload                      │
│  5. Preenche formulário automaticamente              │
│  6. Envia candidatura                                │
│  7. Registra log                                     │
│  8. Próxima vaga →                                   │
└──────────────────────────────────────────────────────┘
```

---

## 🧪 Testes

```bash
# Rodar todos os testes com coverage
pytest

# Ver resultado detalhado
pytest -v

# Relatório HTML de cobertura
open htmlcov/index.html
```

Cobertura mínima exigida: **≥ 80%**

---

## 📋 Log de Candidaturas

Formato salvo em `logs/applications.log`:

```
============================================================
[2026-03-26 15:30:00]
Vaga: Desenvolvedor Python Sênior
Empresa: TechCorp
ATS Score: 78.4%
Curriculo: curriculo_base.pdf
Metodo: Selecionado
Status: Enviado
============================================================
```

---

## 🔒 Regras Absolutas do Sistema

| # | Regra |
|---|-------|
| 1 | **Nunca** enviar candidatura sem ATS ≥ 60% |
| 2 | **Nunca** sobrescrever o currículo base |
| 3 | **Sempre** priorizar currículo salvo no LinkedIn |
| 4 | Cada vaga é processada **isoladamente** |
| 5 | Falhas fazem `retry → skip → continue` (não interrompem o loop) |

---

## 🧩 Comandos Internos da IA

| Comando | Função |
|---------|--------|
| `START_AUTOMATION` | Inicia sistema completo |
| `ANALYZE_JOB` | Analisa descrição da vaga |
| `CALCULATE_ATS` | Calcula score de compatibilidade |
| `GENERATE_RESUME` | Cria currículo adaptado |
| `SELECT_LINKEDIN_RESUME` | Seleciona currículo salvo |
| `UPLOAD_RESUME` | Faz upload de currículo |
| `APPLY_JOB` | Envia candidatura |
| `NEXT_JOB` | Avança para próxima vaga |

---

## 📦 Dependências Principais

| Pacote | Uso |
|--------|-----|
| `playwright` | Automação do browser |
| `sentence-transformers` | Similaridade semântica ATS |
| `spacy` | NLP / extração de keywords |
| `openai` | Adaptação de currículo e formulários |
| `pdfplumber` | Leitura de PDFs |
| `reportlab` | Geração de PDFs |
| `loguru` | Logging estruturado |
| `rich` | Interface CLI premium |
| `pytest` | Testes unitários |
