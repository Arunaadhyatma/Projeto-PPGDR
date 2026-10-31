"""Seleciona uma fila e reúne extrações assistidas para revisão obrigatória."""

import json
import time
from datetime import datetime, timezone
from copy import deepcopy
from pathlib import Path

from coleta.busca_assistida import executar_busca_assistida, PreparacaoBuscaError
from coleta.fila_coleta import selecionar_lote
from coleta.selecao_resultado import DivergenciaFormacaoError
from coleta.menu_lotes import escolher_lote
from coleta.nova_consulta import NovaConsultaError, preparar_nova_consulta
from coleta.pacote_validacao import preparar_pacote_validacao, gerar_pacote_validacao
from coleta.populacao import ForaDaPopulacaoError
from coleta.estado_pagina import EstadoColetaError, StaleFileHandleError
from coleta.rascunho_lote import localizar_rascunho, atualizar_rascunho, RascunhoError
from coleta.espera_resultados import SemResultadosError
from coleta.procurar_candidato import SemCorrespondenciaError
from coleta.verificacao_candidatos import SelecaoPendenteError
from coleta.organizacao_pacotes import (desatualizado, localizar_componentes,
                                       organizar_coleta, caminhos_pacotes)


def _gerar_pacote(curriculos, pasta, contexto):
    if curriculos:
        return preparar_pacote_validacao(curriculos, pasta=pasta, contexto_lote=contexto)
    return gerar_pacote_validacao([], [
        "Nenhum currículo aprovável; evidências excluídas preservadas para revisão e reprocessamento."
    ], pasta=pasta, contexto_lote=contexto)


def _esperar_servidor(segundos=300):
    limite = time.monotonic() + segundos
    while True:
        restante = limite - time.monotonic()
        if restante <= 0:
            return
        time.sleep(min(1, restante))


def _coletar_com_repeticao(item, registro):
    while True:
        try:
            aba_busca = preparar_nova_consulta()
            print('Busca simples pronta. Iniciando a próxima pesquisa automaticamente.')
            print('Para interromper o lote, pressione Ctrl+C.')
            opcoes={}
            if isinstance(registro.get('verificacao_selecao'),dict):
                opcoes['verificacao_anterior']=registro['verificacao_selecao']
            return executar_busca_assistida(item['nome_busca'], egresso=item, aba_busca=aba_busca, **opcoes)
        except StaleFileHandleError as erro:
            historico = registro.setdefault('falhas_temporarias_servidor', [])
            evento = {'ocorrido_em': datetime.now(timezone.utc).isoformat(), 'erro': 'Stale file handle'}
            for campo in ('verificacao_selecao', 'diagnostico_interrupcao'):
                valor = getattr(erro, campo, None)
                if isinstance(valor, dict):
                    evento[campo] = deepcopy(valor)
                    registro[campo] = deepcopy(valor)
            historico.append(evento)
            registro['estado'] = 'aguardando_servidor'
            print(f"Stale file handle para {item['nome_busca']}. Ocorrência {len(historico)}.")
            print('Aguardando 5 minutos antes de repetir a busca desta mesma pessoa. Nenhum candidato será pulado por este erro.', flush=True)
            _esperar_servidor(300)
            print(f"Espera concluída. Refazendo a busca de {item['nome_busca']}.", flush=True)


