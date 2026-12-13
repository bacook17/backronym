"use strict";

const examples = {
  radio: {
    target: "FRIDAY",
    description: "A Python package that fits parametric models to radio interferometric visibilities using automatic differentiation.",
    locks: "Radio Interferometric Data",
    maxInternal: "1",
  },
  disks: {
    target: "FRIDAY",
    description: "A search for faint rings in disks around young stellar objects",
    locks: "",
    maxInternal: "1",
  },
  transit: {
    target: "MESA",
    description: "A project mapping exoplanet spectral absorption in transit observations",
    locks: "",
    maxInternal: "0",
  },
  dust: {
    target: "MIST",
    description: "Use infrared images of interstellar dust clouds to make maps of the temperatures of silicate grains.",
    locks: "Silicate Temperatures",
    maxInternal: "0",
  },
};

const form = document.getElementById("project-form");
const projectFields = document.getElementById("project-fields");
const target = document.getElementById("target");
const description = document.getElementById("description");
const locks = document.getElementById("locks");
const keptTerms = document.getElementById("kept-terms");
const banned = document.getElementById("banned");
const maxInternal = document.getElementById("max-internal");
const generate = document.getElementById("generate");
const generateLabel = document.getElementById("generate-label");
const exampleButtons = document.querySelectorAll("[data-example]");

const resultSection = document.querySelector(".suggestions");
const resultSummary = document.getElementById("result-summary");
const emptyResult = document.getElementById("results-empty");
const emptyTitle = document.getElementById("empty-title");
const emptyDescription = document.getElementById("empty-description");
const clarification = document.getElementById("clarification");
const objectQuestion = document.getElementById("object-question");
const observedObject = document.getElementById("observed-object");
const selectionHelp = document.getElementById("selection-help");
const resultList = document.getElementById("result-list");
const resultNote = document.getElementById("result-note");
const announcement = document.getElementById("announcement");

const refine = document.getElementById("refine");
const refineToggle = document.getElementById("refine-toggle");
const refineControls = document.getElementById("refine-controls");
const refineText = document.getElementById("refine-text");

let busy = false;
let lastRequest = null;
let resultMessage = "";
let activeSelection = null;

function splitEntries(value) {
  return value.split(",").map(entry => entry.trim()).filter(Boolean);
}

function termKey(entry) {
  return entry.replace(/\s+/gu, " ").toLowerCase();
}

function updateKeptTerms() {
  const entries = splitEntries(locks.value);
  const unique = [...new Map(entries.map(entry => [termKey(entry), entry])).values()];
  keptTerms.replaceChildren(...unique.map((entry, index) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    const text = document.createElement("span");
    const icon = document.createElement("span");
    button.type = "button";
    button.className = "secondary kept-term";
    button.setAttribute("aria-label", `Remove ${entry} from kept terms`);
    text.textContent = entry;
    icon.textContent = "×";
    icon.setAttribute("aria-hidden", "true");
    button.append(text, icon);
    item.append(button);
    button.addEventListener("click", () => {
      locks.value = entries.filter(current => termKey(current) !== termKey(entry)).join(", ");
      updateKeptTerms();
      updateExampleButtons();
      updateResultNote();
      const buttons = keptTerms.querySelectorAll("button");
      const next = buttons[Math.min(index, buttons.length - 1)] || locks;
      next.focus({ preventScroll: true });
      announcement.textContent = `Removed ${entry} from kept terms.`;
    });
    return item;
  }));
  keptTerms.hidden = unique.length === 0;
}

function readRequest() {
  return {
    target: target.value.trim().toUpperCase(),
    description: description.value.trim(),
    locks: splitEntries(locks.value),
    banned: splitEntries(banned.value),
    max_internal: maxInternal.value === "" ? null : Number(maxInternal.value),
    limit: 5,
  };
}

function updateExampleButtons() {
  for (const button of exampleButtons) {
    const example = examples[button.dataset.example];
    const active = (
      target.value.trim().toUpperCase() === example.target
      && description.value.trim() === example.description
      && locks.value.trim() === example.locks
      && banned.value.trim() === ""
      && maxInternal.value === example.maxInternal
    );
    button.setAttribute("aria-pressed", String(active));
  }
}

