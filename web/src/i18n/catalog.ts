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
} as const;

type MessageKey = keyof typeof catalog;

export function t(key: MessageKey): string {
  return catalog[key];
}