def executar_lote(lote: list[dict], *, pasta=Path("dados/validacao"), pacote_anterior=None) -> Path | list[Path] | None:
    if not lote:
        return None
    # Valida toda a seleção antes de iniciar qualquer busca.
    selecionados = deepcopy(lote)
    for nivel in {item["nivel_formacao"] for item in selecionados}:
        selecionar_lote(selecionados, nivel=nivel)
    for item in selecionados:
        if not isinstance(item.get("nome_busca"), str) or not item["nome_busca"].strip():
            raise ValueError("Há candidato sem nome para busca.")
    anterior=None;prontos={}
    if pacote_anterior is not None:
        from coleta.validacao import calcular_hash
        from coleta.conferencia import conferir_conteudo
        from coleta.rascunho_lote import Rascunho,_sem_revisao,_chave
        arquivo=Path(pacote_anterior);raw=arquivo.read_bytes();anterior=json.loads(raw)
        if (anterior.get('hash_conteudo')!=calcular_hash(anterior.get('conteudo'))
                or conferir_conteudo(anterior['conteudo'])
                or _chave(anterior['conteudo']['contexto_lote']['selecionados'])!=_chave(selecionados)):
            raise ValueError('O pacote anterior exige reprocessamento ou não corresponde à seleção.')
        rascunho=Rascunho(arquivo,raw) if _sem_revisao(arquivo,anterior) else None
        prontos={x['dados']['origem_fila']['id_fila']:{**deepcopy(x['dados']),'html_validacao':x['html']}
                 for x in anterior['conteudo']['curriculos']}
    else:
        rascunho = localizar_rascunho(selecionados, pasta)
    componentes = localizar_componentes(selecionados, pasta)
    if rascunho is not None:
        print(f"Rascunho pendente encontrado: {rascunho.caminho.name}. Os não recoletados serão preservados.")
    contexto = {
        "completo": False,
        "selecionados": [
            {**{chave: item[chave] for chave in (
                "id_fila", "nivel_formacao", "ano_defesa_informado", "nome_busca"
            )}, "estado": "pendente"}
            for item in selecionados
        ],
        "motivo_interrupcao": None,
    }
    if anterior is not None:
        contexto=deepcopy(anterior['conteudo']['contexto_lote'])
        contexto['motivo_interrupcao']=None
        contexto.pop('detalhe_interrupcao',None)
    curriculos = []
    ids_extraidos = set()
    for numero, item in enumerate(selecionados):
        registro = contexto["selecionados"][numero]
        print(f"\nCandidato {numero + 1}/{len(lote)}: {item['nome_busca']}")
        try:
            if item['id_fila'] in prontos:
                curriculo=prontos[item['id_fila']]
                print('Extração anterior preservada; esta pessoa não será pesquisada novamente.')
            else:
                curriculo = _coletar_com_repeticao(item, registro)
            if curriculo is None:
                registro["estado"] = "nao_concluido"
                print("Nenhum currículo foi extraído para esta pessoa.")
                print("Isso não confirma que ela não possui currículo.")
                while True:
                    resposta = input("P - Pular esta pessoa e continuar; E - Encerrar o lote: ").strip().lower()
                    if resposta in ("p", "e"):
                        break
                    print("Digite P ou E.")
                if resposta == "p":
                    registro["estado"] = "pulado_sem_extracao"
                    continue
                contexto["motivo_interrupcao"] = "busca_sem_extracao"
                break
            if curriculo["id_lattes"] in ids_extraidos:
                raise ValueError("O mesmo currículo foi selecionado duas vezes no lote.")
            curriculo = deepcopy(curriculo)
            fechamento_pendente = curriculo.pop("_fechamento_pendente", False)
            curriculo["origem_fila"] = {
                chave: item[chave] for chave in (
                    "id_fila", "nivel_formacao", "ano_defesa_informado"
                )
            }
            curriculos.append(curriculo)
            ids_extraidos.add(curriculo["id_lattes"])
            registro["estado"] = "extraido"
            registro["referencia"] = f"curriculo_{len(curriculos):03d}"
            for campo in ('verificacao_selecao','diagnostico_interrupcao','motivo'):
                registro.pop(campo,None)
            if fechamento_pendente:
                registro["aviso"] = "fechamento_da_aba_nao_confirmado"
                contexto["motivo_interrupcao"] = "fechamento_da_aba_nao_confirmado"
                print("Lote interrompido antes da próxima busca. Confira a aba no Brave.")
                break
        except SelecaoPendenteError as erro:
            registro['estado'] = 'selecao_pendente'
            registro['motivo'] = erro.verificacao_selecao['estado']
            registro['verificacao_selecao'] = deepcopy(erro.verificacao_selecao)
            print(str(erro))
            print('Seguindo o lote automaticamente. Nenhuma associação feita para este nome.')
            continue
        except SemCorrespondenciaError:
            registro["estado"] = "pulado_sem_extracao"
            registro["motivo"] = "sem_nome_exato_apos_todas_paginas"
            print("Todas as páginas conferidas, sem nome exato. Pessoa pulada automaticamente; não se conclui inexistência de currículo.")
            continue
        except SemResultadosError:
            registro["estado"] = "pulado_sem_extracao"
            registro["motivo"] = "busca_concluida_sem_resultados"
            print("Nenhum candidato encontrado. Pessoa pulada automaticamente; seguindo o lote.")
            continue
        except ForaDaPopulacaoError as erro:
            registro["estado"] = "formacao_nao_confirmada"
            evidencia = getattr(erro, "evidencia_revisao", None)
            if isinstance(evidencia, dict):
                evidencia = deepcopy(evidencia)
                if isinstance(evidencia.get("dados"), dict):
                    evidencia["dados"]["origem_fila"] = {
                        chave: item[chave] for chave in (
                            "id_fila", "nivel_formacao", "ano_defesa_informado"
                        )
                    }
                registro["evidencia_revisao"] = evidencia
            print(str(erro))
            if getattr(erro, "aba_encerrada", False):
                continue
            if getattr(erro, "falha_fechamento", None):
                registro["aviso"] = "fechamento_da_aba_nao_confirmado"
                contexto["motivo_interrupcao"] = "fechamento_da_aba_nao_confirmado"
                print("Fechamento da aba não confirmado. Evidência preservada; lote interrompido antes da próxima pesquisa.")
            else:
                contexto["motivo_interrupcao"] = "formacao_nao_confirmada"
            break  # Não avança com uma aba ainda aberta ou identidade incerta.
        except (KeyboardInterrupt, EOFError) as erro:
            registro["estado"] = "nao_concluido"
            verificacao = getattr(erro, 'verificacao_selecao', None)
            if isinstance(verificacao, dict):
                registro['verificacao_selecao'] = deepcopy(verificacao)
            contexto["motivo_interrupcao"] = "interrompido_pelo_usuario"
            break
        except Exception as erro:
            registro["estado"] = "nao_concluido"
            diagnostico = getattr(erro, 'diagnostico_interrupcao', None)
            if isinstance(diagnostico, dict):
                registro['diagnostico_interrupcao'] = deepcopy(diagnostico)
            verificacao = getattr(erro, 'verificacao_selecao', None)
            if isinstance(verificacao, dict):
                registro['verificacao_selecao'] = deepcopy(verificacao)
            contexto["motivo_interrupcao"] = f"erro_{type(erro).__name__}"
            print(f"Busca interrompida: {type(erro).__name__}. Confira o Brave.")
            if isinstance(erro, (DivergenciaFormacaoError, PreparacaoBuscaError, EstadoColetaError)):
                print(str(erro))
                contexto["detalhe_interrupcao"] = str(erro)
            if isinstance(erro, NovaConsultaError):
                print(f"Retorno à busca: {erro}")
            break
    contexto["total_planejado"] = len(selecionados)
    contexto["total_extraido"] = len(curriculos)
    contexto["completo"] = len(curriculos) == len(selecionados)
    tem_evidencias = any(
        isinstance(x.get('verificacao_selecao'), dict)
        and bool(x['verificacao_selecao'].get('candidatos'))
        or
        isinstance(x.get("evidencia_revisao"), dict)
        and isinstance(x["evidencia_revisao"].get("html"), str)
        and x["evidencia_revisao"]["html"].strip()
        for x in contexto["selecionados"]
    )
    if not curriculos and not tem_evidencias:
        if componentes:
            print('Nenhuma nova extração; pacotes separados anteriores preservados.')
            caminhos=[r.caminho for r in componentes]
            for caminho in caminhos:print(caminho.resolve())
            return caminhos[0] if len(caminhos)==1 else caminhos
        if rascunho is not None:
            print("Nenhuma nova extração concluída. Rascunho anterior mantido sem alteração.")
            print(rascunho.caminho.resolve())
            return rascunho.caminho
        print("Nenhuma extração concluída. Nenhum pacote foi gerado.")
        return None
    print("Lote completo." if contexto["completo"] else "LOTE PARCIAL — há nomes não concluídos.")
    print("Gerando pacote pendente de revisão. A fila e os CSVs não serão alterados.")
    para_mescla=[c for c in curriculos if c['id_lattes'] not in {d['id_lattes'] for d in prontos.values()}] if rascunho is not None else curriculos
    if componentes or any(desatualizado(c) for c in curriculos):
        anteriores={r.caminho.resolve():r for r in componentes}
        if rascunho is not None:anteriores[rascunho.caminho.resolve()]=rascunho
        caminho=organizar_coleta(para_mescla,pasta,contexto,rascunhos=list(anteriores.values()))
    elif rascunho is None:
        caminho = _gerar_pacote(curriculos, pasta, contexto)
    else:
        try:
            caminho = atualizar_rascunho(rascunho, para_mescla, contexto)
        except RascunhoError as erro:
            print(str(erro))
            print("O anterior foi preservado. Gerando outro pacote para não perder as novas extrações.")
            caminho = _gerar_pacote(curriculos, pasta, contexto)
    for arquivo in caminhos_pacotes(caminho):print(arquivo.resolve())
    return caminho


