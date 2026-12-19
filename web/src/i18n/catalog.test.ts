import assert from "node:assert/strict";
import test from "node:test";

import {
  catalog,
  certificationLabel,
  distanceLabel,
  enrollmentLabel,
  eventTypeLabel,
  foundLabel,
  jobKindLabel,
  jobStatusLabel,
  regionLabel,
  rejectionLabel,
  runStatusLabel,
  showingLabel,
  sortLabel,
  sourceLabel,
  submissionStatusLabel,
  surfaceLabel,
  t,
  viewLabel,
} from "./catalog.ts";

test("filter codes render as Portuguese labels", () => {
  assert.equal(distanceLabel("half_marathon"), "Meia maratona");
  assert.equal(distanceLabel("short_trail"), "Trail curto");
  assert.equal(regionLabel("mainland"), "Continente");
  assert.equal(enrollmentLabel("sold_out"), "Esgotado");
  assert.equal(viewLabel("list"), "Lista");
  assert.equal(eventTypeLabel("cross_country"), "Corta-mato");
  assert.equal(eventTypeLabel("walk"), "Caminhada");
  assert.equal(sortLabel("name"), "Nome");
  assert.equal(sortLabel("-date"), "Mais recentes");
  assert.equal(foundLabel(1), "1 prova encontrada");
  assert.equal(foundLabel(0), "0 provas encontradas");
  assert.equal(showingLabel(1, 4), "A mostrar 1 de 4");
});

test("every catalog key resolves to Portuguese text", () => {
  for (const key of Object.keys(catalog) as (keyof typeof catalog)[]) {
    assert.ok(t(key).length > 0);
  }
});

test("codes of the API show as text, and an unknown one shows itself", () => {
  assert.equal(certificationLabel("FPA_certified"), "Homologada pela FPA");
  assert.equal(enrollmentLabel("unconfirmed"), "Por confirmar");
  assert.equal(sourceLabel("aaporto"), "AA Porto");
  assert.equal(sourceLabel("nova"), "nova");
  assert.equal(runStatusLabel("warning"), "Com avisos");
  assert.equal(rejectionLabel("past"), "prova passada");
  assert.equal(jobStatusLabel("queued"), "Em fila");
  assert.equal(jobKindLabel("refresh"), "Atualização de provas próximas");
  assert.equal(submissionStatusLabel("pending"), "Pendente");
  assert.equal(surfaceLabel("gravel"), "Gravilha");
  assert.equal(surfaceLabel("mixed"), "");
});
