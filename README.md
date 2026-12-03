# Controle de acesso por leitura de placas

A webcam e o notebook detectam veículos com YOLO e ByteTrack. O notebook preserva as capturas no disco e sincroniza com a API em segundo plano. A API FastAPI recebe a foto, responde com HTTP 202 e enfileira o reconhecimento. O backend usa o detector `plateDetector.onnx` e o FastPlateOCR com `cct-s-v2-global-model`.

Cada câmera pertence a uma portaria e tem uma direção. Uma leitura aceita gera o evento de entrada ou saída da câmera. Entradas sucessivas preservam a entrada anterior como pendente quando ela fica sem saída correspondente. A interface também exibe saídas isoladas no histórico de eventos. Leituras sem placa ou com baixa confiança ficam pendentes de revisão.

## Produção

O [Compose](compose.yml) executa a API, PostgreSQL, Redis, MinIO e o serviço de migração. As imagens e os recortes novos vão para um bucket privado, com criptografia AES-GCM. O banco guarda as referências, os eventos, as confianças e a auditoria.

Crie o `.env` do backend a partir de [.env.example](.env.example). Em uma instalação existente, acrescente ao arquivo atual as variáveis novas do MinIO.

- Defina `POSTGRES_PASSWORD`, `JWT_SECRET` e `ADMIN_PASSWORD` com valores próprios do ambiente.
- Configure `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY` e `EVIDENCE_ENCRYPTION_KEY`. Gere segredos independentes. Este comando gera uma chave válida para as evidências.

  ```sh
  python -c 'import secrets; print(secrets.token_urlsafe(32) + "=")'
  ```

- Configure `IMAGE_RETENTION_DAYS` conforme a política da instituição. O padrão é 30 dias. A limpeza remove as evidências expiradas e mantém os registros e a auditoria. As imagens pendentes de revisão ficam disponíveis até a decisão.
- Para frontend e API no mesmo domínio, `CORS_ORIGINS=` é suficiente. Use `REPORT_TIMEZONE` para o dia do painel e as datas exportadas em CSV.

```sh
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:8000/health/ready
```

O [guia de frontend e Nginx](docs/frontend-docker.md) mostra o build estático e o proxy HTTPS do servidor. Cadastre as portarias no painel e vincule as câmeras à portaria e à direção. Câmeras antigas conservam suas chaves. Enquanto estiverem sem portaria, as leituras novas dessas câmeras aguardam revisão. Registros antigos sem origem conhecida mantêm o campo de portaria vazio.

O MinIO é construído a partir da versão comunitária fixada no [Dockerfile do MinIO](docker/minio.Dockerfile). As dependências da detecção de placas e do OCR são instaladas na imagem da API.

## Captura com webcam

Crie um ambiente Python próprio do notebook para instalar a versão de OpenCV com interface gráfica.

```sh
python -m pip install ultralytics opencv-python requests python-dotenv
cp .env.deteccao.example .env.deteccao
python script_deteccao.py
```

No `.env.deteccao`, informe `API_URL=https://seu-dominio/api` e `CAMERA_SECRET` com a chave da câmera. A cópia local fica em `capturas_portaria/`. A sincronização retoma automaticamente os envios após falhas e reinícios. O identificador persistido da captura permite repetir o envio sem duplicar a leitura. `CAPTURE_RETENTION_DAYS` controla a limpeza das capturas já enviadas. Fotos pendentes ficam no notebook até a confirmação de recebimento. Capturas de versões anteriores sem identificador continuam preservadas no disco.

## Desenvolvimento e validação

Para rodar a API diretamente em Python, suba PostgreSQL e Redis, instale [requirements.txt](requirements.txt) e aplique as migrações. Sem configuração MinIO, o modo local usa PostgreSQL para a foto e disco para os recortes. O Compose completo requer as credenciais do MinIO e a chave de evidências.

```sh
docker compose up -d postgres redis
python scripts/migrate.py
uvicorn app.main:app --reload
```

```sh
python -m unittest discover -s tests
cd frontend
npm ci
npm test
npm run build:server
```

O build sai em `frontend/dist/`. Consulte a [referência da API](docs/endpoints-api.md) e o [guia de operação e validação](docs/operacao.md). O [comparativo com a proposta](docs/mudancas-proposta-inicial.md) tem como referência a revisão anterior à refatoração.
