import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import test from "node:test";
import {prepareWeek} from "../tools/course_assess.mjs";
import {courseCore as core} from "../tools/course_learning.mjs";
import {compactWorkerRequest, publicOracles} from "../tools/course_authoring.mjs";

const digest = x => createHash("sha256").update(core.stable(x)).digest("hex");
const roles = {author:"writer", reviewer:"reader", examiner:"examiner"};
const week = {
  week:4, sources:["scope"], topics:[{id:"topic", modes:["theory"], assess:true}],
  budget:{theory_minutes:20, noncoding_minutes:20, coding_minutes:80, required_self_study_hours:[8,10]}
};

// Synthetic routes exercise references, not the instructional quality of the text.
function fixture() {
  function book(...ids) {
    return {nbformat:4, nbformat_minor:5, metadata:{}, cells:ids.map(id => ({
      id, source:id, metadata:{}, cell_type:"markdown"
    }))};
  }
  const teacher = book("reference");
  Object.assign(teacher.cells[0], {cell_type:"code", metadata:{tags:["solution"]}, outputs:[], execution_count:null});
  return {
    week:4, action:"create", reason:"Controlled references.",
    notebooks:{main:book("principle","topic"), study:book("prompt","work","extra","choice"), help:book("why","demo")},
    teacher,
    route:{units:[
      {tier:"class", minutes:120, cells:["main/principle","main/topic"]},
      {tier:"homework", minutes:570, cells:["study/prompt","study/work","study/extra","study/choice"]},
      {tier:"conditional", minutes:10, cells:["help/why","help/demo"], trigger:"if needed", returns:"study/work"}
    ]},
    transfer:{principle:"main/principle", prompt:"study/prompt", solution:"teacher/reference", rationale:"Transfer."},
    coverage:[{obligation:"topic.theory", teaching:["main/topic"], assessment:["study/work"], sources:["scope"]}]
  };
}

function review(candidate, demand, official = ["main/topic","study/work"]) {
  const hash = digest(candidate);
  const checks = Object.fromEntries(core.reviewKeys(week).map(k =>
    [k, {verdict:"pass", cells:["main/principle","study/prompt"], finding:"Controlled review."}]));
  checks["topic.theory"] = {verdict:"pass", cells:official, finding:"Controlled topic."};
  checks["demand.source"] = {verdict:"pass", finding:"Controlled demand.", ...demand};
  const report = {reviewer:roles.reviewer, candidate_hash:hash, checks, verdict:checks["demand.source"].verdict};
  return core.checkReview(week, candidate, report, hash, roles, ["demand.source"]);
}

test("an author gets one unchanged baseline on the wire and both versions on a distinct retry", () => {
  const baseline = fixture();
  for (const previous of [baseline, structuredClone(baseline)]) {
    const request = {role:"author", previous, accepted_baseline:baseline, feedback:["retain"]};
    const wire = compactWorkerRequest(request);
    assert.deepEqual(wire, {role:"author", previous_ref:"accepted_baseline", accepted_baseline:baseline, feedback:["retain"]});
    assert.equal(request.previous, previous);
    assert.ok(Buffer.byteLength(JSON.stringify(wire)) < Buffer.byteLength(JSON.stringify(request)));
  }
  const draft = structuredClone(baseline);
  draft.notebooks.study.cells[0].source += " changed";
  for (const request of [
    {role:"author", previous:draft, accepted_baseline:baseline},
    {role:"author", previous:draft, accepted_baseline:null},
    {role:"author", previous:null, accepted_baseline:null},
    {role:"reviewer", previous:baseline, candidate:baseline}
  ]) assert.equal(compactWorkerRequest(request), request);
});

test("solution tags stay in the teacher book and a leaked baseline can still be repaired", () => {
  const clean = fixture();
  clean.notebooks.study.cells[0].metadata.tags = ["question"];
  clean.notebooks.study.cells[1].metadata.tags = ["response"];
  assert.equal(core.validateCandidate(week, clean, null).homework_minutes, 570);
  for (const name of ["main","study","help"]) {
    const bad = structuredClone(clean);
    bad.notebooks[name].cells[0].metadata.tags = ["question","solution"];
    assert.throws(() => core.validateCandidate(week, bad, null), new RegExp("Solution in student book at " + name));
    core.validateCandidate(week, {...clean, action:"revise"}, bad);
  }
});

