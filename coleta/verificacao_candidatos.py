"""Evidências da seleção por formação, sem associar homônimos por pontuação."""
from copy import deepcopy

from bs4 import BeautifulSoup

from coleta.populacao import (validar_populacao, ForaDaPopulacaoError, normalizar,
                              instituicao_e_furb, curso_e_desenvolvimento_regional)


def descrever_resultado_formacao(registro):
    """Explica a situação ao operador sem modificar a evidência persistida."""
    dados = registro.get('dados', {})
    if registro.get('elegivel'):
        try:
            evidencia = validar_populacao(dados)
        except ForaDaPopulacaoError:
            evidencia = {}
        if evidencia.get('situacao_lattes') == 'Em andamento':
            data = dados.get('ultima_atualizacao_lattes') or 'não informada'
            return ('Mestrado em Desenvolvimento Regional na FURB declarado em andamento no Lattes. '
                    f'Última atualização do currículo: {data}. '
                    'Currículo incluído com essa situação; conclusão não confirmada no Lattes.')
        return 'Mestrado em Desenvolvimento Regional na FURB confirmado.'
    for formacao in dados.get('formacao', []):
        if (normalizar(formacao.get('tipo_formacao')) == 'mestrado'
                and curso_e_desenvolvimento_regional(formacao.get('curso'))
                and instituicao_e_furb(formacao.get('instituicao'))
                and normalizar(formacao.get('situacao')) == 'em andamento'):
            atualizado = dados.get('ultima_atualizacao_lattes')
            data = f' Última atualização do currículo: {atualizado}.' if atualizado else ''
            return ('Mestrado em Desenvolvimento Regional na FURB identificado, mas declarado '
                    'em andamento no Lattes.' + data + ' Conclusão não confirmada; evidência preservada.')
    return 'Formação procurada não confirmada neste currículo. Conferindo os demais resultados.'


class SelecaoPendenteError(RuntimeError):
    """Consulta concluída sem uma associação única comprovada."""
    def __init__(self, relatorio):
        self.verificacao_selecao = deepcopy(relatorio)
        mensagem = (
            'Mais de um currículo confirmou a formação; associação mantida pendente.'
            if relatorio['estado'] == 'ambiguo' else
            'Nenhum currículo confirmou a formação procurada; evidências preservadas.'
        )
        if relatorio['estado'] == 'sem_formacao':
            em_andamento = [descrever_resultado_formacao(x) for x in relatorio['candidatos']
                            if 'declarado em andamento' in descrever_resultado_formacao(x)]
            if em_andamento:
                mensagem = em_andamento[0] + ' Associação mantida pendente.'
        super().__init__(mensagem)


def registrar_candidato(candidato, pagina, curriculo, *, nivel='Mestrado'):
    dados = deepcopy({k: v for k, v in curriculo.items()
                      if k not in {'html_validacao', 'origem_fila', 'selecao_automatica',
                                   'verificacao_selecao', 'evidencia_populacao'} and not k.startswith('_')})
    try:
        evidencia = validar_populacao(dados)
        if nivel == 'Doutorado' and not any(
            normalizar(f.get('tipo_formacao')) == 'doutorado'
            and curso_e_desenvolvimento_regional(f.get('curso'), 'Doutorado')
            and instituicao_e_furb(f.get('instituicao'))
            and normalizar(f.get('situacao')) == 'concluida' for f in dados.get('formacao', [])):
            raise ForaDaPopulacaoError('Doutorado concluído em Desenvolvimento Regional na FURB não confirmado.')
    except ForaDaPopulacaoError as erro:
        elegivel, motivo = False, str(erro)
    else:
        elegivel = True
        if evidencia.get('situacao_lattes') == 'Em andamento':
            motivo = evidencia['criterio'] + ('; doutorado concluído em Desenvolvimento Regional na FURB confirmado.'
                                              if nivel == 'Doutorado' else '.')
        else:
            motivo = ('Mestrado e doutorado concluídos em Desenvolvimento Regional na FURB confirmados no currículo.'
                      if nivel == 'Doutorado' else
                      'Mestrado concluído em Desenvolvimento Regional na FURB confirmado no currículo.')
    return {'candidato': deepcopy(candidato), 'pagina': pagina, 'dados': dados,
            'html': curriculo.get('html_validacao'), 'elegivel': elegivel, 'motivo': motivo}


