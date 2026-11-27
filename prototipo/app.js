"use strict";
/* global L, google */

const $ = (id) => document.getElementById(id);
const brl = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
const brlCurto = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", notation: "compact", maximumFractionDigits: 1 });
const inteiro = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 2 });
const dia = new Intl.DateTimeFormat("pt-BR", { timeZone: "UTC" });
const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const mesAno = (d) => `${MESES[d.getUTCMonth()]}/${String(d.getUTCFullYear()).slice(2)}`;
const m2 = (v) => `${inteiro.format(v)} m²`;
const metros = (v) => (v >= 1000 ? `${decimal.format(v / 1000)} km` : `${inteiro.format(v)} m`);
const data = (iso) => new Date(`${iso}T00:00:00Z`);

const SAO_PAULO = [-23.56, -46.64];
const TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const MUNICIPIO = { south: -24.0, west: -46.9, north: -23.3, east: -46.3 };
const DEBOUNCE_MS = 300;
const MIN_CARACTERES = 3;
const DEMOS = [
  { rotulo: "Rua Clímaco Barbosa, 750", bairro: "Cambuci", lat: -23.566709, lon: -46.614157 },
  { rotulo: "Av. São João, 2074", bairro: "Santa Cecília", lat: -23.535524, lon: -46.652163 },
  { rotulo: "Rua Turiassu, 990", bairro: "Perdizes", lat: -23.532191, lon: -46.672617 },
  { rotulo: "Rua Capepuxis, 530", bairro: "Alto de Pinheiros", lat: -23.55658, lon: -46.712261 },
  { rotulo: "Rua Grécia, 360", bairro: "Jardim Europa", lat: -23.574925, lon: -46.685729 },
  { rotulo: "Rua Dianópolis, 900", bairro: "Mooca", lat: -23.577897, lon: -46.593162 },
  { rotulo: "Rua Aquilino Vidal, 215", bairro: "Penha de França", lat: -23.531783, lon: -46.544719 },
  { rotulo: "Rua das Aroeiras, 101", bairro: "Jabaquara", lat: -23.637596, lon: -46.648294 },
  { rotulo: "Rua Colônia da Glória, 367", bairro: "Vila Mariana", lat: -23.585565, lon: -46.626723 },
  { rotulo: "Rua Pascoal Pais, 422", bairro: "Vila Cordeiro", lat: -23.618127, lon: -46.687299 },
];

function el(tag, attrs = {}, ...filhos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k === "style") n.style.cssText = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v);
  }
  n.append(...filhos.filter((f) => f != null && f !== false));
  return n;
}

