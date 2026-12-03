# Endpoints da API

Os caminhos abaixo são da API FastAPI. Pelo Nginx do servidor, use o prefixo `/api`. A referência interativa está em `/api/docs` e o esquema em `/api/openapi.json`.

| Autorização | Rotas | Função |
| --- | --- | --- |
| Pública | `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout` | Iniciar, renovar e encerrar a sessão |
| JWT | `GET /auth/me`, `GET /portarias` | Consultar o perfil atual e as portarias |
| Admin | CRUD em `/portarias`, `/cameras`, `/perfis` e `/usuarios` | Administrar cadastros e permissões |
| Admin | `GET /auditoria` | Consultar a trilha administrativa paginada |
| Chave da câmera | `POST /alpr`, `GET /alpr/fila`, `GET /alpr/{id}`, `POST /alpr/camera/estado` | Enviar uma imagem, acompanhar os envios e informar o estado da câmera |
| Consultar | `GET /operacao` | Painel, fila, câmeras, métricas e alertas |
| Consultar | `GET /eventos/registros`, `GET /eventos/{id}`, `GET /eventos/{id}/auditoria` | Histórico de entradas e saídas, detalhe e trilha do evento |
| Consultar | `GET /eventos`, `GET /eventos/acessos` | Eventos por placa e pareamento de entradas e saídas |
| Consultar | `GET /leituras`, `GET /leituras/fila`, `GET /leituras/{id}`, `GET /leituras/{id}/revisoes` | Histórico, estado da fila, detalhe e revisões |
| Consultar | `GET /leituras/{id}/imagem`, `GET /leituras/deteccoes/{id}/recorte` | Foto e recorte, quando disponíveis |
| Revisar | `POST /leituras/{id}/reprocessar`, `POST /leituras/{id}/revisar`, `POST /leituras/deteccoes/{id}/revisar` | Retentativa e revisão de leituras |
| Revisar | `PATCH /eventos/{id}` | Corrigir a placa de um evento com justificativa |
| Relatórios | `GET /relatorios/acessos-diarios`, `GET /relatorios/{origem}/previa`, `GET /relatorios/{origem}.csv` | Relatório diário e exportação filtrada de `eventos` ou `leituras` |
| Pública | `GET /health/live`, `GET /health/ready` | Verificações de saúde |

O administrador tem todas as permissões de operação. No cadastro de usuário, `permissoes` aceita `consultar`, `revisar` e `relatorios`. A permissão de revisão inclui consulta. O `perfil_id` vincula o operador a um perfil compartilhado e usa as permissões do perfil. O cadastro de câmera recebe `nome`, `chave_hash`, `direcao` (`entrada` ou `saida`) e `portaria_id`. O painel gera a chave e envia apenas seu SHA-256 ao backend.

## Envio, fila e revisão

- Envie `X-Camera-Secret` e o multipart `imagem` ao `POST /alpr`. `capturado_em` aceita ISO 8601 com fuso. O campo `captura_id` aceita UUID. Repetir o UUID na mesma câmera retorna o ID da leitura existente.
- A API devolve HTTP 202 com `id`, `status` e `Location` após guardar a foto. O limite é de 10 MiB. A fila ou o armazenamento indisponível podem retornar 503.
- `POST /alpr/camera/estado` recebe `{"erro": null}` quando a câmera está normal ou uma descrição em caso de falha.
- Leituras de baixa confiança, sem placa ou sem configuração de origem ficam em revisão. A revisão recebe `acao`, `placa` ao aceitar e `motivo`. A correção de um evento recebe `placa` e `motivo`.
- Falhas de inferência são tentadas novamente até o limite da leitura. O reprocessamento manual de um erro exige a imagem e preserva o total de tentativas.

## Filtros e CSV

`/eventos/registros`, `/leituras` e as prévias de relatório aceitam `placa`, `inicio`, `fim`, `portaria_id`, `tipo`, `status`, `resultado`, `limit` e `offset`. Inclua o fuso em `inicio` e `fim`. `tipo` aceita `entrada` ou `saida`. Use a origem `leituras` para exportar também pendências e erros sem evento.

O CSV usa os mesmos filtros da prévia e inclui todas as páginas. As datas exportadas usam `REPORT_TIMEZONE`.