def main() -> int:
    print("COLETA ASSISTIDA EM LOTE — CAPTCHA MANUAL")
    print("1 - Mestrado\n2 - Doutorado\n0 - Cancelar")
    try:
        escolha = input("Escolha o nível: ").strip()
        if escolha == "0":
            return 0
        opcoes = {"1": ("Mestrado", "mestrado"), "2": ("Doutorado", "doutorado")}
        if escolha not in opcoes:
            raise ValueError("Opção inválida.")
        nivel, sufixo = opcoes[escolha]
        caminho = Path(f"dados/restritos/fila_candidatos_{sufixo}.json")
        with caminho.open(encoding="utf-8") as arquivo:
            fila = json.load(arquivo)
        lote = escolher_lote(fila["candidatos"], nivel)
        print(f"\nSelecionados: {len(lote)}")
        for item in lote:
            print(f"{item['ano_defesa_informado']} — {item['nome_busca']}")
        if lote and input("Iniciar este lote? [S/N]: ").strip().lower() == "s":
            executar_lote(lote)
        return 0
    except (KeyboardInterrupt, EOFError):
        print("Operação cancelada.")
        return 130
    except Exception as erro:
        print(f"Operação interrompida: {type(erro).__name__}.")
        if isinstance(erro, RascunhoError):
            print(str(erro))
        print("Se a geração do pacote começou, confira dados/validacao antes de repetir.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
