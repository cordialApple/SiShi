"use strict";

const POSITIONS = ["top", "bottom", "left", "right"];
const MAX_CLUES = 4;
const RESULT_COUNT = 10;
const POSITION_NAMES = { top: "上", bottom: "下", left: "左", right: "右" };
const FRAME_RECT = { x: 3, y: 3, width: 22, height: 22, rx: 2 };
const REGION_RECTS = {
  top: { x: 3, y: 3, width: 22, height: 11 },
  bottom: { x: 3, y: 14, width: 22, height: 11 },
  left: { x: 3, y: 3, width: 11, height: 22 },
  right: { x: 14, y: 3, width: 11, height: 22 },
};
const SVG_NS = "http://www.w3.org/2000/svg";
const LAYOUT_NAMES = {
  "⿰": "左右", "⿱": "上下", "⿲": "左中右", "⿳": "上中下", "⿴": "全包围", "⿵": "上三包围",
  "⿶": "下三包围", "⿷": "左三包围", "⿸": "左上包围", "⿹": "右上包围", "⿺": "左下包围", "⿻": "镶嵌",
};
const LAYOUT_MARKS = /[\u2FF0-\u2FFB]/gu;

const elements = {
  form: document.getElementById("searchForm"),
  clueList: document.getElementById("clueList"),
  clueTemplate: document.getElementById("clueTemplate"),
  addClue: document.getElementById("addClue"),
  searchButton: document.getElementById("searchButton"),
  examplesBlock: document.getElementById("examplesBlock"),
  exampleChips: document.getElementById("exampleChips"),
  errorBox: document.getElementById("errorBox"),
  resultsSection: document.getElementById("resultsSection"),
  resultsHeading: document.getElementById("resultsHeading"),
  resultsMeta: document.getElementById("resultsMeta"),
  resultsEmpty: document.getElementById("resultsEmpty"),
  results: document.getElementById("results"),
  offlineBanner: document.getElementById("offlineBanner"),
  retryHealth: document.getElementById("retryHealth"),
  modelInfo: document.getElementById("modelInfo"),
  toast: document.getElementById("toast"),
};

let nextClueId = 0;
let toastTimer = 0;

const state = {
  clues: [createClue("", "left"), createClue("", "right")],
  expected: null,
  searching: false,
};

function createClue(glyph, position) {
  nextClueId += 1;
  return { id: nextClueId, glyph, position };
}

function lastCharacter(text) {
  const chars = Array.from(text.trim());
  return chars.length ? chars[chars.length - 1] : "";
}

function createSpan(className, text) {
  const span = document.createElement("span");
  span.className = className;
  if (text !== undefined) {
    span.textContent = text;
  }
  return span;
}

function glyphInputs() {
  return elements.clueList.querySelectorAll(".glyph-input");
}

function formatDecomposition(ids) {
  const layout = LAYOUT_NAMES[ids?.[0]];
  if (!layout) {
    return ids || "";
  }
  return `${layout}：${Array.from(ids.slice(1).replace(LAYOUT_MARKS, "")).join(" · ")}`;
}

function createSvgRect(attributes, className) {
  const rect = document.createElementNS(SVG_NS, "rect");
  for (const [key, value] of Object.entries(attributes)) {
    rect.setAttribute(key, String(value));
  }
  rect.classList.add(className);
  return rect;
}

function buildRegionIcon(position) {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", "0 0 28 28");
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("region-icon");
  svg.append(
    createSvgRect(FRAME_RECT, "region-frame"),
    createSvgRect(REGION_RECTS[position], "region-fill"),
  );
  return svg;
}

function buildClueRow(clue, index) {
  const row = elements.clueTemplate.content.firstElementChild.cloneNode(true);
  const inputId = `clueGlyph${clue.id}`;
  const label = row.querySelector(".clue-label");
  const input = row.querySelector(".glyph-input");
  const group = row.querySelector(".position-group");
  const removeButton = row.querySelector(".remove-clue");

  label.htmlFor = inputId;
  row.querySelector(".clue-number").textContent = String(index + 1);
  input.id = inputId;
  input.value = clue.glyph;
  group.setAttribute("aria-label", `线索 ${index + 1} 的位置`);
  removeButton.setAttribute("aria-label", `删除线索 ${index + 1}`);
  removeButton.disabled = state.clues.length <= 1;

  bindGlyphInput(input, clue);

  for (const position of POSITIONS) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "position-button";
    button.dataset.position = position;
    button.setAttribute("aria-pressed", String(clue.position === position));
    const text = document.createElement("span");
    text.textContent = POSITION_NAMES[position];
    button.append(buildRegionIcon(position), text);
    button.addEventListener("click", () => {
      clue.position = position;
      for (const sibling of group.querySelectorAll(".position-button")) {
        sibling.setAttribute("aria-pressed", String(sibling === button));
      }
    });
    group.append(button);
  }

  removeButton.addEventListener("click", () => {
    state.clues = state.clues.filter((item) => item !== clue);
    renderClues();
    const inputs = glyphInputs();
    inputs[Math.min(index, inputs.length - 1)]?.focus();
  });

  return row;
}

