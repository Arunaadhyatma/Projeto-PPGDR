"""Reconcilia a fila somente quando o pacote aprovado corresponde aos CSVs."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from coleta.persistencia_fila import preparar_atualizacao_filas, gravar_atualizacao_filas
from coleta.validacao import calcular_hash, verificar_liberacao
from tratamento import persistencia


DIMENSOES = {
    "formacao": ("formacao.csv", persistencia.CAMPOS_FORMACAO),
    "atuacao_profissional": ("atuacao_profissional.csv", persistencia.CAMPOS_ATUACAO),
    "atividades_profissionais": ("atividades_profissionais.csv", persistencia.CAMPOS_ATIVIDADES),
    "producoes_academicas": ("producoes_academicas.csv", persistencia.CAMPOS_PRODUCOES),
    "orientacoes": ("orientacoes.csv", persistencia.CAMPOS_ORIENTACOES),
    "premios_titulos": ("premios_titulos.csv", persistencia.CAMPOS_PREMIOS_TITULOS),
    "resumo_curriculo": ("resumos_curriculos.csv", persistencia.CAMPOS_RESUMOS),
    "ultima_atualizacao_lattes": ("metadados_curriculos.csv", persistencia.CAMPOS_METADADOS),
    "citacoes": ("citacoes.csv", persistencia.CAMPOS_CITACOES),
}


def ler_csv(caminho, campos):
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        obrigatorios = set(campos)
        if caminho.name == "formacao.csv":
            obrigatorios.discard("ano_obtencao")  # Compatibilidade com o cabeçalho anterior.
        if caminho.name == 'metadados_curriculos.csv':
            obrigatorios.difference_update({'situacao_mestrado_lattes', 'conclusao_mestrado_nao_atualizada'})
        if not obrigatorios.issubset(leitor.fieldnames or []):
            raise ValueError(f"Cabeçalho inválido: {caminho.name}")
        registros = list(leitor)
    if caminho.name == "formacao.csv":
        for registro in registros:
            registro.setdefault("ano_obtencao", "")
    if caminho.name == 'metadados_curriculos.csv':
        for registro in registros:
            registro.setdefault('situacao_mestrado_lattes', '')
            registro.setdefault('conclusao_mestrado_nao_atualizada', '')
    if any(None in r or any(r.get(c) is None for c in campos) for r in registros):
        raise ValueError(f"Linha incompleta: {caminho.name}")
    return registros


def conferir_salvamento(caminho, *, raiz=Path(".")):
    caminho = Path(caminho)
    pacote = json.loads(caminho.read_text(encoding="utf-8-sig"))
    conteudo = pacote["conteudo"]
    hash_atual = calcular_hash(conteudo)
    if pacote.get("hash_conteudo") != hash_atual:
        raise ValueError("O hash do pacote não corresponde ao conteúdo.")
    revisoes = [pacote]
    for arquivo in caminho.parent.glob(caminho.stem + "_revisao_*.json"):
        revisoes.append(json.loads(arquivo.read_text(encoding="utf-8-sig")))
    aprovada = any(
        r.get("hash_conteudo") == hash_atual
        and r.get("conteudo") == conteudo
        and r.get("parecer", {}).get("estado") == "aprovado"
        and r["parecer"].get("hash_revisado") == hash_atual
        for r in revisoes
    )
    if not aprovada:
        raise ValueError("Não foi encontrada revisão aprovada para este conteúdo.")
    verificar_liberacao(conteudo, conteudo["erros_locais"],
                        {"estado": "aprovado", "hash_revisado": hash_atual})
    itens = conteudo["curriculos"]
    if not isinstance(itens, list) or not itens:
        raise ValueError("Pacote sem currículos.")
    curriculos = [item["dados"] for item in itens]
    if any(not isinstance(c, dict) or "origem_fila" not in c for c in curriculos):
        raise ValueError("Cada currículo deve conter sua origem na fila.")
    raiz = Path(raiz)
    cadastros = ler_csv(raiz / "dados/restritos/identificadores.csv", ["id_lattes", "id_pesquisa"])
    tabelas = {k: ler_csv(raiz / "dados/analise" / nome, campos)
               for k, (nome, campos) in DIMENSOES.items()}
    preparados = []
    vistos = set()
    for numero, curriculo in enumerate(curriculos, 1):
        cadastro = [r for r in cadastros if r["id_lattes"] == curriculo["id_lattes"]]
        if len(cadastro) != 1:
            raise ValueError(f"Currículo {numero}: cadastro restrito ausente ou ambíguo.")
        identificador = cadastro[0]["id_pesquisa"]
        if identificador in vistos or sum(r["id_pesquisa"] == identificador for r in cadastros) != 1:
            raise ValueError("Associação de identificadores ambígua.")
        vistos.add(identificador)
        for dimensao, (nome, campos) in DIMENSOES.items():
            encontrados = [r for r in tabelas[dimensao] if r["id_pesquisa"] == identificador]
            if dimensao in ("resumo_curriculo", "ultima_atualizacao_lattes"):
                esperados = [{dimensao: curriculo[dimensao]}]
                if dimensao == 'ultima_atualizacao_lattes':
                    from coleta.populacao import metadados_mestrado
                    esperados[0].update(metadados_mestrado(curriculo))
            else:
                esperados = curriculo[dimensao]
                if not isinstance(esperados, list):
                    raise ValueError("Dimensão inválida no pacote.")
            comparar = [c for c in campos if c not in ("id_pesquisa", "data_coleta")]
            if (dimensao == 'ultima_atualizacao_lattes'
                    and not curriculo.get('evidencia_populacao', {}).get('conclusao_mestrado_nao_atualizada')
                    and encontrados and all(not r.get('situacao_mestrado_lattes')
                        and not r.get('conclusao_mestrado_nao_atualizada') for r in encontrados)):
                # Linhas antigas ainda não recoletadas não ganham classificação por suposição.
                comparar = ['ultima_atualizacao_lattes']
            def chave(registro):
                if any(c not in registro and c != "ano_obtencao" for c in comparar):
                    raise ValueError("O pacote contém registro incompleto.")
                return tuple("" if registro.get(c) is None else str(registro[c]) for c in comparar)
            gravados = Counter(chave(r) for r in encontrados)
            previstos = Counter(chave(r) for r in esperados)
            # Citações preservam histórico: o snapshot do pacote deve existir,
            # mas observações adicionais não impedem a reconciliação.
            compativel = not (previstos - gravados) if dimensao == "citacoes" else previstos == gravados
            if not compativel:
                raise ValueError(f"Currículo {numero}: divergência em {nome}; fila não reconciliada.")
        preparados.append({"id_lattes": curriculo["id_lattes"], "id_pesquisa": identificador})
    return preparar_atualizacao_filas(curriculos, preparados, pasta=raiz / "dados/restritos"), len(curriculos)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Confere o lote já salvo e reconcilia somente a fila.")
    parser.add_argument("pacote", type=Path, help="Pacote original ou revisão aprovada")
    parser.add_argument("--aplicar", action="store_true", help="Pede confirmação para atualizar a fila")
    args = parser.parse_args(argv)
    try:
        plano, total = conferir_salvamento(args.pacote)
        print(f"{total} currículos aprovados correspondem ao cadastro e aos CSVs.")
        print(f"Arquivos de fila que precisam de atualização: {len(plano)}")
        if not plano:
            print("O progresso já está atualizado.")
        elif not args.aplicar:
            print("Conferência concluída. Nenhum arquivo alterado.")
            print("Para atualizar somente a fila, repita com --aplicar.")
        elif input("Atualizar somente a fila? [S/N]: ").strip().lower() == "s":
            # Refaz a conferência após a confirmação do usuário.
            plano, _ = conferir_salvamento(args.pacote)
            gravar_atualizacao_filas(plano)
            print("Fila reconciliada. Nenhum cadastro, pacote ou CSV foi regravado.")
        else:
            print("Atualização cancelada.")
        return 0
    except (KeyboardInterrupt, EOFError):
        print("Operação cancelada.")
        return 130
    except Exception as erro:
        print(f"Reconciliação interrompida: {erro}")
        print("Nenhum cadastro, pacote ou CSV analítico foi regravado. Confira a fila antes de repetir.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
