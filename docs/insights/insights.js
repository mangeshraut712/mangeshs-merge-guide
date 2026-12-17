const examples = [
  ['Suggested experiment', 'Make the next retry informative', 'Isolate the first failing check. Change one thing, rerun that check and record what changed before repeating the full suite.'],
  ['Delivery checklist', 'What reached the remote?', 'Both sessions recorded Git commands. Compare the tested commit with the remote branch, then check the deployment separately.'],
  ['Coverage', 'Two sessions analyzed', 'The report found two synthetic sessions and read both. A second run reused both summaries. Check for skipped or unreadable sessions in your own report.'],
]
const buttons = document.querySelectorAll('#examples button')
buttons.forEach((button, index) => button.onclick = () => {
  for (const option of buttons) option.setAttribute('aria-pressed', String(option === button))
  document.querySelectorAll('.decision > *').forEach((node,i) => { node.textContent = examples[index][i] })
})
const command = document.querySelector('#command')
const message = document.querySelector('#message')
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
