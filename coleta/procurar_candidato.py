"""Confere descrições em todas as páginas; não abre nem aprova currículos."""
from copy import deepcopy
import re

from coleta.espera_resultados import conferir_resultados_carregados, normalizar_nome
from coleta.estado_pagina import EstadoColetaError
from coleta.selecao_resultado import INSTITUICOES_FURB
from parsers.paginacao_busca import extrair_paginacao_busca


class SemCorrespondenciaError(RuntimeError):
    """Busca concluída sem candidato com nome exato; não prova ausência de Lattes."""


def descricao_compativel(candidato, nome):
    if normalizar_nome(candidato.get("nome", "")) != normalizar_nome(nome):
        return False
    descricao = normalizar_nome(candidato.get("descricao", ""))
    match = re.search(r"\bmestrado em desenvolvimento regional pel[ao]\s+([^,]+),", descricao)
    return bool(match and match.group(1).strip() in INSTITUICOES_FURB)


def _ir(leitura, destino, navegar):
    visitadas = set()
    while True:
        p = extrair_paginacao_busca(leitura["html"])
        atual = p["pagina_atual"]
        if atual is None and not p["paginas"]:
            atual = 1
        if atual == destino:
            return leitura
        if atual in visitadas:
            raise EstadoColetaError("A paginação entrou em ciclo; candidato não selecionado.")
        visitadas.add(atual)
        disponiveis = [x["numero"] for x in p["paginas"] if x["numero"] != atual]
        if destino in disponiveis:
            proxima = destino
        else:
            sentido = [x for x in disponiveis if (x < atual if destino < atual else x > atual)]
            if not sentido:
                raise EstadoColetaError("O controle para retornar ao candidato não está disponível.")
            proxima = min(sentido, key=lambda x: abs(x-destino))
        leitura = navegar(leitura, proxima)


def procurar_candidato(leitura, nome, *, navegar, selecionar, egresso=None):
    leitura = _ir(leitura, 1, navegar)
    positivos, exatos = [], []
    total, quantidade, pagina = None, None, 1
    while True:
        estado = conferir_resultados_carregados(leitura, nome)
        p = extrair_paginacao_busca(leitura["html"])
        atual = p["pagina_atual"]
        if atual is None and not p["paginas"]:
            atual = 1
        if estado is None or atual != pagina or not p["total_resultados"]:
            raise EstadoColetaError("Não foi possível confirmar a página e a consulta durante a varredura.")
        if total is None:
            total = p["total_resultados"]
            quantidade = next((x["quantidade"] for x in p["paginas"]), estado["quantidade"])
        if p["total_resultados"] != total:
            raise EstadoColetaError("O total de resultados mudou durante a busca. Confira antes de repetir.")
        final = (total + quantidade - 1) // quantidade
        print(f"Conferindo descrições: página {pagina}/{final}, {len(leitura['resultados'])} candidatos.")
        for candidato in leitura["resultados"]:
            if normalizar_nome(candidato.get("nome", "")) != normalizar_nome(nome):
                continue
            item = (pagina, deepcopy(candidato))
            exatos.append(item)
            if descricao_compativel(candidato, nome):
                positivos.append(item)
        if pagina == final:
            break
        if pagina+1 not in {x["numero"] for x in p["paginas"]}:
            raise EstadoColetaError("A próxima página não está disponível; a busca não foi considerada completa.")
        pagina += 1
        leitura = navegar(leitura, pagina)
    # Não se declara unicidade antes de conferir as páginas restantes.
    if not exatos:
        raise SemCorrespondenciaError("Todas as páginas conferidas; nenhum candidato com nome exato encontrado.")
    if len(positivos) == 1:
        alvo, candidato = positivos[0]
        print("Correspondência única de nome, mestrado, Desenvolvimento Regional e FURB. Conferindo no currículo completo.")
    else:
        opcoes = positivos or exatos
        print("Mais de uma correspondência ou formação não explícita nas descrições. Escolha para conferir o currículo completo.")
        apresentados = [{**c, "pagina_resultado": n} for n,c in opcoes]
        escolhido = selecionar({"resultados": apresentados}, nome)
        if escolhido is None:
            return leitura, None
        if escolhido not in apresentados:
            raise EstadoColetaError("Seleção não corresponde aos candidatos conferidos.")
        alvo, candidato = opcoes[apresentados.index(escolhido)]
    leitura = _ir(leitura, alvo, navegar)
    if (conferir_resultados_carregados(leitura, nome) is None or candidato not in leitura["resultados"]
            or extrair_paginacao_busca(leitura["html"])["total_resultados"] != total):
        raise EstadoColetaError("Os resultados mudaram antes da escolha; candidato não aberto.")
    if len(positivos) == 1 and egresso is not None:
        leitura = {**leitura, "selecao_automatica": {
            "estado": "automatico", "motivo": "Correspondência única após conferir todas as páginas.",
            "candidato": deepcopy(candidato), "criterios": {
                "nome": nome, "nivel_formacao": egresso["nivel_formacao"],
                "curso": "Desenvolvimento Regional", "instituicao": "FURB",
                "ano_conclusao": egresso["ano_defesa_informado"]}}}
    return leitura, deepcopy(candidato)
