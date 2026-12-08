/* WORKER_SOURCE is replaced with the serialized worker by build.mjs. */
(() => {
  const workerURL = URL.createObjectURL(new Blob([/* WORKER_SOURCE */], {type: "text/javascript"}));
  const worker = new Worker(workerURL);
  const pending = new Map();
  const urls = [];
  let nextId = 0;

  worker.onmessage = ({data: {id, result, error}}) => {
    const request = pending.get(id);
    pending.delete(id);
    if (error) request.reject(new Error(error));
    else request.resolve(result);
  };
  worker.onerror = event => {
    for (const request of pending.values()) request.reject(new Error(event.message || "Browser worker failed."));
    pending.clear();
  };
  function call(task, options, file) {
    return new Promise((resolve, reject) => {
      const id = ++nextId;
      pending.set(id, {resolve, reject});
      worker.postMessage({id, task, options, file});
    });
  }
  window.fsmTransport = {
    settings: () => call("settings"),
    async analyze(options, file) {
      for (const url of urls.splice(0)) URL.revokeObjectURL(url);
      const result = await call("analyze", options, file);
      for (const [key, {name, mime, bytes}] of Object.entries(result.files)) {
        const url = URL.createObjectURL(new Blob([bytes], {type: mime}));
        urls.push(url);
        result.files[key] = {name, url};
      }
      return result;
    },
    report(result, report) {
      const {name, url} = result.files[report];
      return {url, name};
    },
  };
})();
