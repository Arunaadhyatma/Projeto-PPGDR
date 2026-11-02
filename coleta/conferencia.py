"""Confere os campos internos e a cobertura da evidência, sem alterar dados."""

import re
from datetime import datetime

from bs4 import BeautifulSoup

from tratamento import persistencia


ESQUEMAS = {
    "formacao": persistencia.CAMPOS_FORMACAO,
    "atuacao_profissional": persistencia.CAMPOS_ATUACAO,
    "atividades_profissionais": persistencia.CAMPOS_ATIVIDADES,
    "producoes_academicas": persistencia.CAMPOS_PRODUCOES,
    "citacoes": persistencia.CAMPOS_CITACOES,
    "orientacoes": persistencia.CAMPOS_ORIENTACOES,
    "premios_titulos": persistencia.CAMPOS_PREMIOS_TITULOS,
}
ENUMERACOES = {
    "tipo_formacao": {"Doutorado", "Mestrado", "Especialização", "Graduação", "Pós-doutorado",
                      "Curso Técnico/profissionalizante", "Ensino Médio", "Ensino Fundamental", "Aperfeiçoamento"},
    "tipo_producao": {"Artigo", "Livro", "Capítulo de livro"},
    "situacao": {"Concluída", "Em andamento", "Interrompida"},
    "papel": {"Orientador", "Coorientador", "Supervisor"},
}
OBRIGATORIOS_PREENCHIDOS = {
    "formacao": {"periodo_original", "tipo_formacao", "situacao", "ano_inicio"},
    "atuacao_profissional": {"periodo_original", "ano_inicio"},
    "atividades_profissionais": {"periodo_original", "ano_inicio", "tipo_atividade"},
    "producoes_academicas": {"tipo_producao", "texto_original"},
    "citacoes": {"fonte"},
    "orientacoes": {"situacao", "tipo_orientacao"},
    "premios_titulos": {"premio_titulo"},
}

def _pos_doutorado_sem_situacao(registro):
    """Ano isolado no pós-doutorado não informa término nem andamento."""
    periodo = registro.get('periodo_original')
    return (registro.get('tipo_formacao') == 'Pós-doutorado'
            and registro.get('situacao') is None
            and isinstance(periodo, str) and re.fullmatch(r'[0-9]{4}', periodo) is not None
            and type(registro.get('ano_inicio')) is int
            and registro['ano_inicio'] == int(periodo)
            and registro.get('ano_fim') is None and registro.get('ano_obtencao') is None)


def conferir_campos(curriculo, referencia):
    erros = []
    for secao, campos in ESQUEMAS.items():
        registros = curriculo.get(secao)
        if not isinstance(registros, list):
            continue
        for numero, registro in enumerate(registros, 1):
            if not isinstance(registro, dict):
                continue
            prefixo = f"{referencia}: {secao}, registro {numero}"
            permitidos = set(campos) - {"id_pesquisa", "data_coleta"}
            if set(registro) - permitidos:
                erros.append(f"{prefixo}: campos não previstos para a dimensão.")
            for campo in campos:
                if campo in ("id_pesquisa", "data_coleta"):
                    continue
                if campo not in registro:
                    # Pacotes anteriores à coleta explícita do ano de obtenção.
                    if campo != "ano_obtencao":
                        erros.append(f"{prefixo}: campo {campo} ausente.")
                    continue
                valor = registro[campo]
                if campo in OBRIGATORIOS_PREENCHIDOS[secao] and (
                        valor is None or isinstance(valor, str) and not valor.strip()):
                    if secao == 'formacao' and campo == 'situacao' and _pos_doutorado_sem_situacao(registro):
                        continue
                    erros.append(f"{prefixo}: {campo} obrigatório sem conteúdo reconhecido.")
                    continue
                if valor is None:
                    continue  # Ausência é legítima quando não declarada no HTML.
                numerico = campo.startswith(("ano", "mes_", "total_"))
                if numerico:
                    valido = isinstance(valor, int) and not isinstance(valor, bool)
                    if secao == "formacao" and campo == "ano_obtencao":
                        # É o valor declarado na fonte. Anomalias geram avisos;
                        # não se apagam valores nem se inferem anos substitutos.
                        valido = valido and valor >= 0
                    elif campo.startswith("ano"):
                        valido = valido and 1800 <= valor <= 2199
                    elif campo.startswith("mes_"):
                        valido = valido and 1 <= valor <= 12
                    else:
                        valido = valido and valor >= 0
                else:
                    valido = isinstance(valor, str)
                if not valido:
                    erros.append(f"{prefixo}: {campo} com tipo ou valor inválido.")
                    continue
                if campo in ENUMERACOES and valor not in ENUMERACOES[campo]:
                    erros.append(f"{prefixo}: categoria inválida em {campo}.")
                if campo == "data_referencia_fonte":
                    try:
                        if not re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", valor):
                            raise ValueError
                        datetime.strptime(valor, "%d/%m/%Y")
                    except ValueError:
                        erros.append(f"{prefixo}: data da fonte inválida.")
            inicio, fim = registro.get("ano_inicio"), registro.get("ano_fim")
            if (type(inicio) is int and type(fim) is int and inicio > fim):
                erros.append(f"{prefixo}: término anterior ao início.")
            if inicio == fim and type(inicio) is int:
                mi, mf = registro.get("mes_inicio"), registro.get("mes_fim")
                if type(mi) is int and type(mf) is int and mi > mf:
                    erros.append(f"{prefixo}: mês de término anterior ao início.")
    return erros


