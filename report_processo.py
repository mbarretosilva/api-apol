import os
import urllib.request
import json
from xml.sax.saxutils import escape
from dotenv import load_dotenv
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta


def local_name(tag):
    return tag.split("}")[-1]


def format_date(iso_str):
    if not iso_str:
        return ""
    try:
        dt = datetime.strptime(iso_str[:10], "%Y-%m-%d")
        return dt.strftime("%d/%m/%Y")
    except:
        return iso_str[:10]


def calc_dates(concessao_str, prorrogacao_str):
    prot_uso = ""
    prorrog_start = ""
    try:
        if concessao_str:
            dt_conc = datetime.strptime(concessao_str[:10], "%Y-%m-%d")
            try:
                dt_prot = dt_conc.replace(year=dt_conc.year + 5)
            except ValueError:
                dt_prot = dt_conc + timedelta(days=5 * 365.25)
            prot_uso = dt_prot.strftime("%d/%m/%Y")

        if prorrogacao_str:
            dt_prorrog = datetime.strptime(prorrogacao_str[:10], "%Y-%m-%d")
            # 1 year before, plus 1 day
            try:
                dt_start = dt_prorrog.replace(year=dt_prorrog.year - 1) + timedelta(
                    days=1
                )
            except ValueError:
                dt_start = dt_prorrog - timedelta(days=365) + timedelta(days=1)
            prorrog_start = dt_start.strftime("%d/%m/%Y")
    except:
        pass
    return prot_uso, prorrog_start


def xml_to_python(node):
    children = list(node)
    if not children:
        return node.text.strip() if node.text and node.text.strip() else ""

    data = {}
    for child in children:
        name = local_name(child.tag)
        value = xml_to_python(child)
        if name in data:
            if not isinstance(data[name], list):
                data[name] = [data[name]]
            data[name].append(value)
        else:
            data[name] = value
    return data


def flatten_value(value, indent=0):
    prefix = " " * indent
    if isinstance(value, dict):
        lines = []
        for key, nested in value.items():
            if isinstance(nested, (dict, list)):
                lines.append(f"{prefix}{key}:")
                lines.extend(flatten_value(nested, indent + 2))
            else:
                lines.append(f"{prefix}{key}: {nested}")
        return lines
    if isinstance(value, list):
        lines = []
        for index, item in enumerate(value, 1):
            if isinstance(item, (dict, list)):
                lines.append(f"{prefix}- Item {index}")
                lines.extend(flatten_value(item, indent + 2))
            else:
                lines.append(f"{prefix}- {item}")
        return lines
    return [f"{prefix}{value}"]


def print_section(title, items, preferred_columns=None):
    if not items:
        return

    print(f"\n--- {title} " + "-" * max(0, 100 - len(title)))

    if preferred_columns:
        headers = " | ".join(preferred_columns)
        print(headers)
        print("-" * max(len(headers), 20))
        for item in items:
            row = []
            for column in preferred_columns:
                value = item.get(column, "") if isinstance(item, dict) else ""
                if isinstance(value, (dict, list)):
                    value = " ; ".join(flatten_value(value))
                row.append(str(value))
            print(" | ".join(row))
        return

    for index, item in enumerate(items, 1):
        print(f"[{index}]")
        for line in flatten_value(item, 2):
            print(line)


