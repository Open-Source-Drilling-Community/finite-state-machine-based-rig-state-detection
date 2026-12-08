/* The build embeds Python sources into this worker. */
const runtimeURL = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
let runtimePromise;

async function loadEngine() {
  importScripts(runtimeURL + "pyodide.js");
  const python = await loadPyodide({indexURL: runtimeURL, stdout: () => {}});
  await python.loadPackage(["pandas", "micropip"]);
  await python.runPythonAsync("import micropip; await micropip.install('plotly==5.24.1')");
  for (const [name, source] of Object.entries(sources)) {
    const path = "/fsm-source/" + name;
    python.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
    python.FS.writeFile(path, source);
  }
  python.runPython("import sys; sys.path.insert(0, '/fsm-source'); import engine, shutil");
  return python;
}

self.onmessage = async ({data: {id, task, file, options}}) => {
  try {
    runtimePromise ??= loadEngine();
    const python = await runtimePromise;
    if (task === "settings") {
      self.postMessage({id, result: JSON.parse(python.runPython("engine.settings()"))});
      return;
    }
    const directory = "/run-" + id;
    python.FS.mkdir(directory);
    python.globals.set("run_directory", directory);
    try {
      if (file) {
        python.FS.writeFile(directory + "/input.csv", new Uint8Array(await file.arrayBuffer()));
      }
      python.globals.set("run_options", JSON.stringify(options));
      const result = JSON.parse(python.runPython("engine.run(run_options, run_directory)"));
      const transfers = [];
      for (const [key, [stage, name, mime]] of Object.entries(result.files)) {
        const bytes = python.FS.readFile([directory, stage, name].filter(Boolean).join("/"));
        result.files[key] = {name, mime, bytes};
        transfers.push(bytes.buffer);
      }
      self.postMessage({id, result}, transfers);
    } finally {
      python.runPython("shutil.rmtree(run_directory)");
    }
  } catch (error) {
    self.postMessage({id, error: String(error.message || error)});
  }
};
