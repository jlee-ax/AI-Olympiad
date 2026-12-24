'use strict';
// Unprivileged native tests against the active, actual pinned production code.
// A disabled controller or synthetic fixture-only replacement must not pass.
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const {spawnSync} = require('node:child_process');
const root = path.resolve(__dirname,'../..');
const required = ['grace-approval-gate.cjs','grace-candidate-gate.cjs','grace-live-runner.cjs'];
if (process.env.GRACE_APP_KEY || process.env.GRACE_MAINTAINER_PRIVATE_KEY)
  throw Error('Validator tests must never receive App credentials.');
for (const file of required) {
  const source=fs.readFileSync(path.join(__dirname,file),'utf8');
  if (!source.includes('const CONTROLLER_ENABLED = true;') ||
      source.includes('const TEST_FIXTURE_ONLY = true;'))
    throw Error('Production controller not ready for exact tests.');
}
const {constants:C}=require('./grace-approval-gate.cjs');
const {constants:M}=require('./grace-merge-gate.cjs');
if (!Number.isSafeInteger(C.VALIDATOR_ID) || C.VALIDATOR_ID<=0 ||
    C.EXTRA_CI.some(v=>!Number.isSafeInteger(v.id)||v.id<=0) ||
    !Number.isSafeInteger(M.RULESET_ID) || M.RULESET_ID<=0 || !Number.isFinite(M.RULESET_UPDATED))
  throw Error('Incomplete production identity pins.');
const env={PATH:process.env.PATH, HOME:os.tmpdir(), LANG:'C.UTF-8'};
const child=spawnSync(process.execPath,['--test','.github/scripts/grace-approval-gate.test.cjs'],{cwd:root,env,stdio:'inherit'});
if(child.error) throw child.error;
process.exitCode=child.status===0?0:1;