def conferir_anomalias_fonte(curriculo, referencia):
    """Avisos sobre a fonte, distintos de erros de fidelidade da extração."""
    avisos = []
    if not isinstance(curriculo, dict) or not isinstance(curriculo.get("formacao"), list):
        return avisos
    for numero, formacao in enumerate(curriculo["formacao"], 1):
        if not isinstance(formacao, dict):
            continue
        if _pos_doutorado_sem_situacao(formacao):
            avisos.append(f'{referencia}: formacao, registro {numero}: pós-doutorado com '
                          f'ano isolado ({formacao["periodo_original"]}), sem situação explícita. '
                          'Situação preservada como nula, sem inferir conclusão ou andamento.')
        ano = formacao.get("ano_obtencao")
        if type(ano) is int and not 1800 <= ano <= 2199:
            avisos.append(f"{referencia}: formacao, registro {numero}: Ano de Obtenção "
                          f"declarado na fonte: {ano}, fora do intervalo 1800–2199. "
                          "Valor preservado sem correção; não determina o ano de egresso nem o período.")
    evidencia = curriculo.get("evidencia_populacao")
    from coleta.populacao import validar_populacao, ForaDaPopulacaoError, nivel_do_curriculo
    nivel_curriculo = nivel_do_curriculo(curriculo)
    try:
        evidencia_atual = validar_populacao(curriculo, nivel_curriculo)
    except ForaDaPopulacaoError:
        evidencia_atual = {}
    if evidencia_atual.get('situacao_lattes') == 'Em andamento':
        data = curriculo.get('ultima_atualizacao_lattes') or 'não informada na fonte'
        numero = evidencia_atual['formacao_numero']
        avisos.append(f'{referencia}: formacao, registro {numero}: {nivel_curriculo.lower()} declarado em andamento '
                      f'no Lattes; última atualização: {data}. Situação preservada, '
                      'sem inferir conclusão pelo ano de egresso ou pelo ano de obtenção.')
    if isinstance(evidencia, dict) and evidencia.get("fonte_curso") == "resumo_curriculo":
        situacao = 'em andamento' if evidencia.get('situacao_lattes') == 'Em andamento' else 'concluído'
        avisos.append(f"{referencia}: curso confirmado no resumo para a formação "
                      f"{evidencia.get('formacao_numero')}; a seção acadêmica declara mestrado {situacao} "
                      "na FURB sem nome de curso. Campos originais preservados, com origem da confirmação registrada.")
    premios = curriculo.get("premios_titulos", [])
    if isinstance(premios, list):
        for numero, premio in enumerate(premios, 1):
            if (isinstance(premio, dict) and premio.get("instituicao_concedente") is None
                    and isinstance(premio.get("premio_titulo"), str) and "," in premio["premio_titulo"]):
                avisos.append(f"{referencia}: premios_titulos, registro {numero}: descrição "
                              "preservada integralmente; instituição concedente não identificada "
                              "com segurança no HTML e não inferida.")
    return avisos