function debounce(fn, ms) {
  let timer;
  const chamar = (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
  chamar.cancelar = () => clearTimeout(timer);
  return chamar;
}

function guardar(chave, valor) {
  try { localStorage.setItem(chave, valor); } catch { /* navegação privada */ }
}

function lerGuardado(chave) {
  try { return localStorage.getItem(chave); } catch { return null; }
}

// ---------- Tema ----------

$("tema").addEventListener("click", () => {
  const tema = document.documentElement.dataset.tema === "escuro" ? "claro" : "escuro";
  document.documentElement.dataset.tema = tema;
  guardar("lote-tema", tema);
});

// ---------- Mapa (um só, desde o início) ----------

const mapa = L.map("mapa", { zoomControl: true }).setView(SAO_PAULO, 12);
L.tileLayer(TILES, { attribution: "&copy; OpenStreetMap", maxZoom: 19 }).addTo(mapa);
// infraestrutura por baixo, transações por cima: os dois conjuntos ficam legíveis juntos
mapa.createPane("entorno").style.zIndex = 410;
mapa.createPane("transacoes").style.zIndex = 420;
const camadaTerreno = L.layerGroup().addTo(mapa);
const camadaTransacoes = L.layerGroup().addTo(mapa);
const camadaEntorno = L.layerGroup().addTo(mapa);

$("camada-transacoes").addEventListener("change", (e) => (e.target.checked ? camadaTransacoes.addTo(mapa) : camadaTransacoes.remove()));
$("camada-entorno").addEventListener("change", (e) => (e.target.checked ? camadaEntorno.addTo(mapa) : camadaEntorno.remove()));

function marcarTerreno(lat, lon) {
  camadaTerreno.clearLayers();
  L.marker([lat, lon], { icon: L.divIcon({ className: "", html: '<div class="pino"></div>', iconSize: [14, 14] }), zIndexOffset: 1000 })
    .addTo(camadaTerreno);
}

// ---------- Divisor arrastável entre mapa e painel ----------

const area = $("area");
const divisor = $("divisor");
const PAINEL_MIN = 340;
const MAPA_MIN = 260;
let quadro = 0;

function larguraPainel(px) {
  const largura = Math.round(Math.min(Math.max(px, PAINEL_MIN), area.clientWidth - MAPA_MIN));
  area.style.setProperty("--painel", `${largura}px`);
  cancelAnimationFrame(quadro);
  quadro = requestAnimationFrame(() => mapa.invalidateSize());
  return largura;
}

const salvo = Number(lerGuardado("lote-painel"));
if (salvo) larguraPainel(salvo);

divisor.addEventListener("pointerdown", (e) => {
  divisor.setPointerCapture(e.pointerId);
  divisor.classList.add("arrastando");
  document.body.classList.add("redimensionando");
});
divisor.addEventListener("pointermove", (e) => {
  if (divisor.hasPointerCapture(e.pointerId)) larguraPainel(area.getBoundingClientRect().right - e.clientX);
});
divisor.addEventListener("pointerup", (e) => {
  divisor.releasePointerCapture(e.pointerId);
  divisor.classList.remove("arrastando");
  document.body.classList.remove("redimensionando");
  guardar("lote-painel", $("painel").getBoundingClientRect().width);
});
divisor.addEventListener("dblclick", () => {
  area.style.removeProperty("--painel");
  guardar("lote-painel", "");
  mapa.invalidateSize();
});
divisor.addEventListener("keydown", (e) => {
  const passo = { ArrowLeft: 32, ArrowRight: -32 }[e.key];
  if (!passo) return;
  e.preventDefault();
  guardar("lote-painel", larguraPainel($("painel").getBoundingClientRect().width + passo));
});
window.addEventListener("resize", () => mapa.invalidateSize());

// ---------- Estados do painel ----------

function mostrarEstado(nome) {
  for (const e of ["vazio", "carregando", "erro", "resultado"]) $(`estado-${e}`).hidden = e !== nome;
  $("camadas").hidden = nome !== "resultado";
  $("painel").scrollTop = 0;
}

$("demos").replaceChildren(...DEMOS.map((d) => el("li", {}, el("button",
  { type: "button", onclick: () => iniciarAnalise({ lat: d.lat, lon: d.lon, end: `${d.rotulo} - ${d.bairro}, São Paulo - SP` }) },
  el("span", {}, d.rotulo), el("small", {}, d.bairro)))));

// ---------- Rotas: #/ e #/analise?lat=&lon=&end= (ou ?q=) na mesma tela ----------

let controleAnalise = null;

function iniciarAnalise(params) {
  location.hash = `#/analise?${new URLSearchParams(params)}`;
}

function rotear() {
  const [rota, consulta = ""] = location.hash.replace(/^#\/?/, "").split("?");
  if (rota === "analise") return analisar(new URLSearchParams(consulta));
  controleAnalise?.abort();
  for (const camada of [camadaTerreno, camadaTransacoes, camadaEntorno]) camada.clearLayers();
  mapa.setView(SAO_PAULO, 12);
  $("busca-input").value = "";
  mostrarEstado("vazio");
}

// ---------- Busca no cabeçalho: autocomplete do Google com debounce ----------

let places = null; // biblioteca "places" do Google, quando a chave existe

function iniciarBusca() {
  const input = $("busca-input");
  const lista = $("busca-lista");
  let sugestoes = [];
  let ativa = -1;
  let versao = 0; // descarta respostas de buscas antigas
  let token = null;
  let ultimoTexto = "";

  const fechar = () => {
    lista.hidden = true;
    input.setAttribute("aria-expanded", "false");
    ativa = -1;
  };
  const abrir = (itens) => {
    lista.replaceChildren(...itens);
    lista.hidden = false;
    input.setAttribute("aria-expanded", "true");
  };
  const carregando = (sim) => { $("busca-spinner").hidden = !sim; };
  const destacar = (i) => {
    ativa = i;
    [...lista.children].forEach((li, k) => li.setAttribute("aria-selected", String(k === i)));
  };
  const erro = (texto) => {
    $("busca-erro").textContent = texto;
    $("busca-erro").hidden = !texto;
  };

  async function escolher(i) {
    const previsao = sugestoes[i];
    if (!previsao) return;
    versao++;
    fechar();
    input.value = previsao.text.text;
    ultimoTexto = input.value;
    carregando(true);
    try {
      const lugar = previsao.toPlace();
      await lugar.fetchFields({ fields: ["location", "formattedAddress"] });
      token = null; // a sessão de autocomplete termina na escolha
      iniciarAnalise({ lat: lugar.location.lat(), lon: lugar.location.lng(), end: lugar.formattedAddress });
    } catch {
      erro("Não foi possível localizar esse endereço. Tente outra sugestão.");
    } finally {
      carregando(false);
    }
  }

  const buscar = debounce(async (texto) => {
    const minha = ++versao;
    carregando(true);
    try {
      token ??= new places.AutocompleteSessionToken();
      const { suggestions } = await places.AutocompleteSuggestion.fetchAutocompleteSuggestions({
        input: texto, sessionToken: token, includedRegionCodes: ["br"], locationRestriction: MUNICIPIO, language: "pt-BR",
      });
      if (minha !== versao) return;
      sugestoes = suggestions.map((s) => s.placePrediction).filter(Boolean);
      if (!sugestoes.length) return abrir([el("li", { class: "sugestoes__msg" }, "Nenhum endereço encontrado em São Paulo.")]);
      abrir(sugestoes.map((p, i) => el("li",
        { class: "sugestao", role: "option", "aria-selected": "false", onmousedown: (e) => { e.preventDefault(); escolher(i); } },
        el("strong", {}, p.mainText?.text ?? p.text.text), el("small", {}, p.secondaryText?.text ?? ""))));
    } catch {
      if (minha === versao) abrir([el("li", { class: "sugestoes__msg" }, "Busca de endereços indisponível no momento.")]);
    } finally {
      if (minha === versao) carregando(false);
    }
  }, DEBOUNCE_MS);

  input.addEventListener("input", () => {
    erro("");
    const texto = input.value.trim();
    if (texto === ultimoTexto) return;
    ultimoTexto = texto;
    sugestoes = [];
    if (!places || texto.length < MIN_CARACTERES) {
      versao++;
      buscar.cancelar();
      carregando(false);
      return fechar();
    }
    buscar(texto);
  });

  input.addEventListener("keydown", (e) => {
    if (lista.hidden || !sugestoes.length) return;
    if (e.key === "ArrowDown") destacar((ativa + 1) % sugestoes.length);
    else if (e.key === "ArrowUp") destacar((ativa - 1 + sugestoes.length) % sugestoes.length);
    else if (e.key === "Escape") fechar();
    else return;
    e.preventDefault();
  });
  input.addEventListener("blur", fechar);

  $("form-busca").addEventListener("submit", (e) => {
    e.preventDefault();
    const texto = input.value.trim();
    if (!texto) {
      erro("Informe o endereço do terreno.");
      return input.focus();
    }
    if (sugestoes.length) return escolher(ativa >= 0 ? ativa : 0);
    fechar();
    iniciarAnalise({ q: texto }); // sem sugestão: o backend geocodifica
  });
}

async function carregarGoogle() {
  try {
    const { google_maps_api_key: chave } = await (await fetch("/api/v1/config")).json();
    if (!chave) return;
    await new Promise((ok, falha) => {
      window.googlePronto = ok;
      const s = el("script", { src: `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(chave)}&callback=googlePronto&loading=async&language=pt-BR&region=BR` });
      s.onerror = falha;
      document.head.append(s);
    });
    places = await google.maps.importLibrary("places");
  } catch {
    places = null; // segue sem sugestões: o envio do formulário geocodifica no backend
  }
}

// ---------- Análise: carregamento no próprio painel ----------

const ETAPAS = [
  ["Localizando o lote", "GeoSampa"],
  ["Consultando o zoneamento", "Lei 18.081/2024"],
  ["Buscando vendas de terrenos", "ITBI, últimos 12 meses"],
  ["Filtrando comparáveis", "venda integral, lote ativo"],
  ["Mapeando a infraestrutura", "Google Places"],
  ["Calculando a estimativa", "mediana e quartis"],
];
const ICONE_OK = '<svg class="icone" viewBox="0 0 24 24"><path d="m5 12 5 5 9-10"/></svg>';

async function analisar(params) {
  controleAnalise?.abort();
  const controle = new AbortController();
  controleAnalise = controle;
  const rotulo = params.get("end") ?? params.get("q") ?? "Ponto no mapa";
  $("busca-input").value = rotulo;
  $("carregando-endereco").textContent = rotulo;
  mostrarEstado("carregando");
  for (const camada of [camadaTransacoes, camadaEntorno]) camada.clearLayers();
  if (params.has("lat")) {
    marcarTerreno(Number(params.get("lat")), Number(params.get("lon")));
    mapa.setView([Number(params.get("lat")), Number(params.get("lon"))], 15);
  }

  const itens = ETAPAS.map(([t, s]) => el("li", { class: "etapa" }, el("span", { class: "etapa__icone" }), el("span", {}, t, el("small", {}, s))));
  $("carregando-etapas").replaceChildren(...itens);
  let passo = 0;
  const avancar = () => {
    if (passo > 0) {
      itens[passo - 1].classList.replace("etapa--ativa", "etapa--feita");
      itens[passo - 1].firstChild.innerHTML = ICONE_OK;
    }
    if (passo < itens.length) itens[passo].classList.add("etapa--ativa");
    $("carregando-barra").style.width = `${(passo / itens.length) * 100}%`;
    passo++;
  };
  avancar();
  // as etapas avançam enquanto a API responde; a última só fecha com a resposta
  const relogio = setInterval(() => { if (passo < itens.length) avancar(); }, 600);

  const corpo = params.has("q")
    ? { endereco: params.get("q") }
    : { endereco: params.get("end"), coordenadas: { lat: Number(params.get("lat")), lon: Number(params.get("lon")) } };
  try {
    const resp = await fetch("/api/v1/analise", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo), signal: controle.signal,
    });
    const json = await resp.json();
    if (!resp.ok) throw new Error(typeof json.detail === "string" ? json.detail : "Endereço fora de São Paulo ou inválido.");
    if (controle === controleAnalise) mostrarResultado(json);
  } catch (e) {
    if (e.name === "AbortError") return;
    $("erro-msg").textContent = e.message === "Failed to fetch" ? "A API não respondeu. Ela está rodando (make api)?" : e.message;
    $("erro-tentar").onclick = () => analisar(params);
    mostrarEstado("erro");
  } finally {
    clearInterval(relogio);
  }
}

