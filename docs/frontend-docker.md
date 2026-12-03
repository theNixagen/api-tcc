# Frontend no Nginx do servidor

O Nginx existente serve os arquivos React e encaminha `/api/*` ao backend.
O frontend fica na raiz de um dominio ou subdominio exclusivo.

## Build

Com Node instalado, execute na raiz do projeto.

```bash
cd frontend
npm ci
npm run build:server
```

O comando gera `frontend/dist/` com `VITE_API_URL=/api`. O Git ignora essa pasta.
O build usa `/api` mesmo se `.env.local`
apontar para localhost. Essa variavel e usada durante o build, nao em runtime.
O Compose da API já usa `API_ROOT_PATH=/api`, de modo que os links da API e o Swagger respeitam o prefixo.
Como frontend e API usam o mesmo dominio, nao e necessario configurar CORS.

## Arquivos no container Nginx existente

Copie o conteudo de `frontend/dist/` para um diretorio do servidor, como
`/srv/alpr/frontend/`, e adicione este volume ao servico Nginx no Compose dele:

```yaml
volumes:
  - /srv/alpr/frontend:/usr/share/nginx/html/alpr:ro
```

Preserve os demais volumes e configuracoes do seu Nginx. Recrie esse servico
apos adicionar o volume; reload sozinho nao adiciona um volume ao container.

## Rede com o backend

O Nginx deve compartilhar uma rede Docker com `alpr-api`. Descubra a rede
`public` do backend:

```bash
docker inspect alpr-api --format '{{json .NetworkSettings.Networks}}'
```

No Compose do Nginx existente, acrescente essa rede como externa e associe-a
ao servico Nginx, mantendo as redes que ele ja usa:

```yaml
services:
  nginx:
    networks:
      - alpr

networks:
  alpr:
    external: true
    name: nome-do-projeto_public
```

Substitua o nome da rede pelo encontrado no inspect.

## Configuracao do dominio

Adicione as diretivas abaixo ao bloco `server` do domínio no Nginx existente,
preservando a configuração de HTTPS. Substitua os blocos `location` duplicados.

```nginx
root /usr/share/nginx/html/alpr;
index index.html;
client_max_body_size 11m;

location /api/ {
    proxy_pass http://alpr-api:8000/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location / {
    try_files $uri $uri/ /index.html;
}
```

`proxy_pass http://alpr-api:8000/` remove o prefixo `/api/` antes de encaminhar
ao backend. `localhost` dentro do container Nginx apontaria para o proprio Nginx.

Com o backend e o volume disponiveis, valide e recarregue:

```bash
docker exec nome-do-nginx nginx -t
docker exec nome-do-nginx nginx -s reload
curl -I https://alpr.exemplo.com/
curl https://alpr.exemplo.com/api/health/ready
```

Recarregue o Nginx se o container do backend for recriado e mudar de IP.
Para atualizar o frontend, gere um novo build e substitua os arquivos no
diretorio montado, removendo assets antigos que nao sao mais usados.

Referencias: [redes Docker](https://docs.docker.com/compose/how-tos/networking/),
[proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass).
