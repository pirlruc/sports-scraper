import assert from "node:assert/strict";
import test from "node:test";

import { catalog, distanceLabel, enrollmentLabel, eventTypeLabel, foundLabel, regionLabel, showingLabel, sortLabel, t, viewLabel } from "./catalog.ts";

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
