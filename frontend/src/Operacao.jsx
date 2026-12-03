import React, { useEffect, useState } from "react";
import { apiFetch, authHeaders, request } from "./api";
import { nomeLeitura } from "./nomesLeitura";

export const data = (valor) => valor ? new Date(valor).toLocaleString("pt-BR") : "—";
const nomes = { online: "Online", offline: "Offline", erro: "Falha de captura", sem_contato: "Aguardando contato" };
const titulos = { consultar: "Consultar", revisar: "Revisar e corrigir", relatorios: "Gerar relatórios" };
const filtrosVazios = { placa: "", inicio: "", fim: "", portaria_id: "", tipo: "", status: "", resultado: "" };

export function Permissoes({ valor, onChange }) {
  const marcadas = valor ?? Object.keys(titulos);
  return <fieldset><legend>Permissões do operador</legend>
    {Object.entries(titulos).map(([id, nome]) => <label className="checkbox" key={id}>
      <input type="checkbox" checked={marcadas.includes(id)} onChange={(e) => {
        const grupo = id === "consultar" ? ["consultar", "revisar"] : [id];
        const permissoes = e.target.checked
          ? [...new Set([...marcadas, id, ...(id === "revisar" ? ["consultar"] : [])])]
          : marcadas.filter((item) => !grupo.includes(item));
        onChange(permissoes);
      }} />{nome}
    </label>)}
  </fieldset>;
}

export function usePortarias(token) {
  const [portarias, setPortarias] = useState([]);
  const [erro, setErro] = useState("");
  useEffect(() => {
    let atual = true;
    request("/portarias", { headers: authHeaders(token) })
      .then((lista) => { if (atual) setPortarias(lista); })
      .catch((error) => { if (atual) setErro(error.message); });
    return () => { atual = false; };
  }, [token]);
  return [portarias, erro];
}

export function EscolherPortaria({ portarias, valor, onChange, obrigatoria = false }) {
  return <label>Portaria<select required={obrigatoria} value={valor ?? ""} onChange={(e) => onChange(e.target.value)}>
    <option value="">{obrigatoria ? "Selecione a portaria" : "Todas"}</option>
    {portarias.map((item) => <option key={item.id} value={item.id}>{item.nome}</option>)}
  </select></label>;
}

export function parametros(filtros) {
  return new URLSearchParams(Object.entries(filtros)
    .filter(([, valor]) => valor)
    .map(([campo, valor]) => [campo, ["inicio", "fim"].includes(campo) ? new Date(valor).toISOString() : valor]));
}

export function FiltrosOperacao({ filtros, onChange, portarias }) {
  return <>
    <label>Placa<input value={filtros.placa} maxLength={10} onChange={(e) => onChange("placa", e.target.value.toUpperCase())} placeholder="ABC1D23" /></label>
    <label>Início<input type="datetime-local" value={filtros.inicio} onChange={(e) => onChange("inicio", e.target.value)} /></label>
    <label>Fim<input type="datetime-local" value={filtros.fim} onChange={(e) => onChange("fim", e.target.value)} /></label>
    <EscolherPortaria portarias={portarias} valor={filtros.portaria_id} onChange={(v) => onChange("portaria_id", v)} />
    {[
      ["tipo", "Movimentação", ["entrada", "saida"]],
      ["status", "Processamento", ["pendente", "processando", "concluida", "erro"]],
      ["resultado", "Resultado", ["aceita", "revisao", "sem_placa", "rejeitada"]],
    ].map(([campo, rotulo, valores]) => <label key={campo}>{rotulo}
      <select value={filtros[campo]} onChange={(e) => onChange(campo, e.target.value)}>
        <option value="">Todos</option>
        {valores.map((v) => <option key={v} value={v}>{nomeLeitura(v)}</option>)}
      </select>
    </label>)}
  </>;
}

export function Paginacao({ offset, total, ir, limite = 50 }) {
  return <div className="pagination">
    <button type="button" disabled={!offset} onClick={() => ir(Math.max(0, offset - limite))}>Anterior</button>
    <span>{total ? offset + 1 : 0}–{Math.min(offset + limite, total)} de {total}</span>
    <button type="button" disabled={offset + limite >= total} onClick={() => ir(offset + limite)}>Próxima</button>
  </div>;
}