// ---------- Resultado ----------

let analise = null;
const marcadores = new Map();
let selecionada = null;
let filtro = "comparaveis";

function mostrarResultado(a) {
  analise = a;
  selecionada = null;
  filtro = "comparaveis";
  const { lote, zoneamento: z, estimativa: e } = a;

  $("r-endereco").textContent = a.endereco ?? lote?.endereco ?? "Ponto no mapa";
  $("r-sub").textContent = [lote && `SQL ${lote.sql}`, lote?.area_m2 && `lote de ${m2(lote.area_m2)}`, z.zona && `zona ${z.zona}`]
    .filter(Boolean).join(" · ") || "Sem lote fiscal no ponto";
  $("r-avisos").replaceChildren(...a.avisos.map((t) => el("li", {}, t)));

  renderizarValor(e, lote);
  renderizarZoneamento(z, lote);
  montarMapa();
  renderizarTransacoes();
  renderizarEntorno();
  mostrarEstado("resultado");
}

function renderizarValor(e, lote) {
  $("r-sem-estimativa").hidden = Boolean(e);
  $("r-com-estimativa").hidden = !e;
  if (!e) return;
  const area = lote?.area_m2;
  $("r-m2").textContent = brl.format(e.valor_m2);
  // a mediana vale para o "momento" das vendas comparáveis: mostra o período e a data mediana
  const datas = analise.transacoes.filter((t) => !t.motivo).map((t) => data(t.data)).sort((x, y) => x - y);
  const meio = datas[Math.floor((datas.length - 1) / 2)];
  const periodo = datas.length ? `${mesAno(datas[0])} a ${mesAno(datas[datas.length - 1])}` : "";
  $("r-referencia").replaceChildren(
    "Mediana de vendas de ", el("strong", {}, periodo), " · data de referência ", el("strong", {}, meio ? mesAno(meio) : "—"),
    " · valores declarados, sem correção monetária");
  $("r-total").textContent = area ? brl.format(e.valor_m2 * area) : "—";
  $("r-area-total").textContent = area ? `· lote de ${m2(area)}` : "· área do lote indisponível";
  $("r-min").textContent = `${brl.format(e.p25)}/m²`;
  $("r-max").textContent = `${brl.format(e.p75)}/m²`;
  $("r-min-total").textContent = area ? `total ${brlCurto.format(e.p25 * area)}` : "";
  $("r-max-total").textContent = area ? `total ${brlCurto.format(e.p75 * area)}` : "";
  const forte = (texto) => el("strong", {}, texto);
  $("r-base").replaceChildren(
    "Baseado em ", forte(`${e.n_comparaveis} de ${e.n_encontradas}`), " vendas de terreno num raio de ",
    forte(metros(e.raio_m)), ", nos últimos 12 meses. Confiança ",
    forte(e.confianca.toLowerCase()), ` (dispersão de ${inteiro.format(e.dispersao * 100)}% em torno da mediana).`);
  $("r-faixa-texto").textContent = e.n_fracoes
    ? `${inteiro.format(e.n_fracoes)} vendas de frações de loteamento no raio não entram na análise.` : "";
  desenharDistribuicao(e);
}

