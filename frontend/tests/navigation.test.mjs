import test from "node:test";
import assert from "node:assert/strict";
import { resolveRoute } from "../src/navigation.js";

test("links de leitura abrem a listagem ou o detalhe", () => {
  assert.deepEqual(resolveRoute("#/leituras"), { area: "leituras" });
  assert.deepEqual(resolveRoute("#/leituras/42/"), { area: "leituras", id: "42" });
});

test("acessos, eventos e relatórios antigos abrem Movimentações", () => {
  assert.deepEqual(resolveRoute("#/acessos"), { area: "movimentacoes", aba: "acessos" });
  assert.deepEqual(resolveRoute("#/eventos"), resolveRoute("#/movimentacoes/eventos"));
  assert.deepEqual(resolveRoute("#/relatorios"), resolveRoute("#/movimentacoes/eventos"));
  assert.deepEqual(resolveRoute("#/eventos/42"), resolveRoute("#/movimentacoes/eventos/42/"));
  assert.deepEqual(resolveRoute("#/movimentacoes/eventos/42"), { area: "movimentacoes", aba: "eventos", id: "42" });
});

test("links antigos de administração conservam a seção", () => {
  for (const aba of ["cameras", "portarias", "usuarios", "perfis", "auditoria"]) {
    assert.deepEqual(resolveRoute(`#/${aba}`), { area: "administracao", aba });
    assert.deepEqual(resolveRoute(`#/${aba}`), resolveRoute(`#/administracao/${aba}`));
  }
  assert.deepEqual(resolveRoute("#/clientes"), resolveRoute("#/administracao/cameras"));
});

test("IDs inválidos não abrem detalhes", () => {
  for (const hash of ["#/leituras/abc", "#/leituras/0", "#/leituras/42/outra", "#/movimentacoes/eventos/0"]) {
    assert.deepEqual(resolveRoute(hash), {});
  }
});
