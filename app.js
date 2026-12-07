"use strict";

const $ = (id) => document.getElementById(id);
const bank = JSON.parse($("bank").textContent);
const byId = new Map(bank.map((problem) => [problem.id, problem]));
const levels = { all: "全部", matched: "基础", stretch: "提高", advanced: "进阶", final: "压轴" };
const tracks = { combined: "装饰器 × 生成器", decorator: "装饰器", generator: "生成器", data: "数据结构与算法" };
const key = "cs1302a-python-practice-v1";
const editor = $("editor");
const editorHighlight = $("editor-highlight");
const lineNumbers = $("line-numbers");
const indentStep = "    ";
const suiteHeader = /^[ \t]*(?:async[ \t]+)?(?:class|def|if|elif|else|for|while|try|except|finally|with|match|case)(?!\p{ID_Continue})/u;
const pythonKeywords = new Set(
  "False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield".split(" ")
);
const pythonTokens = /(?<comment>#[^\r\n]*)|(?:[rRuUbBfF]|[rR][bBfF]|[bBfF][rR])?(?<delimiter>"""|'''|"|')|(?<number>0[xX](?:_?[0-9a-fA-F])+|0[bB](?:_?[01])+|0[oO](?:_?[0-7])+|(?:[0-9](?:_?[0-9])*(?:\.(?:[0-9](?:_?[0-9])*)?)?|\.[0-9](?:_?[0-9])*)(?:[eE][+-]?[0-9](?:_?[0-9])*)?[jJ]?)|(?<word>[\p{ID_Start}_][\p{ID_Continue}]*)|(?<punctuation>[[\](){}:])/gu;
const outcomes = new Map();
let records = {};
let current = null;
let currentLevel = "all";
let worker;
let workerUrl;
let workerReady = false;
let run;
let timer;
let allowTabExit = false;

try {
  records = JSON.parse(localStorage.getItem(key) || "{}") || {};
} catch {
  records = {};
}

function save() {
  try {
    localStorage.setItem(key, JSON.stringify(records));
  } catch {
    // Still keep progress in memory when browser storage is unavailable.
  }
}

function recordFor(id) {
  if (!records[id]) records[id] = { attempts: 0, solved: false, starred: false };
  return records[id];
}

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (className) node.className = className;
  return node;
}

function stringEnd(source, start, delimiter) {
  let index = start;
  while (index < source.length) {
    if (source.startsWith(delimiter, index)) return index + delimiter.length;
    const char = source[index];
    if (char === "\\") {
      // Consume the escaped character, including an escaped line break.
      index += source.startsWith("\r\n", index + 1) ? 3 : 2;
    } else if (delimiter.length === 1 && (char === "\r" || char === "\n")) {
      break;
    } else {
      index += 1;
    }
  }
  return Math.min(index, source.length);
}

function* scanPython(source) {
  const pattern = new RegExp(pythonTokens);
  for (let token; (token = pattern.exec(source)) !== null;) {
    const { delimiter } = token.groups;
    if (delimiter) pattern.lastIndex = stringEnd(source, pattern.lastIndex, delimiter);
    yield { start: token.index, end: pattern.lastIndex, ...token.groups };
  }
}

function appendCodeText(parent, source, start, end, guides) {
  const text = source.slice(start, end);
  let offset = 0;
  if (guides) {
    for (const indent of text.matchAll(/^[ \t]+/gm)) {
      const absolute = start + indent.index;
      if (absolute > 0 && source[absolute - 1] !== "\n") continue;
      if (offset < indent.index) parent.append(document.createTextNode(text.slice(offset, indent.index)));
      parent.append(element("span", indent[0], "indent-guide"));
      offset = indent.index + indent[0].length;
    }
  }
  if (offset < text.length) parent.append(document.createTextNode(text.slice(offset)));
}

function highlightPython(target, source, guides = false) {
  const content = document.createDocumentFragment();
  let offset = 0;
  for (const token of scanPython(source)) {
    const { start, end, delimiter, comment, number, word } = token;
    let style;
    if (delimiter) style = "string";
    else if (comment) style = "comment";
    else if (number) style = "number";
    else if (pythonKeywords.has(word)) style = "keyword";
    else continue;

    appendCodeText(content, source, offset, start, guides);
    const span = element("span", undefined, "py-" + style);
    appendCodeText(span, source, start, end, guides);
    content.append(span);
    offset = end;
  }
  appendCodeText(content, source, offset, source.length, guides);
  target.replaceChildren(content);
}