const pontosGrafico = new Map(); // transação → círculo no gráfico da faixa

function desenharDistribuicao(e) {
  const comparaveis = analise.transacoes.filter((t) => !t.motivo).sort((a, b) => a.valor_m2 - b.valor_m2);
  const valores = comparaveis.map((t) => t.valor_m2);
  const svg = $("r-distribuicao");
  pontosGrafico.clear();
  if (!valores.length) return svg.replaceChildren();
  const [min, max] = [Math.min(valores[0], e.p25), Math.max(valores[valores.length - 1], e.p75)];
  const x = (v) => 6 + ((v - min) / (max - min || 1)) * 388;
  const no = (tag, attrs) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    return n;
  };
  svg.replaceChildren(
    no("rect", { class: "dist-faixa", x: x(e.p25), y: 4, width: Math.max(x(e.p75) - x(e.p25), 2), height: 34 }),
    no("line", { class: "dist-eixo", x1: 6, x2: 394, y1: 38, y2: 38 }),
    no("line", { class: "dist-mediana", x1: x(e.valor_m2), x2: x(e.valor_m2), y1: 0, y2: 42 }),
    ...comparaveis.map((t, i) => {
      const c = no("circle", { class: "dist-ponto", cx: x(t.valor_m2), cy: 12 + ((i * 7) % 20), r: 3.4, tabindex: 0,
        role: "button", "aria-label": `${t.endereco}, ${brl.format(t.valor_m2)} por m²` });
      c.append(Object.assign(no("title", {}), { textContent: `${t.endereco} · ${brl.format(t.valor_m2)}/m²` }));
      c.addEventListener("click", () => selecionar(t, "grafico"));
      c.addEventListener("keydown", (ev) => { if (ev.key === "Enter") selecionar(t, "grafico"); });
      c.addEventListener("mouseenter", () => destacarPonto(t, true));
      c.addEventListener("mouseleave", () => { if (t !== selecionada) destacarPonto(t, false); });
      pontosGrafico.set(t, c);
      return c;
    }),
  );
  // os valores da faixa ficam sob as bordas da faixa no gráfico
  const pos = (v) => `${(x(v) / 400) * 100}%`;
  Object.assign($("r-min").parentElement.style, { left: pos(e.p25), transform: "translateX(-50%)", alignItems: "center" });
  Object.assign($("r-max").parentElement.style, { left: pos(e.p75), transform: "translateX(-50%)", alignItems: "center" });
}

