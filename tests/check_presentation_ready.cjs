const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const storage = new Map([['sana-data-version','sana-clean-2026-09-27']]);
const nodes = new Map();
const node = selector => {
  if (!nodes.has(selector)) nodes.set(selector, {value:'',textContent:'',hidden:true,disabled:false,checked:false,
    classList:{add(){},remove(){},toggle(){}},style:{setProperty(){}},addEventListener(){},setAttribute(){},focus(){},querySelectorAll:()=>[]});
  return nodes.get(selector);
};
const window = {location:{hostname:'127.0.0.1'}};
const context = vm.createContext({window,document:{querySelector:node,querySelectorAll:()=>[],addEventListener(){},body:{classList:{toggle(){}}}},
  localStorage:{getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,String(v)),removeItem:k=>storage.delete(k)},
  MutationObserver:class{observe(){}},setTimeout:fn=>fn()});
const run = code => vm.runInContext(code,context);
run(fs.readFileSync(path.join(__dirname,'../frontend/tracking.js'),'utf8'));
run(fs.readFileSync(path.join(__dirname,'../frontend/app.js'),'utf8').replace(/\binit\(\);\s*/,''));
run(`loadSummary=async()=>{};loadCalendarForecast=async()=>{};loadTrackerData=async()=>{};
renderCalendar=()=>{};renderCharts=()=>{};updateSelectedDate=()=>{};showToast=()=>{};
apiRequest=async()=>{throw new Error('Disconnected');};`);

async function main(){
  node('#notes').value='Unsaved form text';
  await run('saveLog()');
  assert.equal(run('state.logs.size'),0);
  assert.equal(node('#notes').value,'Unsaved form text');
  assert.match(node('#logMessage').textContent,/Сақтау|сохранить/);
  assert.equal(node('#saveLog').disabled,false);

  storage.set('sana-logs','[{"entry_date":"2026-10-01","notes":"Guest"}]');
  storage.set('sana-auth-token','account-one');storage.set('sana-user-id','1');
  assert.equal(run('readLocalLogs().length'),0);
  storage.set('sana-logs:user:1','[{"entry_date":"2026-10-02","notes":"Owner 1"}]');
  assert.equal(run('readLocalLogs()[0].notes'),'Owner 1');
  storage.set('sana-user-id','2');assert.equal(run('readLocalLogs().length'),0);
  storage.set('sana-pregnancy-checklist:user:1','{"id":true}');
  storage.set('sana-user-id','1');
  assert.equal(run('readPregnancyChecklist().id'),true);
  storage.set('sana-user-id','2');
  assert.equal(run('readPregnancyChecklist().id'),undefined);
  storage.delete('sana-auth-token');storage.delete('sana-user-id');
  assert.equal(run('readLocalLogs()[0].notes'),'Guest');

  const backup = run(`({format:'sana-backup',version:2,logs:[{entry_date:dateKey(today),mood:'happy',energy:'high',symptoms:['none'],notes:'Restored'}],periods:[],tracking:{mode:'cycle'},pregnancyChecklist:{id:true}})`);
  context.backupText=JSON.stringify(backup);
  let requests=0;
  context.request=async()=>{requests++;throw new Error('Disconnected');};
  run('apiRequest=request');
  await run('importBackup({target:{files:[{size:100,text:async()=>backupText}],value:"file"}})');
  assert.equal(requests,0);assert.equal(node('#restoreBackupModal').hidden,false);
  run('cancelRestoreBackup()');assert.equal(requests,0);assert.equal(run('state.logs.size'),0);
  await run('importBackup({target:{files:[{size:100,text:async()=>backupText}],value:"file"}})');
  await run('confirmRestoreBackup()');
  assert.equal(requests,1);assert.equal(run('state.logs.size'),0);
  assert.equal(node('#restoreBackupModal').hidden,false);
  context.request=async()=>{requests++;return {status:'restored'};};run('apiRequest=request');
  await run('confirmRestoreBackup()');
  assert.equal(requests,2);assert.equal(run('state.logs.size'),1);
  assert.equal(node('#restoreBackupModal').hidden,true);
  assert.equal(node('#confirmRestore').disabled,false);
  assert.equal(run('readPregnancyChecklist().id'),true);
  assert.throws(()=>run("validateBackup({format:'sana-backup',version:99,logs:[],periods:[]})"));

  window.location.hostname='diaaap.github.io';
  assert.equal(run('canSaveLocally(new Error("Offline"))'),true);
  run('state.backendAvailable=true');
  assert.equal(run('canSaveLocally(new Error("Offline"))'),false);
  console.log('Presentation UX: failed saves preserve form, account caches isolated, restore requires confirmation, failure preserves state, static fallback distinguished');
}
main().catch(error=>{console.error(error);process.exitCode=1;});
