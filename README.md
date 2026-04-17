# API APOL

Um wrapper RESTful simples para interagir com o Webservice SOAP do sistema APOL. 

Esta API foi construída em Python usando **FastAPI** e atua como uma ponte (BFF - Backend For Frontend), recebendo requisições JSON simples e convertendo-as para as chamadas XML pesadas exigidas pelo APOL. A comunicação SOAP é tratada utilizando a biblioteca **Zeep**.

## Funcionalidades (MVP)

Atualmente, a API suporta o resgate dos **três últimos andamentos (providências)** de um determinado processo de marca/patente através da abstração do método `Obter Providência por Processo`.

### Modo Mock 
Se configurado sem as credenciais do Webservice APOL, a API automaticamente cai para o **Modo Mock**, retornando dados simulados consistentes para permitir o desenvolvimento contínuo de aplicativos front-end e mobile sem estar acoplado ao Webservice real.

## 🚀 Instalação e Execução

### Pré-requisitos
- Python 3.8+

### Setup Local

1. Crie o ambiente virtual e instale as dependências:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. Configure o arquivo de ambiente:
   - Copie o `.env.example` para `.env`
   - Preencha `APOL_WS_USER` e `APOL_WS_PASSWORD` com as credenciais (LDSOFT).
   - Se possuir credenciais, altere `USE_MOCK=False`.

3. Inicie o servidor localmente:
   ```bash
   python main.py
   ```

### 📚 Documentação da API (Swagger)
Quando a API estiver rodando, acesse a documentação interativa autogerada no seu navegador em:
`http://localhost:8000/docs`

## ⚙️ Principais Tecnologias
- **[FastAPI](https://fastapi.tiangolo.com/):** Framework rápido para APIs com Swagger automático.
- **[Zeep](https://docs.python-zeep.org/):** Cliente SOAP moderno e potente para Python.
