"""Leitura de abas existentes, sem inicializar todas as páginas com Playwright."""

import json
import time
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

from websocket import create_connection

ENDPOINT = "http://127.0.0.1:9222"
TIMEOUT_ABA = 10


def listar_abas_curriculos() -> list[dict]:
    try:
        with build_opener(ProxyHandler({})).open(
            ENDPOINT + "/json/list", timeout=5
        ) as resposta:
            abas = json.load(resposta)
        if not isinstance(abas, list):
            raise ValueError("Resposta inválida")
    except (OSError, ValueError) as erro:
        raise RuntimeError("Não foi possível consultar o Brave na porta 9222. Inicie-o com --remote-debugging-port=9222.") from erro

    resultado = []
    for aba in abas:
        url = urlsplit(aba.get("url", ""))
        if (aba.get("type") == "page"
                and url.hostname in {"buscatextual.cnpq.br", "lattes.cnpq.br"}
                and url.scheme in {"http", "https"}):
            if url.hostname == "buscatextual.cnpq.br" and url.path != "/buscatextual/visualizacv.do":
                continue
            resultado.append(aba)
    return resultado


def ler_html_aba(aba: dict, timeout: float = TIMEOUT_ABA) -> str:
    endereco = aba.get("webSocketDebuggerUrl", "")
    url = urlsplit(endereco)
    if (url.scheme != "ws" or url.hostname not in {"localhost", "127.0.0.1", "::1"}
            or url.port != 9222):
        raise RuntimeError("A aba não oferece um WebSocket CDP local válido.")

    limite = time.monotonic() + timeout
    conexao = create_connection(endereco, timeout=timeout, suppress_origin=True, http_no_proxy=["localhost", "127.0.0.1", "::1"],)
    contador = 0

    def comando(metodo, parametros):
        nonlocal contador
        contador += 1
        restante = limite - time.monotonic()
        if restante <= 0:
            raise TimeoutError("Tempo de leitura da aba esgotado.")
        conexao.settimeout(restante)
        conexao.send(json.dumps({"id": contador, "method": metodo, "params": parametros}))
        while True:
            restante = limite - time.monotonic()
            if restante <= 0:
                raise TimeoutError("Tempo de leitura da aba esgotado.")
            conexao.settimeout(restante)
            mensagem = json.loads(conexao.recv())
            if mensagem.get("id") != contador:
                continue
            if "error" in mensagem:
                raise RuntimeError(f"Falha na leitura CDP ({metodo}).")
            return mensagem["result"]

    try:
        documento = comando("DOM.getDocument", {"depth": 0})
        return comando("DOM.getOuterHTML", {"nodeId": documento["root"]["nodeId"]})["outerHTML"]
    finally:
        conexao.close(timeout=0)
