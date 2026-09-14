from parsers.atuacao_profissional import extrair_atuacao_profissional
from tratamento.normalizacao import normalizar_atuacao_profissional

html = """
<div class="title-wrapper">
    <a name="AtuacaoProfissional" tabindex="29">
        <h1 tabindex="0">Atuação Profissional</h1>
    </a>

    <hr class="separator">

    <div class="layout-cell layout-cell-12 data-cell">

        <div class="inst_back">
            <b>
                Fundação Universidade Regional de Blumenau, FURB, Brasil.
            </b>
        </div>

        <div class="layout-cell layout-cell-3 text-align-right subtit-1">
            <div class="layout-cell-pad-5 text-align-right">
                <b>Vínculo institucional</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5"></div>
        </div>

        <div class="layout-cell layout-cell-3 text-align-right">
            <div class="layout-cell-pad-5 text-align-right">
                <b>2026 - Atual</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5">
                Vínculo: Colaborador,
                Enquadramento Funcional: Pesquisador
            </div>
        </div>

        <div class="layout-cell layout-cell-3 text-align-right">
            <div class="layout-cell-pad-5 text-align-right">
                <b>Outras informações</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5">
                Colaborador do Grupo de Pesquisa Pesquisas em Controle Gerencial.
            </div>
        </div>


        <div class="inst_back">
            <b>
                Universidade Federal de Pelotas, UFPEL, Brasil.
            </b>
        </div>

        <div class="layout-cell layout-cell-3 text-align-right subtit-1">
            <div class="layout-cell-pad-5 text-align-right">
                <b>Vínculo institucional</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5"></div>
        </div>

        <div class="layout-cell layout-cell-3 text-align-right">
            <div class="layout-cell-pad-5 text-align-right">
                <b>2022 - 2022</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5">
                Vínculo: Bolsista,
                Enquadramento Funcional: Pesquisador,
                Regime: Dedicação exclusiva.
            </div>
        </div>

        <div class="layout-cell layout-cell-3 text-align-right">
            <div class="layout-cell-pad-5 text-align-right">
                <b>Outras informações</b>
            </div>
        </div>

        <div class="layout-cell layout-cell-9">
            <div class="layout-cell-pad-5">
                Projeto para criação de unidade Embrapii InovaAgro.
            </div>
        </div>

    </div>
</div>
"""


registros = extrair_atuacao_profissional(html)

registros_normalizados = [
    normalizar_atuacao_profissional(registro)
    for registro in registros
]

print(f"Registros encontrados: {len(registros_normalizados)}")
print()

for numero, registro in enumerate(registros_normalizados, start=1):
    print(f"Registro {numero}")

    for campo, valor in registro.items():
        print(f"{campo}: {valor}")

        print("-" * 80)

assert len(registros_normalizados) == 5

assert len(registros_normalizados) == 2