import { mkdirSync, readFileSync, writeFileSync } from "node:fs";

const lcov = readFileSync("coverage/lcov.info", "utf8");
let linesHit = 0;
let linesFound = 0;
let branchesHit = 0;
let branchesFound = 0;
for (const line of lcov.split("\n")) {
  if (line.startsWith("DA:")) {
    linesFound += 1;
    if (line.split(",")[1] !== "0") {
      linesHit += 1;
    }
  }
  if (line.startsWith("BRDA:")) {
    branchesFound += 1;
    const taken = line.split(",")[3];
    if (taken && taken !== "-" && taken !== "0") {
      branchesHit += 1;
    }
  }
}
const pct = (hit, found) => (found === 0 ? 100 : Math.round((hit / found) * 10000) / 100);
const linePct = pct(linesHit, linesFound);
const summary = {
  total: {
    lines: { pct: linePct },
    statements: { pct: linePct },
    branches: { pct: pct(branchesHit, branchesFound) },
  },
};
mkdirSync("coverage", { recursive: true });
writeFileSync("coverage/coverage-summary.json", `${JSON.stringify(summary, null, 2)}\n`);
