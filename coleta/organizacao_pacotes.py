"""Separa pacotes por situação, preservando evidências e rascunhos pendentes."""
from copy import deepcopy
from contextlib import ExitStack
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import tempfile
from uuid import uuid4

from coleta.populacao import validar_populacao, ForaDaPopulacaoError, nivel_do_curriculo


def desatualizado(dados):
    # Só o mestrado tem a sinalização de conclusão não atualizada; o equivalente
    # do doutorado ainda depende de decisão (pendência).
    try:
        return validar_populacao(dados, nivel_do_curriculo(dados)).get('conclusao_mestrado_nao_atualizada') is True
    except ForaDaPopulacaoError:
        return False


def caminhos_pacotes(resultado):
    return resultado if isinstance(resultado, list) else [resultado]


def grupos_itens(itens):
    grupos = {}
    for item in itens:
        dados = item.get('dados') if isinstance(item, dict) else None
        separado = desatualizado(dados)
        ano = dados.get('origem_fila', {}).get('ano_defesa_informado') if isinstance(dados, dict) else None
        if type(ano) is not int or not 1900 <= ano <= 2099:
            ano = None
        grupos.setdefault((separado, ano if separado else None), []).append(item)
    return grupos


def contexto_grupo(contexto, itens, desatualizados):
    if not isinstance(contexto, dict):
        return contexto
    novo = deepcopy(contexto)
    referencias = {x.get('referencia'): f'curriculo_{n:03d}' for n,x in enumerate(itens,1)}
    selecionados = []
    for s in novo.get('selecionados', []):
        if s.get('estado') == 'extraido':
            if s.get('referencia') not in referencias:
                continue
            s['referencia'] = referencias[s['referencia']]
        elif desatualizados:
            continue  # Associação incerta permanece no pacote de diagnóstico.
        selecionados.append(s)
    original = contexto.get('selecao_lote_original', contexto.get('selecionados', []))
    novo['selecao_lote_original'] = [
        {k:s[k] for k in ('id_fila','nivel_formacao','ano_defesa_informado')}
        for s in original if all(k in s for k in ('id_fila','nivel_formacao','ano_defesa_informado'))]
    novo.update(selecionados=selecionados, grupo_armazenamento='desatualizados' if desatualizados else 'regulares',
                total_planejado=len(selecionados), total_extraido=len(itens), completo=len(selecionados)==len(itens))
    return novo


def localizar_componentes(selecionados, pasta):
    from coleta.rascunho_lote import _chave, _ler, _sem_revisao, Rascunho, RascunhoError
    chave = _chave(selecionados)
    encontrados, vistos = [], set()
    pasta = Path(pasta)
    if not pasta.exists():
        return encontrados
    for p in pasta.rglob('lote_*.json'):
        if ('historico' in p.relative_to(pasta).parts or not re.fullmatch(r'lote_[0-9a-f]{32}\.json',p.name)
                or any(parte.startswith(('.rascunho_', '.separacao_', '.organizacao_')) for parte in p.relative_to(pasta).parts)
                or p.is_symlink() or not p.resolve().is_relative_to(pasta.resolve())):
            continue
        original = p.read_bytes(); pacote = _ler(p, original)
        contexto = pacote['conteudo'].get('contexto_lote', {})
        selecao_original = contexto.get('selecao_lote_original')
        if not selecao_original or not _sem_revisao(p,pacote) or _chave(selecao_original) != chave:
            continue
        parcial = _chave(contexto['selecionados'])
        if not parcial.issubset(chave) or vistos & parcial:
            raise RascunhoError('Há rascunhos separados sobrepostos; nenhum será sobrescrito.')
        vistos |= parcial
        encontrados.append(Rascunho(p,original))
    return encontrados


