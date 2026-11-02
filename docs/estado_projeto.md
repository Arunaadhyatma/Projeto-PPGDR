# Estado do projeto

> Atualizado em 02/11/2026. Memória operacional compartilhada entre as frentes
> (Scraper, Análise, Dashboard, Metodologia, Reuniões e Relatório/Artigo).
> Este arquivo não contém dados reais: IDs Lattes, nomes e HTMLs de currículos
> ficam fora do GitHub. Decisões, achados e pendências estão nos outros três
> arquivos desta pasta.

## O que é

O scraper de Lattes é uma infraestrutura para estudar trajetórias de egressos do
PPG em Desenvolvimento Regional (FURB): formação, progressão profissional,
produção acadêmica, impacto, orientações, prêmios e contribuições posteriores à
titulação.

## Como o dado percorre o projeto

1. `coletar-lote` busca os egressos da fila no Lattes (Brave, porta 9222, CAPTCHA
   sempre resolvido manualmente) e gera um **pacote pendente de revisão** em
   `dados/validacao/<ano>`. A fila e os CSVs não são alterados nessa etapa.
2. **Validação independente**: o HTML preservado no pacote é conferido contra o que
   o extrator registrou (formação, vínculos, atividades, produções, orientações,
   prêmios, contagens).
3. `revisar-lote <pacote> <hash>` grava o parecer (aprovado ou revisar) em uma
   cópia ao lado do original, que continua pendente.
4. A **confirmação de salvamento (S) é do usuário**. Só então fila e CSVs mudam.
5. Camada analítica: dados pseudonimizados (`EGR_0001`). O ID Lattes fica apenas
   na camada restrita de identificação.

Se a coleta de um ano parar no meio, retomar com `python -m coleta.retomar_lote
<pacote parcial>`. Rodar `coletar-lote` de novo recomeça do zero.

## Atalhos do PowerShell (`scripts/Lattes.psm1`)

`coletar-lote`, `listar-lotes`, `revisar-lote`, `testar-scraper`, `auditar-lote`,
`triar-lotes`, `reprocessar-lote`. Sem atalho: `retomar_lote`,
`registrar_nao_localizados`, `reconciliar_fila`, `coletar_egressos`.

## Situação da coleta (Mestrado em DR/FURB)

Fonte de verdade: `listar-lotes` e `triar-lotes`. O quadro abaixo registra só o que
foi conferido até a data acima.

| Ano | Situação conhecida |
|-----|--------------------|
| 2002–2008 | Pacotes aprovados. Divergem da reextração atual de prêmios (extrator mais novo); não verificado se já foram salvos nos CSVs. |
| 2009 | 15 pendentes delegados ao agente em 30/10/2026; estado atual não verificado nesta atualização. |
| 2015 | Dois lotes aprovados (3 pessoas; 13 pessoas com 11 extraídas). Duas pessoas seguem pendentes: busca sem resultados. |
| 2016 | Lote completo (16 de 16) aprovado e salvo. |
| 2017 | Lote completo (13 de 13) validado, aprovado e salvo pelo usuário em 02/11/2026. |
| 2018 a 2026 | Coletados com o filtro de formação (variações da instituição e, por último, sem filtro), validados pelo agente e revisados pelo usuário em 01–02/11/2026. Cada ano tem um pacote principal e, quando houve mestrado em andamento, um em `desatualizados`. Conferir o salvamento de cada pacote com `triar-lotes`. |
| Pendentes | 32 pessoas sem currículo associado após a varredura final de 02/11/2026 (23 sem resultado na busca; 9 com currículo que não confirma o mestrado). Ver achado P em `achados.md`. |

## Qualidade

- Suíte automatizada: 953 testes OK em 01/11/2026. Confirmar
  com `testar-scraper` na máquina do usuário antes de cada commit.
- Testes usam HTML e registros fictícios. Currículos reais servem para validação
  manual, nunca como fixtures versionadas.

## Fluxo de trabalho

Etapas pequenas e incrementais. Cada avanço relevante vira commit claro e push antes
da próxima funcionalidade. O usuário faz commit e push; o agente prepara as
mensagens. Regras permanentes para IA estão em `AGENTS.md`.
