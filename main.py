from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from apol_client import ApolClient
import uvicorn

app = FastAPI(
    title="APOL API Wrapper",
    description="API RESTful para abstrair e simplificar as chamadas SOAP ao sistema APOL.",
    version="1.0.0"
)

apol_client = ApolClient()

class Providencia(BaseModel):
    ID: Optional[int] = None
    Processo: Optional[str] = None
    DataOficial: Optional[str] = None
    DataGerencial: Optional[str] = None
    Tipo: Optional[str] = None
    Descricao: Optional[str] = None
    Status: Optional[str] = None
    Responsavel: Optional[str] = None
    
    class Config:
        extra = 'allow'

class AndamentosResponse(BaseModel):
    numero_processo: str
    fonte_dados: str
    andamentos: List[Providencia]


class UltimoAndamentoResponse(BaseModel):
    numero_processo: str
    fonte_dados: str
    andamento: Optional[Providencia]


class UltimoProcessoResponse(BaseModel):
    numero_processo: Optional[str]


@app.get("/api/v1/processos/{numero_processo}/andamentos", response_model=AndamentosResponse, summary="Obter últimos 3 andamentos")
def get_ultimos_andamentos(numero_processo: str):
    """
    Retorna os 3 últimos andamentos (providências) de um determinado processo.
    """
    try:
        # Get providencias from APOL (or Mock)
        providencias = apol_client.get_providencias_by_process(numero_processo)
        
        # Sort by DataOficial descending (newest first)
        # Note: In a real scenario, we might need to parse the dates to sort properly
        # For the mock/simplified version, we assume they are sortable strings or already sorted
        def sort_key(x):
            return x.get('DataOficial', '') or x.get('DataGerencial', '') or ''
            
        providencias_sorted = sorted(providencias, key=sort_key, reverse=True)
        
        # Get only the last 3 (which are the first 3 after reverse sort)
        ultimos_3 = providencias_sorted[:3]
        
        return {
            "numero_processo": numero_processo,
            "fonte_dados": "MOCK" if apol_client.use_mock else "APOL_WEBSERVICE",
            "andamentos": ultimos_3
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/processos/{numero_processo}/andamento/ultimo", response_model=UltimoAndamentoResponse, summary="Obter último andamento")
def get_ultimo_andamento(numero_processo: str):
    """Retorna apenas o último andamento (mais recente) de um processo."""
    try:
        ultimo = apol_client.get_latest_providencia(numero_processo)
        if not ultimo:
            raise HTTPException(status_code=404, detail="Nenhum andamento encontrado")
        return {
            "numero_processo": numero_processo,
            "fonte_dados": "MOCK" if apol_client.use_mock else "APOL_WEBSERVICE",
            "andamento": ultimo
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/processos/ultimo", response_model=UltimoProcessoResponse, summary="Obter último número de processo")
def get_ultimo_numero_processo():
    """Retorna apenas o número do último processo disponível (mais recente)."""
    try:
        ultimo = apol_client.get_latest_providencia_global(max_days=30)
        if not ultimo:
            raise HTTPException(status_code=404, detail="Nenhum processo encontrado nos últimos 30 dias")

        # Tentar extrair campos comuns que representam o número do processo
        processo = ultimo.get('Processo') or ultimo.get('processo') or ultimo.get('NumeroProcesso') or ultimo.get('numeroProcesso') or ultimo.get('Numero') or ultimo.get('numero')
        return {"numero_processo": processo}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
