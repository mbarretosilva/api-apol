#!/usr/bin/env python3
"""
Consultas oficiais de RPI na API SOAP do APOL (LDSOFT).

Serviços suportados:
- wsRPI.asmx:
  - ConsultarRPIDeMarcaSimples
  - ConsultarRPIDeMarcaSemPDF
  - ConsultarRPIDeMarca
  - ConsultarRPIDePatenteSimples
  - ConsultarRPIDePatenteSemPDF
  - ConsultarRPIDePatente
- wsProcessoMarca.asmx:
  - ConsultarColidenciasSelecionadas
  - ConsultarProcessoSemPDF
  - ConsultarProcesso
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any
from xml.sax.saxutils import escape

from dotenv import load_dotenv

load_dotenv()

TNS = "http://ld2.ldsoft.com.br//"
SOAP_ENV = "http://schemas.xmlsoap.org/soap/envelope/"

WS_RPI_URL = "http://ld2.ldsoft.com.br/webservices/wsProcessos/wsRPI.asmx"
WS_PROCESSO_MARCA_URL = "http://ld2.ldsoft.com.br/webservices/wsProcessos/wsProcessoMarca.asmx"


def _clean_env(val: str | None) -> str:
    if not val:
        return ""
    val = val.strip()
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        val = val[1:-1]
    return val.strip()


def _local_tag(tag: str) -> str:
    return tag.split("}", 1)[-1]


def _xml_to_dict(elem: ET.Element, truncate_binary: bool = False) -> Any:
    children = list(elem)
    if not children:
        text = (elem.text or "").strip()
        if truncate_binary and _local_tag(elem.tag).upper() == "PDF" and len(text) > 120:
            return f"<base64:{len(text)} chars>"
        return text

    result: dict[str, Any] = {}
    for child in children:
        key = _local_tag(child.tag)
        val = _xml_to_dict(child, truncate_binary=truncate_binary)
        if key in result:
            if not isinstance(result[key], list):
                result[key] = [result[key]]
            result[key].append(val)
        else:
            result[key] = val
    return result


class ApolRPIClient:
    def __init__(self, user: str | None = None, password: str | None = None, timeout: int = 45):
        self.user = user or _clean_env(os.getenv("APOL_WS_USER"))
        self.password = password or _clean_env(os.getenv("APOL_WS_PASSWORD"))
        self.timeout = timeout
        if not self.user or not self.password:
            raise ValueError("Credenciais APOL_WS_USER e APOL_WS_PASSWORD não encontradas no ambiente/.env")

    def _call(
        self,
        endpoint_url: str,
        operation: str,
        params: dict[str, Any],
        truncate_binary: bool = False,
    ) -> dict[str, Any]:
        body_params = "\n".join(
            f"      <tns:{k}>{escape(str(v))}</tns:{k}>" for k, v in params.items()
        )
        envelope = f"""<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="{SOAP_ENV}" xmlns:tns="{TNS}">
  <soap:Body>
    <tns:{operation}>
      <tns:usuario>{escape(self.user)}</tns:usuario>
      <tns:senha>{escape(self.password)}</tns:senha>
{body_params}
    </tns:{operation}>
  </soap:Body>