def conferir_evidencia(curriculo, referencia):
    html = curriculo.get("html_validacao")
    if not isinstance(html, str) or not html.strip():
        return []  # A validação básica já reporta esta ausência.
    soup = BeautifulSoup(html, "html.parser")
    # Fixtures/documentos sem seções não fornecem base para reextração.
    if not soup.select('a[name="FormacaoAcademicaTitulacao"], a[name="Orientacoes"], '
                       'a[name="AtuacaoProfissional"], a[name="ProducoesCientificas"]'):
        return []
    from coleta.navegador_lattes import processar_html_curriculo, extrair_id_lattes_html
    erros = []
    texto = soup.get_text(" ", strip=True)
    try:
        identidade = extrair_id_lattes_html(html, texto)
        if identidade != curriculo.get("id_lattes"):
            erros.append(f"{referencia}: identidade do HTML difere dos dados.")
    except RuntimeError:
        erros.append(f"{referencia}: identidade não confirmada pelo HTML.")
    try:
        reextraido = processar_html_curriculo(html, texto)
    except Exception:
        return erros + [f"{referencia}: não foi possível conferir a extração com o HTML."]
    for campo, valor in reextraido.items():
        if curriculo.get(campo) != valor:
            erros.append(f"{referencia}: {campo} diverge da reextração do HTML; reprocesse o pacote.")

    # Conta registros visíveis sem usar as funções de extração.
    contagens = {campo: 0 for campo in ESQUEMAS}
    secoes_reconhecidas = {"FormacaoAcademicaTitulacao", "FormacaoAcademicaPosDoutorado",
                          "Orientacoes", "AtuacaoProfissional", "ProducoesCientificas", "PremiosTitulos"}
    for ancora in soup.find_all("a", attrs={"name": True}):
        nome = ancora["name"]
        if nome not in secoes_reconhecidas:
            continue
        container = ancora.find_next("div", class_="data-cell")
        if container is None:
            continue
        if nome == "Orientacoes":
            spans = container.select("span.transform")
            contagens["orientacoes"] += len(spans)
            registros = curriculo.get("orientacoes", [])
            if not isinstance(registros, list):
                continue
            for numero, (span, registro) in enumerate(zip(spans, registros), 1):
                if not isinstance(registro, dict):
                    continue
                # Sinaliza instituição explícita perdida, inclusive em formato
                # novo que o parser ainda não reconheça. Não infere pelo título.
                bruto = " ".join(span.get_text(" ", strip=True).split())
                cabecalho = re.search(r"\b(?:19|20)\d{2}\.\s*(?:\d+\s*f\.\s*)?"
                                     r"(?:Orientação de outra natureza|Monografia|Iniciação Científica)"
                                     r"\.?\s*-\s*([^,.]+)", bruto, re.I)
                if cabecalho and cabecalho[1].strip() and not registro.get("instituicao"):
                    erros.append(f"{referencia}: orientacoes, registro {numero}: instituição explícita não coletada.")
                curso_explicito = re.search(
                    r"\b(?:19|20)\d{2}\.\s*(?:\d+\s*f\.\s*)?"
                    r"Orientação de outra natureza\.?\s*\(\S.*\)\s*-\s*\S", bruto, re.I)
                if curso_explicito and not registro.get("curso"):
                    erros.append(f"{referencia}: orientacoes, registro {numero}: curso explícito não coletado.")
        elif nome in ("FormacaoAcademicaTitulacao", "FormacaoAcademicaPosDoutorado", "PremiosTitulos"):
            blocos = container.find_all("div", recursive=False)
            campo = "premios_titulos" if nome == "PremiosTitulos" else "formacao"
            contagens[campo] += sum(
                bool(re.match(r"^(?:18|19|20|21)\d{2}\b", bloco.get_text(" ", strip=True)))
                for bloco in blocos if "layout-cell-3" in bloco.get("class", [])
            )
        elif nome == "AtuacaoProfissional":
            secao = None
            for bloco in container.find_all("div", recursive=False):
                classes = bloco.get("class", [])
                bruto = bloco.get_text(" ", strip=True)
                if "inst_back" in classes:
                    secao = None
                elif "subtit-1" in classes:
                    secao = {"Vínculo institucional": "atuacao_profissional",
                             "Atividades": "atividades_profissionais"}.get(bruto)
                elif secao and "layout-cell-3" in classes and re.match(
                        r"^(?:\d{1,2}/)?\d{4}\s*-\s*(?:Atual|(?:\d{1,2}/)?\d{4})$", bruto, re.I):
                    contagens[secao] += 1
        elif nome == "ProducoesCientificas":
            from parsers.producoes_academicas import SUBCATEGORIAS
            categoria = None
            for elemento in container.find_all(["div", "span"]):
                classes = elemento.get("class", [])
                if "cita-artigos" in classes:
                    categoria = elemento.get_text(" ", strip=True)
                elif elemento.name == "span" and "transform" in classes and categoria in SUBCATEGORIAS:
                    contagens["producoes_academicas"] += 1
    # A âncora de citações fica dentro de seu próprio data-cell.
    ancora_citacoes = soup.find("a", attrs={"name": "Citacoes"})
    if ancora_citacoes:
        container = ancora_citacoes.find_parent("div", class_="data-cell")
        if container:
            contagens["citacoes"] = sum(bool(x.select_one(".web_s")) for x in container.select(".science_cont"))
    for campo, quantidade in contagens.items():
        registros = curriculo.get(campo)
        if isinstance(registros, list) and len(registros) != quantidade:
            erros.append(f"{referencia}: contagem de {campo} não corresponde ao HTML ({quantidade}).")
    return erros


