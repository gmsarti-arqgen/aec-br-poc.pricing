"use strict";

const SAO_PAULO = { lat: -23.55, lng: -46.63 };
const MUNICIPIO = { south: -24.0, west: -46.9, north: -23.3, east: -46.3 };
const DEBOUNCE_BUSCA_MS = 350;
const DEBOUNCE_RUA_MS = 400;
const MIN_CARACTERES = 3;
const CACHE_MAX = 50;

const $ = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 2 });
const fmtArea = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });

let mapa, marcador;

function debounce(fn, ms) {
  let timer;
  const chamar = (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
  chamar.cancelar = () => clearTimeout(timer);
  return chamar;
}

// ---------- Painel ----------

const VIEWS = ["vazio", "carregando", "erro", "resultado"];

function mostrarView(nome) {
  for (const v of VIEWS) $(`view-${v}`).hidden = v !== nome;
}

function mostrarErro(mensagem, tentar) {
  $("erro-msg").textContent = mensagem;
  $("erro-tentar").hidden = !tentar;
  $("erro-tentar").onclick = tentar;
  mostrarView("erro");
}

function texto(id, valor) {
  $(id).textContent = valor ?? "—";
}

function renderizar(r, endereco) {
  const z = r.zoneamento;
  const lote = r.lote;
  const end = endereco ?? lote?.endereco;
  $("r-endereco").hidden = !end;
  $("r-endereco").textContent = end ?? "";
  $("r-zona").textContent = z.zona ?? "sem zona";
  $("r-zona").classList.toggle("badge--vazio", !z.zona);
  $("r-ambigua").hidden = !z.zona_ambigua;
  texto("r-ca-basico", z.ca_basico == null ? null : fmt.format(z.ca_basico));
  texto("r-ca-maximo", z.ca_maximo == null ? null : fmt.format(z.ca_maximo));
  texto("r-sql", lote?.sql);
  texto("r-area", lote?.area_m2 ? `${fmtArea.format(lote.area_m2)} m²` : null);
  texto("r-macroarea", z.macroarea);
  texto("r-ouc", z.operacao_urbana);
  texto("r-coord", `${r.coordenadas.lat.toFixed(6)}, ${r.coordenadas.lon.toFixed(6)}`);
  $("r-avisos").replaceChildren(...r.avisos.map((a) => {
    const li = document.createElement("li");
    li.textContent = a;
    return li;
  }));
  desenharLote(lote);
  mostrarView("resultado");
}

function desenharLote(lote) {
  mapa.data.forEach((f) => mapa.data.remove(f));
  if (lote) mapa.data.addGeoJson({ type: "Feature", geometry: lote.geometria });
}

$("r-copiar").addEventListener("click", async () => {
  const botao = $("r-copiar");
  try {
    await navigator.clipboard.writeText($("r-coord").textContent);
    botao.setAttribute("aria-label", "Copiado");
    botao.style.color = "var(--azul)";
  } catch {
    botao.setAttribute("aria-label", "Não foi possível copiar");
  }
  setTimeout(() => {
    botao.setAttribute("aria-label", "Copiar coordenadas");
    botao.style.color = "";
  }, 1500);
});

// ---------- Consulta do CA ----------

const cache = new Map();
let consultaAtual = null; // AbortController da consulta em andamento
let ultimo = null; // { resultado, endereco } exibido

function chaveDoPonto(lat, lon) {
  return `${lat.toFixed(5)},${lon.toFixed(5)}`; // ~1 m
}

function guardar(chave, resultado) {
  cache.delete(chave);
  cache.set(chave, resultado);
  if (cache.size > CACHE_MAX) cache.delete(cache.keys().next().value);
}

// Ray casting no anel externo: clique dentro do lote já exibido não precisa de nova consulta.
function dentroDoLoteExibido(lat, lon) {
  const lote = ultimo?.resultado.lote;
  if (!lote?.contem_o_ponto || lote.geometria.type !== "Polygon") return false;
  const anel = lote.geometria.coordinates[0];
  let dentro = false;
  for (let i = 0, j = anel.length - 1; i < anel.length; j = i++) {
    const [xi, yi] = anel[i];
    const [xj, yj] = anel[j];
    if ((yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) dentro = !dentro;
  }
  return dentro;
}

async function consultar(latLng, endereco) {
  const lat = latLng.lat();
  const lon = latLng.lng();
  marcador.setPosition(latLng);

  if (dentroDoLoteExibido(lat, lon)) {
    if (endereco) renderizar(ultimo.resultado, endereco);
    return;
  }
  const chave = chaveDoPonto(lat, lon);
  if (cache.has(chave)) {
    consultaAtual?.abort();
    exibir(cache.get(chave), endereco);
    return;
  }

  consultaAtual?.abort();
  const controle = new AbortController();
  consultaAtual = controle;
  mostrarView("carregando");
  try {
    const resp = await fetch("/api/v1/consulta", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lat, lon }),
      signal: controle.signal,
    });
    if (resp.status === 422) {
      mostrarErro("Ponto fora do município de São Paulo. Escolha um local dentro da cidade.");
      desenharLote(null);
      return;
    }
    if (!resp.ok) throw new Error(`a API respondeu ${resp.status}`);
    const resultado = await resp.json();
    if (controle !== consultaAtual) return; // chegou uma consulta mais nova
    guardar(chave, resultado);
    exibir(resultado, endereco);
  } catch (e) {
    if (e.name === "AbortError") return;
    mostrarErro(`Não foi possível consultar o CA (${e.message}).`, () => consultar(latLng, endereco));
  }
}