function bindGlyphInput(input, clue) {
  const commit = () => {
    const glyph = lastCharacter(input.value);
    if (input.value !== glyph) {
      input.value = glyph;
    }
    clue.glyph = glyph;
    input.classList.remove("invalid");
  };
  input.addEventListener("compositionend", commit);
  input.addEventListener("input", (event) => {
    if (event.isComposing) {
      return;
    }
    commit();
  });
  input.addEventListener("focus", () => input.select());
}

function renderClues() {
  elements.clueList.replaceChildren(
    ...state.clues.map((clue, index) => buildClueRow(clue, index)),
  );
  elements.addClue.disabled = state.clues.length >= MAX_CLUES;
}

function addClue() {
  if (state.clues.length >= MAX_CLUES) {
    return;
  }
  const used = new Set(state.clues.map((clue) => clue.position));
  const position = POSITIONS.find((item) => !used.has(item)) ?? "top";
  state.clues.push(createClue("", position));
  renderClues();
  const inputs = glyphInputs();
  inputs[inputs.length - 1]?.focus();
}

function showError(message) {
  elements.errorBox.textContent = message;
  elements.errorBox.hidden = false;
}

function clearError() {
  elements.errorBox.hidden = true;
  elements.errorBox.textContent = "";
}

function showToast(message) {
  elements.toast.textContent = message;
  elements.toast.classList.add("visible");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => elements.toast.classList.remove("visible"), 1800);
}

function setOffline(offline) {
  elements.offlineBanner.hidden = !offline;
}

function setSearching(searching) {
  state.searching = searching;
  elements.searchButton.disabled = searching;
  elements.searchButton.classList.toggle("loading", searching);
  elements.searchButton.querySelector(".button-label").textContent =
    searching ? "查找中…" : "查找";
  elements.resultsSection.setAttribute("aria-busy", String(searching));
}

function formatDetail(detail) {
  const unrenderable = /Cannot render '(.+)'/.exec(typeof detail === "string" ? detail : "");
  if (unrenderable) {
    return `模型不认识「${unrenderable[1]}」，换一个字试试。`;
  }
  return "这次查询无法处理，请检查线索。";
}

function formatLatency(latencyMs) {
  if (latencyMs < 1) {
    return "不到 1 毫秒";
  }
  if (latencyMs < 10) {
    return `${latencyMs.toFixed(1)} 毫秒`;
  }
  return `${Math.round(latencyMs)} 毫秒`;
}

function describeModel(model) {
  const seed = /seed(\d+)/.exec(model ?? "");
  const kind = (model ?? "").startsWith("cnn") ? "卷积神经网络字形检索" : model;
  return seed ? `${kind} · 种子 ${seed[1]}` : kind;
}

function collectClues() {
  const inputs = glyphInputs();
  let firstMissing = null;
  state.clues.forEach((clue, index) => {
    const input = inputs[index];
    const missing = !clue.glyph;
    input?.classList.toggle("invalid", missing);
    if (missing && !firstMissing) {
      firstMissing = input;
    }
  });
  if (firstMissing) {
    firstMissing.focus();
    return null;
  }
  return state.clues.map(({ glyph, position }) => ({ glyph, position }));
}

async function runSearch() {
  if (state.searching) {
    return;
  }
  clearError();
  const clues = collectClues();
  if (!clues) {
    showError("每条线索都要填一个字。请补上或删掉空的线索。");
    return;
  }
  setSearching(true);
  try {
    const response = await fetch("/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clues, k: RESULT_COUNT }),
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      showError(formatDetail(payload.detail));
      return;
    }
    setOffline(false);
    renderResults(payload);
    revealResults();
  } catch {
    setOffline(true);
    showError("连不上模型。");
  } finally {
    setSearching(false);
  }
}

