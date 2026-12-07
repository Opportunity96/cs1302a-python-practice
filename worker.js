const runtimeBase = "https://cs1302a-python.invalid/";
const runtimeTypes = {
  "pyodide.js": "text/javascript",
  "pyodide.asm.js": "text/javascript",
  "pyodide.asm.wasm": "application/wasm",
  "pyodide-lock.json": "application/json",
  "python_stdlib.zip": "application/zip",
};
let py;

self.onmessage = (event) => {
  const data = event.data;
  if (data.kind === "boot") {
    boot(data.assets);
    return;
  }
  if (data.kind !== "grade" || !py) return;
  try {
    py.globals.set("_answer", data.source);
    for (const test of data.cases) {
      py.globals.set("_case", JSON.stringify(test));
      const result = JSON.parse(py.runPython("json.dumps(grade_case(_answer, json.loads(_case)), ensure_ascii=False)"));
      self.postMessage({ kind: "case", result });
      if (result.status === "syntax") break;
    }
    self.postMessage({ kind: "done" });
  } catch (error) {
    self.postMessage({ kind: "error", message: String(error) });
  }
};

async function unpackAsset(base64, type, compressed) {
  const text = atob(base64);
  const bytes = new Uint8Array(text.length);
  for (let i = 0; i < text.length; i += 1) bytes[i] = text.charCodeAt(i);
  const blob = new Blob([bytes], { type });
  if (!compressed) return blob;
  const stream = blob.stream().pipeThrough(new DecompressionStream("gzip"));
  return new Blob([await new Response(stream).arrayBuffer()], { type });
}

async function loadEmbeddedPython(assetsJSON) {
  const assets = JSON.parse(assetsJSON);
  const resources = new Map(await Promise.all(Object.entries(runtimeTypes).map(async ([name, type]) => {
    const blob = await unpackAsset(assets[name], type, name !== "python_stdlib.zip");
    return [name, blob];
  })));
  const stub = URL.createObjectURL(resources.get("pyodide.js"));
  const runtime = URL.createObjectURL(resources.get("pyodide.asm.js"));
  const fetchBeforeBoot = self.fetch;
  // Pyodide looks up these three files by URL. Serve them from memory during boot.
  self.fetch = async (input) => {
    const url = new URL(input instanceof Request ? input.url : input, runtimeBase);
    const file = resources.get(url.pathname.slice(1));
    if (url.origin !== new URL(runtimeBase).origin || !file) {
      throw new Error("Missing embedded Python resource: " + url.pathname);
    }
    return new Response(file, { headers: { "Content-Type": file.type } });
  };
  try {
    importScripts(stub, runtime);
    return await self.loadPyodide({ indexURL: runtimeBase });
  } finally {
    self.fetch = fetchBeforeBoot;
    URL.revokeObjectURL(stub);
    URL.revokeObjectURL(runtime);
  }
}

async function boot(assetsJSON) {
  try {
    py = await loadEmbeddedPython(assetsJSON);
    py.runPython(/* EMBED_PYTHON */);
    self.postMessage({ kind: "ready" });
  } catch (error) {
    self.postMessage({ kind: "error", message: String(error) });
  }
}
