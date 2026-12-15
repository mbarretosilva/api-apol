# API APOL

Wrapper e conjunto de ferramentas em Python para interagir com os WebServices SOAP do sistema **APOL** (LDSOFT), convertendo respostas XML SOAP em JSON estruturado e relatórios legíveis no terminal.

---

## Estrutura do Repositório

| Arquivo | Descrição |
| :--- | :--- |
| `rpi_queries.py` | Cliente SOAP e CLI para todas as consultas oficiais de **RPI** (`wsRPI.asmx` e `wsProcessoMarca.asmx`), usando apenas stdlib Python + `python-dotenv`. |
| `report_processo.py` | Script autônomo que consulta `wsProcessoMarca.asmx` e gera um relatório visual no terminal (metadados, prazos, classes, titulares, despachos e petições). |
| `test_apol_connection.py` | Utilitário para testar conectividade SOAP e listar providências (`wsProvidencia.asmx`) por processo ou intervalo de datas. |
| `main.py` / `apol_client.py` | Ponte RESTful (FastAPI) para consulta de providências (suporte a modo mock e integração). |
| `Tutorial_WebService.pdf` | Manual oficial da LDSOFT (Versão 18.0) com especificação dos WebServices do APOL. |
| `.env.example` | Modelo de variáveis de ambiente para credenciais. |

---

## Funcionalidades Principais

### 1. Consultas de RPI (`rpi_queries.py`)

Implementa as consultas oficiais relacionadas à **Revista da Propriedade Industrial (RPI)** expostas pela API SOAP do APOL (`http://ld2.ldsoft.com.br/webservices/wsProcessos/`):

| Consulta / Método | WebService | Parâmetros | O que retorna |
| :--- | :--- | :--- | :--- |
| **`ConsultarRPIDeMarcaSimples`** | `wsRPI.asmx` | `usuario`, `senha`, `numeroDaRPI` | Payload enxuto (7 campos): `Id`, `NumeroDoProcesso`, `RPI`, `DataDaRPI`, `DespachosRegulares`, `DespachosComplementares`, `DespachosCitantes`. |
| **`ConsultarRPIDeMarcaSemPDF`** *(recomendado)* | `wsRPI.asmx` | `usuario`, `senha`, `numeroDaRPI` | Pacote completo (20 campos): metadados da marca, titular, NCL/Nice, status, responsável, envolvidos e despachos — **sem o binário PDF**. |
| **`ConsultarRPIDeMarca`** | `wsRPI.asmx` | `usuario`, `senha`, `numeroDaRPI` | Mesmo retorno de `SemPDF`, adicionando `Pagina` e o binário **`PDF`** (Base64, ~260 KB/processo) em cada despacho. |
| **`ConsultarRPIDePatenteSimples` / `SemPDF` / `Completa`** | `wsRPI.asmx` | `usuario`, `senha`, `numeroDaRPI` | Mesmas 3 variações voltadas para **Patentes**. |
| **`ConsultarColidenciasSelecionadas`** | `wsProcessoMarca.asmx` | `usuario`, `senha`, `rpi`, `registrosPorPagina`, `paginaAtual` | Lista paginada das colidências já selecionadas manualmente no APOL para aquela RPI (inclui `Procurador` do colidente). |
| **`ConsultarProcessoSemPDF`** / **`ConsultarProcesso`** | `wsProcessoMarca.asmx` | `usuario`, `senha`, `numeroDoProcesso` | Detalhe completo do processo (51 campos), incluindo **`Procurador`**, `Especificacao`, histórico integral de `Despachos`, `Ocorrencias`, `Providencias`, `Envolvidos`, `Custos`, etc. |

> **Observações importantes sobre a API do APOL:**
> - **Sem parâmetro de `Procurador`**: a API SOAP não aceita filtro nativo por procurador nem por intervalo de RPIs. Ela retorna todos os **processos cadastrados na conta** (`APOL_WS_USER`/`APOL_WS_PASSWORD`) que tiveram publicação na RPI informada.
> - **Filtragem por `Procurador`**: como `ConsultarRPIDeMarcaSemPDF` não retorna o campo `Procurador`, é necessário cruzar cada `NumeroDoProcesso` com `ConsultarProcessoSemPDF` para filtrar localmente.
> - **Consulta livre fora da base cadastrada**: a busca aberta por procurador em toda a revista (inclusive processos não cadastrados no APOL) não é exposta pela API SOAP — exige consumo direto do XML oficial do INPI.

---

### 2. Relatório de Processos de Marcas (`report_processo.py`)

Consulta o webservice `wsProcessoMarca.asmx` (`ConsultarProcesso`) e renderiza no terminal um painel estruturado com:
- Dados gerais do processo, apresentação e natureza
- Cálculo automático de datas de **Proteção de Uso** e **Prorrogação**
- Classes (Nice/NCL), Titulares, Despachos e Petições

---

### 3. Teste de Conexão e Providências (`test_apol_connection.py`)

Valida a conectividade com `wsProvidencia.asmx` e permite listar providências por processo ou intervalo de datas usando `urllib.request` e `xml.etree.ElementTree` (sem dependência do `zeep`).

---

## Instalação e Configuração

### Pré-requisitos
- Python 3.10+ (compatível com Python 3.13/3.14, pois as consultas SOAP usam stdlib nativa)

### Setup Local

1. Crie e ative o ambiente virtual:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure as credenciais no `.env`:
   ```bash
   cp .env.example .env
   ```
   Preencha `APOL_WS_USER` e `APOL_WS_PASSWORD` com suas credenciais da LDSOFT.

---

## Como Executar

### Consultas de RPI (`rpi_queries.py`)

```bash
# Consulta recomendada (leve e rápida) para uma RPI
.venv/bin/python rpi_queries.py --rpi 2918 --consulta marca_sem_pdf

# Outras consultas individuais
.venv/bin/python rpi_queries.py --rpi 2918 --consulta marca_simples
.venv/bin/python rpi_queries.py --rpi 2918 --consulta marca_com_pdf
.venv/bin/python rpi_queries.py --rpi 2918 --consulta patente_sem_pdf
.venv/bin/python rpi_queries.py --rpi 2918 --consulta colidencias
.venv/bin/python rpi_queries.py --consulta processo_sem_pdf --processo 939845148

# Executar todas as consultas e salvar em JSON
.venv/bin/python rpi_queries.py --rpi 2918 > resultado_rpi_2918.json
```

### Relatório de Processo (`report_processo.py`)

```bash
.venv/bin/python report_processo.py 935312870
```

---

## Principais Tecnologias

- **Python stdlib (`urllib.request`, `xml.etree.ElementTree`)**: chamadas SOAP leves e resilientes, sem quebra em versões recentes do Python.
- **FastAPI**: camada REST opcional (`main.py`).
- **python-dotenv**: carregamento seguro de credenciais via `.env`.
