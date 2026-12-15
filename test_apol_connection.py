#!/usr/bin/env python3
"""
Minimal APOL connection tester and simple listing helper.

This script validates connectivity (already done) and can list providências
by process number or by official date range. It reads credentials from `.env`.
"""

from __future__ import annotations

import os
import sys
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
import datetime
import json

from dotenv import load_dotenv

load_dotenv()


def clean(v: str | None) -> str:
    if v is None:
        return ""
    v = v.strip()
    if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
        v = v[1:-1]
    return v.strip()


def local(tag: str) -> str:
    return tag.split('}')[-1]


def find_wsdl_input_elements(wsdl_bytes: bytes, op_name: str) -> list[str]:
    XSD_NS = 'http://www.w3.org/2001/XMLSchema'
    try:
        r = ET.fromstring(wsdl_bytes)
    except Exception:
        return []
    el = r.find(f".//{{{XSD_NS}}}element[@name='{op_name}']")
    if el is None:
        return []
    seq = el.find(f".//{{{XSD_NS}}}sequence")
    if seq is None:
        return []
    names: list[str] = []
    for child in seq.findall(f"{{{XSD_NS}}}element"):
        n = child.attrib.get('name')
        if n:
            names.append(n)
    return names


def build_soap_payload(tns: str, soap_env: str, user: str, password: str, op_name: str, params: dict[str, str], wsdl_bytes: bytes) -> str:
    inputs = find_wsdl_input_elements(wsdl_bytes, op_name)
    parts: list[str] = []
    if not inputs:
        for k, v in params.items():
            parts.append(f"  <tns:{k}>{escape(v)}</tns:{k}>")
    else:
        for name in inputs:
            val = params.get(name)
            if val is None:
                lname = name.lower()
                if 'data' in lname:
                    end = datetime.date.today()
                    start = end - datetime.timedelta(days=7)
                    if 'inicio' in lname or 'inicial' in lname:
                        val = start.isoformat()
                    elif 'final' in lname or 'fim' in lname:
                        val = end.isoformat()
                    else:
                        val = start.isoformat()
                elif 'numero' in lname or 'processo' in lname:
                    val = params.get('numeroProcesso') or params.get('numero_processo') or ''
                else:
                    val = ''
            parts.append(f"  <tns:{name}>{escape(val)}</tns:{name}>")

    body_inner = '\n'.join(parts)
    payload = f'''<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="{soap_env}" xmlns:tns="{tns}">
  <soap:Header>
    <tns:UsuarioSoapHeader>
      <tns:Usuario>{escape(user)}</tns:Usuario>
      <tns:Senha>{escape(password)}</tns:Senha>
    </tns:UsuarioSoapHeader>
  </soap:Header>
  <soap:Body>
    <tns:{op_name}>
{body_inner}
    </tns:{op_name}>
  </soap:Body>
</soap:Envelope>'''
    return payload