function leadingIndent(line) {
  return /^[ \t]*/.exec(line)[0];
}

function nextLineIndent(beforeCaret, afterCaret) {
  const lineStart = beforeCaret.lastIndexOf("\n") + 1;
  const line = beforeCaret.slice(lineStart);
  const indent = leadingIndent(line);
  const blockEnd = /^:[ \t]*(?:#[^\n]*)?$/;
  if (!/:[ \t]*(?:#[^\n]*)?$/.test(line) || !/^[ \t]*(?:#.*)?$/.test(afterCaret)) return indent;

  let depth = 0;
  let headerStart = 0;
  let previous = 0;
  for (const { start, end, punctuation } of scanPython(beforeCaret)) {
    if (depth === 0) {
      const gap = beforeCaret.slice(previous, start);
      for (const newline of gap.matchAll(/(?<!\\)\n/g)) {
        headerStart = previous + newline.index + 1;
      }
    }
    previous = end;
    if (!punctuation) continue;
    if ("([{".includes(punctuation)) depth += 1;
    else if (")]}".includes(punctuation)) depth = Math.max(0, depth - 1);
    else if (start >= lineStart && depth === 0 && blockEnd.test(beforeCaret.slice(start))) {
      const header = beforeCaret.slice(headerStart, start);
      if (suiteHeader.test(header)) return leadingIndent(header) + indentStep;
    }
  }
  return indent;
}

function renderList() {
  const solved = bank.filter((problem) => records[problem.id]?.solved).length;
  $("progress").value = solved;
  $("progress-label").textContent = solved + " / " + bank.length + " 已通过";
  for (const button of $("level-filters").children) {
    button.setAttribute("aria-pressed", String(button.dataset.level === currentLevel));
  }
  const track = $("track").value;
  const onlyStars = $("star-filter").checked;
  const items = bank.filter((problem) =>
    (currentLevel === "all" || problem.level === currentLevel) &&
    (track === "all" || problem.track === track) &&
    (!onlyStars || records[problem.id]?.starred)
  );
  const nav = $("questions");
  const scroll = nav.scrollTop;
  nav.replaceChildren();
  let section = "";
  for (const problem of items) {
    if (section !== problem.level) {
      section = problem.level;
      const heading = element("h3", undefined, "group-title");
      heading.style.margin = "0";
      heading.append(element("span", levels[section]), element("span", items.filter((p) => p.level === section).length + " 题"));
      nav.append(heading);
    }
    const link = element("a", undefined, "question-link");
    link.href = "#q" + problem.id;
    link.title = problem.title;
    if (current?.id === problem.id) link.setAttribute("aria-current", "page");
    const state = records[problem.id];
    const label = element("span", state?.solved ? "✓" : state?.starred ? "★" : "", state?.solved ? "done" : "starred");
    if (state?.solved || state?.starred) label.setAttribute("aria-label", state.solved ? "已通过" : "已收藏");
    link.append(element("span", String(problem.id).padStart(2, "0"), "q-number"), element("span", problem.name, "q-name"), label);
    nav.append(link);
  }
  if (!items.length) nav.append(element("p", "当前筛选下没有题目。", "empty"));
  nav.scrollTop = scroll;
}

function updateStatus() {
  if (!current) return;
  const record = recordFor(current.id);
  $("solved-status").textContent = record.solved ? "已通过" : "待完成";
  $("solved-status").className = record.solved ? "done" : "";
  $("attempts").textContent = "评测 " + record.attempts + " 次";
  $("star").textContent = record.starred ? "★" : "☆";
  $("star").setAttribute("aria-pressed", String(record.starred));
  $("star").setAttribute("aria-label", record.starred ? "取消收藏本题" : "收藏本题");
}

function testCode(test) {
  return (test.setup ? test.setup + "\n\n" : "") + "print(repr(" + test.expression + "))";
}

function syncEditorScroll() {
  editorHighlight.scrollTop = editor.scrollTop;
  editorHighlight.scrollLeft = editor.scrollLeft;
  lineNumbers.scrollTop = editor.scrollTop;
}

function syncEditorViewport() {
  editorHighlight.style.width = editor.clientWidth + "px";
  editorHighlight.style.height = editor.clientHeight + "px";
  lineNumbers.style.height = editor.clientHeight + "px";
  syncEditorScroll();
}

function refreshEditor() {
  const count = editor.value.split("\n").length;
  lineNumbers.textContent = Array.from({ length: count }, (_, i) => i + 1).join("\n");
  highlightPython(editorHighlight, editor.value, true);
  // Keep the visually blank final line in the mirrored scroll area.
  if (editor.value.endsWith("\n")) editorHighlight.append(document.createTextNode("\u200b"));
  syncEditorViewport();
}

function adjacent(id, label) {
  const neighbor = byId.get(id);
  const link = $(label);
  link.hidden = !neighbor;
  if (!neighbor) return;
  link.href = "#q" + neighbor.id;
  link.textContent = (label === "previous" ? "上一题" : "下一题") + " · " + neighbor.id;
}

function openQuestion(problem) {
  const first = problem.tests[0];
  $("crumb").textContent = levels[problem.level] + " / " + tracks[problem.track];
  $("question-title").textContent = problem.title;
  $("question-number").textContent = "Question " + String(problem.id).padStart(2, "0");
  $("focus").textContent = problem.focus;
  $("signature").textContent = problem.starter.split("\n")[0].slice(4, -1);
  $("prompt").replaceChildren(...problem.rules.map((rule) => element("p", rule)));
  highlightPython($("example-test"), testCode(first));
  $("example-result").textContent = first.stdout + first.expected;
  editor.value = recordFor(problem.id).draft ?? problem.starter;
  editor.scrollTop = 0;
  editor.scrollLeft = 0;
  refreshEditor();
  $("hint").textContent = problem.hint;
  $("explanation").textContent = problem.explanation;
  highlightPython($("solution"), problem.solution);
  $("tests-label").textContent = "全部测试数据（" + problem.tests.length + "）";
  $("tests").replaceChildren(...problem.tests.map((test, i) => {
    const item = element("section", undefined, "test-case");
    item.lang = "en";
    const code = element("pre");
    highlightPython(code, testCode(test));
    item.append(element("strong", (i + 1) + ". " + test.name), code, element("pre", "Expected:\n" + test.stdout + test.expected));
    return item;
  }));
  document.querySelectorAll(".explanations details").forEach((node) => { node.open = false; });
  adjacent(problem.id - 1, "previous");
  adjacent(problem.id + 1, "next");
  updateStatus();
  updateResults();
}

function route(initial = false) {
  const hash = location.hash.slice(1);
  if (hash.startsWith("level-")) {
    const level = hash.slice(6);
    const first = bank.find((problem) => problem.level === level);
    if (first) {
      currentLevel = level;
      $("track").value = "all";
      $("star-filter").checked = false;
      location.replace("#q" + first.id);
      return;
    }
  }
  current = /^q\d+$/.test(hash) ? byId.get(Number(hash.slice(1))) ?? null : null;
  const view = current ? "exercise" : hash === "guide" ? "guide" : "tutorial";
  for (const page of ["tutorial", "exercise", "guide"]) $(page).hidden = view !== page;
  for (const page of ["tutorial", "guide", "exercise"]) {
    const link = $(page === "exercise" ? "practice-link" : page + "-link");
    if (view === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (current) {
    const track = $("track").value;
    if (currentLevel !== "all" && currentLevel !== current.level) currentLevel = current.level;
    if (track !== "all" && track !== current.track) $("track").value = "all";
    if ($("star-filter").checked && !recordFor(current.id).starred) $("star-filter").checked = false;
    openQuestion(current);
    $("practice-link").href = "#q" + current.id;
  }
  renderList();
  if (!initial) {
    if (current && window.matchMedia("(max-width: 690px)").matches) $("main").scrollIntoView();
    else window.scrollTo(0, 0);
  }
}

function resultValue(value, stdout) {
  return (value || "—") + (stdout ? "\n\nPrint:\n" + stdout : "");
}

function resultTable(cases, rows) {
  if (!rows.length) return null;
  const labels = { pass: "通过", fail: "结果不符", syntax: "语法错误", recursion: "递归深度超限", error: "运行错误", timeout: "超时" };
  const table = element("table");
  const head = table.createTHead().insertRow();
  for (const label of ["Test", "Expected", "Got"]) head.append(element("th", label));
  const tbody = table.createTBody();
  rows.forEach((result, index) => {
    const test = cases[index];
    const row = tbody.insertRow();
    row.className = result.status === "syntax" || result.status === "recursion" ? "error" : result.status;
    row.insertCell().append(element("span", labels[result.status], "status"), element("span", test.name));
    row.insertCell().append(element("pre", resultValue(test.expected, test.stdout)));
    row.insertCell().append(element("pre", result.error || resultValue(result.actual, result.stdout)));
  });
  return table;
}

function updateResults() {
  if (!current) return;
  const result = outcomes.get(current.id);
  const busy = Boolean(run);
  $("run-all").disabled = busy;
  $("run-sample").disabled = busy;
  $("stop").hidden = !busy;
  $("reset").disabled = run?.problem.id === current.id;
  $("runtime").textContent = busy
    ? (workerReady ? "评测进行中" : "正在启动内置 Python")
    : (workerReady ? "Python 已就绪" : "内置 Python 3 · 可离线评测");
  const panel = $("results");
  panel.hidden = !result;
  if (!result) return;
  const table = resultTable(result.cases, result.rows);
  panel.className = "results " + result.status;
  $("result-heading").textContent = result.message;
  $("result-table").replaceChildren(...(table ? [table] : []));
  if (result.detail) $("result-table").append(element("pre", result.detail));
}

function releaseWorkerUrl() {
  if (workerUrl) URL.revokeObjectURL(workerUrl);
  workerUrl = undefined;
}

function discardWorker() {
  if (worker) worker.terminate();
  releaseWorkerUrl();
  worker = undefined;
  workerReady = false;
}

function finish(status, message) {
  if (!run) return;
  clearTimeout(timer);
  const completed = run;
  run = null;
  completed.result.status = status;
  completed.result.message = message;
  if (status === "pass" && !completed.sample) {
    recordFor(completed.problem.id).solved = true;
    save();
  }
  updateStatus();
  renderList();
  updateResults();
}

function startTimer(ms, callback) {
  clearTimeout(timer);
  timer = setTimeout(callback, ms);
}

function handleWorker(data) {
  if (!run) return;
  if (data.kind === "ready") {
    releaseWorkerUrl();
    workerReady = true;
    dispatch();
  } else if (data.kind === "case") {
    run.result.rows.push(data.result);
    run.result.message = "已评测 " + run.result.rows.length + " / " + run.result.cases.length;
    startCaseTimer();
    updateResults();
  } else if (data.kind === "done") {
    const count = run.result.rows.filter((row) => row.status === "pass").length;
    const total = run.result.cases.length;
    const noun = run.sample ? "样例" : "测试";
    const syntax = run.result.rows.some((row) => row.status === "syntax");
    const recursion = run.result.rows.some((row) => row.status === "recursion");
    const summary = count + " / " + total + " " + noun + "通过";
    if (syntax) finish("error", "语法错误 · 查看 answer.py 的报错行");
    else if (recursion) finish("error", summary + " · 递归深度超限，检查递归终止条件");
    else finish(count === total ? "pass" : "fail", summary);
  } else if (data.kind === "error") {
    const message = workerReady
      ? "Python 运行环境中断，请重试。"
      : "内置 Python 启动失败。请用 Chrome 或 Edge 打开下载到本地的 HTML。";
    run.result.detail = data.message;
    discardWorker();
    finish("error", message);
  }
}

function startCaseTimer() {
  startTimer(7000, () => {
    const index = run.result.rows.length;
    if (index < run.result.cases.length) run.result.rows.push({ status: "timeout", error: "This test exceeded 7 seconds." });
    discardWorker();
    finish("error", "评测超时，代码已经停止。");
  });
}

function dispatch() {
  run.result.message = "正在运行 Python 测试";
  startCaseTimer();
  worker.postMessage({ kind: "grade", source: run.source, cases: run.result.cases });
  if (!run.sample) {
    recordFor(run.problem.id).attempts += 1;
    save();
    updateStatus();
  }
  updateResults();
}

function evaluate(sample) {
  if (!current || run) return;
  const result = {
    cases: sample ? current.tests.slice(0, 1) : current.tests,
    rows: [], status: "running", message: "正在启动内置 Python",
  };
  run = { problem: current, result, sample, source: editor.value };
  outcomes.set(current.id, result);
  const record = recordFor(current.id);
  record.draft = editor.value;
  save();
  updateResults();
  if (workerReady) {
    dispatch();
    return;
  }
  startTimer(60000, () => {
    discardWorker();
    finish("error", "内置 Python 启动超时。可重试或使用 README 里的命令行评测。");
  });
  try {
    const blob = new Blob([$("runner").textContent], { type: "text/javascript" });
    workerUrl = URL.createObjectURL(blob);
    const created = new Worker(workerUrl);
    worker = created;
    worker.onmessage = (event) => { if (worker === created) handleWorker(event.data); };
    worker.onerror = (event) => {
      event.preventDefault();
      if (worker === created) handleWorker({ kind: "error", message: event.message });
    };
    worker.postMessage({ kind: "boot", assets: $("runtime-assets").textContent });
  } catch (error) {
    handleWorker({ kind: "error", message: String(error) });
  }
}

for (const [value, label] of Object.entries(levels)) {
  const button = element("button", label);
  button.type = "button";
  button.dataset.level = value;
  button.addEventListener("click", () => {
    currentLevel = value;
    $("questions").scrollTop = 0;
    renderList();
  });
  $("level-filters").append(button);
}
for (const link of document.querySelectorAll("[data-problem]")) {
  const topic = bank.find((problem) => problem.name === link.dataset.problem);
  link.href = "#q" + topic.id;
}
for (const snippet of document.querySelectorAll("#tutorial pre code")) {
  highlightPython(snippet, snippet.textContent);
}
$("track").addEventListener("change", renderList);
$("star-filter").addEventListener("change", renderList);
$("star").addEventListener("click", () => {
  const record = recordFor(current.id);
  record.starred = !record.starred;
  save();
  updateStatus();
  renderList();
});
$("reset").addEventListener("click", () => {
  const record = recordFor(current.id);
  if (editor.value !== current.starter && !window.confirm("把这题恢复成初始代码？")) return;
  delete record.draft;
  outcomes.delete(current.id);
  save();
  openQuestion(current);
  editor.focus();
});
$("run-all").addEventListener("click", () => evaluate(false));
$("run-sample").addEventListener("click", () => evaluate(true));
$("stop").addEventListener("click", () => {
  discardWorker();
  finish("error", "已停止本次评测。");
});
function storeDraft() {
  recordFor(current.id).draft = editor.value;
  save();
  refreshEditor();
}
function replaceEditorSelection(text) {
  const command = text ? "insertText" : "delete";
  if (document.execCommand(command, false, text)) return;
  editor.setRangeText(text, editor.selectionStart, editor.selectionEnd, "end");
  editor.dispatchEvent(new Event("input", { bubbles: true }));
}
function insertIndentedLine(event) {
  const before = editor.value.slice(0, editor.selectionStart);
  const after = editor.value.slice(editor.selectionEnd).split("\n", 1)[0];
  const indent = nextLineIndent(before, after);
  if (!indent) return;
  event.preventDefault();
  replaceEditorSelection("\n" + indent);
}
function deleteIndentStep(event) {
  const caret = editor.selectionStart;
  if (caret === 0 || caret !== editor.selectionEnd) return;
  const lineStart = editor.value.lastIndexOf("\n", caret - 1) + 1;
  const indent = editor.value.slice(lineStart, caret);
  if (!/^[ \t]+$/.test(indent)) return;

  let column = 0;
  let previousStop = 0;
  for (let index = 0; index < indent.length; index += 1) {
    const remainder = column % indentStep.length;
    if (remainder === 0) previousStop = index;
    column += indent[index] === "\t" ? indentStep.length - remainder : 1;
  }
  event.preventDefault();
  editor.setSelectionRange(lineStart + previousStop, caret);
  replaceEditorSelection("");
}
editor.addEventListener("input", storeDraft);
editor.addEventListener("beforeinput", (event) => {
  if (!event.cancelable || event.isComposing) return;
  const newline = event.inputType === "insertLineBreak" || event.inputType === "insertParagraph";
  if (newline) insertIndentedLine(event);
  else if (event.inputType === "deleteContentBackward") deleteIndentStep(event);
});
editor.addEventListener("scroll", syncEditorScroll);
if (typeof ResizeObserver !== "undefined") {
  new ResizeObserver(syncEditorViewport).observe(editor);
} else {
  window.addEventListener("resize", syncEditorViewport);
}
editor.addEventListener("keydown", (event) => {
  if (event.isComposing) return;
  if (event.key === "Escape") {
    allowTabExit = true;
    return;
  }
  if (event.key === "Tab" && !event.shiftKey && !allowTabExit) {
    event.preventDefault();
    replaceEditorSelection(indentStep);
  }
  if (event.key === "Backspace" && !event.ctrlKey && !event.metaKey && !event.altKey && !event.shiftKey) {
    deleteIndentStep(event);
  }
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    evaluate(false);
  } else if (event.key === "Enter" && !event.altKey && !event.shiftKey) {
    insertIndentedLine(event);
  }
  allowTabExit = false;
});
window.addEventListener("hashchange", () => route());
route(true);
