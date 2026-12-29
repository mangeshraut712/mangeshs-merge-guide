const byId = id => document.getElementById(id)
const plan = byId('plan')
const steps = Array.from(byId('track').querySelectorAll('button'))
const labels = ['Choose a project', 'Find an issue', 'Confirm the problem', 'Test the change', 'Prepare the pull request', 'Respond to review', 'Verify the merge']
let step = 0
function renderPlan() {
  const field = name => plan.elements.namedItem(name)
  const value = name => field(name).value.trim()
  const org = value('org') || 'awslabs'
  const repo = org + '/' + (value('repo') || (org === 'awslabs' ? 'stickler' : 'REPO'))
  const skill = value('skill') || 'Python'
  const example = repo === 'awslabs/stickler'
  const issue = repo + '#' + (value('issue') || (example ? '541' : 'ISSUE'))
  const pr = repo + '#' + (value('pr') || (example ? '553' : 'PR'))
  const prompts = [
    'Compare up to three public projects in ' + org + ' for a ' + skill + ' contributor. Check recent human reviews, contribution rules and test setup. Recommend one fit and explain why. Read only.',
    'Find up to three open issues in ' + repo + ' suited to ' + skill + '. Check assignments, recent discussion and competing fixes. Recommend one with a small test plan, or explain why none fit. No claims.',
    'Check ' + issue + ' for an existing fix and contribution rules. If still open and suitable, reproduce the failure locally. Record the command and expected behavior. Stop before editing.',
    'For ' + issue + ', confirm the issue is still available. Add a failing regression, make a minimal local fix and run a nearby test. Review the diff and recheck duplicates. Keep the patch local.',
    'For ' + issue + ', check the upstream base, branch, signoffs, test evidence and competing fixes. Draft the PR with the project template. Show the proposed destination and ask before any push or publication.',
    'Review ' + pr + ' at its current commit. Check required CI, approvals and all threads. Separate author actions from maintainer decisions. Draft replies only and leave the merge to the project.',
    'Check whether ' + pr + ' merged. If confirmed, verify author, merger, role evidence, branch, commit and linked issue status. Celebrate privately with the impact and PR link. Otherwise report the blocker or closure. Do not post.'
  ]
  const visible = ['org', step < 2 ? 'skill' : '', step ? 'repo' : '', step >= 5 ? 'pr' : step >= 2 ? 'issue' : '']
  for (const input of plan.querySelectorAll('input')) input.parentElement.hidden = !visible.includes(input.name)
  steps.forEach((button, i) => button.setAttribute('aria-pressed', String(i === step)))
  byId('position').textContent = (step + 1) + ' / 7'
  byId('stage').textContent = labels[step]
  byId('prompt').textContent = 'Use Merge Guide (oss-contribution-insights). ' + prompts[step]
  byId('next').textContent = step === 6 ? 'See a real merge ↓' : 'Next · ' + steps[step + 1].textContent + ' →'
  byId('prompt-status').textContent = 'Blank fields use examples or placeholders. Edit before pasting. No GitHub requests.'
}
steps.forEach((button, i) => button.addEventListener('click', () => { step = i; renderPlan() }))
plan.addEventListener('input', renderPlan)
plan.addEventListener('submit', event => {
  event.preventDefault()
  if (step === 6) { byId('merged').scrollIntoView(); byId('celebrate').focus({preventScroll:true}); return }
  step++
  renderPlan()
  steps[step].focus({preventScroll:true})
})
renderPlan()

