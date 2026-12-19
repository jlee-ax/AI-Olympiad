// The published Week 1 review pins course_core.mjs. Compose the additional
// authoring rules with its public checks without modifying the shared object.
import {courseCore as base} from "./course_core.mjs";

function markedCells(candidate) {
  const cells = new Map();
  for (const [book, notebook] of Object.entries({...candidate.notebooks, teacher: candidate.teacher})) {
    for (const cell of notebook.cells) {
      const ref = book + "/" + cell.id;
      if (!Object.hasOwn(cell.metadata, "tags")) continue;
      const tags = cell.metadata.tags;
      if (!Array.isArray(tags) || !tags.every(t => typeof t === "string" && t.trim())) {
        throw new Error("Invalid cell tags " + ref);
      }
      const labels = new Set(tags.map(t => t.trim().toLowerCase()));
      if (book !== "teacher" && labels.has("solution")) throw new Error("Solution in student book at " + ref);
      if (cell.cell_type === "code") {
        const body = Array.isArray(cell.source) ? cell.source.join("") : cell.source;
        cells.set(ref, {labels, body: body.trim()});
      }
    }
  }
  return cells;
}

function validateCandidate(week, candidate, previous) {
  // The old notebook may be the very item that needs repair.
  const result = base.validateCandidate(week, candidate, previous);
  const cells = markedCells(candidate);
  for (const claim of candidate.coverage) {
    if (!claim.obligation.endsWith(".practical")) continue;
    const key = cells.get(claim.solution);
    if (!key?.labels.has("solution")) continue;
    for (const ref of claim.assessment) {
      const work = cells.get(ref);
      if (work?.labels.has("response") && work.body === key.body) {
        throw new Error("Student response " + ref + " copies its solution " + claim.solution);
      }
    }
  }
  return result;
}

function checkReview(week, candidate, report, hash, readers, demands = [], toolEvidence = null) {
  // Identify the specific missing pair before the general evidence checks.
  markedCells(candidate);
  const required = candidate.route.units.filter(u => u.tier !== "conditional").flatMap(u => u.cells);
  const order = new Map(required.map((ref, i) => [ref, i]));
  const examples = new Set((candidate.route.provided_examples ?? []).map(item => item.cell));
  const paths = [...candidate.coverage, {
    teaching: [candidate.transfer.principle], assessment: [candidate.transfer.prompt]
  }];
  for (const [key, check] of Object.entries(report?.checks ?? {})) {
    if (!Array.isArray(check?.cells)) continue;  // The base validator rejects malformed entries.
    const cited = new Set(check.cells.filter(ref => order.has(ref)));
    const citesPair = ({teaching, assessment}) => teaching.some(from => cited.has(from) &&
      assessment.some(to => cited.has(to) && !examples.has(to) && order.get(from) < order.get(to)));
    if (key.startsWith("demand.") && check.verdict === "pass") {
      const separate = Object.hasOwn(check, "teaching") || Object.hasOwn(check, "assessment");
      const linked = separate ? citesPair({teaching: [check.teaching], assessment: [check.assessment]})
                              : paths.some(citesPair);
      if (!linked) throw new Error("Demand needs a mandatory explanation and distinct later assessment for " + key);
    }
    const claim = candidate.coverage.find(row => row.obligation === key);
    if (claim && !citesPair(claim)) throw new Error("Review missed obligation evidence " + key);
  }
  return base.checkReview(week, candidate, report, hash, readers, demands, toolEvidence);
}

export const courseCore = {...base, validateCandidate, checkReview};
