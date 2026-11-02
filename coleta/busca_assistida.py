"""Busca assistida com pacote opcional; sem gravacao de CSVs."""

import argparse
from copy import deepcopy

from coleta.abas_lote import (
    capturar_ids_curriculos,
)
from coleta.busca_lattes import (
    localizar_aba_busca,
    preencher_nome_busca,
    definir_filtro_formacao,
    conferir_filtro_formacao,
    INSTITUICOES_FILTRO,
    acionar_busca,
    abrir_detalhes_candidato,
    aguardar_detalhes_candidato,
    aguardar_previa_candidato,
    acionar_abertura_curriculo,
)
from coleta.curriculo_lote import aguardar_curriculo_confirmado
from coleta.fechar_curriculo import fechar_aba_extraida
from coleta.selecao_resultado import (
    confirmar_candidato, confirmar_resumo_candidato,
    validar_formacao_automatica, DivergenciaFormacaoError,
)
from coleta.paginacao_busca import selecionar_com_paginacao
from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.organizacao_pacotes import caminhos_pacotes
from coleta.espera_resultados import aguardar_resultados, SemResultadosError
from coleta.nova_consulta import preparar_nova_consulta
from coleta.estado_pagina import EstadoColetaError
from coleta.procurar_candidato import SemCorrespondenciaError
from coleta.previa_candidato import inspecionar_previa, fechar_previa
from coleta.populacao import (validar_populacao, ForaDaPopulacaoError, normalizar,
                              instituicao_e_furb, curso_e_desenvolvimento_regional)
from coleta.verificacao_candidatos import SelecaoPendenteError


def aguardar_usuario(mensagem: str) -> bool:
    print()
    print(mensagem)
    print("Resolva qualquer CAPTCHA manualmente no Brave.")

    while True:
        resposta = input(
            "Enter para continuar ou C para cancelar: "
        ).strip().lower()

        if resposta == "":
            return True
        if resposta == "c":
            print("Operação cancelada.")
            return False

        print("Pressione apenas Enter ou digite C.")


class PreparacaoBuscaError(RuntimeError):
    """Diagnóstico da etapa de busca, sem expor dados do navegador."""


# Variações da instituição no filtro e, por último, a busca sem filtro.
INSTITUICOES_BUSCA = (*INSTITUICOES_FILTRO, None)


class SemResultadosFiltradosError(SemResultadosError):
    """Nenhuma variação do filtro de formação devolveu resultados.

    Não prova que a pessoa não tenha currículo: só que nenhum currículo com
    mestrado na instituição filtrada tem esse nome."""
    motivo = "busca_filtrada_sem_resultados"


def conferir_curriculo_candidato(leitura, candidato):
    """Abre uma vez, confere a identidade e fecha apenas a aba criada aqui."""
    abrir_detalhes_candidato(leitura, candidato)
    conferencia = aguardar_detalhes_candidato(leitura, candidato)
    aguardar_previa_candidato(conferencia)
    ids_anteriores = capturar_ids_curriculos()
    acionar_abertura_curriculo(conferencia)
    try:
        nova_aba, curriculo = aguardar_curriculo_confirmado(ids_anteriores, candidato)
    except RuntimeError as erro:
        diagnostico = getattr(erro, 'diagnostico_interrupcao', None)
        if isinstance(diagnostico, dict) and isinstance(leitura.get('html'), str):
            from parsers.paginacao_busca import extrair_paginacao_busca
            paginacao = extrair_paginacao_busca(leitura['html'])
            pagina = paginacao['pagina_atual']
            if pagina is None and not paginacao['paginas']:
                pagina = 1
            if type(pagina) is int and pagina > 0:
                diagnostico['pagina'] = pagina
        raise
    try:
        fechar_aba_extraida(nova_aba, ids_anteriores, curriculo)
        fechar_previa(leitura, candidato)
    except (Exception, KeyboardInterrupt) as falha:
        erro = EstadoColetaError('O fechamento após a conferência não foi confirmado; evidência preservada e lote interrompido.')
        erro.curriculo_extraido = curriculo
        raise erro from falha
    return curriculo


