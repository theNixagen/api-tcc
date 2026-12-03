# Operação e validação

## Operação

O painel mostra entradas e saídas do dia, fila, pendências de revisão, falhas e o último contato das câmeras. As câmeras enviam estado a cada 20 segundos. O painel avisa quando uma câmera fica sem contato por `CAMERA_OFFLINE_SECONDS`, quando informa erro de captura e quando há falhas de processamento ou atraso na fila. Use `/api/health/live` para checar o processo e `/api/health/ready` para checar PostgreSQL, Redis, MinIO e o worker. Configure a monitoração externa na URL HTTPS de prontidão.

Administradores cadastram portarias, câmeras, perfis e usuários e consultam a trilha de auditoria. Operadores podem ter permissões individuais ou herdadas de um perfil para consulta, revisão e relatórios. Conceder revisão inclui o acesso à consulta. A correção exige justificativa e preserva o texto original do OCR. A portaria e a direção são gravadas quando a foto chega. Para uma leitura antiga pendente que ainda não tenha esses campos, a revisão usa a configuração da câmera.

O PostgreSQL é a fonte dos eventos, horários, confianças e referências. O Redis guarda sessões. No MinIO, o original e cada recorte novo ficam criptografados com a chave do backend. As rotas de evidência exigem autenticação, e as respostas de foto usam `Cache-Control: no-store`. O notebook mantém cópias para contingência. Use criptografia de disco no notebook e nos volumes do servidor, inclusive para proteger o banco, os logs, as cópias locais e imagens de instalações antigas.

## Backup e restauração

- Inclua o PostgreSQL e o volume `minio_data` no mesmo ponto de recuperação. Pause o recebimento e aguarde a fila concluir antes de fazer um `pg_dump` e um snapshot consistente do volume MinIO. O Redis contém sessões que podem ser recriadas por login.
- Guarde a chave `EVIDENCE_ENCRYPTION_KEY` num cofre separado do backup dos dados. A chave usada para criptografar uma evidência precisa estar disponível na restauração.
- Teste o retorno em uma instalação isolada. Restaure o dump e os objetos, suba os serviços, confira a prontidão e abra fotos e recortes previamente selecionados. Valide também a consulta, a auditoria e a exportação.
- A retenção do backup precisa acompanhar a política institucional de descarte e de acesso. Oriente operadores sobre finalidade, uso de CSV e acesso às imagens. Restrinja credenciais e registre quem tem acesso às cópias.

## Ensaio de campo

A referência inicial de acurácia exata é **90%**. Valide o limite com a instituição. Prepare imagens rotuladas do ambiente de instalação, separadas por iluminação, chuva, reflexo, sombra, ângulo e distância, com casos de imagem sem placa. Use imagens de amostras diferentes das usadas para ajustar os limites de confiança. O CSV recebe uma imagem por linha e uma placa por cena. Deixe `placa` vazia para os negativos.

```csv
arquivo,placa,condicao
dia/001.jpg,ABC1D23,dia
noite/001.jpg,XYZ1A23,noite
chuva/001.jpg,,negativo_chuva
```

```sh
python scripts/avaliar.py ocr /caminho/amostras.csv --meta 0.90
python scripts/avaliar.py api https://alpr.exemplo.com/api --rota /eventos/registros --amostras 100 --concorrencia 5
```

Defina `ALPR_TEST_TOKEN` para as consultas protegidas. Para medir o registro HTTP na instalação de testes, defina `ALPR_TEST_CAMERA_SECRET` e use `--imagem /caminho/captura.jpg`. Esse modo gera leituras reais na fila do ambiente de teste. O ensaio da API verifica o limite de 2 segundos em cada resposta da amostra e exibe também o p95. Meça em separado o tempo até concluir a leitura, a capacidade da fila e a taxa de erro sob o volume esperado. Rode com o número esperado de câmeras e repita em diferentes períodos.

Meça a meta de **99% de disponibilidade** pelas verificações do endpoint de prontidão no período acordado, desconsiderando manutenções programadas. A instalação de um único servidor reinicia serviços após falha, mas pode parar em caso de falha do host. Registre as datas e duração das falhas, as condições ambientais, o tamanho da amostra, a versão do código e o retorno dos operadores sobre navegação e revisão. As metas e os testes de campo precisam de resultados da instalação real.
