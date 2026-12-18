'use strict';

const choices = [...document.querySelectorAll('[data-choice]')];
const menu = document.querySelector('.boot-menu');
const status = document.querySelector('#selection-status');
const backgroundToggle = document.querySelector('#background-toggle');
const params = new URLSearchParams(location.search);
const names = {linux: 'Linux', windows: 'Windows', advanced: 'Advanced options', firmware: 'UEFI Firmware Settings'};
let selected = 'linux';

function select(choice, focus = false) {
  if (!(choice in names)) return;
  selected = choice;
  menu.dataset.selected = choice;
  for (const button of choices) {
    const active = button.dataset.choice === choice;
    button.setAttribute('aria-checked', String(active));
    button.tabIndex = active ? 0 : -1;
    if (active && focus) button.focus({preventScroll: true});
  }
  status.textContent = `${names[choice]} selected. Visual preview only.`;
}

for (const button of choices) {
  button.addEventListener('pointerenter', event => {
    if (event.pointerType !== 'touch') select(button.dataset.choice);
  });
  button.addEventListener('click', () => select(button.dataset.choice));
  button.addEventListener('focus', () => select(button.dataset.choice));


}

document.addEventListener('keydown', event => {
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  const row = ['linux', 'windows'].includes(selected) ? ['linux', 'windows'] : ['advanced', 'firmware'];
  const column = ['linux', 'advanced'].includes(selected) ? 0 : 1;
  let next;
  const cycle = ['linux', 'windows', 'advanced', 'firmware'];
  if (event.key === 'ArrowRight') next = cycle[(cycle.indexOf(selected) + 1) % cycle.length];
  if (event.key === 'ArrowLeft') next = cycle[(cycle.indexOf(selected) + cycle.length - 1) % cycle.length];
  if (event.key === 'ArrowDown') next = ['advanced', 'firmware'][column];
  if (event.key === 'ArrowUp') next = ['linux', 'windows'][column];
  if (event.key === 'Home') next = 'linux';
  if (event.key === 'End') next = 'firmware';
  if (next) {
    event.preventDefault();
    select(next, true);
  }
});

function toggleBackdrop() {
  const enabled = document.body.dataset.backdrop !== 'grid';
  document.body.dataset.backdrop = enabled ? 'grid' : 'black';
  backgroundToggle.setAttribute('aria-pressed', String(enabled));
  backgroundToggle.textContent = enabled ? 'Back to black' : 'Check transparency';
}
backgroundToggle.addEventListener('click', toggleBackdrop);
document.addEventListener('keydown', event => {
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key.toLowerCase() === 'b') toggleBackdrop();
  if (event.key.toLowerCase() === 'h') {
    document.body.dataset.clean = String(document.body.dataset.clean !== 'true');
  }
});

if (params.get('clean') === '1') document.body.dataset.clean = 'true';
if (params.get('backdrop') === 'grid') toggleBackdrop();
select(params.get('selected') || 'linux');
