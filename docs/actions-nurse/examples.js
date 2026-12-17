const panels = [...document.querySelectorAll('#reports article')]
const controls = document.querySelector('#cases')
const prompt = document.querySelector('#prompt')
const copy = document.querySelector('#copy-prompt')

function select(index) {
  panels.forEach((panel, i) => {
    panel.hidden = i !== index
    controls.children[i].setAttribute('aria-pressed', String(i === index))
  })
  const run = panels[index].querySelector('a').href.split('/job/')[0]
  prompt.textContent = '$actions-nurse summary ' + run
  copy.textContent = 'Copy prompt'
}

panels.forEach((panel, i) => {
  const button = document.createElement('button')
  button.textContent = panel.dataset.label
  button.setAttribute('aria-controls', 'reports')
  button.addEventListener('click', () => select(i))
  controls.append(button)
})
select(0)
copy.addEventListener('click', async () => {
  const text = prompt.textContent
  try {
    await navigator.clipboard.writeText(text)
    if (prompt.textContent === text) copy.textContent = 'Copied'
  } catch {
    if (prompt.textContent === text) copy.textContent = 'Select and copy the text below'
  }
})
copy.closest('.shell').hidden = false
