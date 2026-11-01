function Invoke-LattesPython {
    param([string[]]$Argumentos)

    $raizProjeto = Split-Path -Parent $PSScriptRoot
    $pythonProjeto = Join-Path $raizProjeto '.venv\Scripts\python.exe'

    Push-Location -LiteralPath $raizProjeto
    try {
        if (Test-Path -LiteralPath $pythonProjeto) {
            & $pythonProjeto @Argumentos
        }
        else {
            & python @Argumentos
        }
    }
    finally {
        Pop-Location
    }
}

function coletar-egressos {
    Invoke-LattesPython -Argumentos @('-m', 'coleta.coletar_egressos')
}

function coletar-lote {
    # Sem parametros: menu interativo, como sempre. Com -Nivel: nenhuma pergunta e
    # um lote por ano em -Anos (ou um unico lote com todos os anos pendentes).
    param(
        [ValidateSet('Mestrado', 'Doutorado')][string]$Nivel,
        [int[]]$Anos,
        [int]$Quantidade,
        [switch]$Simular
    )

    $argumentos = @('-m', 'coleta.coleta_lote_assistida')
    if ($Nivel) { $argumentos += @('--nivel', $Nivel.ToLower()) }
    if ($Anos) { $argumentos += '--anos'; $argumentos += @($Anos | ForEach-Object { "$_" }) }
    if ($Quantidade) { $argumentos += @('--quantidade', "$Quantidade") }
    if ($Simular) { $argumentos += '--simular' }
    Invoke-LattesPython -Argumentos $argumentos
}

function analisar-lote {
    param([switch]$AbrirPasta)

    $raizProjeto = Split-Path -Parent $PSScriptRoot
    $pastaValidacao = Join-Path $raizProjeto 'dados\validacao'
    if (-not (Test-Path -LiteralPath $pastaValidacao)) {
        Write-Host 'Nenhum pacote encontrado.'
        return
    }
    $pacotes = @(Get-ChildItem -LiteralPath $pastaValidacao -File -Recurse |
        Where-Object { $_.Name -match '^lote_[0-9a-f]{32}\.json$' -and $_.FullName -notmatch '[\\/](?:historico|\.(?:rascunho_|separacao_|organizacao_)[^\\/]*)[\\/]' } |
        Sort-Object LastWriteTime -Descending)
    if ($pacotes.Count -eq 0) {
        Write-Host 'Nenhum pacote original encontrado.'
        return
    }
    Write-Host 'Escolha o pacote para enviar ao ChatGPT (mais recentes primeiro):'
    for ($indice = 0; $indice -lt $pacotes.Count; $indice++) {
        $grupo = $pacotes[$indice].DirectoryName.Substring($pastaValidacao.Length).TrimStart([char]92, [char]47)
        Write-Host ('{0} - {1} | {2} | {3}' -f ($indice + 1), $pacotes[$indice].LastWriteTime, $grupo, $pacotes[$indice].Name)
    }
    Write-Host '0 - Cancelar'
    $resposta = Read-Host 'Numero do pacote'
    $numero = 0
    if (-not [int]::TryParse($resposta, [ref]$numero) -or $numero -lt 0 -or $numero -gt $pacotes.Count) {
        Write-Host 'Opcao invalida.'
        return
    }
    if ($numero -eq 0) { return }
    $escolhido = $pacotes[$numero - 1]
    Write-Host ''
    Write-Host 'Anexe este arquivo ao ChatGPT para conferir dados e HTML:'
    Write-Host $escolhido.FullName
    Write-Host ''
    Write-Host 'Solicite APROVADO ou REVISAR e o hash do conteudo conferido.'
    Write-Host 'Este comando apenas localiza o pacote; nao executa analise por IA nem registra aprovacao.'
    if ($AbrirPasta) {
        Invoke-Item -LiteralPath $escolhido.DirectoryName
    }
}

function listar-lotes {
    $raizProjeto = Split-Path -Parent $PSScriptRoot
    $pastaValidacao = Join-Path $raizProjeto 'dados\validacao'

    if (-not (Test-Path -LiteralPath $pastaValidacao)) {
        Write-Host 'Nenhum pacote de validacao encontrado.'
        return
    }

    $pacotes = @(Get-ChildItem -LiteralPath $pastaValidacao -File -Recurse |
        Where-Object { $_.Name -match '^lote_[0-9a-f]{32}\.json$' -and $_.FullName -notmatch '[\\/](?:historico|\.(?:rascunho_|separacao_|organizacao_)[^\\/]*)[\\/]' } |
        Sort-Object LastWriteTime -Descending)

    if ($pacotes.Count -eq 0) {
        Write-Host 'Nenhum pacote original encontrado.'
        return
    }

    $pacotes | Select-Object LastWriteTime, Name, FullName
}

function revisar-lote {
    param(
        [Parameter(Mandatory = $true, Position = 0)]
        [string]$Pacote,

        [Parameter(Mandatory = $true, Position = 1)]
        [ValidatePattern('^[0-9a-fA-F]{64}$')]
        [string]$HashRevisado
    )

    Invoke-LattesPython -Argumentos @(
        '-m', 'coleta.revisar_lote', $Pacote,
        '--hash-revisado', $HashRevisado.ToLowerInvariant()
    )
}

function testar-scraper {
    Invoke-LattesPython -Argumentos @(
        '-m', 'unittest', 'discover', '-s', 'testes', '-p', 'teste_*.py'
    )
}

function auditar-lote {
    param([Parameter(Mandatory = $true, Position = 0)][string]$Pacote)
    Invoke-LattesPython -Argumentos @('-m', 'coleta.auditar_pacote', $Pacote)
}

function triar-lotes {
    # Classifica os pacotes pendentes (REVISAR, ATENCAO ou SEM PENDENCIAS LOCAIS).
    # Nao aprova, nao salva e nao altera a fila.
    param([string]$Pasta)

    $argumentos = @('-m', 'coleta.triagem_pacotes')
    if ($Pasta) { $argumentos += $Pasta }
    Invoke-LattesPython -Argumentos $argumentos
}

function reprocessar-lote {
    param([Parameter(Mandatory = $true, Position = 0)][string]$Pacote)
    Invoke-LattesPython -Argumentos @('-m', 'coleta.reprocessar_pacote', $Pacote)
}

Export-ModuleMember -Function coletar-egressos, coletar-lote, analisar-lote, listar-lotes, revisar-lote, testar-scraper, auditar-lote, triar-lotes, reprocessar-lote
