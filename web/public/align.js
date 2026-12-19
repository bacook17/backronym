// Browser port of BACKRONYM align.py. Positions count Unicode code points.
function backronymFold(text) {
  // Caseless comparisons, including sharp S, final sigma, ligatures and dotless I.
  return Array.from(text, c => c === 'ı' ? c : c === 'ẞ' ? 'ss' : c.toUpperCase().toLowerCase())
    .join('').replace(/[\p{White_Space}\x1c-\x1f]+/gu, ' ').replace(/^ | $/g, '');
}

function matches(phrase, locks = [], banned = []) {
  const text = backronymFold(phrase);
  function contains(term) {
    const literal = backronymFold(term).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    if (!literal) return false;
    const atom = '[\\p{L}\\p{N}]';
    return new RegExp('(?<!' + atom + "['’]?)" + literal + "(?!['’]?" + atom + ')', 'u').test(text);
  }
  return locks.every(contains) && !banned.some(contains);
}

function align(target, phrase, maxInternal = null, allowSkips = false) {
  if (typeof target !== 'string' || !/^[A-Za-z]{2,16}$/.test(target) ||
      typeof phrase !== 'string' || phrase.length > 512 ||
      (maxInternal !== null && (!Number.isInteger(maxInternal) || maxInternal < 0))) return null;
  const letters = Array.from(phrase, c => c.toUpperCase());
  if (letters.length > 256) return null;
  const budget = Math.min(maxInternal ?? target.length - 1, target.length - 1);
  const requireAll = budget === 0 && !allowSkips;
  const connectors = new Set('a an and as at by for from in into of on or the to via with'.split(' '));
  const words = [];
  let skipped = 0;
  for (const match of phrase.matchAll(/[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)*/gu)) {
    const start = Array.from(phrase.slice(0, match.index)).length;
    const end = start + Array.from(match[0]).length;
    const before = skipped;
    if (!connectors.has(backronymFold(match[0]))) skipped += allowSkips ? 5 : 30;
    words.push({start, end, before, through: skipped});
  }
  target = target.toUpperCase();
  if (!words.length || letters[words[0].start] !== target[0]) return null;

  // Compare cost, internal count and finally the earliest spelling.
  function better(a, b, delta = 0) {
    if (!b) return a;
    if (a && a.cost < b.cost + delta) return a;
    if (a && a.cost === b.cost + delta) {
      if (a.internal < b.internal) return a;
      for (let i = 0; a.internal === b.internal && i < a.positions.length; ++i) {
        if (a.positions[i] < b.positions[i]) return a;
        if (a.positions[i] > b.positions[i]) break;
      }
    }
    return delta ? {...b, cost: b.cost + delta} : b;
  }

  const first = words[0].start;
  let paths = new Map([[0, new Map([[first, {positions:[first], internal:0, cost:0}]])]]);
  for (const wanted of target.slice(1)) {
    const next = new Map();
    for (const [used, endings] of paths) {
      let previous = null;
      for (const {start, end, before, through} of words) {
        // Prefix minima avoid searching all earlier words and nonadjacent letters.
        let after = requireAll && before !== through ? null : previous;
        let distant = null;
        for (let i = start; i < end; ++i) {
          after = better(after, endings.get(i), -through);
          if (i >= start + 2) distant = better(distant, endings.get(i-2), -(i-2));
          const inner = i !== start ? 1 : 0;
          const count = used + inner;
          if (letters[i] !== wanted || count > budget) continue;
          let best = inner ? endings.get(i-1) : null;
          best = better(best, distant, 5 + i - 1);
          best = better(best, previous, before + (inner ? 5 + i - start : 0));
          if (!best) continue;
          if (!next.has(count)) next.set(count, new Map());
          next.get(count).set(i, {
            positions: [...best.positions, i], internal: count, cost: best.cost + 4 * inner
          });
        }
        previous = after;
      }
    }
    if (!next.size) return null;
    paths = next;
  }
  let result = null;
  for (const {start, end, through} of words) {
    const trailing = skipped - through;
    if (requireAll && trailing) continue;
    for (const endings of paths.values()) {
      for (let i = start; i < end; ++i) result = better(result, endings.get(i), trailing);
    }
  }
  return result;
}
