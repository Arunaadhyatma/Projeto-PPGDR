# Coleta de currículos Lattes

Inicie o Brave com `--remote-debugging-port=9222`, abra os currículos e resolva o CAPTCHA manualmente. No ambiente virtual do projeto, execute `coletar-egressos` (ou `python -m coleta.coletar_egressos`). O salvamento continua sujeito à confirmação no terminal.

## Conexão com o navegador

A coleta consulta `http://127.0.0.1:9222/json/list` e lê o DOM das abas Lattes por WebSockets CDP individuais. Não usa mais `connect_over_cdp` no fluxo de coleta: essa chamada inicializa todas as abas e pode ficar bloqueada por páginas que não respondem, mesmo quando `/json/version` e o WebSocket funcionam.

Na sessão diagnosticada, comandos de inicialização de duas abas não responderam, enquanto as quatro abas de currículo aceitaram a leitura isolada. A causa interna do travamento dessas duas abas não foi determinada; não é necessário fechá-las para coletar os currículos acessíveis.

Cada aba tem um limite total de 10 segundos para conexão e leitura. Falhas são informadas por número de aba candidata, sem URLs ou identificadores pessoais. As demais continuam sendo processadas; confira os avisos antes de salvar um lote parcial. A coleta não navega, não resolve CAPTCHA e não fecha o navegador. Currículos duplicados são eliminados pelo ID Lattes; somente a camada restrita recebe esse identificador.

A dependência `websocket-client==1.9.0` está em `requirements.txt`. Instale as dependências no ambiente virtual com `python -m pip install -r requirements.txt`.

## Verificação

Execute `python -m unittest discover -s testes -p "teste_*.py"`. Os testes novos cobrem isolamento de falhas, CAPTCHA, deduplicação, limite de leitura, fechamento do socket, atividades, metadados e pseudonimização. A persistência é testada em diretório temporário.