export function Registros({ token, podeConsultar, podeExportar }) {
  const [portarias, erroPortaria] = usePortarias(token);
  const [rascunho, setRascunho] = useState(filtrosVazios);
  const [filtros, setFiltros] = useState(filtrosVazios);
  const [escopo, setEscopo] = useState("eventos");
  const origem = podeExportar ? escopo : "eventos";
  const [offset, setOffset] = useState(0);
  const [pagina, setPagina] = useState(null);
  const [erro, setErro] = useState("");
  const [baixando, setBaixando] = useState(false);
  const query = parametros(filtros).toString();
  const base = podeExportar ? `/relatorios/${origem}/previa` : "/eventos/registros";

  useEffect(() => {
    let atual = true;
    setPagina(null);
    setErro("");
    request(`${base}?limit=50&offset=${offset}&${query}`, { headers: authHeaders(token) })
      .then((lista) => { if (atual) setPagina(lista); })
      .catch((error) => { if (atual) setErro(error.message); });
    return () => { atual = false; };
  }, [base, query, offset, token]);

  async function exportar() {
    setBaixando(true);
    setErro("");
    try {
      const resposta = await apiFetch(`/relatorios/${origem}.csv?${query}`, { headers: authHeaders(token) });
      if (!resposta.ok) throw new Error("Falha ao exportar o relatório");
      const url = URL.createObjectURL(await resposta.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = `${origem}.csv`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) { setErro(error.message); }
    finally { setBaixando(false); }
  }

  return <section>
    <form className="form-grid" onSubmit={(e) => { e.preventDefault(); setOffset(0); setFiltros(rascunho); }}>
      {podeExportar && <label>Tipo de registro<select value={origem} onChange={(e) => { setEscopo(e.target.value); setOffset(0); }}>
        <option value="eventos">Eventos</option><option value="leituras">Leituras</option>
      </select></label>}
      <FiltrosOperacao filtros={rascunho} portarias={portarias} onChange={(campo, valor) => setRascunho({ ...rascunho, [campo]: valor })} />
      <button>Filtrar</button>
      <button type="button" className="secondary" onClick={() => { setRascunho(filtrosVazios); setFiltros(filtrosVazios); setOffset(0); }}>Limpar</button>
      {podeExportar && <button type="button" disabled={!pagina?.total || baixando} onClick={exportar}>{baixando ? "Exportando…" : "Exportar CSV"}</button>}
    </form>
    {(erro || erroPortaria) && <p role="alert" className="error">{erro || erroPortaria}</p>}
    {podeExportar && pagina?.resumo && <dl className="leitura-campos">
      <div><dt>Total filtrado</dt><dd>{pagina.total}</dd></div>
      {(origem === "eventos" ? ["entrada", "saida"] : ["pendente", "processando", "concluida", "erro"]).map((status) =>
        <div key={status}><dt>{nomeLeitura(status)}</dt><dd>{pagina.resumo[status] || 0}</dd></div>)}
    </dl>}
    {pagina && <><div className="table-wrap"><table>
      <thead><tr><th>Registro</th><th>Placa</th><th>Captura</th><th>Portaria</th><th>Movimentação</th><th>Status</th><th>Resultado</th></tr></thead>
      <tbody>{pagina.itens.map((item) => <tr key={item.id}>
        <td>{podeConsultar
          ? (origem === "eventos"
            ? <a href={`#/movimentacoes/eventos/${item.id}`}>Evento #{item.id}</a>
            : <a href={`#/leituras/${item.id}`}>Leitura #{item.id}</a>)
          : `#${item.id}`}</td>
        <td>{item.placa || item.placas || "—"}</td><td>{data(item.data_hora || item.capturado_em)}</td>
        <td>{item.portaria || "—"}</td><td>{nomeLeitura(item.tipo_evento || item.direcao)}</td>
        <td>{nomeLeitura(item.status)}</td><td>{nomeLeitura(item.resultado)}</td>
      </tr>)}{!pagina.total && <tr><td colSpan="7">Nenhum registro encontrado.</td></tr>}</tbody>
    </table></div><Paginacao offset={offset} total={pagina.total} ir={setOffset} /></>}
  </section>;
}

export function Foto({ path, alt, token }) {
  const [url, setUrl] = useState("");
  const [erro, setErro] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl;
    (async () => {
      try {
        const response = await apiFetch(path, { headers: authHeaders(token), signal: controller.signal });
        if (!response.ok) throw new Error("Nao foi possivel carregar a foto");
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        objectUrl = URL.createObjectURL(blob);
        setUrl(objectUrl);
      } catch (error) { if (!controller.signal.aborted) setErro(error.message); }
    })();
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [path, token]);
  return erro ? <p className="error">{erro}</p> : url ? <img className="leitura-foto" src={url} alt={alt} /> : <p>Carregando foto...</p>;
}

export function EventoDetalhe({ id, token, podeRevisar }) {
  const [registro, setRegistro] = useState(null);
  const [form, setForm] = useState({ placa: "", motivo: "" });
  const [historico, setHistorico] = useState([]);
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);
  async function carregar() {
    try {
      const [evento, auditoria] = await Promise.all([
        request(`/eventos/${id}`, { headers: authHeaders(token) }),
        request(`/eventos/${id}/auditoria`, { headers: authHeaders(token) }),
      ]);
      setRegistro(evento);
      setHistorico(auditoria);
      setForm({ placa: evento.placa, motivo: "" });
      setErro("");
    } catch (error) { setErro(error.message); }
  }
  useEffect(() => { carregar(); }, [id, token]);

  async function salvar(e) {
    e.preventDefault();
    setSalvando(true);
    try {
      await request(`/eventos/${id}`, { method: "PATCH", headers: authHeaders(token), body: JSON.stringify(form) });
      await carregar();
    } catch (error) { setErro(error.message); }
    finally { setSalvando(false); }
  }
  return <section>
    <header className="page-header"><h2>Evento {id}</h2><a href="#/movimentacoes/eventos">Voltar para registros</a></header>
    {erro && <p role="alert" className="error">{erro}</p>}
    {registro && <article className="edit-panel">
      <dl className="leitura-campos">
        <div><dt>Placa</dt><dd>{registro.placa}</dd></div>
        <div><dt>Movimentação</dt><dd>{nomeLeitura(registro.tipo_evento)}</dd></div>
        <div><dt>Portaria</dt><dd>{registro.portaria || "Não informada"}</dd></div>
        <div><dt>Captura</dt><dd>{data(registro.data_hora)}</dd></div>
        <div><dt>Confiança do OCR</dt><dd>{registro.confianca_ocr == null ? "—" : `${(registro.confianca_ocr * 100).toFixed(1)}%`}</dd></div>
      </dl>
      {(registro.imagem_disponivel || registro.recorte_disponivel) && <div className="evidencias-evento">
        {registro.imagem_disponivel && <div><h3>Foto do veículo</h3>
          <Foto token={token} path={`/leituras/${registro.leitura_id}/imagem`} alt="Foto original do veículo" />
        </div>}
        {registro.recorte_disponivel && <div><h3>Recorte da placa</h3>
          <Foto token={token} path={`/leituras/deteccoes/${registro.metadado_id}/recorte`} alt="Recorte da placa" />
        </div>}
      </div>}
      {registro.leitura_id && <p><a href={`#/leituras/${registro.leitura_id}`}>Ver detalhes da leitura</a></p>}
      {podeRevisar && <form className="form-grid" onSubmit={salvar}>
        <label>Placa corrigida<input required maxLength={10} value={form.placa} onChange={(e) => setForm({ ...form, placa: e.target.value.toUpperCase() })} /></label>
        <label>Justificativa<input required minLength={3} maxLength={1000} value={form.motivo} onChange={(e) => setForm({ ...form, motivo: e.target.value })} /></label>
        <button disabled={salvando || registro.placa === form.placa}>Salvar correção</button>
      </form>}
      <h3>Histórico</h3>
      {historico.length ? <ul>{historico.map((item) => <li key={item.id}>
        {data(item.criado_em)} · {item.usuario} · {item.acao === "corrigir"
          ? `${item.alteracoes.antes.placa} → ${item.alteracoes.depois.placa} · ${item.alteracoes.motivo}` : "Criação do evento"}
      </li>)}</ul> : <p>Sem alterações registradas.</p>}
    </article>}
  </section>;
}

