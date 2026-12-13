// Called by tests/test_interface_parity.py with saved reviews on stdin.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const read = file => fs.readFileSync(path.join(__dirname, '../public', file), 'utf8');

function rejection(message) {
  if (message.startsWith('Missing “')) return 'missing:' + message.slice(9,-1);
  if (message.startsWith('Excluded “')) return 'excluded:' + message.slice(10,-1);
  assert.match(message, /^Spelling fails/);
  return 'spelling';
}

function replay({payload, review}) {
  const url = 'https://backronym.example/' + (review ? '#review' : '#generate');
  const {window:w} = new JSDOM(read('index.html'), {url, runScripts:'outside-only'});
  const $ = id => w.document.getElementById(id);
  let requests = 0;
  w.fetch = () => { requests++; throw new Error('Network disabled'); };
  w.HTMLElement.prototype.scrollIntoView = () => {};
  w.HTMLDialogElement.prototype.close = function() { this.open = false; };
  try {
    // Use the shipped import handler and render function. No production test hook.
    const scripts = [...w.document.scripts].map(el => read(el.getAttribute('src')));
    scripts.push('({render, scoreOriginal: () => score(imported.original, request())})');
    const {render, scoreOriginal} = w.eval(scripts.join('\n'));
    $('target').value = payload.target;
    $('budget').value = payload.max_internal ?? '';
    $('locks').value = (payload.locks || []).join(', ');
    $('banned').value = (payload.banned || []).join(', ');
    const reviews = payload.reviews.map(row => ({...row, reason:'Recorded judgment.'}));
    const original = review ? reviews.shift() : undefined;
    if (original) $('original').value = original.phrase;
    $('reply').value = JSON.stringify({reviews, original});
    $('import').click();
    assert.equal($('error').textContent, '');
    const {rows,passed,unique,matchesOnly} = render();
    const counts = {
      returned:reviews.length, passed:passed.length, distinct:unique.length,
      ranked:matchesOnly.length, shown:Math.min(5,matchesOnly.length)
    };
    // Read rejected rows too, including the pinned original.
    if (original) rows.unshift(scoreOriginal());
    const scores = rows.map(row => {
      const issues = row.problems.map(rejection);
      if (!row.faithful) issues.push('fit');
      return {
        phrase:row.phrase, spelling:row.spelling, name:row.name, overall:row.overall,
        issues:issues.sort(), internal:row.m?.internal ?? null,
        marked:row.m ? Array.from(row.phrase, (c,i) =>
          row.m.positions.includes(i) ? '['+c+']' : c).join('') : null
      };
    });
    const display = [...$('rows').children].map(button => {
      const label = button.firstElementChild;
      const marked = [...label.childNodes].map(el =>
        el.nodeName === 'STRONG' ? '['+el.textContent+']' : el.textContent
      ).join('').replace(/^Original · /, '');
      const score = button.querySelector('.points')?.textContent;
      if (score) assert.match(score, /^\d+\/100$/);
      return [marked, score ? parseInt(score) : null];
    });
    assert.equal(requests, 0);
    return {rows:scores, display, counts};
  } finally {
    w.close();
  }
}

console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(replay)));
