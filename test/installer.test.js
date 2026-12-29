import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {install,destination,main} from '../cli/merge-guide.js';
async function fixture(fn){const root=await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(),'merge-test-')));try{const source=path.join(root,'source');await fs.mkdir(source);await fs.writeFile(path.join(source,'SKILL.md'),'test');await fs.writeFile(path.join(source,'LICENSE'),'MIT');await fn({root,source,dest:path.join(root,'home','skill')});}finally{await fs.rm(root,{recursive:true,force:true});}}
test('Windows and POSIX paths',()=>{assert.equal(destination({target:'codex',home:'C:\\Users\\A',platformPath:path.win32}),'C:\\Users\\A\\.agents\\skills\\oss-contribution-insights');assert.equal(destination({target:'cursor',scope:'project',cwd:'/project',platformPath:path.posix}),'/project/.cursor/skills/oss-contribution-insights');assert.throws(()=>destination({target:'unknown'}));});
test('dry run writes nothing',()=>fixture(async o=>{const r=await install({...o,dryRun:true});assert.equal(r.dryRun,true);await assert.rejects(fs.stat(path.dirname(o.dest)));}));
test('install keeps license and refuses existing destination',()=>fixture(async o=>{await install(o);assert.equal(await fs.readFile(path.join(o.dest,'LICENSE'),'utf8'),'MIT');await assert.rejects(install(o),/already exists/);}));
test('upgrade replaces the managed install and leaves no sibling backup',()=>fixture(async o=>{await install(o);await fs.writeFile(path.join(o.source,'SKILL.md'),'new');const r=await install({...o,upgrade:true});assert.equal(await fs.readFile(path.join(o.dest,'SKILL.md'),'utf8'),'new');assert.equal(r.backup,null);const siblings=await fs.readdir(path.dirname(o.dest));assert.equal(siblings.filter(name=>name.startsWith('skill.backup-')||name.includes('.backup-')).length,0);}));
test('modified and additional files block upgrade',()=>fixture(async o=>{await install(o);await fs.writeFile(path.join(o.dest,'notes.txt'),'mine');await assert.rejects(install({...o,upgrade:true}),/modified or added/);await fs.unlink(path.join(o.dest,'notes.txt'));await fs.writeFile(path.join(o.dest,'SKILL.md'),'mine');await assert.rejects(install({...o,upgrade:true}),/modified or added/);}));
test('unmanaged and missing upgrades refused',()=>fixture(async o=>{await assert.rejects(install({...o,upgrade:true}),/No existing/);await fs.mkdir(o.dest,{recursive:true});await assert.rejects(install({...o,upgrade:true}),/not managed/);}));
test('symlink destination including dangling target refused',()=>fixture(async o=>{await fs.mkdir(path.dirname(o.dest),{recursive:true});await fs.symlink(path.join(o.root,'missing'),o.dest);await assert.rejects(install(o),/symlink/);}));
test('symlink ancestor refused',()=>fixture(async o=>{await fs.mkdir(path.join(o.root,'actual'));await fs.symlink(path.join(o.root,'actual'),path.dirname(o.dest));await assert.rejects(install(o),/symlink/);}));
test('source symlink refused',()=>fixture(async o=>{await fs.symlink(path.join(o.source,'LICENSE'),path.join(o.source,'link'));await assert.rejects(install(o),/symlink/);}));
test('regular-file destination refused',()=>fixture(async o=>{await fs.mkdir(path.dirname(o.dest),{recursive:true});await fs.writeFile(o.dest,'keep');await assert.rejects(install(o),/Not a directory/);assert.equal(await fs.readFile(o.dest,'utf8'),'keep');}));
test('installer lock refused without changing target',()=>fixture(async o=>{await fs.mkdir(path.dirname(o.dest),{recursive:true});await fs.writeFile(o.dest+'.install-lock','keep');await assert.rejects(install(o),/EEXIST/);assert.equal(await fs.readFile(o.dest+'.install-lock','utf8'),'keep');}));
test('argument errors',async()=>{await assert.rejects(main(['install','--target']),/Missing/);await assert.rejects(main(['install','--wat']),/Unknown/);assert.throws(()=>destination({target:'codex',dest:'x'}),/cannot/);});
test('version flags print the package version',async()=>{
  const pkg=JSON.parse(await fs.readFile(new URL('../package.json',import.meta.url),'utf8'));
  for(const flag of ['--version','-V','version']){
    const chunks=[];
    const write=process.stdout.write;
    process.stdout.write=(chunk)=>{chunks.push(String(chunk));return true;};
    try{await main([flag]);}finally{process.stdout.write=write;}
    assert.equal(chunks.join('').trim(),pkg.version);
  }
});
test('equals target syntax is accepted by the CLI parser',async()=>{
  await assert.rejects(main(['install','--target=unknown','--dry-run']),/Choose --target/);
  await assert.rejects(main(['install','--target=','--dry-run']),/Missing value/);
});

