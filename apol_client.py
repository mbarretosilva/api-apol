import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
import logging

load_dotenv()

USE_MOCK = os.getenv("USE_MOCK", "True").lower() in ("true", "1", "yes")

# If not mocking, we would import zeep here
if not USE_MOCK:
    try:
        from zeep import Client
    except ImportError:
        logging.warning("Zeep is not installed. Will fallback to mock if called.")


class ApolClient:
    def __init__(self):
        self.use_mock = USE_MOCK
        self.url = os.getenv("APOL_WS_URL")
        self.user = os.getenv("APOL_WS_USER")
        self.password = os.getenv("APOL_WS_PASSWORD")
        self.client = None
        
        if not self.use_mock and self.url:
            try:
                # Initialize Zeep client
                self.client = Client(wsdl=self.url)
            except Exception as e:
                logging.error(f"Failed to initialize Zeep Client: {e}")
                self.use_mock = True

    def get_providencias_by_process(self, numero_processo: str):
        if self.use_mock:
            return self._get_mock_providencias(numero_processo)
        
        try:
            # According to the manual, Obter Providencia por Processo requires User, Password, Processo.
            # We don't have the exact WSDL structure, so this is an educated guess based on Zeep usage.
            response = self.client.service.ObterProvidenciaPorProcesso(
                Usuario=self.user,
                Senha=self.password,
                Processo=numero_processo
            )
            # The exact response mapping would depend on the WSDL's return type.
            # Assuming it returns a list of Providencia objects
            
            providencias = []
            if response:
                # Need to convert Zeep objects to dicts
                from zeep.helpers import serialize_object
                items = serialize_object(response)
                
                # Handling if items is a single object or a list
                if isinstance(items, list):
                    providencias = items
                elif isinstance(items, dict) and 'Providencia' in items:
                    prov_items = items['Providencia']
                    if isinstance(prov_items, list):
                        providencias = prov_items
                    else:
                        providencias = [prov_items]
            
            return providencias
        
        except Exception as e:
            logging.error(f"SOAP Call Failed: {e}")
            raise

    def _get_mock_providencias(self, numero_processo: str):
        # Generate mock data that looks like APOL history items
        now = datetime.now()
        
        return [
            {
                "ID": 1003,
                "Processo": numero_processo,
                "DataOficial": (now - timedelta(days=1)).isoformat(),
                "DataGerencial": (now - timedelta(days=1)).isoformat(),
                "Tipo": "Despacho",
                "Descricao": "Publicação de despacho na RPI.",
                "Status": "Concluído",
                "Responsavel": "Sistema"
            },
            {
                "ID": 1002,
                "Processo": numero_processo,
                "DataOficial": (now - timedelta(days=15)).isoformat(),
                "DataGerencial": (now - timedelta(days=15)).isoformat(),
                "Tipo": "Exame de Mérito",
                "Descricao": "Processo encaminhado para exame de mérito.",
                "Status": "Concluído",
                "Responsavel": "Analista INPI"
            },
            {
                "ID": 1001,
                "Processo": numero_processo,
                "DataOficial": (now - timedelta(days=45)).isoformat(),
                "DataGerencial": (now - timedelta(days=45)).isoformat(),
                "Tipo": "Depósito",
                "Descricao": "Depósito do pedido de marca.",
                "Status": "Concluído",
                "Responsavel": "Protocolo"
            },
            {
                "ID": 1000,
                "Processo": numero_processo,
                "DataOficial": (now - timedelta(days=50)).isoformat(),
                "DataGerencial": (now - timedelta(days=50)).isoformat(),
                "Tipo": "Análise Prévia",
                "Descricao": "Análise de viabilidade realizada.",
                "Status": "Concluído",
                "Responsavel": "Equipe Interna"
            }
        ]
