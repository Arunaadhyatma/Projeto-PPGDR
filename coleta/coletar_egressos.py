from tratamento.gravacao import transacao_gravacao
from coleta.navegador_lattes import (
    coletar_curriculos_abertos
)

from coleta.pacote_validacao import preparar_pacote_validacao
from coleta.organizacao_pacotes import caminhos_pacotes

from tratamento.identificadores import (
    buscar_por_id_lattes,
    gerar_proximo_id,
    cadastrar_identificador
)

from tratamento.persistencia import (salvar_coleta)
from coleta.populacao import metadados_mestrado


def mascarar_id_lattes(id_lattes: str) -> str:
    """
    Exibe somente os últimos quatro dígitos no terminal.
    """

    if len(id_lattes) <= 4:
        return "*" * len(id_lattes)

    return ("*" * (len(id_lattes) - 4) + id_lattes[-4:])


def preparar_curriculos(curriculos: list[dict]) -> list[dict]:
    """
    Associa cada currículo ao seu ID pseudonimizado.

    Currículos já conhecidos reutilizam o EGR_XXXX.
    Currículos novos recebem automaticamente o próximo ID.
    """

    preparados = []

    ids_reservados = set()
    ids_lattes = set()

    for curriculo in curriculos:

        id_lattes = curriculo["id_lattes"]
        if id_lattes in ids_lattes:
            raise ValueError("O lote contém currículo repetido.")
        ids_lattes.add(id_lattes)
        cadastro = buscar_por_id_lattes(id_lattes)

        if cadastro:
            id_pesquisa = cadastro["id_pesquisa"]
            novo_cadastro = False

        else:
            id_pesquisa = gerar_proximo_id(ids_reservados)
            ids_reservados.add(id_pesquisa)
            novo_cadastro = True

        preparados.append({
            "id_pesquisa": id_pesquisa,
            "id_lattes": id_lattes,
            "novo_cadastro": novo_cadastro,
            "formacao": curriculo["formacao"],
            "atuacao_profissional": curriculo["atuacao_profissional"],
            "atividades_profissionais": curriculo["atividades_profissionais"],
            "producoes_academicas": curriculo["producoes_academicas"],
            "citacoes": curriculo["citacoes"],
            "orientacoes": curriculo["orientacoes"],
            "premios_titulos": curriculo["premios_titulos"],
            "resumo_curriculo": curriculo["resumo_curriculo"],
            "ultima_atualizacao_lattes": curriculo["ultima_atualizacao_lattes"]
        })

    return preparados


def mostrar_resumo(curriculos: list[dict]) -> None:

    print()
    print("=" * 70)
    print("RESUMO DA COLETA")
    print("=" * 70)
    for numero, curriculo in enumerate(curriculos,start=1):    
        resumo = curriculo["resumo_curriculo"]       
        situacao = ("NOVO" if curriculo["novo_cadastro"] else "JÁ CADASTRADO")
        situacao_resumo = "Sim" if resumo else "Não"

        print()
        print(f"Currículo {numero}")
        print(f"ID de pesquisa: {curriculo['id_pesquisa']}")
        print(f"ID Lattes: {mascarar_id_lattes(curriculo['id_lattes'])}")
        print(f"Situação: {situacao}")
        print(f"Formações encontradas: {len(curriculo['formacao'])}")
        from coleta.populacao import validar_populacao, ForaDaPopulacaoError, nivel_do_curriculo
        nivel = nivel_do_curriculo(curriculo)
        try:
            evidencia = validar_populacao(curriculo, nivel)
        except ForaDaPopulacaoError:
            pass
        else:
            formacao = curriculo['formacao'][evidencia['formacao_numero'] - 1]
            print(f"Situação do {nivel.lower()} na FURB declarada no Lattes: {formacao['situacao']}")
            if evidencia.get('conclusao_mestrado_nao_atualizada'):
                print('Sinalização: conclusão do mestrado não atualizada no Lattes.')
        print(f"Vínculos profissionais encontrados: {len(curriculo['atuacao_profissional'])}")
        print(f"Atividades profissionais encontradas: {len(curriculo['atividades_profissionais'])}")
        print(f"Produções acadêmicas encontradas: {len(curriculo['producoes_academicas'])}")
        print(f"Fontes de citações encontradas: {len(curriculo['citacoes'])}")
        print(f"Orientações encontradas: {len(curriculo['orientacoes'])}")
        print(f"Prêmios e títulos encontrados: {len(curriculo['premios_titulos'])}")
        print(f"Resumo do currículo encontrado: {situacao_resumo}")
        print(f"Última atualização do Lattes: {curriculo['ultima_atualizacao_lattes']}")


def salvar_curriculos(curriculos: list[dict]) -> None:

    with transacao_gravacao():
        for curriculo in curriculos:

            id_pesquisa = curriculo["id_pesquisa"]

            # Somente esta camada recebe o ID Lattes.
            if curriculo["novo_cadastro"]:
                cadastrar_identificador(
                    id_pesquisa=id_pesquisa,
                    id_lattes=curriculo["id_lattes"]
                )

            resultado_analitico = {
                **metadados_mestrado(curriculo),
                "formacao": curriculo["formacao"],
                "atuacao_profissional": curriculo["atuacao_profissional"],
                "atividades_profissionais": curriculo["atividades_profissionais"],
                "producoes_academicas": curriculo["producoes_academicas"],
                "citacoes": curriculo["citacoes"],
                "orientacoes": curriculo["orientacoes"],
                "premios_titulos": curriculo["premios_titulos"],
                "resumo_curriculo": curriculo["resumo_curriculo"],
                "ultima_atualizacao_lattes": curriculo["ultima_atualizacao_lattes"]
            }

            salvar_coleta(id_pesquisa, resultado_analitico)


def main():
    print("=" * 70)
    print("COLETA DE EGRESSOS - VALIDAÇÃO DO LOTE")
    print("=" * 70)
    print()
    print("Procurando currículos carregados no Brave...")

    try:
        curriculos = coletar_curriculos_abertos(
            incluir_html=True,
        )

        caminho = preparar_pacote_validacao(curriculos)

    except Exception as erro:
        print()
        print("Não foi possível gerar o pacote de validação.")
        print(f"Tipo do erro: {type(erro).__name__}")
        print("Nenhum cadastro ou CSV analítico foi gravado.")
        return

    print()
    print(f"Currículos incluídos no pacote: {len(curriculos)}")
    print("Estado: PENDENTE DE REVISÃO")
    print()
    print("Pacote de validação:")
    for arquivo in caminhos_pacotes(caminho):print(arquivo.resolve())
    print()
    print("Anexe esse arquivo ao ChatGPT e solicite a conferência")
    print("conforme o campo instrucao_revisao do pacote.")
    print()
    print("O pacote pode conter erros locais que exigem correção.")
    print("Nenhum cadastro ou CSV analítico foi gravado.")
    print("O salvamento permanece bloqueado neste comando.")


if __name__ == "__main__":
    main()
