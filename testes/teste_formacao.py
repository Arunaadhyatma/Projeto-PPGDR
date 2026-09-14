from parsers.formacao import extrair_formacao
from tratamento.normalizacao import normalizar_formacao

html = """
<div class="title-wrapper">
    <a name="FormacaoAcademicaTitulacao" tabindex="27">
        <h1 tabindex="0">Formação acadêmica/titulação</h1>
    </a>
    <hr class="separator">

    <div class="layout-cell layout-cell-12 data-cell">

        <div class="layout-cell layout-cell-3 text-align-right">
            <div class="layout-cell-pad-5 text-align-right">
                <b>2026</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5">
                Graduação em andamento em Ciência de Dados.
                <br class="clear">
                Fundação Universidade Regional de Blumenau, FURB, Brasil.
            </div>
        </div>

        <div class="layout-cell layout-cell-3 text-align-right">
            <div class="layout-cell-pad-5 text-align-right">
                <b>2023</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5">
                Graduação em andamento em Engenharia de Controle e Automação.
                <br class="clear">
                Universidade Federal de Santa Catarina, UFSC, Brasil.
            </div>
        </div>

        <div class="layout-cell layout-cell-3 text-align-right">
            <div class="layout-cell-pad-5 text-align-right">
                <b>2020 interrompida</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5">
                Graduação interrompida em 2023 em Engenharia de Controle e Automação.
                <br class="clear">
                Universidade Federal de Pelotas, UFPEL, Brasil.
                <br class="clear">
                Ano de interrupção: 2023
            </div>
        </div>

        <div class="layout-cell layout-cell-3 text-align-right">
            <div class="layout-cell-pad-5 text-align-right">
                <b>2025</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5">
                Curso técnico/profissionalizante em andamento em Técnico de Desenvolvimento de Sistemas.
                <br class="clear">
                SERVICO NACIONAL DE APRENDIZAGEM COMERCIAL - SENAC, SNACS_PPPROV, Brasil.
            </div>
        </div>

        <div class="layout-cell layout-cell-3 text-align-right">
            <div class="layout-cell-pad-5 text-align-right">
                <b>2016 - 2018</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5">
                Ensino Médio (2º grau).
                <br class="clear">
                Colégio Nova Geração (SP), NG, Brasil.
            </div>
        </div>

    </div>
</div>
"""

registros = extrair_formacao(html)

registros_normalizados = [
    normalizar_formacao(registro)
    for registro in registros
]

print(f"Registros encontrados: {len(registros_normalizados)}")
print()

for numero, registro in enumerate(registros_normalizados, start=1):
    print(f"Registro {numero}")

    for campo, valor in registro.items():
        print(f"{campo}: {valor}")

    print("-" * 80)