function displayEmpty(title, detail, question = "", answer = "") {
  clarification.reset();
  clarification.hidden = !question;
  objectQuestion.textContent = question;
  emptyTitle.hidden = Boolean(question);
  emptyDescription.hidden = Boolean(question) && !answer;
  emptyTitle.textContent = title;
  emptyDescription.textContent = detail;
  emptyResult.hidden = false;
  if (answer) {
    // A failed retry belongs only to the current, unchanged brief.
    observedObject.value = answer;
    observedObject.focus();
  }
  resultSummary.hidden = true;
  selectionHelp.hidden = true;
  showSelection(null);
  resultList.hidden = true;
  resultList.replaceChildren();
  resultNote.hidden = true;
  refine.hidden = true;
  setRefineExpanded(false);
}

function loadExample(event) {
  const button = event.currentTarget;
  const example = examples[button.dataset.example];
  target.value = example.target;
  description.value = example.description;
  locks.value = example.locks;
  banned.value = "";
  maxInternal.value = example.maxInternal;
  target.setCustomValidity("");
  description.setCustomValidity("");
  updateKeptTerms();
  updateExampleButtons();
  lastRequest = null;
  displayEmpty("Your suggestions will appear here", "The highlighted letters will spell your target.");
  announcement.textContent = `Loaded ${button.textContent} example for ${example.target}.`;
}

function updateResultNote() {
  if (!clarification.hidden) {
    displayEmpty("The brief has changed", "Generate again to apply your edits.");
  }
  if (lastRequest === null || resultList.hidden) {
    return;
  }

  const changed = JSON.stringify(readRequest()) !== JSON.stringify(lastRequest);
  resultNote.textContent = changed
    ? "The brief has changed. Generate again to apply your edits."
    : resultMessage;
  resultNote.hidden = !resultNote.textContent;
}

function setRefineExpanded(expanded) {
  refineToggle.setAttribute("aria-expanded", String(expanded));
  refineControls.hidden = !expanded;
  if (expanded) {
    refineText.focus();
  } else {
    refineText.value = "";
    refineText.setCustomValidity("");
  }
}

function applyRefinement(field) {
  const additions = splitEntries(refineText.value);
  if (additions.length === 0) {
    refineText.setCustomValidity("Enter a word or phrase to refine the suggestions.");
    refineText.reportValidity();
    return;
  }

  appendTerms(field, additions);
  form.requestSubmit();
}

function appendTerms(field, additions) {
  const existing = new Map(splitEntries(field.value).map(entry => [termKey(entry), entry]));
  for (const entry of additions) {
    if (!existing.has(termKey(entry))) {
      existing.set(termKey(entry), entry);
    }
  }
  field.value = Array.from(existing.values()).join(", ");
  if (field === locks) {
    updateKeptTerms();
  }
  updateExampleButtons();
  updateResultNote();
}

function showSelection(button, entry) {
  if (activeSelection && activeSelection.button !== button) {
    activeSelection.button.hidden = true;
  }
  activeSelection = button ? { button, entry } : null;
  if (button) {
    button.title = entry;
    button.hidden = false;
  }
}