function renderizarZoneamento(z, lote) {
  const area = lote?.area_m2;
  $("r-zona-sigla").textContent = z.zona ?? "sem zona";
  $("r-zona-nome").textContent = z.nome_zona ?? "Zona não identificada no ponto";
  $("r-ca-basico").textContent = z.ca_basico == null ? "—" : decimal.format(z.ca_basico);
  $("r-ca-maximo").textContent = z.ca_maximo == null ? "—" : decimal.format(z.ca_maximo);
  $("r-to").textContent = z.to_maxima == null ? "—" : `${inteiro.format(z.to_maxima * 100)}%`;
  $("r-gabarito").textContent = z.gabarito ?? "—";
  $("r-area").textContent = area ? m2(area) : "—";
  $("r-potencial").textContent = area && z.ca_maximo != null ? m2(area * z.ca_maximo) : "—";
  $("r-potencial-conta").textContent = area && z.ca_maximo != null ? `${m2(area)} × CA máximo ${decimal.format(z.ca_maximo)}` : "";
  $("r-contexto").textContent = [z.macroarea && `Macroárea ${z.macroarea}`, z.operacao_urbana && `Operação urbana ${z.operacao_urbana}`,
    z.zona_ambigua && "ponto perto da divisa entre zonas"].filter(Boolean).join(" · ");
}

