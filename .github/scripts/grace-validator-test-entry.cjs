'use strict';
// Unprivileged fixture-only activation before actual workflow and ruleset IDs exist.
// This never changes checkout files and never runs the controller's CLI against real GitHub.
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const {spawnSync} = require('node:child_process');
const root = path.resolve(__dirname,'../..');
const approval='.github/scripts/grace-approval-gate.cjs';
const source=fs.readFileSync(path.join(root,approval),'utf8');
if (process.env.GRACE_APP_KEY || process.env.GRACE_MAINTAINER_PRIVATE_KEY)
  throw Error('Validator tests must never receive App credentials.');
let dir;
function rewrite(file, values) {
  const p=path.join(dir,file);
  let body=fs.readFileSync(p,'utf8');
  for (const [name,value] of Object.entries(values)) {
    const pending=new RegExp('const '+name+' = (?:false|null);','g');
    const hits=[...body.matchAll(pending)];
    if(hits.length!==1) throw Error('Fixture marker changed: '+name);
    body=body.replace(pending,'const '+name+' = '+value+';');
  }
  fs.writeFileSync(p,body);
}
try {
  let cwd=root;
  if (source.includes('const CONTROLLER_ENABLED = false;')) {
    dir=fs.mkdtempSync(path.join(os.tmpdir(),'grace-dormant-fixture-'));
    fs.mkdirSync(path.join(dir,'.github'),{recursive:true});
    for(const sub of ['scripts','workflows'])
      fs.cpSync(path.join(root,'.github',sub),path.join(dir,'.github',sub),{recursive:true});
    rewrite(approval,{CONTROLLER_ENABLED:'true',TEST_FIXTURE_ONLY:'true',
      VALIDATOR_ID:'900000002',NOTEBOOK_CI_ID:'900000001'});
    rewrite('.github/scripts/grace-candidate-gate.cjs',{CONTROLLER_ENABLED:'true'});
    rewrite('.github/scripts/grace-merge-gate.cjs',{RULESET_ID:'900000003',
      RULESET_UPDATED:"Date.parse('2026-12-24T14:21:56.172+09:00')"});
    rewrite('.github/scripts/grace-live-runner.cjs',{CONTROLLER_ENABLED:'true',TEST_FIXTURE_ONLY:'true'});
    cwd=dir;
    console.log('DORMANT SETUP: synthetic IDs only in isolated test copies; no live operation.');
  }
  const env={PATH:process.env.PATH, HOME:os.tmpdir(), LANG:'C.UTF-8'};
  const child=spawnSync(process.execPath,['--test',approval.replace('.cjs','.test.cjs')],{cwd,env,stdio:'inherit'});
  if(child.error) throw child.error;
  process.exitCode=child.status===0?0:1;
} finally {
  if(dir) fs.rmSync(dir,{recursive:true,force:true});
}
