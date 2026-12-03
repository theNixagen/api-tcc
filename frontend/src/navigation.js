const rotasAntigas = {
  "/acessos": "/movimentacoes/acessos",
  "/eventos": "/movimentacoes/eventos",
  "/relatorios": "/movimentacoes/eventos",
  "/clientes": "/administracao/cameras",
  "/cameras": "/administracao/cameras",
  "/portarias": "/administracao/portarias",
  "/usuarios": "/administracao/usuarios",
  "/perfis": "/administracao/perfis",
  "/auditoria": "/administracao/auditoria",
};

export function resolveRoute(hash) {
  const caminho = hash.replace(/^#/, "").replace(/\/$/, "");
  const leitura = /^\/leituras\/([1-9]\d*)$/.exec(caminho);
  if (leitura) return { area: "leituras", id: leitura[1] };
  const evento = /^\/(?:movimentacoes\/)?eventos\/([1-9]\d*)$/.exec(caminho);
  if (evento) return { area: "movimentacoes", aba: "eventos", id: evento[1] };

  const rota = rotasAntigas[caminho] ?? caminho;
  const grupo = /^\/(movimentacoes|administracao)(?:\/([a-z]+))?$/.exec(rota);
  if (grupo) return { area: grupo[1], aba: grupo[2] };
  if (rota === "/painel" || rota === "/leituras") return { area: rota.slice(1) };
  return {};
}