export function PainelOperacao({ token }) {
  const [estado, setEstado] = useState(null);
  const [erro, setErro] = useState("");
  useEffect(() => {
    let atual = true;
    async function carregar() {
      try {
        const valor = await request("/operacao", { headers: authHeaders(token) });
        if (atual) { setEstado(valor); setErro(""); }
      } catch (error) { if (atual) setErro(error.message); }
    }
    carregar();
    const timer = setInterval(carregar, 10000);
    return () => { atual = false; clearInterval(timer); };
  }, [token]);
  return <section>
    <header className="page-header"><h2>Painel</h2><p>Acompanhe o movimento e as condições de operação.</p></header>
    {erro && <p role="alert" className="error">{erro}</p>}
    {estado && <>
      <dl className="leitura-campos">
        {[
          ["Entradas de hoje", estado.entradas], ["Saídas de hoje", estado.saidas],
          ["Em revisão", estado.fila.revisao], ["Aguardando na fila", estado.fila.pendentes],
          ["Processando", estado.fila.processando], ["Com falha", estado.fila.erros],
          ["Tempo médio hoje", estado.tempo_medio_ms == null ? "—" : `${(estado.tempo_medio_ms / 1000).toFixed(1)} s`],
        ].map(([titulo, valor]) => <div key={titulo}><dt>{titulo}</dt><dd>{valor}</dd></div>)}
      </dl>
      {!!estado.alertas.length && <div className="notice" role="status"><strong>Alertas</strong><ul>{estado.alertas.map((item, i) => <li key={i}>{item}</li>)}</ul></div>}
      <h3>Câmeras ativas</h3>
      <div className="table-wrap"><table>
        <thead><tr><th>Câmera</th><th>Portaria</th><th>Estado</th><th>Último contato</th></tr></thead>
        <tbody>{estado.cameras.map((item) => <tr key={item.id}><td>{item.nome}</td>
          <td>{item.portaria || "—"}</td><td>{nomes[item.status]}{item.erro && ` · ${item.erro}`}</td><td>{data(item.ultimo_contato)}</td></tr>)}
          {!estado.cameras.length && <tr><td colSpan="4">Nenhuma câmera ativa.</td></tr>}
        </tbody>
      </table></div>
    </>}
  </section>;
}

