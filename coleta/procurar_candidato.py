"""Confere todas as páginas e permite verificar os currículos por formação."""
from copy import deepcopy
from difflib import SequenceMatcher
import re
import time

from coleta.busca_lattes import ResultadosMudaramError, ler_resultados_busca
from coleta.espera_resultados import conferir_resultados_carregados, normalizar_nome
from coleta.estado_pagina import EstadoColetaError
from coleta.populacao import INSTITUICOES
from parsers.mencoes_mestrado import extrair_mencoes_mestrado, prioridade_formacao, menciona_mestrado_em_andamento
from parsers.paginacao_busca import extrair_paginacao_busca


class SemCorrespondenciaError(RuntimeError):
    """Busca sem candidatos; não prova ausência de Lattes."""


def descricao_compativel(candidato, nome):
    # O nome da fila é uma referência de busca, não um filtro de formação.
    texto = candidato.get('descricao', '')
    return (bool(extrair_mencoes_mestrado(texto, INSTITUICOES))
            or menciona_mestrado_em_andamento(texto, INSTITUICOES))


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


RELEITURAS = 3  # tentativas de conferir o mesmo candidato quando a página ainda se completava
INTERVALO_RELEITURA = 2  # segundos entre leituras


def _reler_pagina(leitura, candidato, pagina, nome, total):
    """Relê a página atual após uma divergência e localiza o mesmo candidato.

    Só aceita a nova leitura se for a mesma consulta, página e total, e se o
    candidato (nome e ação de detalhe) continuar único. Nada é clicado aqui.
    """
    time.sleep(INTERVALO_RELEITURA)
    nova = ler_resultados_busca(leitura['aba'])
    atual = {**leitura, 'aba': nova['aba'], 'html': nova['html'], 'resultados': nova['resultados']}
    paginacao = extrair_paginacao_busca(atual['html'])
    if (conferir_resultados_carregados(atual, nome) is None or paginacao['pagina_atual'] != pagina
            or (paginacao['total_resultados'] or 1) != total):
        raise EstadoColetaError('Os resultados mudaram antes da conferência do currículo.')
    iguais = [x for x in atual['resultados']
              if x['nome'] == candidato['nome'] and x['acao_detalhe'] == candidato['acao_detalhe']]
    if len(iguais) != 1:
        raise EstadoColetaError('Os resultados mudaram antes da conferência do currículo.')
    if iguais[0] != candidato:
        print('A página completou a descrição do resultado; seguindo com a leitura atual.')
    return atual, deepcopy(iguais[0])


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


