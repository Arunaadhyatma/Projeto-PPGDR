from coleta.navegador_lattes import (
    coletar_curriculos_abertos
)

from tratamento.identificadores import (
    buscar_por_id_lattes,
    gerar_proximo_id,
    cadastrar_identificador
)

from tratamento.persistencia import (salvar_coleta)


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

    for curriculo in curriculos:

        id_lattes = curriculo["id_lattes"]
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
        print(f"Vínculos profissionais encontrados: {len(curriculo['atuacao_profissional'])}")
        print(f"Atividades profissionais encontradas: {len(curriculo['atividades_profissionais'])}")
        print(f"Produções acadêmicas encontradas: {len(curriculo['producoes_academicas'])}")
        print(f"Fontes de citações encontradas: {len(curriculo['citacoes'])}")
        print(f"Orientações encontradas: {len(curriculo['orientacoes'])}")
        print(f"Prêmios e títulos encontrados: {len(curriculo['premios_titulos'])}")
        print(f"Resumo do currículo encontrado: {situacao_resumo}")
        print(f"Última atualização do Lattes: {curriculo['ultima_atualizacao_lattes']}")


def salvar_curriculos(curriculos: list[dict]) -> None:

    for curriculo in curriculos:

        id_pesquisa = curriculo["id_pesquisa"]

        # Somente esta camada recebe o ID Lattes.
        if curriculo["novo_cadastro"]:
            cadastrar_identificador(
                id_pesquisa=id_pesquisa,
                id_lattes=curriculo["id_lattes"]
            )

        resultado_analitico = {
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
    print("COLETA DE EGRESSOS - CURRÍCULOS LATTES")
    print("=" * 70)

    print()
    print("Procurando currículos carregados no Brave...")

    try:
        curriculos = coletar_curriculos_abertos()

        curriculos = preparar_curriculos(curriculos)

    except Exception as erro:
        print()
        print("Não foi possível realizar a coleta.")
        print(f"Erro: {erro}")
        return

    mostrar_resumo(curriculos)

    print()
    print("=" * 70)

    confirmacao = input("Deseja salvar esta coleta? [S/N]: ").strip().lower()

    if confirmacao != "s":
        print()
        print("Coleta cancelada. Nenhum dado foi salvo.")
        return

    try:
        salvar_curriculos(curriculos)

    except Exception as erro:
        print()
        print("Ocorreu um erro durante o salvamento.")
        print(f"Erro: {erro}")
        return

    print()
    print("=" * 70)
    print("Coleta concluída com sucesso.")
    print(f"Currículos processados: {len(curriculos)}")
    print("=" * 70)


if __name__ == "__main__":
    main()