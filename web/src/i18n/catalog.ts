/** Portuguese copy. Keys are stable and covered by the catalog test. */
export const catalog = {
  title: "Calendário de corridas",
  search: "Pesquisar",
  minKm: "Distância mínima",
  maxKm: "Distância máxima",
  minElev: "Desnível mínimo",
  tabRoad: "Estrada",
  tabTrail: "Trail",
  tabAll: "Todas",
  viewList: "Lista",
  viewCard: "Cartões",
  viewCalendar: "Calendário",
  viewMap: "Mapa",
  regionMainland: "Continente",
  regionMadeira: "Madeira",
  regionAzores: "Açores",
  regionAll: "Todas as regiões",
  enrollment: "Inscrições",
  detail: "Prova",
  results: "Resultados",
  logistics: "Logística",
  calendar: "Prazos",
  subscribe: "Subscrever calendário",
  tracked: "Acompanhamento",
  addAthlete: "Adicionar atleta",
  apiKey: "Chave da API",
  save: "Guardar",
  missingCoords: "Provas sem coordenadas",
  nearMe: "Provas perto de mim",
  useLocation: "Usar a minha localização",
  municipality: "Concelho",
  wholeRegion: "Ver região toda",
  away: "a",
  empty: "Sem provas para estes filtros.",
  km: "km",
  elevation: "Desnível",
  price: "Preço",
  open: "Abertas",
  closing: "A fechar",
  opening: "A abrir",
  district: "Distrito",
  month: "Mês",
  certification: "Certificação",
  cutoff: "Tempo limite",
  aid: "Abastecimentos",
  itra: "ITRA",
  utmb: "UTMB",
  gpx: "GPX",
  timeline: "Janelas de inscrição",
  openingSoon: "A abrir em breve",
  closingWeek: "A fechar esta semana",
  races: "Provas",
  totalKm: "Quilómetros",
  podiums: "Pódios",
  pace: "Ritmo",
  minutes: "min",
  soldOut: "Esgotado",
  distance5k: "5 km",
  distanceUnder10k: "Menos de 10 km",
  distance10k: "10 km",
  distance15k: "15 km",
  distanceHalf: "Meia maratona",
  distanceMarathon: "Maratona",
  distanceOtherRoad: "Outra distância",
  distanceShortTrail: "Trail curto",
  distanceLongTrail: "Trail longo",
  distanceUltra: "Ultra",
  distance100k: "100 km+",
  distanceVertical: "KM vertical",
  modalityWalk: "Caminhada",
  modalityCross: "Corta-mato",
  modalityTrack: "Atletismo",
  modalityOcr: "Obstáculos",
  weekend: "Provas deste fim de semana",
  youth: "Jovens",
  priceMax: "Preço máximo",
  hasResults: "Com resultados",
  sort: "Ordenar",
  sortDate: "Data",
  sortDateDesc: "Mais recentes",
  sortDistance: "Distância",
  sortPrice: "Preço",
  sortName: "Nome",
  foundOne: "1 prova encontrada",
  foundMany: "provas encontradas",
  showing: "A mostrar",
  of: "de",
  loadMore: "Ver mais provas",
  register: "Inscrever",
  official: "Página oficial",
  regulation: "Regulamento",
  addCalendar: "Adicionar ao calendário",
  share: "Partilhar",
  favourite: "Favorita",
  disclaimer: "Confirma os dados junto do organizador.",
  editions: "Outras edições",
  bagDrop: "Guarda-volumes",
  showers: "Chuveiros",
  shuttle: "Transporte",
  meal: "Refeição",
  tshirt: "T-shirt",
  medal: "Medalha",
  agenda: "A minha agenda",
  browserOnly: "Guardadas apenas neste navegador.",
  exportCalendar: "Exportar calendário (.ics)",
  remove: "Remover",
  removeAll: "Remover todas",
  confirm: "Confirmar",
  cancel: "Cancelar",
  clearFilters: "Limpar filtros",
  filters: "Filtros",
  loading: "A carregar provas…",
  errorLoad: "Não foi possível carregar as provas.",
  retry: "Tentar novamente",
  guide: "Guia do atleta",
  news: "Notícias",
  ops: "Estado",
  submit: "Submeter prova",
  copied: "Ligação copiada",
  allDistricts: "Todos os distritos",
  prevMonth: "Mês anterior",
  nextMonth: "Mês seguinte",
  surface: "Superfície",
  maxAltitude: "Altitude máx.",
  maxParticipants: "Limite participantes",
  courseMap: "Mapa do percurso",
  federated: "Federados",
  insurance: "Seguro",
  opsTitle: "Estado dos scrapers",
  database: "Base de dados",
  eventsTotal: "Total de provas",
  sources: "Fontes",
  source: "Fonte",
  lastSuccess: "Último sucesso",
  seen: "Vistas",
  created: "Novas",
  operatorKey: "Chave de operador (apenas em memória)",
  unlock: "Carregar consola",
  triggerSync: "Iniciar sincronização",
  syncQueued: "Sincronização em fila",
  jobs: "Tarefas recentes",
  runs: "Execuções recentes",
  submissions: "Submissões pendentes",
  approve: "Aprovar",
  reject: "Rejeitar",
  submitTitle: "Submeter uma prova",
  submitIntro: "Sugere uma corrida ou trail em Portugal para revisão.",
  raceName: "Nome da prova",
  startDate: "Data",
  eventType: "Modalidade",
  regionLabel: "Região",
  officialUrl: "Página oficial (URL)",
  registrationUrl: "Inscrições (URL)",
  regulamentoUrl: "Regulamento (URL)",
  guiaUrl: "Guia do atleta (URL)",
  organizer: "Organizador",
  notes: "Notas",
  submitButton: "Enviar submissão",
  submitOk: "Submissão registada para revisão.",
  submitError: "Não foi possível enviar a submissão.",
} as const;

