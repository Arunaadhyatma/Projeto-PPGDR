"""Espera pela leitura completa da consulta, sem repetir a pesquisa."""

import re
import time
import unicodedata

from bs4 import BeautifulSoup

from coleta.busca_lattes import localizar_resultados_busca, ResultadosIndisponiveisError
from parsers.paginacao_busca import extrair_paginacao_busca
from coleta.estado_pagina import observar_pagina, EstadoColetaError, StaleFileHandleError


class SemResultadosError(RuntimeError):
    """Consulta concluída com mensagem explícita de nenhum resultado."""


def normalizar_nome(texto):
    texto = unicodedata.normalize("NFD", texto.casefold())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def conferir_resultados_carregados(leitura, nome):
    """None significa carregamento incompleto ou leitura de outra consulta."""
    soup = BeautifulSoup(leitura["html"], "html.parser")
    campos = soup.select('input[name="parametrosBusca"]')
    if len(campos) != 1:
        return None
    consulta = campos[0].get("value", "").strip().strip("'\"").strip()
    if normalizar_nome(consulta) != normalizar_nome(nome):
        return None
    resumo = soup.select_one(".tit_form")
    lista = soup.select_one(".resultado > ol")
    if resumo is None or lista is None:
        return None
    if "stale file handle" in lista.get_text(" ", strip=True).casefold():
        erro = StaleFileHandleError('O Lattes retornou Stale file handle na página de resultados.')
        erro.diagnostico_interrupcao = {'consulta': nome, 'html': leitura['html'], 'origem': 'pagina_resultados'}
        raise erro
    texto = " ".join(resumo.get_text(" ", strip=True).split())
    if re.match(r"Nenhum resultado foi encontrado para:", texto, re.I):
        if lista.select("li") or leitura["resultados"]:
            return None
        return {"quantidade": 0, "pagina": None}
    intervalo = re.search(
        r"Resultados? de\s+([0-9]+)\s*-\s*([0-9]+)\s+dos?\s+([0-9]+)\s+encontrados", texto, re.I
    )
    if intervalo:
        inicio, fim, total = map(int, intervalo.groups())
        if not 1 <= inicio <= fim <= total:
            raise ValueError("O resumo da busca contém um intervalo inválido.")
        quantidade = fim - inicio + 1
    else:
        # Formato singular observado nas buscas com uma única correspondência.
        singular = re.search(r"Resultado de\s+1\s*-\s*1\s+de\s+1\s+encontrado", texto, re.I)
        if not singular:
            return None
        quantidade = 1
    if len(leitura["resultados"]) != quantidade or len(lista.select("li")) != quantidade:
        return None
    pagina = extrair_paginacao_busca(leitura["html"])["pagina_atual"]
    return {"quantidade": quantidade, "pagina": pagina}


def aguardar_resultados(nome, *, timeout=60, aba_busca=None):
    if not isinstance(nome, str) or not nome.strip():
        raise ValueError("Informe o nome pesquisado.")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("Informe um prazo positivo.")
    print("Aguardando os resultados da busca. Resolva eventual CAPTCHA manualmente no Brave.")
    limite = time.monotonic() + timeout
    ultimo_estado = None
    observar_em = 0
    while time.monotonic() < limite:
        try:
            leitura = localizar_resultados_busca()
        except ResultadosIndisponiveisError:
            if aba_busca is not None and time.monotonic() >= observar_em:
                observar_em = time.monotonic() + 2
                try:
                    atual = observar_pagina(aba_busca)
                except Exception:
                    atual = "transicao_de_aba"
                if atual != ultimo_estado:
                    mensagens = {
                        "formulario": "Formulário ainda aberto: aguardando a resposta do site, sem repetir uma pesquisa possivelmente recebida.",
                        "carregando": "Página carregando...",
                        "captcha": "Possível desafio CAPTCHA visível. Resolva-o manualmente no Brave; a observação continuará.",
                        "resumo": "Painel de resumo visível. Conferindo os resultados antes de avançar.",
                        "transicao_de_aba": "Aba em transição; conferindo a nova página de resultados.",
                    }
                    print(mensagens.get(atual, "Conferindo o estado atual da página..."))
                    ultimo_estado = atual
            time.sleep(0.3)
            continue
        estado = conferir_resultados_carregados(leitura, nome)
        if estado is not None:
            pagina = f", página {estado['pagina']}" if estado["pagina"] else ""
            print(f"Página de resultados carregada: {estado['quantidade']} candidatos{pagina}.")
            leitura["estado_resultados"] = estado
            return leitura
        time.sleep(0.3)
    detalhe = " O formulário continuou aberto após o acionamento." if ultimo_estado == "formulario" else ""
    raise EstadoColetaError("Os resultados da consulta não ficaram prontos no prazo." + detalhe + " Confira o Brave e eventual CAPTCHA. A pesquisa não foi repetida.")