// ---------- Mapa da análise ----------

function montarMapa() {
  const { coordenadas: c, lote, estimativa: e } = analise;
  camadaTerreno.clearLayers();
  const raioM = e?.raio_m ?? 1000;
  L.circle([c.lat, c.lon], { radius: raioM, className: "raio-halo", interactive: false }).addTo(camadaTerreno);
  const raio = L.circle([c.lat, c.lon], { radius: raioM, className: "raio" })
    .bindTooltip(`Raio das transações do ITBI · ${metros(raioM)}`, { sticky: true }).addTo(camadaTerreno);
  // infraestrutura: entorno imediato, raio fixo e menor que o das transações
  L.circle([c.lat, c.lon], { radius: analise.raio_entorno_m, className: "raio-entorno" })
    .bindTooltip(`Raio da infraestrutura · ${metros(analise.raio_entorno_m)}`, { sticky: true }).addTo(camadaTerreno);
  $("leg-raio").textContent = `(${metros(raioM)})`;
  if (lote?.geometria) L.geoJSON(lote.geometria, { style: { className: "lote" }, interactive: false }).addTo(camadaTerreno);
  const centro = lote ? [lote.lat, lote.lon] : [c.lat, c.lon];
  L.marker(centro, { icon: L.divIcon({ className: "", html: '<div class="pino"></div>', iconSize: [14, 14] }), zIndexOffset: 1000 })
    .bindTooltip(lote?.area_m2 ? `Terreno · ${m2(lote.area_m2)}` : "Ponto analisado").addTo(camadaTerreno);

  marcadores.clear();
  for (const t of analise.transacoes) {
    marcadores.set(t, L.circleMarker([t.lat, t.lon], { radius: raioPonto(t), pane: "transacoes", className: t.motivo ? "pt--desc" : "pt--comp" })
      .bindTooltip(`${t.motivo ? "Excluída" : "Considerada"} · ${t.endereco} · ${brl.format(t.valor_m2)}/m²`)
      .on("click", () => selecionar(t, "mapa")));
  }
  camadaEntorno.clearLayers();
  for (const cat of analise.entorno) {
    for (const p of cat.equipamentos) {
      p.marcador = L.circleMarker([p.lat, p.lon], { radius: 3.5, pane: "entorno", className: `pt-cat pt-cat--${cat.id}` })
        .bindTooltip(`${cat.nome} · ${p.nome} · ${metros(p.distancia_m)}`)
        .addTo(camadaEntorno);
    }
  }
  $("camada-transacoes").checked = true;
  $("camada-entorno").checked = true;
  camadaTransacoes.addTo(mapa);
  camadaEntorno.addTo(mapa);
  mapa.invalidateSize();
  mapa.fitBounds(raio.getBounds(), { padding: [16, 16] });
}