const platforms = {
  dots: ['codex', 'chatgpt-dots', byId('instructions').textContent, byId('invoke').textContent],
  desktop: ['codex', 'chatgpt-dots', 'Open Skills in ChatGPT desktop. Type @ and choose Mangesh’s Merge Guide when listed.', 'Use the selected Merge Guide skill for one local contribution.'],
  bot: ['', 'grok-bot', 'Share the skill instructions and a public issue. After a successful task, ask Grok Bot to save the workflow as a private skill named Merge Guide. Enable it in Connect apps under Private skills. For an existing skill, refresh its saved instructions from the current guide. This does not install scripts.', 'Use the Merge Guide workflow. Check contribution rules, ownership and competing fixes. Propose a test and identify the next owner. Mark unavailable evidence. Do not publish.'],
  build: ['cursor', 'grok-build-and-cursor', 'Grok Build can read .cursor/skills and .agents/skills locally. Use one copy and confirm discovery in your workspace.', '/oss-contribution-insights'],
  cursor: ['cursor', 'grok-build-and-cursor', 'Start a new Agent chat in Cursor. Select the skill by name.', '/oss-contribution-insights'],
  claude: ['claude', 'claude-code-plugin', 'Start a fresh Claude Code session. Choose either the npm setup or the marketplace plugin.', '/oss-contribution-insights'],
  plugin: ['', 'claude-code-plugin', 'Run each line separately inside Claude Code. For an existing installation, use the plugin manager to refresh the marketplace and update the plugin. Check /plugin to confirm it is enabled.', '/mangeshs-merge-guide:oss-contribution-insights'],
  codex: ['codex', 'codex', 'Start a fresh CLI or IDE session. Check /skills or type $ to select Merge Guide.', '$oss-contribution-insights'],
  manual: ['', 'other-agents-and-manual-installation', 'Download the Lite ZIP. Review and import the entire oss-contribution-insights folder into a supported skills location. For upgrades, back up the existing folder and compare it with a fresh copy in a separate location. For chat-only tools use the portable prompt in the guide.', 'Use the attached Merge Guide instructions. Tell me which checks you can perform and leave publication to me.']
}
const prefix = byId('command').textContent.split(' install ')[0]
function renderSetup() {
  const key = byId('platform').value
  const [target, anchor, instructions, invoke] = platforms[key]
  const mode = byId('mode').value
  const scope = byId('project').checked ? ' --scope project' : ''
  const status = mode === 'status'
  const upgrade = mode.startsWith('upgrade')
  const preview = mode.includes('preview')
  byId('instructions').textContent = instructions
  byId('invoke').textContent = invoke
  byId('platform-doc').hash = anchor
  byId('download').hidden = key !== 'manual'
  byId('botguide').hidden = key !== 'bot'
  byId('terminal-options').hidden = !target
  byId('terminal').hidden = !target && key !== 'plugin'
  byId('full').disabled = status
  byId('where').textContent = key === 'plugin' ? 'Claude Code chat' : 'Terminal · Node.js 20+'
  const flags = (upgrade ? ' --upgrade' : '') + (byId('full').checked ? ' --full' : '') + (preview ? ' --dry-run' : '')
  byId('command').textContent = key === 'plugin'
    ? '/plugin marketplace add mangeshraut712/mangeshs-merge-guide\n/plugin install mangeshs-merge-guide@mangeshraut712'
    : status ? 'npx @mangeshraut712/merge-guide@latest status --target ' + target + scope
      : prefix + ' install --target ' + target + scope + flags
  const hints = []
  if (target) {
    if (key === 'dots' || key === 'desktop') hints.push('The codex target selects the shared local skills directory.')
    if (scope) hints.push('Run from the project root.')
    if (status) hints.push('Compares a managed copy with the latest installer.')
    if (upgrade) hints.push('Keep the original target and scope. Select Full references to retain the extended library.')
    if (!status) hints.push(preview ? 'Preview only. No skill files changed.' : 'Run in your terminal, then reopen the agent.')
  } else if (key === 'bot' || key === 'manual') {
    hints.push('Use the platform guide for the instructions and downloads.')
  }
  byId('message').textContent = hints.join(' ')
}
for (const control of document.querySelectorAll('#install select, #install input')) control.addEventListener('change', renderSetup)
renderSetup()
for (const button of document.querySelectorAll('[data-copy]')) {
  button.addEventListener('click', async () => {
    const el = byId(button.dataset.copy)
    const feedback = byId(el.id === 'prompt' ? 'prompt-status' : 'message')
    const text = el.textContent
    try {
      await navigator.clipboard.writeText(text)
      if (el.textContent === text) feedback.textContent = 'Copied. Review the text before using it.'
    } catch {
      window.getSelection().selectAllChildren(el)
      feedback.textContent = 'Copy the selection with Ctrl+C or ⌘C.'
    }
  })
}
byId('celebrate').addEventListener('click', () => {
  byId('cheer').textContent = '🎉 Merged! A better warning for every developer who calls compare_with. Thank you to the contributor and reviewer.'
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
  const panel = byId('merged')
  if (panel.querySelector('.paper')) return
  for (let i = 0; i < 32; i++) {
    const piece = document.createElement('i')
    piece.className = 'paper'
    piece.style.left = ((i * 37) % 100) + '%'
    piece.style.background = ['#b3aaff','#ffd077','#a5eac9','#fff'][i % 4]
    piece.style.animationDelay = ((i * 19) % 40) / 100 + 's'
    panel.append(piece)
    setTimeout(() => piece.remove(), 2100)
  }
})