def organizar_coleta(curriculos, pasta, contexto, *, rascunhos=()):
    """Mescla antes de separar; troca apenas rascunhos ainda sem revisão."""
    from coleta.rascunho_lote import (_ler, _sem_revisao, _chave, _mesclar_rascunho,
                                     bloquear_pacotes, RascunhoError)
    from coleta.pacote_validacao import preparar_pacote_validacao, gerar_pacote_validacao, pasta_por_ano
    from coleta.validacao import calcular_hash, criar_parecer_pendente
    from tratamento.gravacao import escrever_atomico, transacao_gravacao
    pasta = Path(pasta)
    pasta.mkdir(parents=True,exist_ok=True)
    anteriores = []
    with ExitStack() as pilha:
        for pai in sorted({r.caminho.parent.resolve() for r in rascunhos} | {pasta.resolve()},key=str):
            pilha.enter_context(bloquear_pacotes(pai))
        por_id, selecionados, chaves = {}, {}, set()
        for r in rascunhos:
            if (not r.caminho.resolve().is_relative_to(pasta.resolve()) or r.caminho.is_symlink()
                    or r.caminho.read_bytes()!=r.original):
                raise RascunhoError('Um rascunho mudou antes da organização.')
            p = _ler(r.caminho,r.original)
            if not _sem_revisao(r.caminho,p):
                raise RascunhoError('Um rascunho recebeu revisão; original preservado.')
            c = p['conteudo']; chave = _chave(c['contexto_lote']['selecionados'])
            if chaves & chave:
                raise RascunhoError('Há rascunhos sobrepostos; originais preservados.')
            chaves |= chave; anteriores.append((r,p,chave))
            selecionados.update({s['id_fila']:deepcopy(s) for s in c['contexto_lote']['selecionados']})
            for item in c['curriculos']:
                copia=deepcopy(item)
                copia.setdefault('incluido_no_pacote_em',c['criado_em'])
                por_id[item['dados']['origem_fila']['id_fila']] = copia
        combinado = {'criado_em': datetime.now(timezone.utc).isoformat(), 'curriculos':[],
                     'contexto_lote':{'selecionados':[]}}
        for s in contexto['selecionados']:
            antigo = selecionados.get(s['id_fila'], deepcopy(s))
            if s['id_fila'] in por_id:
                item = por_id[s['id_fila']]
                item['referencia'] = f"curriculo_{len(combinado['curriculos'])+1:03d}"
                antigo.update(estado='extraido',referencia=item['referencia'])
                combinado['curriculos'].append(item)
            combinado['contexto_lote']['selecionados'].append(antigo)
        mesclados, novo_contexto, datas, preservados = _mesclar_rascunho(combinado,curriculos,contexto)
        with tempfile.TemporaryDirectory(prefix='.organizacao_',dir=pasta) as tmp:
            if mesclados:
                gerados = preparar_pacote_validacao(mesclados,pasta=Path(tmp),contexto_lote=novo_contexto)
            else:
                gerados = gerar_pacote_validacao([],['Nenhum currículo aprovável; evidências preservadas.'],
                    pasta=Path(tmp),contexto_lote=novo_contexto)
            payloads = [json.loads(p.read_text(encoding='utf-8')) for p in caminhos_pacotes(gerados)]
        plano=[]; reutilizados=set()
        datas_por_id={c['id_lattes']:data for c,data in zip(mesclados,datas)}
        for pacote in payloads:
            c = pacote['conteudo']; chave = _chave(c['contexto_lote']['selecionados'])
            for item in c['curriculos']:
                item['incluido_no_pacote_em']=datas_por_id[item['dados']['id_lattes']]
            iguais = [(r,p) for r,p,k in anteriores if k==chave]
            if iguais:
                r, velho = iguais[0]
                c.update(lote_id=velho['conteudo']['lote_id'],criado_em=velho['conteudo']['criado_em'],
                         atualizado_em=datetime.now(timezone.utc).isoformat())
            pacote['hash_conteudo']=calcular_hash(c);pacote['parecer']=criar_parecer_pendente()
            destino=pasta_por_ano(pasta,c['curriculos'],c.get('contexto_lote'))/f"lote_{c['lote_id']}.json"
            if destino.is_symlink() or not destino.resolve().is_relative_to(pasta.resolve()):
                raise RascunhoError('Destino do pacote fora da pasta de validação.')
            if destino.exists() and not any(destino.resolve()==r.caminho.resolve() for r,_,_ in anteriores):
                raise RascunhoError('Já existe outro pacote no destino; nada sobrescrito.')
            plano.append((destino,json.dumps(pacote,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')))
            reutilizados.add(destino.resolve())
        removidos=[]
        try:
            with transacao_gravacao():
                for r,_,_ in anteriores:
                    if r.caminho.read_bytes()!=r.original or not _sem_revisao(r.caminho,_ler(r.caminho,r.original)):
                        raise RascunhoError('Um rascunho mudou durante a organização.')
                for destino,texto in plano:
                    escrever_atomico(destino,texto)
                for r,_,_ in anteriores:
                    if r.caminho.resolve() in reutilizados:
                        continue
                    arquivo = pasta/'historico'/uuid4().hex/r.caminho.name
                    if not arquivo.resolve().is_relative_to(pasta.resolve()):
                        raise RascunhoError('Histórico fora da pasta de validação.')
                    escrever_atomico(arquivo,r.original)
                    if r.caminho.read_bytes()!=r.original:
                        raise RascunhoError('Um rascunho mudou antes de arquivar.')
                    r.caminho.unlink();removidos.append(r)
        except BaseException:
            for r in removidos:
                if not r.caminho.exists():
                    with r.caminho.open('xb') as f:f.write(r.original)
            raise
    print(f'Pacotes organizados: {len(plano)}; {preservados} currículos anteriores preservados.')
    caminhos=[p for p,_ in plano]
    return caminhos[0] if len(caminhos)==1 else caminhos