test("only the paired student response is checked for an exact copy of its marked practical solution", () => {
  const candidate = fixture();
  const practical = {...week, topics:[{id:"topic", modes:["practical"], assess:true}]};
  Object.assign(candidate.coverage[0], {obligation:"topic.practical", solution:"teacher/reference"});
  const answer = candidate.teacher.cells[0];
  answer.source = "def predict(row):\n    return row.id";
  const response = {...answer, id:"work", metadata:{tags:["response"]}, source:["  ",answer.source,"\n"]};
  candidate.notebooks.study.cells[1] = response;
  assert.throws(() => core.validateCandidate(practical, candidate, null), /study\/work copies its solution teacher\/reference/);
  candidate.notebooks.study.cells[2] = {...response, id:"extra"};
  response.source = "# Student workspace";
  core.validateCandidate(practical, candidate, null);
  response.source = answer.source;
  answer.metadata.tags = ["example"];
  core.validateCandidate(practical, candidate, null);
});

test("a passing external demand needs a cited teaching and assessment pair on the required route", () => {
  const candidate = fixture();
  const pair = {cells:["study/choice","study/extra"], teaching:"study/extra", assessment:"study/choice"};
  for (const demand of [
    {cells:["main/principle","study/prompt"]},
    {cells:["help/why","study/work","main/topic","teacher/reference"]},
    pair
  ]) assert.equal(review(candidate, demand), "pass");
  for (const demand of [
    {cells:["help/why","help/demo"]},
    {cells:["main/principle","help/demo"]},
    {cells:["main/topic","study/prompt"]},
    {cells:["main/principle","main/topic","teacher/reference"]},
    {cells:["help/why","help/demo"], teaching:"help/why", assessment:"help/demo"},
    {...pair, assessment:"study/extra"},
    {...pair, teaching:"study/choice", assessment:"study/extra"},
    {...pair, cells:["study/extra","teacher/reference"]}
  ]) assert.throws(() => review(candidate, demand), /mandatory explanation.*demand.source/);
  candidate.route.provided_examples = [{cell:"study/choice", alternative:"study/work", reason:"Demonstration."}];
  assert.throws(() => review(candidate, pair), /mandatory explanation/);
  // A reader can still point to the offending optional cell to withhold approval.
  for (const verdict of ["revise","uncertain"])
    assert.equal(review(candidate, {verdict, cells:["help/demo"]}), verdict);
});

test("one overlapping cell cannot stand in for both sides of an obligation", () => {
  const candidate = fixture();
  candidate.coverage[0].teaching.push("study/work");
  core.validateCandidate(week, candidate, null);
  const demand = {cells:["main/principle","study/prompt"]};
  assert.equal(review(candidate, demand), "pass");
  assert.throws(() => review(candidate, demand, ["study/work"]), /missed obligation evidence/);
});

test("the examiner models a boundary, the blind solver checks it, and legacy three-case suites stay evaluable", async () => {
  // The A measurements in Week 4 Q12. Only p4 distinguishes <= from < at the fitted cut.
  const cases = [
    {id:"p2", kind:"normal", input:8, expected:1},
    {id:"p9", kind:"invariant", base:"p2", input:5, expected:1},
    {id:"p7", kind:"sensitive", base:"p2", input:2, expected:-1},
    {id:"p4", kind:"boundary", input:4, expected:-1}
  ];
  const wrong = cases.map(c => c.input < 4 ? -1 : 1);
  assert.equal(core.evaluateCases(cases.slice(0,3), wrong.slice(0,3)).passed, true);
  assert.deepEqual(core.evaluateCases(cases, wrong).rows.filter(r => !r.passed).map(r => r.id), ["p4"]);
  async function prepare(fault, design=cases) {
    return prepareWeek(week, {scope:{}}, {}, roles, async (_, request) => {
      if (request.role === "examiner") {
        assert.deepEqual(request.format.probes.key.cases.map(c => c.kind).sort(), ["boundary","invariant","normal","sensitive"]);
        return {probes:{transfer:{spec:"Classify at cut 4, including equality in the lower class.",entrypoint:"predict",cases:design}}};
      }
      assert.equal(request.role,"assessor");
      const transfer = request.questions.transfer;
      assert.deepEqual(Object.keys(transfer).sort(), ["entrypoint","inputs","spec"]);
      return {verdict:"pass", finding:"Equality matters.", answers:{transfer:fault ? wrong : transfer.inputs.map(x => x <= 4 ? -1 : 1)}};
    }, digest, "private");
  }
  const packet = await prepare(false);
  assert.deepEqual(Object.keys(publicOracles(week, packet).transfer).sort(), ["entrypoint","spec"]);
  const oldSuite = structuredClone(packet);
  oldSuite.probes.transfer.cases.pop();
  assert.ok(publicOracles(week,oldSuite).transfer);
  await assert.rejects(prepare(false,cases.slice(0,3)), /boundary case/);
  await assert.rejects(prepare(true), /Independent solution disagreed for transfer/);
});