export function Cadastros({ token, tipo }) {
  const perfis = tipo === "perfis";
  const rota = `/${tipo}`;
  const singular = perfis ? "perfil" : "portaria";
  const titulo = perfis ? "Perfis de acesso" : "Portarias";
  const descricao = perfis ? "Defina permissões compartilhadas pelos operadores." : "Cadastre os pontos de acesso e vincule as câmeras.";
  const vazio = { nome: "", permissoes: [] };
  const [registros, setRegistros] = useState([]);
  const [edicao, setEdicao] = useState(vazio);
  const [erro, setErro] = useState("");
  async function carregar() {
    try { setRegistros(await request(rota, { headers: authHeaders(token) })); }
    catch (error) { setErro(error.message); }
  }
  useEffect(() => { carregar(); }, [token]);
  async function salvar(e) {
    e.preventDefault();
    setErro("");
    try {
      await request(edicao.id ? `${rota}/${edicao.id}` : rota, {
        method: edicao.id ? "PUT" : "POST", headers: authHeaders(token), body: JSON.stringify(edicao),
      });
      setEdicao(vazio);
      await carregar();
    } catch (error) { setErro(error.message); }
  }
  async function excluir(item) {
    if (!window.confirm(`Excluir o cadastro de ${item.nome}?`)) return;
    setErro("");
    try {
      await request(`${rota}/${item.id}`, { method: "DELETE", headers: authHeaders(token) });
      if (edicao.id === item.id) setEdicao(vazio);
      await carregar();
    } catch (error) { setErro(error.message); }
  }
  return <section>
    <header className="page-header"><h2>{titulo}</h2><p>{descricao}</p></header>
    <form className="form-grid" onSubmit={salvar}>
      <label>Nome<input required maxLength={80} value={edicao.nome} onChange={(e) => setEdicao({ ...edicao, nome: e.target.value })} /></label>
      {perfis && <Permissoes valor={edicao.permissoes} onChange={(permissoes) => setEdicao({ ...edicao, permissoes })} />}
      <button>{edicao.id ? "Salvar" : `Cadastrar ${singular}`}</button>
      {edicao.id && <button type="button" className="secondary" onClick={() => setEdicao(vazio)}>Cancelar</button>}
    </form>
    {erro && <p role="alert" className="error">{erro}</p>}
    <div className="table-wrap"><table><thead><tr><th>Nome</th>{perfis && <th>Permissões</th>}<th>Ações</th></tr></thead>
      <tbody>{registros.map((item) => <tr key={item.id}><td>{item.nome}</td>
        {perfis && <td>{item.permissoes.map((id) => titulos[id]).join(", ") || "Sem permissões"}</td>}
        <td className="actions">
        <button className="secondary small" onClick={() => setEdicao(item)}>Editar</button>
        <button className="danger small" onClick={() => excluir(item)}>Excluir</button>
      </td></tr>)}{!registros.length && <tr><td colSpan={perfis ? 3 : 2}>Nenhum cadastro encontrado.</td></tr>}</tbody>
    </table></div>
  </section>;
}