def executar_busca_assistida(nome: str, *, egresso: dict | None = None,
                            aba_busca: dict | None = None, verificacao_anterior=None,
                            instituicoes=INSTITUICOES_BUSCA) -> dict | None:
    """Busca por nome com filtro de formação (mestrado na instituição) e variações.

    Cada variação da instituição é uma pesquisa filtrada; passa à seguinte quando
    a anterior não devolve resultados ou não confirma a formação. O elemento None
    faz a pesquisa sem filtro (busca completa pelo nome); por padrão é a última
    tentativa, pois o filtro pode excluir um currículo que o Lattes cadastra de
    outro modo. Sem `egresso` (uso manual) a busca não usa filtro.
    """

    if not isinstance(nome, str) or not nome.strip():
        raise ValueError("Informe um nome para pesquisar.")
    if aba_busca is not None and not isinstance(aba_busca, dict):
        raise ValueError("A aba de busca deve ser um dicionário.")
    if egresso is None:
        return _buscar_e_extrair(nome, egresso=egresso, aba_busca=aba_busca,
                                 verificacao_anterior=verificacao_anterior, filtrar=False,
                                 instituicao=None, tentadas=[])

    instituicoes = tuple(instituicoes)
    if not instituicoes:
        raise ValueError("Informe ao menos uma variação de instituição.")
    tentadas, pendente = [], None
    for indice, instituicao in enumerate(instituicoes):
        if indice:
            # A variação anterior terminou numa página de resultados (ou vazia):
            # volta ao formulário pelo botão "Nova consulta" antes de preencher de novo.
            print("Voltando à busca simples para a próxima variação da instituição."
                  if instituicao is not None else
                  "Nenhuma variação com filtro serviu; voltando à busca simples para pesquisar sem filtro.")
            aba_busca = preparar_nova_consulta()
        tentadas.append(instituicao)
        try:
            return _buscar_e_extrair(nome, egresso=egresso, aba_busca=aba_busca,
                                     verificacao_anterior=verificacao_anterior, filtrar=True,
                                     instituicao=instituicao, tentadas=list(tentadas))
        except SemResultadosError:
            if instituicao is None:
                raise
            print(f"Nenhum resultado com o filtro de formação ({instituicao}).")
        except SelecaoPendenteError as erro:
            if erro.verificacao_selecao.get("estado") != "sem_formacao":
                raise
            pendente = erro
            print(f"Nenhum currículo confirmou a formação com o filtro ({instituicao}).")
    if pendente is not None:
        raise pendente
    raise SemResultadosFiltradosError("Nenhum candidato encontrado com o filtro de formação.")


def _instituicoes_no_curriculo(dados, nivel):
    """Instituições, como gravadas no currículo, dos cursos de Desenvolvimento Regional no nível."""
    encontradas = []
    for formacao in dados.get('formacao', []):
        if (normalizar(formacao.get('tipo_formacao')) == normalizar(nivel)
                and curso_e_desenvolvimento_regional(formacao.get('curso'), nivel)):
            item = {'instituicao': formacao.get('instituicao'), 'sigla': formacao.get('sigla_instituicao')}
            if item not in encontradas:
                encontradas.append(item)
    return encontradas


def _coberta_pelo_filtro(texto, variacoes):
    """O filtro do Lattes casa a variação como trecho do nome gravado no currículo."""
    return any(normalizar(v) in normalizar(texto) for v in variacoes if v)