def call_operation(endpoint: str, tns: str, soap_env: str, user: str, password: str, op_name: str, params: dict[str, str], wsdl_bytes: bytes) -> tuple[int, bytes]:
    payload = build_soap_payload(tns, soap_env, user, password, op_name, params, wsdl_bytes)
    headers = {
        'Content-Type': 'text/xml; charset=utf-8',
        'Content-Length': str(len(payload.encode('utf-8'))),
        'SOAPAction': f"{tns.rstrip('/')}/{op_name}" if tns else op_name,
    }
    req = urllib.request.Request(endpoint, data=payload.encode('utf-8'), headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return (r.status, r.read())
    except urllib.error.HTTPError as e:
        try:
            return (e.code, e.read())
        except Exception:
            return (e.code, b'')
    except Exception:
        return (0, b'')


def extract_providencias(body: bytes) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    try:
        root_resp = ET.fromstring(body)
    except Exception:
        return items

    for el in root_resp.iter():
        if local(el.tag).lower() == 'providencia':
            row: dict[str, str] = {}
            for c in el:
                row[local(c.tag)] = (c.text or '').strip()
            items.append(row)

    if items:
        return items

    processes = set()
    for el in root_resp.iter():
        if local(el.tag).lower() in ('numeroprocesso', 'numero_processo', 'numero') and el.text:
            processes.add(el.text.strip())
    for p in processes:
        items.append({'NumeroProcesso': p})
    return items


def print_providencia_summary(p: dict[str, str]) -> None:
    """Print a compact, user-friendly summary for one providencia."""
    print(f"- ID: {p.get('ID','')}")
    print(f"  Descrição: {p.get('Descrição','')}")
    print(f"  Prazo Oficial: {p.get('PrazoOficial','')}")
    print(f"  Prazo Gerencial: {p.get('PrazoGerencial','')}")
    print(f"  RPI: {p.get('RPI','')}")
    print(f"  Responsável: {p.get('Responsavel','')}")
    print()


def save_summary(processo: str, items: list[dict[str, str]]) -> str:
    """Save a small JSON summary for the given process and returned items.

    The summary contains the process number, count, first providencia and any
    date-like fields found in the first providencia.
    Returns the filename written.
    """
    first = items[0] if items else {}
    dates = {k: v for k, v in first.items() if 'data' in k.lower() or 'prazo' in k.lower()}
    summary = {
        'processo': processo,
        'found_count': len(items),
        'first_providencia': first,
        'dates': dates,
    }
    fname = f"apol_processo_{processo}.json"
    with open(fname, 'w', encoding='utf-8') as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    return fname


def main() -> int:
    wsdl = clean(os.getenv('APOL_WS_URL') or os.getenv('APOL_WSDL'))
    user = clean(os.getenv('APOL_WS_USER') or os.getenv('APOL_USER'))
    password = clean(os.getenv('APOL_WS_PASSWORD') or os.getenv('APOL_PASS') or os.getenv('APOL_WS_PWD'))
    test_processo = clean(os.getenv('APOL_TEST_NUMERO_PROCESSO') or '')

    if not wsdl:
        print('MISSING: APOL_WS_URL not set')
        return 2
    if not user:
        print('MISSING: APOL_WS_USER not set')
        return 2

    print('WSDL:', wsdl)
    print('User:', user)
    print('Password:', '(hidden)' if password else '(empty)')

    try:
        with urllib.request.urlopen(wsdl, timeout=30) as r:
            wsdl_bytes = r.read()
        print('WSDL fetched:', len(wsdl_bytes), 'bytes')
    except Exception as e:
        print('WSDL_FETCH_ERROR:', e)
        return 3

    target_ns = None
    endpoint = None
    WSDL_NS = 'http://schemas.xmlsoap.org/wsdl/'
    SOAP_NS = 'http://schemas.xmlsoap.org/wsdl/soap/'

    try:
        root = ET.fromstring(wsdl_bytes)
        if root.tag.endswith('definitions') or root.tag == f'{{{WSDL_NS}}}definitions':
            defs = root
        else:
            defs = root.find(f'.//{{{WSDL_NS}}}definitions') or root
        target_ns = defs.attrib.get('targetNamespace')
        print('targetNamespace:', target_ns)

        for service in defs.findall(f'.//{{{WSDL_NS}}}service'):
            for port in service.findall(f'{{{WSDL_NS}}}port'):
                address = port.find(f'{{{SOAP_NS}}}address')
                if address is not None and 'location' in address.attrib:
                    endpoint = address.attrib['location']
                    break
            if endpoint:
                break
        if not endpoint:
            endpoint = wsdl.split('?')[0]
        print('Endpoint:', endpoint)
    except Exception as e:
        print('WSDL_PARSE_ERROR:', e)
        endpoint = wsdl.split('?')[0]
        print('Falling back to endpoint:', endpoint)

    tns = target_ns or ''
    soap_env = 'http://schemas.xmlsoap.org/soap/envelope/'

    # initial probe by process (keeps previous behaviour)
    op = 'ObterProvidenciaPorProcesso'
    numero_processo = test_processo or '000000000'
    status, body = call_operation(endpoint, tns, soap_env, user, password, op, {'numeroProcesso': numero_processo}, wsdl_bytes)
    if status == 0:
        print('No HTTP response captured')
    else:
        print(f'Connection OK: HTTP {status} -> {endpoint}')
        try:
            items = extract_providencias(body)
            if not items:
                print('Connected, but no providências found for the probe.')
            else:
                print(f'Found {len(items)} providência(s). Showing first:')
                print_providencia_summary(items[0])
        except ET.ParseError:
            print('Connected, but response could not be parsed as XML')

    # Listing: by process(es) from env or by data range
    nums = clean(os.getenv('APOL_TEST_NUMERO_PROCESSO') or '')
    if nums:
        for n in [x.strip() for x in nums.split(',') if x.strip()]:
            print('\n=== Consulta por processo:', n)
            status, body = call_operation(endpoint, tns, soap_env, user, password, 'ObterProvidenciaPorProcesso', {'numeroProcesso': n}, wsdl_bytes)
            print('HTTP status:', status)
            items = extract_providencias(body)
            if not items:
                print('Nenhum registro encontrado para', n)
            else:
                print(f'Encontradas {len(items)} providência(s):')
                for it in items:
                    print_providencia_summary(it)
                try:
                    fname = save_summary(n, items)
                    print('Saved summary to', fname)
                except Exception as e:
                    print('Failed to save summary:', e)
    else:
        print('\n=== Consulta por data oficial (últimos 7 dias)')
        end = datetime.date.today()
        start = end - datetime.timedelta(days=7)
        params = {'dataInicial': start.isoformat(), 'dataFinal': end.isoformat()}
        status, body = call_operation(endpoint, tns, soap_env, user, password, 'ObterProvidenciaPorDataOficial', params, wsdl_bytes)
        print('HTTP status:', status)
        items = extract_providencias(body)
        if not items:
            print('Nenhum registro encontrado no período')
        else:
            print(f'Encontradas {len(items)} providência(s) no período:')
            for it in items:
                print_providencia_summary(it)
            try:
                fname = save_summary(f"period_{start.isoformat()}_{end.isoformat()}", items)
                print('Saved summary to', fname)
            except Exception as e:
                print('Failed to save summary:', e)

    return 0


if __name__ == '__main__':
    sys.exit(main())