export function Auditoria({ token }) {
  const [pagina, setPagina] = useState({ itens: [], total: 0 });
  const [offset, setOffset] = useState(0);
  const [erro, setErro] = useState("");
  useEffect(() => {
    request(`/auditoria?offset=${offset}`, { headers: authHeaders(token) }).then(setPagina).catch((error) => setErro(error.message));
  }, [token, offset]);
  const rotulos = { cameras: "Câmera", usuarios: "Usuário", perfis: "Perfil", portarias: "Portaria", eventos: "Evento", leituras: "Leitura" };
  const acoes = { criar: "Criação", editar: "Edição", excluir: "Exclusão", corrigir: "Correção", aceitar: "Aceitação", rejeitar: "Rejeição" };
  const campos = { nome: "Nome", direcao: "Direção", ativo: "Ativo", portaria_id: "ID da portaria", perfil_id: "ID do perfil", username: "Usuário", papel: "Perfil", permissoes: "Permissões", senha_alterada: "Senha alterada", placa: "Placa", tipo: "Movimentação", leitura_id: "ID da leitura", motivo: "Justificativa", evento_id: "ID do evento" };
  function descrever(valores) {
    return Object.entries(valores ?? {}).map(([campo, valor]) => `${campos[campo] || campo} · ${typeof valor === "boolean" ? (valor ? "Sim" : "Não") : valor ?? "—"}`).join(" | ") || "—";
  }
  return <section>
    <header className="page-header"><h2>Auditoria</h2><p>Alterações efetuadas no sistema.</p></header>
    {erro && <p role="alert" className="error">{erro}</p>}
    <div className="table-wrap"><table><thead><tr><th>Horário</th><th>Responsável</th><th>Registro</th><th>Ação</th><th>Alterações</th></tr></thead>
      <tbody>{pagina.itens.map((item) => <tr key={item.id}><td>{data(item.criado_em)}</td><td>{item.usuario}</td>
        <td>{rotulos[item.entidade] || item.entidade} #{item.registro_id}</td><td>{acoes[item.acao] || item.acao}</td>
        <td><details><summary>Ver dados</summary>{("antes" in item.alteracoes) ? <>
          <p>Antes · {descrever(item.alteracoes.antes)}</p><p>Depois · {descrever(item.alteracoes.depois)}</p>
          {item.alteracoes.motivo && <p>{item.alteracoes.motivo}</p>}
        </> : <p>{descrever(item.alteracoes)}</p>}</details></td>
      </tr>)}{!pagina.total && <tr><td colSpan="5">Nenhum registro de auditoria.</td></tr>}</tbody>
    </table></div><Paginacao offset={offset} total={pagina.total} ir={setOffset} />
  </section>;
}