function updateSelection() {
  const selection = window.getSelection();
  if (!selection || selection.isCollapsed || selection.rangeCount !== 1) {
    if (document.activeElement !== activeSelection?.button) {
      showSelection(null);
    }
    return;
  }

  const range = selection.getRangeAt(0);
  const ancestor = range.commonAncestorContainer;
  const element = ancestor.nodeType === Node.ELEMENT_NODE ? ancestor : ancestor.parentElement;
  const phrase = element?.closest(".result-phrase");
  if (!phrase || !resultList.contains(phrase)) {
    showSelection(null);
    return;
  }

  const raw = range.toString();
  const entry = raw.trim();
  const prefix = document.createRange();
  prefix.selectNodeContents(phrase);
  prefix.setEnd(range.startContainer, range.startOffset);
  const start = prefix.toString().length + raw.length - raw.trimStart().length;
  const end = start + entry.length;
  // Match the language names recognized by the offline generator as whole terms.
  const words = [...phrase.textContent.matchAll(/C(?:\+\+|#)(?![\p{L}\p{N}_])|[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)*/giu)];
  const wholeWords = words.some(word => word.index === start)
    && words.some(word => word.index + word[0].length === end);
  const button = phrase.parentElement.querySelector(".keep-selection");
  showSelection(wholeWords && !entry.includes(",") ? button : null, entry);
}

function keepSelection(button, phrase) {
  if (activeSelection?.button !== button) {
    return;
  }
  const { entry } = activeSelection;
  const entries = splitEntries(locks.value);
  if (entries.some(current => termKey(current) === termKey(entry))) {
    announcement.textContent = `${entry} is already a kept term.`;
  } else {
    appendTerms(locks, [entry]);
    announcement.textContent = `Kept ${entry}. Generate names to apply your edits.`;
  }
  phrase.focus({ preventScroll: true });
  window.getSelection()?.removeAllRanges();
  showSelection(null);
}

function phraseWithHighlights(phrase, positions) {
  const fragment = document.createDocumentFragment();
  const selected = new Set(positions);
  let plainText = "";

  Array.from(phrase).forEach((character, index) => {
    if (!selected.has(index)) {
      plainText += character;
      return;
    }

    fragment.append(plainText);
    plainText = "";
    const letter = document.createElement("mark");
    letter.textContent = character;
    fragment.append(letter);
  });
  fragment.append(plainText);
  return fragment;
}

async function copyPhrase(phrase) {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(phrase);
      return true;
    } catch {
      // Try a selection-based copy when browser permissions require it.
    }
  }

  const focused = document.activeElement;
  const buffer = document.createElement("textarea");
  buffer.className = "clipboard-text";
  buffer.tabIndex = -1;
  buffer.value = phrase;
  document.body.append(buffer);
  buffer.focus({ preventScroll: true });
  buffer.select();
  try {
    return document.execCommand("copy");
  } catch {
    return false;
  } finally {
    buffer.remove();
    focused?.focus({ preventScroll: true });
  }
}

function candidateCard(candidate, index) {
  const card = document.createElement("li");
  card.className = "result-card";

  const rank = document.createElement("span");
  rank.className = "result-rank";
  rank.setAttribute("aria-hidden", "true");
  rank.textContent = String(index + 1);

  const content = document.createElement("div");
  const phrase = document.createElement("p");
  phrase.className = "result-phrase";
  phrase.tabIndex = -1;
  phrase.append(phraseWithHighlights(candidate.phrase, candidate.positions));

  const detail = document.createElement("div");
  detail.className = "result-detail";
  const internal = document.createElement("span");
  internal.textContent = candidate.internal === 0
    ? "Initials only"
    : `${candidate.internal} internal ${candidate.internal === 1 ? "letter" : "letters"}`;

  const copy = document.createElement("button");
  copy.className = "copy";
  copy.type = "button";
  copy.textContent = "Copy";
  copy.setAttribute("aria-label", `Copy suggestion ${index + 1}`);
  let resetCopyLabel;
  copy.addEventListener("click", async () => {
    const copied = await copyPhrase(candidate.phrase);
    copy.textContent = copied ? "Copied" : "Copy unavailable";
    copy.setAttribute("aria-label", copied ? `Copied suggestion ${index + 1}` : `Copy unavailable for suggestion ${index + 1}`);
    announcement.textContent = copied
      ? `Suggestion ${index + 1} copied.`
      : "Automatic copy is unavailable. You can select and copy the phrase.";
    clearTimeout(resetCopyLabel);
    resetCopyLabel = setTimeout(() => {
      copy.textContent = "Copy";
      copy.setAttribute("aria-label", `Copy suggestion ${index + 1}`);
    }, 2200);
  });

  const keep = document.createElement("button");
  keep.className = "keep-selection";
  keep.type = "button";
  keep.textContent = "Keep selection";
  keep.hidden = true;
  keep.addEventListener("pointerdown", event => event.preventDefault());
  keep.addEventListener("focusout", updateSelection);
  keep.addEventListener("click", () => keepSelection(keep, phrase));

  const actions = document.createElement("div");
  actions.className = "result-actions";
  actions.append(keep, copy);
  detail.append(internal, actions);
  content.append(phrase, detail);
  card.append(rank, content);
  return card;
}

function displayResult(result, previousQuestion, answer) {
  const count = result.candidates.length;
  if (count === 0) {
    displayEmpty("No matching names", result.message || "Try adjusting the spelling rule or editing your constraints.",
      result.clarification || previousQuestion, answer);
    announcement.textContent = result.clarification || `No matching names for ${result.target}. ${emptyDescription.textContent}`;
    return;
  }

  emptyResult.hidden = true;
  resultSummary.textContent = `${count} ${count === 1 ? "name" : "names"} for ${result.target}`;
  resultSummary.hidden = false;
  selectionHelp.hidden = false;
  resultList.replaceChildren(...result.candidates.map(candidateCard));
  resultList.hidden = false;
  resultMessage = result.message || "";
  updateResultNote();
  refine.hidden = false;
  announcement.textContent = `${resultSummary.textContent}. Highlighted letters in each name spell the target.`;
}

function validate(request) {
  target.setCustomValidity(/^[A-Za-z]{2,16}$/.test(target.value.trim()) ? "" : "Enter 2–16 letters, A–Z.");
  if (!target.reportValidity()) {
    return false;
  }

  description.setCustomValidity(request.description ? "" : "Enter a project description.");
  return description.reportValidity();
}

function setBusy(nextBusy) {
  busy = nextBusy;
  projectFields.disabled = nextBusy;
  generate.setAttribute("aria-disabled", String(nextBusy));
  generateLabel.textContent = nextBusy ? "Generating…" : "Generate names";
  resultList.setAttribute("aria-busy", String(nextBusy));
}

function revealSuggestions() {
  if (resultSection.getBoundingClientRect().top >= window.innerHeight - 70) {
    resultSection.scrollIntoView({ block: "start" });
  }
}

async function submit(event) {
  event.preventDefault();
  if (busy) {
    return;
  }

  const request = readRequest();
  if (!validate(request)) {
    return;
  }

  const retry = event.currentTarget === clarification;
  if (retry && (clarification.hidden || JSON.stringify(request) !== JSON.stringify(lastRequest))) {
    updateResultNote();
    return;
  }
  const previousQuestion = retry ? objectQuestion.textContent : "";
  const payload = retry ? { ...request, observed_object: observedObject.value.trim() } : request;
  lastRequest = request;
  generate.focus({ preventScroll: true });
  announcement.textContent = "Generating names.";
  setBusy(true);
  displayEmpty("Generating names…", `Checking spelling and constraints for ${request.target}.`);
  revealSuggestions();

  try {
    const response = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.error || "Try generating again.");
    }
    displayResult(result, previousQuestion, payload.observed_object);
  } catch (error) {
    const message = error instanceof TypeError || error instanceof SyntaxError
      ? "Check that the local engine is running, then try again."
      : error.message;
    displayEmpty("Generation failed", message, previousQuestion, payload.observed_object);
    announcement.textContent = `Generation failed. ${message}`;
  } finally {
    setBusy(false);
  }
}