function exibir(resultado, endereco) {
  ultimo = { resultado, endereco };
  renderizar(resultado, endereco);
}

// ---------- Busca de endereço (Places API New) ----------

function iniciarBusca({ AutocompleteSuggestion, AutocompleteSessionToken }) {
  const input = $("busca-input");
  const lista = $("busca-lista");
  const spinner = $("busca-spinner");
  const limpar = $("busca-limpar");
  let token = new AutocompleteSessionToken();
  let versao = 0; // descarta respostas de buscas antigas
  let sugestoes = [];
  let ativa = -1;
  let ultimoTexto = "";

  function carregando(sim) {
    spinner.hidden = !sim;
    limpar.hidden = sim || !input.value;
  }

  function fechar() {
    lista.hidden = true;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    ativa = -1;
  }

  function abrir(itens) {
    lista.replaceChildren(...itens);
    lista.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  function mensagem(textoMsg) {
    const li = document.createElement("li");
    li.className = "busca__mensagem";
    li.textContent = textoMsg;
    sugestoes = [];
    abrir([li]);
  }

  function destacar(i) {
    ativa = i;
    [...lista.children].forEach((li, k) => li.setAttribute("aria-selected", String(k === i)));
    if (i >= 0) {
      input.setAttribute("aria-activedescendant", `sugestao-${i}`);
      lista.children[i].scrollIntoView({ block: "nearest" });
    }
  }

  function mostrarSugestoes(lista_) {
    sugestoes = lista_.map((s) => s.placePrediction).filter(Boolean);
    if (!sugestoes.length) return mensagem("Nenhum endereço encontrado em São Paulo.");
    abrir(sugestoes.map((p, i) => {
      const li = document.createElement("li");
      li.id = `sugestao-${i}`;
      li.className = "sugestao";
      li.setAttribute("role", "option");
      li.setAttribute("aria-selected", "false");
      const principal = document.createElement("span");
      principal.className = "sugestao__principal";
      principal.textContent = p.mainText?.text ?? p.text.text;
      const secundario = document.createElement("span");
      secundario.className = "sugestao__secundario";
      secundario.textContent = p.secondaryText?.text ?? "";
      li.append(principal, secundario);
      // mousedown evita que o blur do input feche a lista antes do clique
      li.addEventListener("mousedown", (e) => {
        e.preventDefault();
        selecionar(i);
      });
      return li;
    }));
    ativa = -1;
  }

  const buscar = debounce(async (consulta) => {
    const minha = ++versao;
    carregando(true);
    try {
      const { suggestions } = await AutocompleteSuggestion.fetchAutocompleteSuggestions({
        input: consulta,
        sessionToken: token,
        includedRegionCodes: ["br"],
        locationRestriction: MUNICIPIO,
        language: "pt-BR",
      });
      if (minha === versao) mostrarSugestoes(suggestions);
    } catch {
      if (minha === versao) mensagem("Não foi possível buscar endereços. Tente de novo.");
    } finally {
      if (minha === versao) carregando(false);
    }
  }, DEBOUNCE_BUSCA_MS);

  async function selecionar(i) {
    const previsao = sugestoes[i];
    if (!previsao) return;
    versao++;
    buscar.cancelar();
    fechar();
    input.value = previsao.text.text;
    ultimoTexto = input.value;
    carregando(true);
    try {
      const lugar = previsao.toPlace();
      await lugar.fetchFields({ fields: ["location", "formattedAddress"] });
      token = new AutocompleteSessionToken(); // a sessão termina na escolha
      mapa.panTo(lugar.location);
      mapa.setZoom(19);
      consultar(lugar.location, lugar.formattedAddress);
    } catch {
      mostrarErro("Não foi possível localizar esse endereço.", () => selecionar(i));
    } finally {
      carregando(false);
    }
  }

  input.addEventListener("input", () => {
    const consulta = input.value.trim();
    limpar.hidden = !input.value;
    if (consulta === ultimoTexto) return;
    ultimoTexto = consulta;
    if (consulta.length < MIN_CARACTERES) {
      versao++;
      buscar.cancelar();
      carregando(false);
      fechar();
      return;
    }
    buscar(consulta);
  });

  input.addEventListener("keydown", (e) => {
    if (lista.hidden || !sugestoes.length) {
      if (e.key === "Escape") fechar();
      return;
    }
    if (e.key === "ArrowDown") destacar((ativa + 1) % sugestoes.length);
    else if (e.key === "ArrowUp") destacar((ativa - 1 + sugestoes.length) % sugestoes.length);
    else if (e.key === "Enter") selecionar(ativa >= 0 ? ativa : 0);
    else if (e.key === "Escape") fechar();
    else return;
    e.preventDefault();
  });

  input.addEventListener("blur", fechar);
  input.addEventListener("focus", () => {
    if (sugestoes.length && input.value.trim() === ultimoTexto) abrir([...lista.children]);
  });

  limpar.addEventListener("click", () => {
    input.value = "";
    ultimoTexto = "";
    versao++;
    buscar.cancelar();
    fechar();
    sugestoes = [];
    limpar.hidden = true;
    input.focus();
  });

  input.disabled = false;
}

// ---------- Mapa ----------

async function iniciar() {
  const { Map } = await google.maps.importLibrary("maps");
  mapa = new Map($("mapa"), {
    center: SAO_PAULO,
    zoom: 13,
    clickableIcons: false,
    mapTypeControl: true,
    streetViewControl: true,
    fullscreenControl: false,
    mapTypeControlOptions: { position: google.maps.ControlPosition.TOP_RIGHT },
    // no celular o painel cobre a parte de baixo do mapa
    zoomControlOptions: { position: google.maps.ControlPosition.RIGHT_CENTER },
    streetViewControlOptions: { position: google.maps.ControlPosition.RIGHT_CENTER },
  });
  marcador = new google.maps.Marker({ map: mapa });
  mapa.data.setStyle({ fillColor: "#2563eb", fillOpacity: 0.18, strokeColor: "#2563eb", strokeWeight: 2 });
  mapa.addListener("click", (e) => consultar(e.latLng));

  // no Street View, consulta onde a pessoa parou de andar
  const rua = mapa.getStreetView();
  const consultarRua = debounce(() => {
    if (rua.getVisible()) consultar(rua.getPosition());
  }, DEBOUNCE_RUA_MS);
  rua.addListener("position_changed", consultarRua);

  iniciarBusca(await google.maps.importLibrary("places"));
}

// chamado pelo Google quando a chave é recusada
window.gm_authFailure = () => {
  mostrarErro("A chave do Google Maps foi recusada. Confira as APIs habilitadas e as restrições da chave.");
};

async function carregarGoogle() {
  try {
    const resp = await fetch("/api/v1/config");
    if (!resp.ok) throw new Error(resp.status);
    const { google_maps_api_key: chave } = await resp.json();
    if (!chave) {
      mostrarErro("Defina GOOGLE_MAPS_API_KEY no .env e reinicie a API.");
      return;
    }
    window.iniciarMapa = () => iniciar().catch(() => mostrarErro("Falha ao iniciar o mapa.", () => location.reload()));
    const script = document.createElement("script");
    script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(chave)}&callback=iniciarMapa&loading=async&language=pt-BR&region=BR`;
    script.async = true;
    script.onerror = () => mostrarErro("Não foi possível carregar o Google Maps. Verifique a conexão.", () => location.reload());
    document.head.append(script);
  } catch {
    mostrarErro("A API do projeto não respondeu. Ela está rodando (make api)?", () => location.reload());
  }
}

carregarGoogle();
