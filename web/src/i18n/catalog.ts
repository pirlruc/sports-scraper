/** Portuguese copy. Keys are stable and covered by the catalog test. */
export const catalog = {
  title: "Calendário de corridas",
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

function text(labels: Record<string, MessageKey>, code: string): string {
  const key = labels[code];
  return key ? t(key) : code;
}