def conferir_evidencias_revisao(conteudo, *, conferir_elegibilidade=True):
    """Confere excluídos sem autorizar sua persistência ou modificar o pacote."""
    contexto = conteudo.get("contexto_lote")
    if not isinstance(contexto, dict) or not isinstance(contexto.get("selecionados"), list):
        return []  # A validação do contexto é feita por conferir_conteudo.
    from coleta.navegador_lattes import processar_html_curriculo, extrair_id_lattes_html
    from coleta.populacao import validar_populacao, ForaDaPopulacaoError
    vistos = {item["dados"].get("id_lattes") for item in conteudo.get("curriculos", [])
              if isinstance(item, dict) and isinstance(item.get("dados"), dict)
              and isinstance(item["dados"].get("id_lattes"), str)}
    erros = []
    for numero, selecionado in enumerate(contexto["selecionados"], 1):
        if not isinstance(selecionado, dict) or "evidencia_revisao" not in selecionado:
            continue
        prefixo = f"Evidência excluída {numero}"
        evidencia = selecionado["evidencia_revisao"]
        if (not isinstance(evidencia, dict) or not isinstance(evidencia.get("dados"), dict)
                or not isinstance(evidencia.get("html"), str) or not evidencia["html"].strip()
                or not isinstance(evidencia.get("motivo"), str) or not evidencia["motivo"].strip()):
            erros.append(f"{prefixo}: dados, HTML ou motivo inválidos.")
            continue
        if selecionado.get("estado") != "formacao_nao_confirmada" or "referencia" in selecionado:
            erros.append(f"{prefixo}: estado ou referência incompatível com a exclusão.")
        dados, html = evidencia["dados"], evidencia["html"]
        origem = dados.get("origem_fila")
        if (not isinstance(selecionado.get("id_fila"), str) or not selecionado["id_fila"].strip()
                or selecionado.get("nivel_formacao") not in ("Mestrado", "Doutorado")
                or type(selecionado.get("ano_defesa_informado")) is not int
                or not isinstance(origem, dict) or any(
                origem.get(campo) != selecionado.get(campo)
                for campo in ("id_fila", "nivel_formacao", "ano_defesa_informado"))):
            erros.append(f"{prefixo}: origem não corresponde ao contexto da fila.")
        try:
            texto = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
            identidade = extrair_id_lattes_html(html, texto)
            if identidade != dados.get("id_lattes"):
                erros.append(f"{prefixo}: identidade do HTML difere dos dados.")
            if identidade in vistos:
                erros.append(f"{prefixo}: ID Lattes repetido entre currículos e evidências.")
            vistos.add(identidade)
            if not conferir_elegibilidade:
                continue
            reextraido = {"id_lattes": identidade, **processar_html_curriculo(html, texto)}
        except Exception:
            erros.append(f"{prefixo}: não foi possível conferir a identidade ou reextrair o HTML.")
            continue
        try:
            nivel_fila = selecionado.get("nivel_formacao")
            validar_populacao(reextraido, nivel_fila if nivel_fila in ("Mestrado", "Doutorado") else "Mestrado")
        except ForaDaPopulacaoError:
            pass
        else:
            erros.append(f"{prefixo}: formação elegível com o extrator atual; reprocesse o pacote antes da aprovação.")
    return erros