def procurar_candidato(leitura, nome, *, navegar, selecionar, egresso=None, conferir_previa=None,
                       conferir_curriculo=None, verificacao_anterior=None):
    anteriores=[]
    if verificacao_anterior is not None:
        from coleta.verificacao_candidatos import reprocessar_verificacao, conferir_verificacao
        verificacao_anterior=reprocessar_verificacao(verificacao_anterior)
        if conferir_verificacao(verificacao_anterior,consulta=nome):
            raise EstadoColetaError('A evidência anterior não corresponde à consulta; retomada interrompida.')
        if (egresso is None or verificacao_anterior.get('nivel_formacao','Mestrado')!=egresso['nivel_formacao']):
            raise EstadoColetaError('O nível da evidência anterior difere da fila.')
        anteriores=verificacao_anterior['candidatos']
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
            if anteriores and verificacao_anterior['total_resultados'] != total:
                anteriores=[]
                print('O total da consulta mudou; as inspeções serão refeitas com os resultados atuais.')
            quantidade = next((x["quantidade"] for x in p["paginas"]), estado["quantidade"])
        if total_atual != total:
            raise EstadoColetaError("O total de resultados mudou durante a busca. Confira antes de repetir.")
        final = (total + quantidade - 1) // quantidade
        print(f"Conferindo descrições: página {pagina}/{final}, {len(leitura['resultados'])} candidatos.")
        for candidato in leitura["resultados"]:
            item = (pagina, deepcopy(candidato))
            candidatos.append(item)
            compativel = descricao_compativel(candidato, nome)
            anterior=next((x for x in anteriores if x['pagina']==pagina and x['candidato']==candidato),None)
            if anterior is not None:
                compativel=anterior['elegivel']
            if anterior is None and not compativel and conferir_previa is not None:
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
    if conferir_curriculo is not None:
        from coleta.verificacao_candidatos import registrar_candidato, concluir_relatorio, SelecaoPendenteError, descrever_resultado_formacao
        if egresso is None:
            raise ValueError('A seleção por formação exige os critérios da fila.')
        # As menções só priorizam a inspeção. Todos os demais currículos também
        # são conferidos, pois ausência de menção não comprova ausência do mestrado.
        candidatos.sort(key=lambda item: (item in positivos,
            prioridade_formacao(item[1].get('descricao', '')),
            _proximidade_nome(item[1].get('nome'), nome)), reverse=True)
        relatorio = {'versao': 1, 'consulta': nome, 'total_resultados': total,
                     'nivel_formacao': egresso['nivel_formacao'],
                     'busca_completa': False, 'estado': 'incompleto', 'candidatos': []}
        cache = {}
        reutilizados=0
        try:
            for alvo, candidato in candidatos:
                anterior=next((x for x in anteriores if x['pagina']==alvo and x['candidato']==candidato),None)
                if anterior is not None:
                    # Preserva o snapshot anterior somente para o mesmo resultado atual.
                    relatorio['candidatos'].append(deepcopy(anterior))
                    cache[anterior['dados']['id_lattes']]={**deepcopy(anterior['dados']),'html_validacao':anterior['html']}
                    reutilizados+=1
                    print(f"Inspeção anterior preservada: {candidato['nome']}.")
                    continue
                leitura = _ir(leitura, alvo, navegar)
                if (conferir_resultados_carregados(leitura, nome) is None
                        or candidato not in leitura['resultados']
                        or (extrair_paginacao_busca(leitura['html'])['total_resultados'] or 1) != total):
                    raise EstadoColetaError('Os resultados mudaram antes da conferência do currículo.')
                print(f"Conferindo formação no currículo completo de {candidato['nome']}...")
                for tentativa in range(1, RELEITURAS + 1):
                    try:
                        curriculo = conferir_curriculo(leitura, deepcopy(candidato))
                        break
                    except ResultadosMudaramError:
                        if tentativa == RELEITURAS:
                            raise
                        print('A página ainda diferia da leitura; relendo antes de abrir o currículo.')
                        leitura, candidato = _reler_pagina(leitura, candidato, alvo, nome, total)
                registro = registrar_candidato(candidato, alvo, curriculo, nivel=egresso['nivel_formacao'])
                relatorio['candidatos'].append(registro)
                cache[curriculo['id_lattes']] = curriculo
                print(descrever_resultado_formacao(registro, egresso['nivel_formacao']))
            positivos_confirmados = concluir_relatorio(relatorio)
        except (Exception, KeyboardInterrupt) as erro:
            extraido = getattr(erro, 'curriculo_extraido', None)
            if isinstance(extraido, dict):
                relatorio['candidatos'].append(registrar_candidato(candidato, alvo, extraido, nivel=egresso['nivel_formacao']))
            erro.verificacao_selecao = deepcopy(relatorio)
            raise
        if reutilizados:print(f'{reutilizados} inspeções anteriores reaproveitadas; todas as páginas atuais foram conferidas.')
        if len(positivos_confirmados) != 1:
            raise SelecaoPendenteError(relatorio)
        registro = positivos_confirmados[0]
        escolhido = registro['candidato']
        decisao = {'estado': 'automatico',
                   'motivo': ('Único currículo com mestrado concluído em Desenvolvimento Regional na FURB após conferir todos os resultados.'
                              if egresso['nivel_formacao'] == 'Mestrado' else
                              f"Único currículo com {egresso['nivel_formacao'].lower()} em Desenvolvimento Regional na FURB após conferir todos os resultados."),
                   'candidato': deepcopy(escolhido), 'criterios': {
                       'nome': nome, 'nivel_formacao': egresso['nivel_formacao'],
                       'curso': 'Desenvolvimento Regional', 'instituicao': 'FURB',
                       'ano_conclusao': egresso['ano_defesa_informado']}}
        return {**leitura, 'selecao_automatica': decisao,
                '_curriculo_verificado': {**cache[registro['dados']['id_lattes']],
                                          'verificacao_selecao': relatorio}}, deepcopy(escolhido)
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