test('Claude configuration root respected',()=>{assert.equal(destination({target:'claude',claudeConfig:'/custom',platformPath:path.posix}),'/custom/skills/oss-contribution-insights');});
test('symlinked executable entry runs CLI',()=>fixture(async o=>{
  const {spawnSync}=await import('node:child_process');
  const {fileURLToPath}=await import('node:url');
  const link=path.join(o.root,'merge-guide');
  await fs.symlink(fileURLToPath(new URL('../cli/merge-guide.js',import.meta.url)),link);
  const run=spawnSync(process.execPath,[link,'--help'],{encoding:'utf8'});
  assert.equal(run.status,0);assert.match(run.stdout,/Mangesh’s Merge Guide installer/);
}));

test('default recorded version matches package.json',()=>fixture(async o=>{
  await install(o);
  const marker=JSON.parse(await fs.readFile(path.join(o.dest,'.merge-guide-install.json'),'utf8'));
  const pkg=JSON.parse(await fs.readFile(new URL('../package.json',import.meta.url),'utf8'));
  assert.equal(marker.version,pkg.version);
}));

test('generated source bytecode excluded',()=>fixture(async o=>{await fs.mkdir(path.join(o.source,'__pycache__'));await fs.writeFile(path.join(o.source,'__pycache__','foo.pyc'),'cache');await install(o);await assert.rejects(fs.stat(path.join(o.dest,'__pycache__')));}));


test('running Python helpers does not block a managed upgrade',()=>fixture(async o=>{
  await install(o);
  await fs.mkdir(path.join(o.dest,'scripts','__pycache__'),{recursive:true});
  await fs.writeFile(path.join(o.dest,'scripts','__pycache__','ledger.cpython-313.pyc'),'generated');
  await fs.writeFile(path.join(o.source,'SKILL.md'),'updated');
  const result=await install({...o,upgrade:true});
  assert.equal(await fs.readFile(path.join(o.dest,'SKILL.md'),'utf8'),'updated');
  assert.equal(result.backup,null);
  await assert.rejects(fs.stat(path.join(o.dest,'scripts','__pycache__','ledger.cpython-313.pyc')));
}));

test('non-bytecode files in Python caches block upgrades',()=>fixture(async o=>{
  await install(o);
  await fs.mkdir(path.join(o.dest,'__pycache__'));
  await fs.writeFile(path.join(o.dest,'__pycache__','notes.txt'),'keep');
  await assert.rejects(install({...o,upgrade:true}),/modified or added/);
  assert.equal(await fs.readFile(path.join(o.dest,'__pycache__','notes.txt'),'utf8'),'keep');
}));

test('cache-named symlinks are refused in source and managed installs',()=>fixture(async o=>{
  await install(o);
  for(const root of [o.source,o.dest]) {
    for(const name of ['__pycache__','helper.pyc']) {
      const link=path.join(root,name);
      await fs.symlink(path.join(root,'LICENSE'),link);
      await assert.rejects(install({...o,upgrade:true}),/symlink/);
      assert.equal((await fs.lstat(link)).isSymbolicLink(),true);
      await fs.unlink(link);
    }
  }
}));

test('Lite keeps one reference and a full upgrade restores the catalog',()=>fixture(async o=>{
  const refs=path.join(o.source,'references');
  await fs.mkdir(refs);
  for(const file of ['lite.md','helpers.md']) await fs.writeFile(path.join(refs,file),file);
  const first=await install({...o,version:'0.1.10'});
  assert.deepEqual(await fs.readdir(path.join(o.dest,'references')),['lite.md']);
  assert.equal(first.edition,'lite');
  const next={...o,version:'0.3.0',upgrade:true,full:true};
  const preview=await install({...next,dryRun:true});
  assert.equal(preview.previousVersion,'0.1.10');
  assert.equal(preview.version,'0.3.0');
  assert.equal(preview.edition,'full');
  assert.equal((await install(next)).edition,'full');
  assert.deepEqual((await fs.readdir(path.join(o.dest,'references'))).sort(),['helpers.md','lite.md']);
  await install({...o,upgrade:true});
  assert.deepEqual(await fs.readdir(path.join(o.dest,'references')),['lite.md']);
}));

test('status compares numeric versions, reports unmanaged copies and never updates',()=>fixture(async o=>{
  const {status}=await import('../cli/merge-guide.js');
  const read=()=>status({dest:o.dest,version:'0.10.0'});
  assert.equal((await read()).state,'missing');
  await install({...o,version:'0.3.0'});
  assert.equal((await read()).state,'update-available');
  assert.equal((await status({dest:o.dest,version:'0.3.0'})).state,'current');
  assert.equal((await status({dest:o.dest,version:'0.2.0'})).state,'newer-installed');
  const marker=path.join(o.dest,'.merge-guide-install.json');
  assert.equal(JSON.parse(await fs.readFile(marker)).version,'0.3.0');
  await fs.writeFile(marker,'{"version":');
  assert.equal((await read()).state,'unknown');
  assert.equal(await fs.readFile(marker,'utf8'),'{"version":');
  await fs.unlink(marker);
  assert.equal((await read()).state,'unmanaged');
}));