def conferir_conteudo(conteudo):
    """Refaz a validação no salvamento, inclusive para pacotes antigos."""
    from coleta.validacoes_locais import CAMPOS_LISTAS, validar_curriculo
    erros = []
    itens = conteudo.get("curriculos")
    if not isinstance(itens, list):
        return ["O pacote não contém um lote válido."]
    if not itens:
        erros.append("O pacote não contém currículos aprováveis; salvamento bloqueado.")
    vistos = set()
    referencias = set()
    for numero, item in enumerate(itens, 1):
        referencia = f"curriculo_{numero:03d}"
        if not isinstance(item, dict) or not isinstance(item.get("dados"), dict):
            erros.append(f"{referencia}: dados inválidos.")
            continue
        if item.get("referencia") != referencia:
            erros.append(f"{referencia}: referência inválida.")
        referencias.add(referencia)
        dados = item["dados"]
        from coleta.populacao import validar_populacao, ForaDaPopulacaoError, nivel_do_curriculo
        nivel_item = nivel_do_curriculo(dados)
        try:
            evidencia = validar_populacao(dados, nivel_item)
            if ((evidencia.get("fonte_curso") == "resumo_curriculo"
                    or evidencia.get('situacao_lattes') == 'Em andamento')
                    and dados.get("evidencia_populacao") != evidencia):
                erros.append(f"{referencia}: origem da confirmação pelo resumo ou situação declarada ausente ou divergente; reprocesse o pacote.")
        except ForaDaPopulacaoError:
            erros.append(f"{referencia}: não confirmado {nivel_item.lower()} concluído ou em andamento em Desenvolvimento Regional na FURB.")
        erros.extend(validar_curriculo({**dados, "html_validacao": item.get("html")}, referencia))
        identidade = dados.get("id_lattes")
        if isinstance(identidade, str):
            if identidade in vistos:
                erros.append(f"{referencia}: ID Lattes repetido no lote.")
            vistos.add(identidade)
        contagens = item.get("contagens")
        if not isinstance(contagens, dict):
            erros.append(f"{referencia}: contagens ausentes.")
        else:
            for campo in CAMPOS_LISTAS:
                esperado = len(dados[campo]) if isinstance(dados.get(campo), list) else None
                if type(contagens.get(campo)) is not int or contagens[campo] != esperado:
                    erros.append(f"{referencia}: contagem inválida em {campo}.")
    contexto = conteudo.get("contexto_lote")
    if contexto is not None:
        selecionados = contexto.get("selecionados") if isinstance(contexto, dict) else None
        if not isinstance(selecionados, list) or any(not isinstance(x, dict) for x in selecionados):
            return erros + ["Contexto do lote inválido."]
        ids_fila = [x.get("id_fila") for x in selecionados]
        if (any(not isinstance(x, str) or not x.strip() for x in ids_fila)
                or len(ids_fila) != len(set(ids_fila))):
            erros.append("Identificadores da fila ausentes ou repetidos no contexto.")
        extraidos = [x for x in selecionados if x.get("estado") == "extraido"]
        refs = [x.get("referencia") for x in extraidos]
        if (len(refs) != len(set(refs)) or set(refs) != referencias
                or type(contexto.get("total_extraido")) is not int
                or contexto["total_extraido"] != len(itens)
                or type(contexto.get("total_planejado")) is not int
                or contexto["total_planejado"] != len(selecionados)
                or contexto.get("completo") is not (len(extraidos) == len(selecionados))):
            erros.append("Contagens e referências do contexto do lote são inconsistentes.")
        por_ref = {x.get("referencia"): x for x in extraidos}
        for item in itens:
            if not isinstance(item, dict) or not isinstance(item.get("dados"), dict):
                continue
            origem = item["dados"].get("origem_fila")
            selecionado = por_ref.get(item.get("referencia"))
            if not isinstance(origem, dict) or selecionado is None or any(
                origem.get(campo) != selecionado.get(campo)
                for campo in ("id_fila", "nivel_formacao", "ano_defesa_informado")
            ):
                erros.append("Origem de currículo não corresponde ao contexto da fila.")
    erros.extend(conferir_evidencias_revisao(conteudo))
    from coleta.verificacao_candidatos import conferir_verificacao
    for item in itens:
        dados = item.get('dados') if isinstance(item, dict) else None
        if isinstance(dados, dict) and 'verificacao_selecao' in dados:
            origem_selecao = next((x for x in contexto.get('selecionados', [])
                if isinstance(x, dict) and x.get('referencia') == item.get('referencia')), None) if isinstance(contexto, dict) else None
            consulta = origem_selecao.get('nome_busca') if origem_selecao else None
            erros.extend(conferir_verificacao(dados['verificacao_selecao'], id_selecionado=dados.get('id_lattes'), consulta=consulta))
    if isinstance(contexto, dict) and isinstance(contexto.get('selecionados'), list):
        for selecionado in contexto['selecionados']:
            if isinstance(selecionado, dict) and 'verificacao_selecao' in selecionado:
                erros.extend(conferir_verificacao(selecionado['verificacao_selecao'], consulta=selecionado.get('nome_busca')))
    return erros