function popup(t) {
  return el("div", { class: "popup" },
    el("span", { class: `popup__status ${t.motivo ? "popup__status--desc" : ""}` }, t.motivo ? `Descartada · ${t.motivo}` : "Comparável"),
    el("p", { class: "popup__endereco" }, t.endereco),
    el("p", { class: "popup__m2" }, `${brl.format(t.valor_m2)}/m²`),
    el("dl", {},
      el("dt", {}, "Data"), el("dd", {}, dia.format(data(t.data))),
      el("dt", {}, "Valor declarado"), el("dd", {}, brl.format(t.valor)),
      el("dt", {}, "Área do terreno"), el("dd", {}, m2(t.area_terreno)),
      el("dt", {}, "Bairro (ITBI)"), el("dd", {}, t.bairro),
      el("dt", {}, "SQL"), el("dd", {}, t.sql),
      el("dt", {}, "Distância"), el("dd", {}, metros(t.distancia_m))));
}

// ---------- Transações ----------

function visiveis() {
  if (filtro === "comparaveis") return analise.transacoes.filter((t) => !t.motivo);
  if (filtro === "descartadas") return analise.transacoes.filter((t) => t.motivo);
  return analise.transacoes;
}

function raioPonto(t) {
  return t.motivo ? 5 : 6;
}

function destacarPonto(t, sim) {
  const m = marcadores.get(t);
  m.setRadius(sim ? 9 : raioPonto(t));
  m.getElement()?.classList.toggle("pt--ativo", sim);
  if (sim) m.bringToFront();
  const c = pontosGrafico.get(t);
  if (c) {
    c.classList.toggle("dist-ponto--ativo", sim);
    c.setAttribute("r", sim ? 5.5 : 3.4);
    if (sim) c.parentNode.append(c); // por cima dos vizinhos
  }
  $("r-transacoes").querySelector(`tr[data-sql="${t.sql}"][data-data="${t.data}"]`)?.classList.toggle("realce", sim);
}