def _buscar_e_extrair(nome, *, egresso, aba_busca, verificacao_anterior, filtrar, instituicao, tentadas):
    """Uma pesquisa (filtrada ou não) até a extração em memória."""

    nome = " ".join(nome.split())

    print("1/5 — Preenchendo e acionando a busca por nome.")
    etapa = "localizar a aba de busca"
    try:
        aba = localizar_aba_busca() if aba_busca is None else aba_busca
        # O preenchimento confere o domínio e os controles no DOM atual.
        etapa = "preencher o nome"
        preencher_nome_busca(aba, nome)
        if filtrar:
            etapa = "aplicar o filtro de formação"
            nivel = (egresso or {}).get('nivel_formacao') or 'Mestrado'
            definir_filtro_formacao(aba, instituicao, nivel=nivel)
            etapa = "conferir o filtro de formação"
            conferir_filtro_formacao(aba, instituicao, nivel=nivel)
            print(f"Filtro de formação: {nivel} em {instituicao}." if instituicao
                  else "Pesquisa completa pelo nome, sem filtro de formação.")
    except Exception as erro:
        # A mensagem vem do nosso código ou do script da página; não contém dados da pessoa.
        detalhe = " ".join(str(erro).split())[:300]
        raise PreparacaoBuscaError(
            "Falha ao preparar ou preencher o formulário. A pesquisa não foi acionada. "
            f"Etapa: {etapa}. Tipo da falha: {type(erro).__name__}"
            f"{': ' + detalhe if detalhe else ''}. Confira a busca simples no Brave."
        ) from erro
    try:
        acionar_busca(aba, nome)
    except EstadoColetaError:
        raise
    except Exception as erro:
        raise PreparacaoBuscaError(
            "Não foi possível confirmar o acionamento da pesquisa. "
            "Confira o Brave antes de repetir; o clique não será repetido automaticamente. "
            f"Tipo da falha: {type(erro).__name__}."
        ) from erro

    print("2/5 — Aguardando os resultados da consulta.")
    leitura = aguardar_resultados(nome, aba_busca=aba)
    estado = leitura.get("estado_resultados")
    if (isinstance(estado, dict) and type(estado.get("quantidade")) is int
            and estado["quantidade"] == 0 and leitura.get("resultados") == []):
        raise SemResultadosError("Nenhum candidato encontrado nesta consulta concluída.")
    opcoes = {'egresso': egresso, 'conferir_previa': inspecionar_previa}
    if egresso is not None:
        opcoes['conferir_curriculo'] = conferir_curriculo_candidato
    if verificacao_anterior is not None:
        opcoes['verificacao_anterior'] = verificacao_anterior
    filtro = ({"nivel_formacao": egresso["nivel_formacao"], "instituicao": instituicao,
               "tentativas": tentadas} if filtrar else None)
    try:
        leitura, escolhido = selecionar_com_paginacao(leitura, nome, selecionar=confirmar_candidato, **opcoes)
    except (Exception, KeyboardInterrupt) as erro:
        evidencia = getattr(erro, "verificacao_selecao", None)
        if filtro is not None and isinstance(evidencia, dict):
            if instituicao is None and evidencia.get("estado") == "sem_formacao":
                # Busca sem filtro sem confirmação: lista como a instituição aparece nos
                # cursos de Desenvolvimento Regional não reconhecidos (só o texto da instituição).
                desconhecidas = []
                for registro in evidencia.get("candidatos", []):
                    for item in _instituicoes_no_curriculo(registro.get("dados", {}), egresso["nivel_formacao"]):
                        if not instituicao_e_furb(item["instituicao"]) and item not in desconhecidas:
                            desconhecidas.append(item)
                if desconhecidas:
                    filtro["instituicoes_nao_reconhecidas"] = desconhecidas
                    print("Cursos de Desenvolvimento Regional com instituição não reconhecida como a FURB: "
                          + "; ".join(repr(x["instituicao"]) for x in desconhecidas) + ".")
            evidencia["filtro_formacao"] = deepcopy(filtro)
        raise

    if '_curriculo_verificado' in leitura:
        curriculo = deepcopy(leitura['_curriculo_verificado'])
        if filtro is not None:
            if instituicao is None and len(tentadas) > 1:
                # Só apareceu sem filtro: guarda como a instituição consta no currículo e se
                # alguma variação já usada no filtro deveria cobri-la, para ampliar o repertório.
                variacoes = [x for x in tentadas[:-1] if x]
                no_curriculo = _instituicoes_no_curriculo(curriculo, egresso["nivel_formacao"])
                fora = [x for x in no_curriculo
                        if not _coberta_pelo_filtro(x["instituicao"], variacoes)]
                filtro["instituicao_no_curriculo"] = no_curriculo
                filtro["variacao_fora_do_filtro"] = bool(fora)
                if fora:
                    print("Encontrado sem filtro. Variação da instituição no currículo, ainda fora do filtro: "
                          + "; ".join(repr(x["instituicao"]) for x in fora) + ".")
                else:
                    print("Encontrado sem filtro, embora a instituição do currículo contenha uma variação do "
                          "filtro. Vale investigar por que o filtro não o retornou.")
            curriculo['verificacao_selecao']['filtro_formacao'] = deepcopy(filtro)
        decisao = leitura['selecao_automatica']
        evidencia = validar_populacao(curriculo, egresso['nivel_formacao'])
        if (evidencia.get('fonte_curso') == 'resumo_curriculo'
                or evidencia.get('situacao_lattes') == 'Em andamento'):
            curriculo['evidencia_populacao'] = evidencia
        try:
            confirmacao = validar_formacao_automatica(curriculo, decisao['criterios'])
        except Exception as erro:
            erro.verificacao_selecao = deepcopy(curriculo['verificacao_selecao'])
            raise
        curriculo['selecao_automatica'] = {
            'motivo': decisao['motivo'], 'criterios': decisao['criterios'],
            'formacao_confirmada_no_curriculo': True, **confirmacao}
        print('Único currículo compatível confirmado automaticamente. Extração e evidências preservadas.')
        if confirmacao['divergencia_ano_fila']:
            print('Ano de egresso, fim do período e obtenção mantidos separadamente, sem reclassificar a fila.')
        return curriculo

    if escolhido is None:
        return None

    print("3/5 — Abrindo o resumo do candidato selecionado.")
    abrir_detalhes_candidato(leitura, escolhido)

    conferencia = aguardar_detalhes_candidato(leitura, escolhido)
    aguardar_previa_candidato(conferencia)
    decisao = leitura.get("selecao_automatica")
    if decisao:
        print("Candidato selecionado automaticamente. Conferindo a formação no currículo completo.")
    elif not confirmar_resumo_candidato(conferencia):
        return None

    print("4/5 — Solicitando abertura do currículo.")
    ids_anteriores = capturar_ids_curriculos()
    acionar_abertura_curriculo(conferencia)

    print("5/5 — Conferindo abertura, carregamento e identidade.")
    nova_aba, curriculo = aguardar_curriculo_confirmado(ids_anteriores, escolhido)
    try:
        nivel_populacao = (egresso or {}).get('nivel_formacao') or 'Mestrado'
        evidencia_populacao = validar_populacao(curriculo, nivel_populacao)
        if (evidencia_populacao.get("fonte_curso") == "resumo_curriculo"
                or evidencia_populacao.get('situacao_lattes') == 'Em andamento'):
            curriculo = {**curriculo, "evidencia_populacao": evidencia_populacao}
            print(f'{nivel_populacao} na FURB identificado; situação da formação e fontes preservadas separadamente.')
    except ForaDaPopulacaoError as erro:
        # A exclusão é provisória: conserva a mesma fotografia para diagnosticar
        # e reprocessar falhas do extrator, fora dos currículos aprováveis.
        erro.evidencia_revisao = {
            "dados": deepcopy({k: v for k, v in curriculo.items() if k != "html_validacao"}),
            "html": curriculo.get("html_validacao"),
            "motivo": str(erro),
        }
        erro.aba_encerrada = False
        try:
            fechar_aba_extraida(nova_aba, ids_anteriores, curriculo)
        except (Exception, KeyboardInterrupt) as falha:
            # Não perde a evidência nem avança com fechamento incerto.
            erro.falha_fechamento = type(falha).__name__
            erro.args = (str(erro) + " Fechamento da aba não confirmado; evidência preservada.",)
        else:
            erro.aba_encerrada = True
        raise
    if decisao:
        confirmacao_formacao = validar_formacao_automatica(curriculo, decisao["criterios"])
        curriculo = {**curriculo, "selecao_automatica": {
            "motivo": decisao["motivo"], "criterios": decisao["criterios"],
            "formacao_confirmada_no_curriculo": True,
            **confirmacao_formacao,
        }}
        print("Nível, curso e instituição confirmados no currículo.")
        print(f"Fim do período informado no Lattes: {confirmacao_formacao['ano_utilizado']}.")
        if confirmacao_formacao["divergencia_ano_fila"]:
            print(f"Ano de egresso na fila: {confirmacao_formacao['ano_fila_informado']}. Campos distintos preservados; essa diferença isolada não reprova o lote.")
    try:
        fechar_aba_extraida(nova_aba, ids_anteriores, curriculo)
        print("Aba do currículo encerrada. Extração e HTML preservados em memória.")
    except (Exception, KeyboardInterrupt):
        print("O fechamento da aba não foi confirmado. A extração foi preservada.")
        curriculo = {**curriculo, "_fechamento_pendente": True}
    return curriculo


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Pesquisa uma pessoa no Lattes, solicita confirmação "
            "e permite gerar um pacote pendente para revisão."
        )
    )
    parser.add_argument("nome", nargs="?", help="Nome a pesquisar")
    parser.add_argument(
        "--gerar-pacote",
        action="store_true",
        help="Gera um pacote pendente; não grava cadastros ou CSVs.",
    )
    argumentos = parser.parse_args(argv)

    print("BUSCA ASSISTIDA — UMA PESSOA")
    print("Deixe uma única busca simples do Lattes aberta no Brave.")

    try:
        nome = argumentos.nome

        if nome is None:
            nome = input("Nome a pesquisar: ")

        curriculo = executar_busca_assistida(nome)

        if curriculo is None:
            print("Nenhum cadastro, pacote ou CSV foi gravado.")
            return 0

        print()
        print("EXTRAÇÃO EM MEMÓRIA CONCLUÍDA")

        for campo in (
            "formacao",
            "atuacao_profissional",
            "atividades_profissionais",
            "producoes_academicas",
            "citacoes",
            "orientacoes",
            "premios_titulos",
        ):
            print(f"{campo}: {len(curriculo[campo])}")

        print("Resumo encontrado:", bool(curriculo["resumo_curriculo"]))
        print("HTML preservado em memória:", bool(curriculo["html_validacao"]))
        if argumentos.gerar_pacote:
            print()
            print("Gerando o pacote e executando as validações locais...")
            caminho = preparar_pacote_validacao([curriculo])
            print("Estado: PENDENTE DE REVISÃO")
            print("Pacote de validação:")
            for arquivo in caminhos_pacotes(caminho):print(arquivo.resolve())
            print("Anexe o arquivo ao ChatGPT para revisão.")
            print("O pacote pode conter erros locais que exigem correção.")
            print("Nenhum cadastro ou CSV analítico foi gravado.")
        else:
            print("Nenhum cadastro, pacote ou CSV foi gravado.")
            print("Os dados em memória são descartados ao encerrar o comando.")

        return 0

    except (SemResultadosError, SemCorrespondenciaError) as erro:
        print(str(erro))
        print("Nenhum cadastro, pacote ou CSV foi gravado.")
        return 0
    except (KeyboardInterrupt, EOFError):
        print("\nOperação cancelada. Nenhum cadastro ou CSV foi gravado.")
        print("Se a geração do pacote começou, confira a pasta de validação.")
        return 130
    except Exception as erro:
        print(f"\nOperação interrompida: {type(erro).__name__}.")
        if isinstance(erro, (DivergenciaFormacaoError, PreparacaoBuscaError, ForaDaPopulacaoError, EstadoColetaError)):
            print(str(erro))
        print("Confira a última etapa e a página no Brave antes de repetir.")
        print("Nenhuma ação será repetida automaticamente.")
        print("Nenhum cadastro ou CSV analítico foi gravado.")
        print("Se a geração do pacote começou, confira a pasta de validação.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