def concluir_relatorio(relatorio):
    ids = [x['dados']['id_lattes'] for x in relatorio['candidatos']]
    if len(ids) != len(set(ids)):
        raise ValueError('O mesmo ID Lattes apareceu em resultados distintos da consulta.')
    if len(ids) != relatorio['total_resultados']:
        raise ValueError('A verificação não cobriu todos os resultados da consulta.')
    positivos = [x for x in relatorio['candidatos'] if x['elegivel']]
    relatorio['busca_completa'] = True
    relatorio['estado'] = 'unico' if len(positivos) == 1 else 'ambiguo' if positivos else 'sem_formacao'
    return positivos


def reprocessar_verificacao(relatorio):
    """Atualiza a seleção pela mesma evidência, sem buscar ou inferir anos."""
    from coleta.navegador_lattes import extrair_id_lattes_html, processar_html_curriculo
    novo = deepcopy(relatorio)
    itens = []
    for item in novo['candidatos']:
        html = item['html']
        soup = BeautifulSoup(html, 'html.parser')
        nome = soup.select_one('h2.nome')
        if nome is None or normalizar(nome.get_text(' ', strip=True)) != normalizar(item['candidato']['nome']):
            raise ValueError('O nome do currículo difere do resultado inspecionado.')
        texto = soup.get_text(' ', strip=True)
        identidade = extrair_id_lattes_html(html, texto)
        if identidade != item['dados']['id_lattes']:
            raise ValueError('A identidade da evidência de seleção mudou.')
        registro = {'id_lattes': identidade, **processar_html_curriculo(html, texto), 'html_validacao': html}
        itens.append(registrar_candidato(item['candidato'], item['pagina'], registro,
                                        nivel=novo.get('nivel_formacao', 'Mestrado')))
    novo['candidatos'] = itens
    if relatorio.get('busca_completa') is True:
        concluir_relatorio(novo)
    return novo


def conferir_verificacao(relatorio, *, id_selecionado=None, consulta=None):
    try:
        if (not isinstance(relatorio, dict) or relatorio.get('versao') != 1
                or not isinstance(relatorio.get('consulta'), str) or not relatorio['consulta'].strip()
                or type(relatorio.get('total_resultados')) is not int or relatorio['total_resultados'] < 1
                or type(relatorio.get('busca_completa')) is not bool
                or relatorio.get('nivel_formacao', 'Mestrado') not in {'Mestrado', 'Doutorado'}
                or not isinstance(relatorio.get('candidatos'), list)):
            return ['Evidência da seleção automática inválida.']
        if consulta is not None and normalizar(consulta) != normalizar(relatorio['consulta']):
            return ['A consulta da seleção difere do nome original da fila.']
        if (relatorio.get('estado') not in {'incompleto', 'unico', 'ambiguo', 'sem_formacao'}
                or (relatorio['busca_completa'] is False and relatorio['estado'] != 'incompleto')):
            return ['Estado da seleção automática inválido.']
        for item in relatorio['candidatos']:
            if (not isinstance(item, dict) or type(item.get('pagina')) is not int or item['pagina'] < 1
                    or type(item.get('elegivel')) is not bool or not isinstance(item.get('candidato'), dict)
                    or not isinstance(item['candidato'].get('nome'), str) or not item['candidato']['nome'].strip()
                    or not isinstance(item['candidato'].get('descricao'), str)):
                return ['Registro da seleção automática inválido.']
        novo = reprocessar_verificacao(relatorio)
        if novo != relatorio:
            return ['Evidência da seleção diverge do HTML; reprocesse o pacote.']
        if id_selecionado is not None:
            positivos = [x for x in novo['candidatos'] if x['elegivel']]
            if (novo.get('busca_completa') is not True or novo.get('estado') != 'unico'
                    or len(positivos) != 1 or positivos[0]['dados']['id_lattes'] != id_selecionado):
                return ['A seleção não comprova um único currículo compatível com o coletado.']
        return []
    except (KeyError, TypeError, ValueError, RuntimeError):
        return ['Não foi possível conferir as evidências da seleção com o HTML.']