type MessageKey = keyof typeof catalog;

export function t(key: MessageKey): string {
  return catalog[key];
}

const distances: Record<string, MessageKey> = {
  "5k": "distance5k",
  under_10k: "distanceUnder10k",
  "10k": "distance10k",
  "15k": "distance15k",
  half_marathon: "distanceHalf",
  marathon: "distanceMarathon",
  other_road: "distanceOtherRoad",
  short_trail: "distanceShortTrail",
  long_trail: "distanceLongTrail",
  ultra_trail: "distanceUltra",
  "100k_plus": "distance100k",
  vertical_km: "distanceVertical",
};

const regions: Record<string, MessageKey> = {
  mainland: "regionMainland",
  madeira: "regionMadeira",
  azores: "regionAzores",
};

const enrollments: Record<string, MessageKey> = {
  open: "open",
  opening_soon: "opening",
  closing_soon: "closing",
  sold_out: "soldOut",
};

const views: Record<string, MessageKey> = {
  list: "viewList",
  card: "viewCard",
  calendar: "viewCalendar",
  map: "viewMap",
};

const eventTypes: Record<string, MessageKey> = {
  road: "tabRoad",
  trail: "tabTrail",
  walk: "modalityWalk",
  cross_country: "modalityCross",
  track: "modalityTrack",
  ocr: "modalityOcr",
};

const sorts: Record<string, MessageKey> = {
  date: "sortDate",
  "-date": "sortDateDesc",
  distance_km: "sortDistance",
  price: "sortPrice",
  name: "sortName",
};

export function distanceLabel(code: string): string {
  return text(distances, code);
}

export function regionLabel(code: string): string {
  return text(regions, code);
}

export function enrollmentLabel(code: string): string {
  return text(enrollments, code);
}

export function viewLabel(code: string): string {
  return text(views, code);
}

export function eventTypeLabel(code: string): string {
  return text(eventTypes, code);
}

export function sortLabel(code: string): string {
  return text(sorts, code);
}

export function foundLabel(total: number): string {
  if (total === 1) {
    return t("foundOne");
  }
  return `${total} ${t("foundMany")}`;
}

export function showingLabel(shown: number, total: number): string {
  return `${t("showing")} ${shown} ${t("of")} ${total}`;
}

function text(labels: Record<string, MessageKey>, code: string): string {
  const key = labels[code];
  return key ? t(key) : code;
}