async function showEngineStatus() {
  const status = document.getElementById("engine-status");
  try {
    const response = await fetch("/api/status");
    if (!response.ok) {
      throw new Error("Engine status unavailable");
    }
    const { mode } = await response.json();
    if (mode === "gguf") {
      status.textContent = "Local GGUF model";
    } else if (mode === "terms") {
      status.textContent = "Local terms + rules";
    } else if (mode === "heuristic") {
      status.textContent = "Local heuristic prototype";
    } else {
      throw new Error("Unknown engine mode");
    }
    status.dataset.state = "ready";
  } catch {
    status.textContent = "Local engine unavailable";
    status.dataset.state = "error";
  }
}

// Offer every finite limit accepted by the API, including those in near-miss hints.
const unlimited = maxInternal.querySelector('option[value=""]');
for (let limit = 2; limit <= 16; limit++) {
  maxInternal.add(new Option(`Up to ${limit} internal letters`, String(limit)), unlimited);
}

for (const button of exampleButtons) {
  button.addEventListener("click", loadExample);
}
form.addEventListener("input", event => {
  target.setCustomValidity("");
  description.setCustomValidity("");
  if (event.target === locks) {
    updateKeptTerms();
  }
  updateExampleButtons();
  updateResultNote();
});
form.addEventListener("submit", submit);
clarification.addEventListener("submit", submit);
refineToggle.addEventListener("click", () => setRefineExpanded(refineControls.hidden));
refineText.addEventListener("input", () => refineText.setCustomValidity(""));
document.getElementById("refine-keep").addEventListener("click", () => applyRefinement(locks));
document.getElementById("refine-exclude").addEventListener("click", () => applyRefinement(banned));
document.addEventListener("selectionchange", updateSelection);

updateKeptTerms();
showEngineStatus();
