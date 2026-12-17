const cases = [
  ['Regression test passed', 'No open review threads', 'One approval required',
    'awaiting_review', 'Wait for a reviewer',
    'Checks passed, but a maintainer still needs to review the change. Check existing requests before sending another.'],
  ['Reviewer requested a leap-year test', 'Test added and passing on the new commit', 'No open threads, review still pending',
    'awaiting_rereview', 'Check the fix against the request',
    'Confirm the test fails on the old revision. Share the result once, then request another review if the project allows it.'],
  ['Patch submitted from a fork', 'No failing checks reported', 'Workflow needs maintainer authorization',
    'inspect_gates', 'Check who can start CI',
    'The tests have yet to run. Confirm the approval requirement and ask an eligible maintainer once. Avoid pushing an empty commit.'],
]

function choices(id, select) {
  const buttons = document.querySelectorAll('#' + id + ' button')
  buttons.forEach((button, index) => button.addEventListener('click', () => {
    for (const option of buttons) option.setAttribute('aria-pressed', String(option === button))
    select(index, button)
  }))
}

choices('cases', index => {
  const nodes = document.querySelectorAll('#scenario li, #scenario span, #scenario h3, #scenario p')
  nodes.forEach((node, i) => { node.textContent = cases[index][i] })
})

let target = 'codex'
let preview = true
const command = document.querySelector('#command')
const message = document.querySelector('#message')
function update() {
  command.textContent = 'npx @mangeshraut712/merge-guide@0.1.10 install --target ' + target + (preview ? ' --dry-run' : '')
  message.textContent = preview ? 'Preview lists the destination without installing the skill.'
    : 'Run this in your terminal to install for your user account. Then start a new agent session.'
}
choices('targets', (_, button) => { target = button.dataset.target; update() })
choices('mode', index => { preview = index === 0; update() })
document.querySelector('#copy').addEventListener('click', async () => {
  const text = command.textContent
  try {
    await navigator.clipboard.writeText(text)
    if (command.textContent === text) message.textContent = 'Command copied. Review it before running.'
  } catch {
    window.getSelection().selectAllChildren(command)
    message.textContent = 'Copy the selected command using Ctrl+C or ⌘C.'
  }
})