function renderizarTransacoes() {
  const lista = visiveis();
  const e = analise.estimativa;
  const descartadas = analise.transacoes.filter((t) => t.motivo).length;
  $("r-transacoes-resumo").textContent = e
    ? `${e.n_encontradas} vendas de terreno inteiro em ${metros(e.raio_m)}.`
    : `${analise.transacoes.length} vendas de terreno inteiro no raio de 3 km, nenhuma comparável.`;
  $("leg-comp").textContent = `(${analise.transacoes.length - descartadas})`;
  $("leg-desc").textContent = `(${descartadas})`;
  document.querySelectorAll(".segmentado button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.filtro === filtro)));

  camadaTransacoes.clearLayers();
  for (const t of lista) camadaTransacoes.addLayer(marcadores.get(t));

  $("r-transacoes").replaceChildren(...(lista.length ? lista.map((t) => el("tr",
    { class: t.motivo ? "desc" : "", tabindex: "0", "aria-selected": String(t === selecionada),
      "data-sql": t.sql, "data-data": t.data,
      onclick: () => selecionar(t, "tabela"), onkeydown: (ev) => { if (ev.key === "Enter") selecionar(t, "tabela"); },
      onmouseenter: () => destacarPonto(t, true), onmouseleave: () => { if (t !== selecionada) destacarPonto(t, false); } },
    el("td", { class: "end" }, el("i", { class: `ponto ${t.motivo ? "ponto--desc" : "ponto--comp"}` }), t.endereco,
      t.motivo && el("small", {}, `Excluída: ${t.motivo.toLowerCase()}`)),
    el("td", {}, dia.format(data(t.data))),
    el("td", { class: "num" }, m2(t.area_terreno)),
    el("td", { class: "num col-valor" }, brlCurto.format(t.valor)),
    el("td", { class: "num" }, brl.format(t.valor_m2)),
    el("td", { class: "num" }, metros(t.distancia_m))))
    : [el("tr", { class: "vazio" }, el("td", { colspan: 6 }, "Nenhuma transação neste filtro."))]));
}

function selecionar(t, origem) {
  if (selecionada && selecionada !== t) destacarPonto(selecionada, false);
  selecionada = t;
  if (!camadaTransacoes.hasLayer(marcadores.get(t))) {
    filtro = "todas";
    renderizarTransacoes();
  }
  destacarPonto(t, true);
  const m = marcadores.get(t);
  m.bindPopup(popup(t), { maxWidth: 300 }).openPopup();
  const lista = visiveis();
  const linhas = [...$("r-transacoes").children];
  linhas.forEach((tr, i) => tr.setAttribute("aria-selected", String(lista[i] === t)));
  if (origem !== "tabela") linhas[lista.indexOf(t)]?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  if (origem !== "mapa") mapa.panTo(m.getLatLng());
}

document.querySelectorAll(".segmentado button").forEach((b) => b.addEventListener("click", () => {
  filtro = b.dataset.filtro;
  mapa.closePopup();
  renderizarTransacoes();
}));

// ---------- Infraestrutura: todas as categorias visíveis juntas ----------

function renderizarEntorno() {
  if (!analise.entorno.length) {
    return $("r-categorias").replaceChildren(el("p", { class: "categoria__vazio" }, "Infraestrutura indisponível (sem chave do Google)."));
  }
  $("r-categorias").replaceChildren(...analise.entorno.map((cat) => {
    const qtd = cat.equipamentos.length >= 20 ? "20+" : String(cat.equipamentos.length);
    const itens = cat.equipamentos.slice(0, 8).map((p) => el("li", {
      onmouseenter: () => realcarEquipamento(p, true), onmouseleave: () => realcarEquipamento(p, false),
    }, el("span", {}, p.nome), el("span", {}, metros(p.distancia_m))));
    return el("div", { class: "categoria" },
      el("div", { class: "categoria__topo" },
        el("i", { class: "categoria__cor", style: `background: var(--cat-${cat.id})` }),
        el("span", { class: "categoria__nome" }, cat.nome),
        el("span", { class: "categoria__qtd" }, qtd, el("small", {}, "em 1 km"))),
      itens.length ? el("ul", {}, ...itens) : el("p", { class: "categoria__vazio" }, "Nenhum equipamento no raio."));
  }));
}

function realcarEquipamento(p, sim) {
  p.marcador.setRadius(sim ? 7 : 4);
  p.marcador.getElement()?.classList.toggle("pt-cat--ativo", sim);
  if (sim) p.marcador.bringToFront();
}

iniciarBusca();
carregarGoogle();
window.addEventListener("hashchange", rotear);
rotear();
