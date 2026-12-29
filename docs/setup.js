// Keep the pinned, readable HTML command as the single source of defaults.
const command = document.querySelector('#command')
const original = command.textContent
const message = document.querySelector('#message')
const hint = message.textContent
const selected = group => document.querySelector('#' + group + ' [aria-pressed="true"]')

for (const group of document.querySelectorAll('.setup .choices')) {
  for (const button of group.children) {
    button.addEventListener('click', () => {
      for (const option of group.children) option.setAttribute('aria-pressed', String(option === button))
      message.textContent = hint
      if (group.id === 'days') {
        command.textContent = original.replace('--days 7', '--days ' + parseInt(button.textContent, 10))
      } else {
        const mode = selected('mode')
        const target = selected('targets').dataset.target
        if (mode.dataset.action === 'status') {
          command.textContent = 'npx @mangeshraut712/merge-guide@latest status --target ' + target
          message.textContent = 'Checks your user installation. For project installs, add --scope project in the original repository.'
          return
        }
        const preview = mode === document.querySelector('#mode button')
        command.textContent = original.replace('codex --dry-run', target + (preview ? ' --dry-run' : ''))
        if (!preview) message.textContent = 'Run this in your terminal, then start a fresh agent session.'
      }
    })
  }
}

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