</soap:Envelope>"""

        req = urllib.request.Request(
            endpoint_url,
            data=envelope.encode("utf-8"),
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": f'"{TNS}{operation}"',
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw_xml = resp.read()
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {e.code} em {operation}: {err_body[:500]}") from e

        root = ET.fromstring(raw_xml)
        body = root.find(f"{{{SOAP_ENV}}}Body")
        if body is None or not list(body):
            return {}
        op_response = list(body)[0]
        result_node = list(op_response)[0] if list(op_response) else op_response
        return _xml_to_dict(result_node, truncate_binary=truncate_binary)

    # --- wsRPI.asmx (Marcas) ---
    def consultar_rpi_marca_simples(self, numero_rpi: int | str) -> dict[str, Any]:
        return self._call(WS_RPI_URL, "ConsultarRPIDeMarcaSimples", {"numeroDaRPI": numero_rpi})

    def consultar_rpi_marca_sem_pdf(self, numero_rpi: int | str) -> dict[str, Any]:
        return self._call(WS_RPI_URL, "ConsultarRPIDeMarcaSemPDF", {"numeroDaRPI": numero_rpi})

    def consultar_rpi_marca(self, numero_rpi: int | str, truncate_binary: bool = True) -> dict[str, Any]:
        return self._call(
            WS_RPI_URL,
            "ConsultarRPIDeMarca",
            {"numeroDaRPI": numero_rpi},
            truncate_binary=truncate_binary,
        )

    # --- wsRPI.asmx (Patentes) ---
    def consultar_rpi_patente_simples(self, numero_rpi: int | str) -> dict[str, Any]:
        return self._call(WS_RPI_URL, "ConsultarRPIDePatenteSimples", {"numeroDaRPI": numero_rpi})

    def consultar_rpi_patente_sem_pdf(self, numero_rpi: int | str) -> dict[str, Any]:
        return self._call(WS_RPI_URL, "ConsultarRPIDePatenteSemPDF", {"numeroDaRPI": numero_rpi})

    def consultar_rpi_patente(self, numero_rpi: int | str, truncate_binary: bool = True) -> dict[str, Any]:
        return self._call(
            WS_RPI_URL,
            "ConsultarRPIDePatente",
            {"numeroDaRPI": numero_rpi},
            truncate_binary=truncate_binary,
        )

    # --- wsProcessoMarca.asmx ---
    def consultar_colidencias_selecionadas(
        self,
        rpi: int | str,
        registros_por_pagina: int = 50,
        pagina_atual: int = 1,
    ) -> dict[str, Any]:
        return self._call(
            WS_PROCESSO_MARCA_URL,
            "ConsultarColidenciasSelecionadas",
            {
                "rpi": rpi,
                "registrosPorPagina": registros_por_pagina,
                "paginaAtual": pagina_atual,
            },
        )

    def consultar_processo_sem_pdf(self, numero_processo: str) -> dict[str, Any]:
        return self._call(
            WS_PROCESSO_MARCA_URL,
            "ConsultarProcessoSemPDF",
            {"numeroDoProcesso": numero_processo},
        )

    def consultar_processo(self, numero_processo: str, truncate_binary: bool = True) -> dict[str, Any]:
        return self._call(
            WS_PROCESSO_MARCA_URL,
            "ConsultarProcesso",
            {"numeroDoProcesso": numero_processo},
            truncate_binary=truncate_binary,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Executa consultas oficiais de RPI na API SOAP do APOL.")
    parser.add_argument("--rpi", type=int, default=2918, help="Número da RPI (padrão: 2918)")
    parser.add_argument("--processo", type=str, default="", help="Número do processo para ConsultarProcessoSemPDF")
    parser.add_argument(
        "--consulta",
        choices=[
            "all",
            "marca_simples",
            "marca_sem_pdf",
            "marca_com_pdf",
            "patente_simples",
            "patente_sem_pdf",
            "colidencias",
            "processo_sem_pdf",
        ],
        default="all",
        help="Consulta a executar (padrão: all)",
    )
    args = parser.parse_args()

    client = ApolRPIClient()
    results: dict[str, Any] = {}

    if args.consulta in ("all", "marca_simples"):
        results["ConsultarRPIDeMarcaSimples"] = client.consultar_rpi_marca_simples(args.rpi)

    if args.consulta in ("all", "marca_sem_pdf"):
        results["ConsultarRPIDeMarcaSemPDF"] = client.consultar_rpi_marca_sem_pdf(args.rpi)

    if args.consulta in ("all", "marca_com_pdf"):
        results["ConsultarRPIDeMarca"] = client.consultar_rpi_marca(args.rpi, truncate_binary=True)

    if args.consulta in ("all", "patente_simples"):
        results["ConsultarRPIDePatenteSimples"] = client.consultar_rpi_patente_simples(args.rpi)

    if args.consulta in ("all", "patente_sem_pdf"):
        results["ConsultarRPIDePatenteSemPDF"] = client.consultar_rpi_patente_sem_pdf(args.rpi)

    if args.consulta in ("all", "colidencias"):
        results["ConsultarColidenciasSelecionadas"] = client.consultar_colidencias_selecionadas(args.rpi)

    if args.consulta in ("all", "processo_sem_pdf"):
        proc = args.processo
        if not proc:
            # Pega o primeiro processo retornado em ConsultarRPIDeMarcaSemPDF, se houver
            sem_pdf = results.get("ConsultarRPIDeMarcaSemPDF") or {}
            dados = sem_pdf.get("Response") or sem_pdf.get("Result") or sem_pdf.get("Dados") or sem_pdf
            if isinstance(dados, dict):
                for v in dados.values():
                    if isinstance(v, list) and v and isinstance(v[0], dict) and v[0].get("NumeroDoProcesso"):
                        proc = str(v[0]["NumeroDoProcesso"])
                        break
                    if isinstance(v, dict) and v.get("NumeroDoProcesso"):
                        proc = str(v["NumeroDoProcesso"])
                        break
        if proc:
            results["ConsultarProcessoSemPDF"] = client.consultar_processo_sem_pdf(proc)

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
