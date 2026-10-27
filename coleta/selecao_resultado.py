from copy import deepcopy


def confirmar_candidato(
    leitura: dict,
    nome_pesquisado: str,
) -> dict | None:
    """
    Apresenta candidatos e devolve uma cópia do escolhido.

    Não abre páginas nem modifica a leitura ou a fila. Com paginação,
    pode devolver uma solicitação com a chave pagina_destino.
    """

    resultados = leitura.get("resultados")

    if not isinstance(resultados, list):
        raise ValueError("A leitura não contém uma lista de resultados.")

    print()
    print(f"Nome pesquisado: {nome_pesquisado}")
    paginacao = leitura.get("paginacao", {})
    atual = paginacao.get("pagina_atual")
    disponiveis = {p["numero"] for p in paginacao.get("paginas", [])}
    destinos = {}
    if atual is not None:
        print(f"Página atual: {atual}")
        for comando, deslocamento in (("p", 1), ("a", -1)):
            if atual + deslocamento in disponiveis:
                destinos[comando] = atual + deslocamento

    if not resultados:
        print("Nenhum candidato disponível nesta leitura.")
        return None

    for numero, candidato in enumerate(resultados, start=1):
        print()
        print(f"{numero}. {candidato['nome']}")
        print(candidato["descricao"])

    print()
    print("Confira nome, formação e instituição antes de escolher.")
    print("0 - Não selecionar nenhum candidato")
    if "p" in destinos:
        print("P - Próxima página")
    if "a" in destinos:
        print("A - Página anterior")

    while True:
        resposta = input("Número do candidato: ").strip()
        if resposta.lower() in destinos:
            return {"pagina_destino": destinos[resposta.lower()]}

        try:
            numero = int(resposta)
        except ValueError:
            print("Informe um número da lista ou 0 para cancelar.")
            continue

        if numero == 0:
            print("Nenhum candidato selecionado.")
            return None

        if not 1 <= numero <= len(resultados):
            print("Número fora da lista.")
            continue

        escolhido = resultados[numero - 1]

        print()
        print(f"Selecionado: {escolhido['nome']}")
        print(escolhido["descricao"])

        confirmacao = input(
            "Confirma que este é o currículo procurado? [S/N]: "
        ).strip().lower()

        if confirmacao != "s":
            print("Seleção cancelada.")
            return None

        return deepcopy(escolhido)
