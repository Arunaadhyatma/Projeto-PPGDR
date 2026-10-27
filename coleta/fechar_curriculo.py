"""Fecha somente a nova aba do currículo após a extração em memória."""

import json
import re
import time
from urllib.parse import quote, urlsplit
from urllib.request import ProxyHandler, build_opener

from coleta.cdp_lattes import ENDPOINT


def listar_abas():
    with build_opener(ProxyHandler({})).open(ENDPOINT + "/json/list", timeout=5) as resposta:
        abas = json.load(resposta)
    if not isinstance(abas, list):
        raise RuntimeError("Resposta inválida do navegador.")
    return abas


def fechar_aba_extraida(aba, ids_anteriores, curriculo, *, timeout=5):
    identificador = aba.get("id")
    if not isinstance(ids_anteriores, set) or not isinstance(identificador, str) or not identificador:
        raise ValueError("Não foi possível conferir a origem da aba.")
    if identificador in ids_anteriores:
        raise ValueError("A aba já existia antes desta busca; fechamento bloqueado.")
    if (not isinstance(curriculo, dict) or not curriculo.get("html_validacao")
            or not re.fullmatch(r"[0-9]{16}", str(curriculo.get("id_lattes", "")))):
        raise ValueError("A extração e seu HTML precisam estar preservados antes do fechamento.")
    if isinstance(timeout, bool) or not isinstance(timeout,(int,float)) or timeout <= 0:
        raise ValueError("Informe um prazo positivo.")
    url = urlsplit(aba.get("url", ""))
    if (aba.get("type") != "page" or url.scheme not in ("http", "https")
            or url.hostname not in ("lattes.cnpq.br", "buscatextual.cnpq.br")
            or (url.hostname == "buscatextual.cnpq.br" and url.path != "/buscatextual/visualizacv.do")):
        raise ValueError("A aba não corresponde a um currículo.")
    correspondentes = [a for a in listar_abas() if isinstance(a,dict) and a.get("id") == identificador]
    if not correspondentes:
        return  # A aba exata já foi fechada manualmente.
    if len(correspondentes) != 1 or any(correspondentes[0].get(k) != aba.get(k) for k in ("type","url")):
        raise RuntimeError("A aba mudou depois da extração; fechamento bloqueado.")
    # O endpoint recebe o identificador exato; não procura a última aba.
    try:
        with build_opener(ProxyHandler({})).open(
            ENDPOINT + "/json/close/" + quote(identificador, safe=""), timeout=timeout
        ) as resposta:
            resposta.read()
    except Exception:
        pass  # A resposta pode se perder. Confere o resultado sem repetir a ação.
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        if not any(isinstance(a,dict) and a.get("id") == identificador for a in listar_abas()):
            return
        time.sleep(0.2)
    raise RuntimeError("O fechamento da aba não foi confirmado.")
