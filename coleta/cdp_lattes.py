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
        if not isinstance(aba, dict):
            continue
        url = urlsplit(aba.get("url", ""))
        if (aba.get("type") == "page"
                and url.hostname in {"buscatextual.cnpq.br", "lattes.cnpq.br"}
                and url.scheme in {"http", "https"}):
            if url.hostname == "buscatextual.cnpq.br" and url.path != "/buscatextual/visualizacv.do":
                continue
            resultado.append(aba)
    return resultado


def ler_html_aba(aba: dict, timeout: float = TIMEOUT_ABA, *, incluir_estado=False):
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("Informe um limite de tempo positivo.")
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
        if incluir_estado:
            # Uma única fotografia: estado, endereço e HTML do mesmo documento.
            resultado = comando("Runtime.evaluate", {
                "expression": "({estado: document.readyState, url: location.href, html: document.documentElement ? document.documentElement.outerHTML : ''})",
                "returnByValue": True,
            })
            if "exceptionDetails" in resultado:
                raise RuntimeError("Não foi possível ler o estado do documento.")
            valor = resultado.get("result", {}).get("value")
            if (not isinstance(valor, dict) or valor.get("estado") not in ("loading", "interactive", "complete")
                    or not isinstance(valor.get("url"), str) or not isinstance(valor.get("html"), str)):
                raise RuntimeError("Estado do documento inválido.")
            return valor
        documento = comando("DOM.getDocument", {"depth": 0})
        return comando("DOM.getOuterHTML", {"nodeId": documento["root"]["nodeId"]})["outerHTML"]
    finally:
        conexao.close(timeout=0)

class AcionamentoIncertoError(RuntimeError):
    """Um evento pode ter sido enviado; observar o resultado sem repetir."""


def executar_script_busca(aba: dict, script: str, timeout: float = TIMEOUT_ABA, *, clique_nativo=False):
    """Executa um script na aba de busca por uma conexão isolada."""

    pagina = urlsplit(aba.get("url", ""))

    if (
        aba.get("type") != "page"
        or pagina.scheme not in ("http", "https")
        or pagina.hostname != "buscatextual.cnpq.br"
        or pagina.path == "/buscatextual/visualizacv.do"
    ):
        raise ValueError("A aba informada não é uma candidata de busca.")

    endereco = aba.get("webSocketDebuggerUrl", "")
    url = urlsplit(endereco)

    if (
        url.scheme != "ws"
        or url.hostname not in ("localhost", "127.0.0.1", "::1")
        or url.port != 9222
    ):
        raise RuntimeError("WebSocket CDP local inválido.")

    if not isinstance(script, str) or not script.strip():
        raise ValueError("O script não pode estar vazio.")

    if timeout <= 0:
        raise ValueError("O limite de tempo deve ser positivo.")

    limite = time.monotonic() + timeout

    conexao = create_connection(
        endereco,
        timeout=timeout,
        suppress_origin=True,
        http_no_proxy=["localhost", "127.0.0.1", "::1"],
    )

    try:
        restante = limite - time.monotonic()

        if restante <= 0:
            raise TimeoutError("Tempo da operação esgotado.")

        conexao.settimeout(restante)

        conexao.send(json.dumps({
            "id": 1,
            "method": "Runtime.evaluate",
            "params": {
                "expression": script,
                "returnByValue": True,
                "userGesture": True,
                "timeout": restante * 1000,
            },
        }))

        while True:
            restante = limite - time.monotonic()

            if restante <= 0:
                raise TimeoutError("Tempo da operação esgotado.")

            conexao.settimeout(restante)
            mensagem = json.loads(conexao.recv())

            if mensagem.get("id") != 1:
                continue

            if "error" in mensagem:
                raise RuntimeError("Falha na operação CDP.")

            resultado = mensagem["result"]

            if "exceptionDetails" in resultado:
                detalhe = resultado["exceptionDetails"]
                excecao = detalhe.get("exception") if isinstance(detalhe, dict) else None
                motivo = ""
                if isinstance(excecao, dict) and isinstance(excecao.get("description"), str):
                    motivo = excecao["description"].strip().split("\n")[0]
                elif isinstance(detalhe, dict) and isinstance(detalhe.get("text"), str):
                    motivo = detalhe["text"].strip()
                if motivo:
                    raise RuntimeError(f"Falha ao executar a ação na página: {motivo[:200]}")
                raise RuntimeError("Falha ao executar a ação na página.")

            retorno = resultado["result"]

            if "value" not in retorno:
                raise RuntimeError(
                    "A ação não retornou um resultado verificável."
                )

            valor = retorno["value"]
            if not clique_nativo or not isinstance(valor, dict) or valor.get("pronto_para_clique") is not True:
                return valor
            import math
            x, y = valor.get("x"), valor.get("y")
            if any(isinstance(v, bool) or not isinstance(v, (int, float))
                   or not math.isfinite(v) or v < 0 for v in (x, y)):
                raise RuntimeError("Coordenadas do botão inválidas; nenhum clique efetuado.")
            # Usa eventos de entrada confiáveis do navegador. Um href javascript:
            # pode perder a ativação do usuário quando acionado por elemento.click().
            try:
                for identificador, tipo in ((2, "mousePressed"), (3, "mouseReleased")):
                    restante = limite - time.monotonic()
                    if restante <= 0:
                        raise TimeoutError
                    conexao.settimeout(restante)
                    conexao.send(json.dumps({"id": identificador, "method": "Input.dispatchMouseEvent",
                                            "params": {"type": tipo, "x": x, "y": y,
                                                       "button": "left", "clickCount": 1}}))
                    while True:
                        restante = limite - time.monotonic()
                        if restante <= 0:
                            raise TimeoutError
                        conexao.settimeout(restante)
                        evento = json.loads(conexao.recv())
                        if evento.get("id") != identificador:
                            continue
                        if "error" in evento:
                            raise RuntimeError("Falha no evento de entrada.")
                        break
            except Exception as erro:
                raise AcionamentoIncertoError("O clique pode ter ocorrido. Aguardar a aba sem repetir.") from erro
            confirmado = {"abertura_acionada": True}
            if valor.get("rastrear_clique") is True:
                confirmado["rastrear_clique"] = True
            return confirmado

    finally:
        conexao.close(timeout=0)
