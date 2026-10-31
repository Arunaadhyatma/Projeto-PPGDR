"""Confere descrições em todas as páginas; não abre nem aprova currículos."""
from copy import deepcopy
from difflib import SequenceMatcher
import re

from coleta.espera_resultados import conferir_resultados_carregados, normalizar_nome
from coleta.estado_pagina import EstadoColetaError
from coleta.populacao import instituicao_e_furb
from parsers.paginacao_busca import extrair_paginacao_busca


class SemCorrespondenciaError(RuntimeError):
    """Busca sem candidatos; não prova ausência de Lattes."""


def descricao_compativel(candidato, nome):
    # O nome da fila é uma referência de busca, não um filtro de formação.
    descricao = normalizar_nome(candidato.get("descricao", ""))
    match = re.search(r"\bmestrado em desenvolvimento regional pel[ao]\s+([^,]+),", descricao)
    return bool(match and instituicao_e_furb(match.group(1)))


def _proximidade_nome(nome_resultado, nome_busca):
    """Ordena sugestões; a pontuação não é prova de identidade nem corte."""
    def partes(nome):
        palavras = re.findall(r"[a-z0-9]+", normalizar_nome(nome or ""))
        return [p for p in palavras if p not in {"de", "da", "do", "das", "dos", "e"}]
    esperado, encontrado = partes(nome_busca), partes(nome_resultado)
    if not esperado or not encontrado:
        return 0.0
    caracteres = SequenceMatcher(None, " ".join(esperado), " ".join(encontrado), autojunk=False).ratio()
    componentes = 2 * len(set(esperado) & set(encontrado)) / (len(set(esperado)) + len(set(encontrado)))
    return (caracteres + componentes) / 2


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


def procurar_candidato(leitura, nome, *, navegar, selecionar, egresso=None, conferir_previa=None):
    leitura = {k:v for k,v in leitura.items() if k != "selecao_automatica"}
    leitura = _ir(leitura, 1, navegar)
    positivos, candidatos = [], []
    total, quantidade, pagina = None, None, 1
    while True:
        estado = conferir_resultados_carregados(leitura, nome)
        p = extrair_paginacao_busca(leitura["html"])
        atual = p["pagina_atual"]
        if atual is None and not p["paginas"]:
            atual = 1
        total_atual = p["total_resultados"]
        if total_atual is None and estado and estado["quantidade"] == 1 and not p["paginas"]:
            total_atual = 1  # Resumo singular explícito, já conferido.
        if estado is None or atual != pagina or not total_atual:
            raise EstadoColetaError("Não foi possível confirmar a página e a consulta durante a varredura.")
        if total is None:
            total = total_atual
            quantidade = next((x["quantidade"] for x in p["paginas"]), estado["quantidade"])
        if total_atual != total:
            raise EstadoColetaError("O total de resultados mudou durante a busca. Confira antes de repetir.")
        final = (total + quantidade - 1) // quantidade
        print(f"Conferindo descrições: página {pagina}/{final}, {len(leitura['resultados'])} candidatos.")
        for candidato in leitura["resultados"]:
            item = (pagina, deepcopy(candidato))
            candidatos.append(item)
            compativel = descricao_compativel(candidato, nome)
            if not compativel and conferir_previa is not None:
                print(f"Mestrado não explícito na descrição. Conferindo o pré-resumo de {candidato['nome']}...")
                compativel = conferir_previa(leitura, deepcopy(candidato))
                if type(compativel) is not bool:
                    raise EstadoColetaError("A conferência do pré-resumo não retornou um resultado válido.")
                print("Mestrado em Desenvolvimento Regional na FURB mencionado no pré-resumo."
                      if compativel else "Pré-resumo sem menção explícita à formação procurada.")
            if compativel:
                positivos.append(item)
        if pagina == final:
            break
        if pagina+1 not in {x["numero"] for x in p["paginas"]}:
            raise EstadoColetaError("A próxima página não está disponível; a busca não foi considerada completa.")
        pagina += 1
        leitura = navegar(leitura, pagina)
    # Não se declara unicidade antes de conferir as páginas restantes.
    if not candidatos:
        raise SemCorrespondenciaError("Todas as páginas conferidas; nenhum candidato disponível nesta consulta.")
    ordenar = lambda item: _proximidade_nome(item[1].get("nome"), nome)
    positivos.sort(key=ordenar, reverse=True)
    candidatos.sort(key=ordenar, reverse=True)
    if len(positivos) == 1:
        alvo, candidato = positivos[0]
        print("Um candidato menciona o mestrado em Desenvolvimento Regional na FURB. Conferindo no currículo completo.")
    elif len(candidatos) == 1:
        alvo, candidato = candidatos[0]
        print("Um candidato na consulta; a ausência no pré-resumo não descarta o mestrado. Confira o currículo completo.")
    else:
        opcoes = positivos or candidatos
        print("Candidatos ordenados pela proximidade do nome da fila; essa ordem não confirma identidade.")
        print("Mais de uma correspondência ou formação não explícita. Escolha o resumo para conferir.")
        apresentados = [{**c, "pagina_resultado": n} for n,c in opcoes]
        escolhido = selecionar({"resultados": apresentados}, nome)
        if escolhido is None:
            return leitura, None
        if escolhido not in apresentados:
            raise EstadoColetaError("Seleção não corresponde aos candidatos conferidos.")
        alvo, candidato = opcoes[apresentados.index(escolhido)]
    leitura = _ir(leitura, alvo, navegar)
    leitura = {k:v for k,v in leitura.items() if k != "selecao_automatica"}
    if (conferir_resultados_carregados(leitura, nome) is None or candidato not in leitura["resultados"]
            or (extrair_paginacao_busca(leitura["html"])["total_resultados"] or 1) != total):
        raise EstadoColetaError("Os resultados mudaram antes da escolha; candidato não aberto.")
    if (len(positivos) == 1 and egresso is not None
            and normalizar_nome(candidato.get("nome", "")) == normalizar_nome(nome)):
        leitura = {**leitura, "selecao_automatica": {
            "estado": "automatico", "motivo": "Correspondência única após conferir as páginas e os pré-resumos necessários.",
            "candidato": deepcopy(candidato), "criterios": {
                "nome": nome, "nivel_formacao": egresso["nivel_formacao"],
                "curso": "Desenvolvimento Regional", "instituicao": "FURB",
                "ano_conclusao": egresso["ano_defesa_informado"]}}}
    return leitura, deepcopy(candidato)
