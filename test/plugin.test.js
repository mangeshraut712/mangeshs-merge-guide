import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (path) => JSON.parse(fs.readFileSync(new URL(path, import.meta.url), 'utf8'));
const pkg = read('../package.json');
const plugin = read('../.claude-plugin/plugin.json');
const marketplace = read('../.claude-plugin/marketplace.json');

test('plugin version tracks the npm package version', () => {
  assert.equal(plugin.version, pkg.version);
});

test('marketplace entry installs the plugin from the repository root', () => {
  assert.equal(marketplace.plugins.length, 1);
  assert.equal(marketplace.plugins[0].name, plugin.name);
  assert.equal(marketplace.plugins[0].source, './');
});

test('plugin root keeps the layout claude.ai can install', () => {
  // claude.ai and Cowork refuse a plugin with a top-level bin/ directory.
  assert.equal(fs.existsSync(new URL('../bin', import.meta.url)), false);
  assert.ok(fs.existsSync(new URL('../skills/oss-contribution-insights/SKILL.md', import.meta.url)));
  assert.equal(plugin.license, pkg.license);
});

test('docs name the package version that npm pack and the registry use', () => {
  for (const file of ['../README.md', '../docs/installer.md', '../SECURITY.md']) {
    const text = fs.readFileSync(new URL(file, import.meta.url), 'utf8');
    const pins = [
      ...text.matchAll(/merge-guide@(\d+\.\d+\.\d+)/g),
      ...text.matchAll(/merge-guide-(\d+\.\d+\.\d+)\.tgz/g),
      ...text.matchAll(/targets version (\d+\.\d+\.\d+)/g),
    ].map((match) => match[1]);
    for (const version of pins) assert.equal(version, pkg.version, `${file} names ${version}`);
  }
});

test('online release notice and packaged skill match the installer version', () => {
  const version = JSON.parse(fs.readFileSync(new URL('../package.json',import.meta.url),'utf8')).version;
  const skill = new URL('../skills/oss-contribution-insights/',import.meta.url);
  const helper = fs.readFileSync(new URL('scripts/pr_brief.py',skill),'utf8');
  const entry = fs.readFileSync(new URL('SKILL.md',skill),'utf8');
  assert.equal(helper.match(/^VERSION = "([0-9.]+)"$/m)?.[1],version);
  assert.ok(entry.includes('Merge Guide '+version));
});

test('Lite keeps live gates available without loading them for fixture replays', () => {
  const root = new URL('../skills/oss-contribution-insights/', import.meta.url);
  const entry = fs.readFileSync(new URL('SKILL.md', root), 'utf8');
  assert.ok(Buffer.byteLength(entry.replaceAll('\r\n', '\n')) <= 950);
  assert.match(entry, /Start at supplied stage/);
  assert.match(entry, /Offline replay: .*Skip references and live helpers/);
  assert.match(entry, /Inspect narrowly.*No directory, symbol or log dumps/);
  assert.match(entry, /all live work first read .*references\/lite\.md#live/);
  const guide = fs.readFileSync(new URL('references/lite.md', root), 'utf8');
  const live = guide.replaceAll('\r\n', '\n').split('\n## live\n')[1].split('\n## ')[0];
  for (const gate of ['filenames for caller search', 'No directory, symbol or log dumps', 'ownership', '--overlap', 'authorization', 'approvals', 'unresolved threads',
    'Missing evidence blocks merge', 'Match tested head', 'closure and attribution']) {
    assert.ok(live.includes(gate), gate);
  }
});
