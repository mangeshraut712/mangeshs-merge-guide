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