def get_process_data(process_number):
    load_dotenv()
    user = os.getenv("APOL_WS_USER") or os.getenv("APOL_USER")
    password = (
        os.getenv("APOL_WS_PASSWORD")
        or os.getenv("APOL_PASS")
        or os.getenv("APOL_WS_PWD")
    )

    endpoint = "http://ld2.ldsoft.com.br/webservices/wsProcessos/wsProcessoMarca.asmx"
    tns = "http://ld2.ldsoft.com.br//"
    soap_env = "http://schemas.xmlsoap.org/soap/envelope/"
    op_name = "ConsultarProcesso"

    payload = f"""<?xml version="1.0" encoding="utf-8"?>
    <soap:Envelope xmlns:soap="{soap_env}" xmlns:tns="{tns}">
      <soap:Body>
        <tns:{op_name}>
          <tns:usuario>{escape(user)}</tns:usuario>
          <tns:senha>{escape(password)}</tns:senha>
          <tns:numeroDoProcesso>{escape(str(process_number))}</tns:numeroDoProcesso>
        </tns:{op_name}>
      </soap:Body>
    </soap:Envelope>"""

    headers = {
        "Content-Type": "text/xml; charset=utf-8",
        "Content-Length": str(len(payload.encode("utf-8"))),
        "SOAPAction": f"http://ld2.ldsoft.com.br//ConsultarProcesso",
    }

    req = urllib.request.Request(
        endpoint, data=payload.encode("utf-8"), headers=headers, method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            return parse_process_xml(body)
    except Exception as e:
        return {"erro": str(e)}


def parse_process_xml(xml_body):
    root = ET.fromstring(xml_body)
    data = {"metadados": {}, "secoes": {}}

    response = None

    for el in root.iter():
        if local_name(el.tag) == "Response":
            response = el
            break

    if response is None:
        return data

    for child in response:
        child_name = local_name(child.tag)
        if list(child):
            items = [xml_to_python(item) for item in child if list(item) or (item.text and item.text.strip())]
            if items:
                data["secoes"][child_name] = items
        else:
            value = child.text.strip() if child.text and child.text.strip() else ""
            if value:
                data["metadados"][child_name] = value

    return data


def main():
    import sys

    if len(sys.argv) > 1:
        numero_processo = sys.argv[1]
    else:
        numero_processo = "942945000"

    print(f"Buscando dados do processo {numero_processo}...\n")

    data = get_process_data(numero_processo)

    if "erro" in data:
        print(f"Erro ao buscar processo (HTTP/Conexão): {data['erro']}")
        return

    m = data.get("metadados", {})
    secoes = data.get("secoes", {})

    # Validação rigorosa: se a API retornou XML válido, mas sem o ID do processo,
    # provavelmente houve falha de autorização ou processo inexistente.
    if not m.get("Id"):
        print(
            f"ERRO: A API APOL respondeu com sucesso, mas não retornou os dados do processo {numero_processo}."
        )
        print("Causas possíveis:")
        print(
            " 1) Credenciais inválidas no arquivo .env (A API retornou Autorizado=false)."
        )
        print(" 2) O número do processo não existe nesta base de dados.")
        print(
            " 3) O processo existe, mas as credenciais utilizadas não têm permissão para acessá-lo."
        )
        return

    marca = m.get("Marca", "N/A")
    processo = m.get("NumeroDoProcesso", "N/A")
    apresentacao = m.get("DescricaoApresentacao", "N/A")
    natureza = m.get("DescricaoNatureza", "N/A")

    deposito = format_date(m.get("DataDeDeposito"))
    concessao = format_date(m.get("DataDeConcessao"))
    vigencia = format_date(m.get("DataDeVigencia"))
    prorrogacao = format_date(m.get("DataDeProrrogacao"))

    prot_uso, prorrog_start = calc_dates(
        m.get("DataDeConcessao"), m.get("DataDeProrrogacao")
    )

    cfes = [
        m.get(f"CFE{i}")
        for i in range(1, 6)
        if m.get(f"CFE{i}") and m.get(f"CFE{i}") != ".."
    ]
    cfe_str = " - ".join(cfes) if cfes else ""

    procurador = m.get("Procurador", "")
    madri = "[X]" if m.get("ProtocoloDeMadri", "").lower() == "true" else "[ ]"

    # Render layout visual
    print("=" * 110)
    print(f"{marca.center(110)}")
    print("=" * 110)
    print(f"Processo: {processo:<30} {apresentacao:<30} {natureza}")
    print()
    print(
        f"Depósito: {deposito:<30} Concessão: {concessao:<29} Proteção de uso: {prot_uso}"
    )
    print(f"Vigência: {vigencia} até {prorrogacao}")
    print(f"Prorrogação: {prorrog_start} até {prorrogacao}")
    print()
    print(f"Situação: {m.get('Situacao', '')}")
    if cfe_str:
        print(f"CFE: {cfe_str}")
    print()
    print(f"Procurador: {procurador}")
    print("-" * 110)
    print(f"{madri} Protocolo de Madri")
    print("-" * 110)

    extras = [
        (k, v)
        for k, v in sorted(m.items())
        if k
        not in {
            "Id",
            "NumeroDoProcesso",
            "Marca",
            "Apresentacao",
            "DescricaoApresentacao",
            "Natureza",
            "DescricaoNatureza",
            "DataDeDeposito",
            "DataDeConcessao",
            "DataDeVigencia",
            "DataDeProrrogacao",
            "Situacao",
            "Procurador",
            "Titular",
            "Nice",
            "NCL",
            "Especificacao",
            "CFE1",
            "CFE2",
            "CFE3",
            "CFE4",
            "CFE5",
            "ProtocoloDeMadri",
        }
    ]

    if extras:
        print("\n--- Campos adicionais " + "-" * 84)
        for key, value in extras:
            print(f"{key}: {value}")

    print("\n--- Classes " + "-" * 98)
    print(f"{'Código':<15} | {'Especificação'}")
    nice = m.get("Nice", "")
    ncl = m.get("NCL", "")
    codigo_classe = f"NCL ({nice}) {ncl}"
    espec_raw = m.get("Especificacao", "").replace("\n", "")
    espec = (espec_raw[:90] + "...") if len(espec_raw) > 90 else espec_raw
    print(f"{codigo_classe:<15} | {espec}")

    print("\n--- Titulares " + "-" * 96)
    print("Nome")
    print(m.get("Titular", ""))

    print_section("Andamentos e movimentacoes", secoes.get("Providencias", []))
    print_section(
        "Despachos",
        secoes.get("Despachos", []),
        preferred_columns=["RPI", "DataRPI", "Despacho", "Descricao", "Complemento"],
    )
    print_section(
        "Peticoes",
        secoes.get("Ocorrencias", []),
        preferred_columns=["DataDeGeracao", "Protocolo", "Descricao", "Detalhe", "Idioma"],
    )
    print_section("Despachos complementares", secoes.get("DespachosComplementares", []))
    print_section("Despesas e custos", secoes.get("Custos", []))
    print_section("Envolvidos", secoes.get("Envolvidos", []))
    print_section("Registros vinculados", secoes.get("RegistrosVinculados", []))
    print_section("Arquivos anexados", secoes.get("ArquivosAnexados", []))

    handled_sections = {
        "Providencias",
        "Despachos",
        "Ocorrencias",
        "DespachosComplementares",
        "Custos",
        "Envolvidos",
        "RegistrosVinculados",
        "ArquivosAnexados",
    }

    for sec_name, items in secoes.items():
        if sec_name in handled_sections:
            continue
        print_section(sec_name, items)

    print("=" * 110)


if __name__ == "__main__":
    main()