function buildResultCard(result) {
  const item = document.createElement("li");
  const card = document.createElement("button");
  card.type = "button";
  card.className = "result-card";
  card.classList.toggle("top-result", result.rank === 1);
  const isExpected = Boolean(state.expected) && result.char === state.expected;
  card.classList.toggle("expected", isExpected);
  const pinyin = (result.pinyin ?? []).join(", ");
  card.setAttribute(
    "aria-label",
    `第 ${result.rank} 名：${result.char}${pinyin ? `，${pinyin}` : ""}。点击复制。`,
  );

  const glyph = createSpan("glyph", result.char);
  glyph.lang = "zh-Hans";

  const decomposition = createSpan("decomposition", formatDecomposition(result.decomposition));
  decomposition.lang = "zh-Hans";

  const score = Number(result.score) || 0;
  const fill = createSpan("score-fill");
  fill.style.width = `${Math.max(0, Math.min(1, score)) * 100}%`;
  const bar = createSpan("score-bar");
  bar.append(fill);
  const scoreRow = createSpan("score-row");
  scoreRow.append(bar, createSpan("score-value", score.toFixed(3)));

  card.append(
    createSpan("rank", `#${result.rank}`),
    glyph,
    createSpan("pinyin", pinyin || "—"),
    decomposition,
    scoreRow,
  );
  if (isExpected) {
    card.append(createSpan("expected-badge", "目标"));
  }
  card.addEventListener("click", () => copyCharacter(result.char));
  item.append(card);
  return item;
}

function renderResults(payload) {
  const results = payload.results ?? [];
  elements.results.replaceChildren(...results.map(buildResultCard));
  elements.resultsEmpty.hidden = results.length > 0;
  if (!results.length) {
    elements.resultsEmpty.textContent = "没有找到。";
  }
  const count = Number(payload.candidate_count ?? 0).toLocaleString("zh-CN");
  const latency = formatLatency(Number(payload.latency_ms ?? 0));
  elements.resultsMeta.textContent = `比对了 ${count} 个字，用时 ${latency}`;
}

function revealResults() {
  const heading = elements.resultsHeading;
  const top = heading.getBoundingClientRect().top;
  if (top >= 0 && top < window.innerHeight * 0.6) {
    return;
  }
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  heading.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
  heading.focus({ preventScroll: true });
}

async function copyCharacter(char) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(char);
    } else {
      copyWithTextarea(char);
    }
    showToast(`已复制「${char}」`);
  } catch {
    showToast(`复制失败，这个字是「${char}」`);
  }
}

// Clipboard API is unavailable over plain http on a LAN IP, e.g. a classroom laptop hitting Docker.
function copyWithTextarea(text) {
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.append(area);
  area.select();
  const copied = document.execCommand("copy");
  area.remove();
  if (!copied) {
    throw new Error("copy failed");
  }
}

function applyExample(example) {
  const clues = (example.clues ?? []).slice(0, MAX_CLUES);
  if (!clues.length) {
    return;
  }
  state.clues = clues.map((clue) => createClue(lastCharacter(clue.glyph ?? ""), clue.position));
  state.expected = example.expected || null;
  renderClues();
  runSearch();
}

function buildExampleChip(example) {
  const chip = document.createElement("button");
  chip.type = "button";
  chip.className = "chip";
  const clueText = (example.clues ?? [])
    .map((clue) => `${clue.glyph}在${POSITION_NAMES[clue.position] ?? clue.position}`)
    .join(" + ");
  chip.append(createSpan("chip-label", example.label || clueText));
  if (example.label && clueText) {
    const detail = createSpan("chip-detail", clueText);
    detail.lang = "zh-Hans";
    chip.append(detail);
  }
  const titleParts = [example.expected && `目标：${example.expected}`, example.note];
  chip.title = titleParts.filter(Boolean).join("。");
  chip.addEventListener("click", () => applyExample(example));
  return chip;
}

async function loadExamples() {
  try {
    const response = await fetch("/api/examples");
    if (!response.ok) {
      return;
    }
    const examples = await response.json();
    if (!Array.isArray(examples) || !examples.length) {
      return;
    }
    elements.exampleChips.replaceChildren(...examples.map(buildExampleChip));
    elements.examplesBlock.hidden = false;
  } catch {
    elements.examplesBlock.hidden = true;
  }
}

async function checkHealth() {
  try {
    const response = await fetch("/api/health", { cache: "no-store" });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const health = await response.json();
    const count = Number(health.candidates ?? 0).toLocaleString("zh-CN");
    elements.modelInfo.textContent = `${describeModel(health.model)} · ${count} 个候选字`;
    setOffline(false);
    return true;
  } catch {
    elements.modelInfo.textContent = "模型未连接";
    setOffline(true);
    return false;
  }
}

async function connect() {
  if (await checkHealth()) {
    loadExamples();
  }
}

async function initialize() {
  for (const slot of document.querySelectorAll(".eq-icon")) {
    slot.replaceWith(buildRegionIcon(slot.dataset.position));
  }
  renderClues();
  elements.addClue.addEventListener("click", addClue);
  elements.form.addEventListener("submit", (event) => {
    event.preventDefault();
    runSearch();
  });
  elements.form.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.isComposing || event.keyCode === 229)) {
      event.preventDefault();
    }
  });
  elements.clueList.addEventListener("input", () => {
    state.expected = null;
  });
  elements.retryHealth.addEventListener("click", connect);
  await connect();
}

initialize();
