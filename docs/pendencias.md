# Pendências

> Lista viva. Marcar como concluída (com data) em vez de apagar, para manter o
> histórico auditável. "Quem" indica o responsável pela próxima ação.

## Para fechar agora

- [x] Salvar o lote de 2017 com `revisar-lote` e confirmar o salvamento (usuário, 02/11/2026).
- [x] `testar-scraper`, conferir `git status` e commitar/pushar as alterações de
  01/11/2026 (usuário, 02/11/2026).
- [ ] Apagar `dados/backup_lote_2017_parcial.json`, se tiver sido criado (usuário).
- [x] Coletar 2018 em diante, na ordem da fila (concluído até 2026 em 02/11/2026).

## Coleta

- [ ] 32 pessoas pendentes após a varredura final de 02/11/2026 (achado P de
  `achados.md`): 23 sem resultado na busca e 9 com currículo que não confirma o mestrado.
  Decidir com o professor se vale usar `registrar_nao_localizados` (usuário + Metodologia).
- [ ] Decidir como tratar os 3 casos de mestrado citado só no resumo (MES_0271,
  MES_0280, MES_0292; achado O): manter pendentes ou aceitar o resumo como evidência.
  Aceitar exigiria registro em `decisoes.md` e em `AGENTS.md` (usuário + Metodologia).
- [ ] Decidir se os lotes de 2002–2008 serão reprocessados antes da análise final e
  verificar se já foram salvos nos CSVs (usuário).
- [x] Verificar o estado dos 15 pendentes de 2009 (02/11/2026: 2 seguem pendentes, MES_0072 e MES_0078, sem resultado na busca).

## Filtro de formação e variações da instituição

- [ ] Confirmar se o filtro do Lattes exclui mestrados em andamento. Hipótese
  sustentada por 11 casos em 11 (achado L); falta um teste direto, por exemplo
  comparando a busca com e sem filtro para um caso conhecido (Scraper + Metodologia).
- [ ] Decidir se vale manter um arquivo cumulativo de variantes da instituição
  encontradas em currículos achados só sem filtro (usuário).
- [ ] Se surgirem grafias não reconhecidas (`instituicoes_nao_reconhecidas`),
  decidir com o usuário se entram em `instituicao_e_furb`.
- [ ] Doutorado: tratar só depois de concluir o mestrado (decisão do usuário).

## Melhorias do scraper (só depois de fechar o ano em curso)

- [ ] `coletar-lote` avisar quando houver pacote parcial do mesmo ano e sugerir o
  `retomar_lote`.
- [ ] Guardar também os pré-resumos já conferidos, para encurtar a varredura inicial
  de cada retomada.
- [ ] Mostrar andamento (por exemplo, "113/148") durante a conferência de homônimos.
- [ ] Mensagem final "Confira o pacote em dados/validacao" aparece mesmo sem pacote
  gerado; tornar o texto específico.
- [ ] Se a falha de prévia ou de timeout se repetir: tornar a espera mais tolerante.
  Só com evidência de recorrência.
- [ ] Aviso sonoro de CAPTCHA ainda não foi exercitado em operação real; o detector
  não tem evidência além do relato do operador.

## Perguntas para o professor (Reuniões)

- [ ] Qual ano define a coorte quando período e ano de obtenção divergem?
- [ ] Nomes muito comuns (100+ resultados): manter a varredura completa ou deixar
  pendente?
- [ ] Uso de `registrar_nao_localizados` na análise (32 pessoas pendentes, achado P).
- [ ] Mestrado citado só no resumo do currículo, sem registro de formação, vale como
  evidência? (3 casos, achado O.)
- [ ] O filtro do Lattes parece não retornar mestrados em andamento (11 casos); isso
  afeta a forma de coletar a próxima coorte?

## Refatorações deliberadas (não no meio de uma funcionalidade)

- [ ] Fixture central de currículo fictício e contrato dos dados (por exemplo,
  `TypedDict`).
- [ ] Mover o salvamento de `coletar_egressos.py` para módulo próprio e só então
  apagar o `main()` antigo.

## Documentação

- [ ] Manter estes quatro arquivos atualizados a cada avanço relevante.
- [ ] Registrar no Relatório as limitações A–G e L–P de `achados.md`.
