# 🤖 AI_AUTOMATION_LINKEDIN
Sistema Inteligente de Automação de Candidaturas LinkedIn (Python)
## 🎯 Objetivo do Sistema

Desenvolver um sistema em Python capaz de automatizar candidaturas no LinkedIn utilizando inteligência artificial para:

- Buscar vagas automaticamente
- Filtrar vagas com Candidatura Simplificada
- Analisar compatibilidade ATS entre vaga e currículo
- Reescrever currículo automaticamente quando necessário
- Salvar currículo dentro do LinkedIn
- Selecionar automaticamente currículo salvo
- Preencher formulários automaticamente
- Enviar candidatura e avançar para próxima vaga

## 🧠 Skills da IA (Capabilities)
### 1️⃣ Automação Web

A IA deve controlar o navegador utilizando:

- Playwright (preferencial)
- Selenium (fallback)

Capacidades:

- Login automático no LinkedIn
- Navegação dinâmica
- Detecção de botões Easy Apply
- Upload e seleção de currículo
- Manipulação de modais

### 2️⃣ NLP — Processamento da Descrição da Vaga

A IA deve:

- Ler descrição completa da vaga
- Extrair:
  - skills técnicas
  - tecnologias
  - senioridade
  - keywords ATS
  - requisitos obrigatórios

Tecnologias sugeridas:

- spaCy
- sentence-transformers
- embeddings semânticos

### 3️⃣ Sistema ATS (Applicant Tracking Score)

Cálculo obrigatório:

ATS_SCORE = SimilaridadeSemantica(curriculo, descricao_vaga)

Critérios:

- Match de palavras-chave
- Similaridade semântica
- Stack tecnológica
- Experiência relevante
- Regras ATS

| Score | Ação                 |
| ------| -------------------- |
| ≥ 60% | Utilizar currículo   |
| < 60% | Gerar novo currículo |

### 4️⃣ Engenharia Automática de Currículo

Se ATS < 60%:

A IA deve:

1. Criar cópia do currículo base
2. Adaptar conteúdo à vaga
3. Inserir keywords ATS
4. Preservar veracidade das informações
5. Salvar novo arquivo

Estrutura:

/curriculos/
    curriculo_base.pdf
    curriculo_vaga_<hash>.pdf

### 🧾 🆕 Gestão de Currículos no LinkedIn (NOVA REGRA)

Objetivo

Garantir reutilização inteligente de currículos já armazenados no LinkedIn.

**Fluxo Obrigatório**

Após aprovação ATS:

**Step 1** — Verificar currículos salvos no LinkedIn

A automação deve:

1. Abrir modal de candidatura
2. Detectar seção:
Resume / Currículo

3. Verificar lista de currículos existentes.

**Step 2** — Regra de Seleção

IF existir_curriculo_salvo:
    selecionar PRIMEIRO curriculo da lista
ELSE:
    fazer upload do curriculo_aprovado

**Step 3** — Salvar currículo no LinkedIn

Caso upload seja necessário:

A IA deve:

- Enviar currículo aprovado
- Confirmar que LinkedIn salvou o arquivo
- Garantir reutilização futura

**Step 4** — Validação

O sistema deve confirmar:

curriculo_selecionado == TRUE

Antes de enviar candidatura.

❗ Regras Importantes
1. Nunca fazer upload duplicado se já existir currículo.
2. Sempre priorizar currículo já salvo.
3. Upload apenas quando necessário.
4. Validar seleção visual do currículo.

### ⚙️ Fluxo de Execução Geral

**Step 1** — Input

Sistema solicita:

```
Digite a vaga:
> Desenvolvedor Python
```

**Step 2** — Busca LinkedIn

A IA deve:

1. Abrir LinkedIn
2. Realizar login
3. Pesquisar termo digitado
4. Aplicar filtro:

✅ Easy Apply

**Step 3** — Loop de Vagas

```
FOR vaga IN vagas:
```
Executar:

3.1 Ler descrição da vaga

Extrair texto completo.

3.2 Calcular ATS

Comparar:

```
descricao_vaga VS curriculo_base
```

3.3 Validar Score

```
IF ATS >= 60:
    usar curriculo
ELSE:
    gerar novo
```

3.4 Revalidar

Máximo:

```
3 tentativas
```

3.5 Seleção de Currículo (LinkedIn)

Executar fluxo:

✅ verificar currículos salvos
✅ selecionar primeiro disponível
✅ ou fazer upload

3.6 Preenchimento Inteligente

IA deve:

- Ler perguntas
- Interpretar contexto
- Gerar resposta automaticamente

Exemplos:

- Experiência
- Pretensão salarial
- Stack
- Disponibilidade

3.7 Enviar candidatura
- Confirmar envio
- Registrar log

3.8 Próxima vaga

```
continue
```

### 🧪 Testes Unitários (Obrigatório)

Framework:

```
pytest
```

Cobertura mínima:

```
>= 80%
```

**Testes exigidos**

**ATS**
- cálculo correto
- validação limite 60%

**Resume Builder**
- criação correta
- nomeação única

**LinkedIn Automation**
- seleção de currículo salvo
- upload quando necessário
- confirmação visual

## 🔒 Rules (Regras Absolutas)

**REGRA 1**

Nunca enviar candidatura sem ATS ≥ 60%.

**REGRA 2**

Nunca sobrescrever currículo base.

**REGRA 3**

Sempre tentar usar currículo já salvo no LinkedIn primeiro.

**REGRA 4**

Cada vaga deve rodar isoladamente.

**REGRA 5**

Falhas não interrompem execução global.

retry → skip → continue

**🧾 Logs**

Arquivo:

```
logs/applications.log
```

Formato:

```
[DATA]
Vaga:
Empresa:
ATS Score:
Curriculo:
Metodo: (Selecionado | Upload)
Status:
```

## 🧩 Comandos da IA

| Comando | Função |
| --- | --- |
| START_AUTOMATION | Inicia sistema |
| ANALYZE_JOB | Analisa vaga |
| CALCULATE_ATS | Calcula score |
| GENERATE_RESUME | Cria currículo |
| SELECT_LINKEDIN_RESUME | Seleciona currículo salvo |
| UPLOAD_RESUME | Faz upload |
| APPLY_JOB | Envia candidatura |
| NEXT_JOB | Próxima vaga |

## 🧠 Nível de Inteligência Esperado

A IA deve operar como:

    Autonomous LinkedIn Job Application Agent

Capaz de:

- tomar decisões
- reutilizar recursos
- otimizar currículos
- interpretar formulários desconhecidos
- executar fluxo completo sozinho