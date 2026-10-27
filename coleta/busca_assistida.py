"""Busca assistida com pacote opcional; sem gravacao de CSVs."""

import argparse

from coleta.abas_lote import (
    capturar_ids_curriculos,
    localizar_nova_aba_curriculo,
)
from coleta.busca_lattes import (
    localizar_aba_busca,
    preencher_nome_busca,
    acionar_busca,
    localizar_resultados_busca,
    abrir_detalhes_candidato,
    conferir_detalhes_candidato,
    acionar_abertura_curriculo,
)
from coleta.curriculo_lote import extrair_curriculo_confirmado
from coleta.fechar_curriculo import fechar_aba_extraida
from coleta.selecao_resultado import confirmar_candidato
from coleta.paginacao_busca import selecionar_com_paginacao
from coleta.pacote_validacao import preparar_pacote_validacao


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


def executar_busca_assistida(nome: str) -> dict | None:
    """Mantem as referencias da busca ate a extracao em memoria."""

    if not isinstance(nome, str) or not nome.strip():
        raise ValueError("Informe um nome para pesquisar.")

    nome = " ".join(nome.split())

    print("1/5 — Preenchendo e acionando a busca por nome.")
    aba = localizar_aba_busca()
    preencher_nome_busca(aba, nome)
    acionar_busca(aba, nome)

    if not aguardar_usuario(
        "Aguarde a lista de resultados aparecer no Brave."
    ):
        return None

    print("2/5 — Lendo os resultados atuais.")
    leitura = localizar_resultados_busca()
    leitura, escolhido = selecionar_com_paginacao(leitura, nome, selecionar=confirmar_candidato)

    if escolhido is None:
        return None

    print("3/5 — Abrindo os detalhes do candidato confirmado.")
    abrir_detalhes_candidato(leitura, escolhido)

    if not aguardar_usuario(
        "Aguarde o painel com o botão Abrir Currículo aparecer."
    ):
        return None

    conferencia = conferir_detalhes_candidato(leitura, escolhido)

    print("4/5 — Abrindo o currículo em uma nova aba.")
    ids_anteriores = capturar_ids_curriculos()
    acionar_abertura_curriculo(conferencia)

    if not aguardar_usuario(
        "Aguarde o currículo ficar completamente carregado na nova aba."
    ):
        return None

    nova_aba = localizar_nova_aba_curriculo(ids_anteriores)

    if nova_aba is None:
        raise RuntimeError(
            "Nenhuma nova aba de currículo foi identificada. "
            "O navegador pode ter reutilizado uma aba existente."
        )

    print("5/5 — Conferindo o nome e extraindo somente a nova aba.")
    curriculo = extrair_curriculo_confirmado(nova_aba, escolhido)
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
            print(caminho.resolve())
            print("Anexe o arquivo ao ChatGPT para revisão.")
            print("O pacote pode conter erros locais que exigem correção.")
            print("Nenhum cadastro ou CSV analítico foi gravado.")
        else:
            print("Nenhum cadastro, pacote ou CSV foi gravado.")
            print("Os dados em memória são descartados ao encerrar o comando.")

        return 0

    except (KeyboardInterrupt, EOFError):
        print("\nOperação cancelada. Nenhum cadastro ou CSV foi gravado.")
        print("Se a geração do pacote começou, confira a pasta de validação.")
        return 130
    except Exception as erro:
        print(f"\nOperação interrompida: {type(erro).__name__}.")
        print("Confira a última etapa e a página no Brave antes de repetir.")
        print("Nenhuma ação será repetida automaticamente.")
        print("Nenhum cadastro ou CSV analítico foi gravado.")
        print("Se a geração do pacote começou, confira a pasta de validação.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
