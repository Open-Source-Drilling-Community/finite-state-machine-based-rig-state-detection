# Standalone browser workbench

Build one HTML file with Node.js 22 or newer:

```sh
node browser/build.mjs
```

Open `browser/standalone.html` in a browser, or serve the generated file from any static file host. No local Python installation or application server is needed. The JavaScript interface runs the repository's Python FSM in a WebAssembly worker using Pyodide. This shares the classifier implementation with the native Python workflow.

The worker downloads the pinned Pyodide runtime, pandas, and Plotly from public package hosts. CSV contents stay in the browser and are processed in memory. A network connection is needed to initialize the runtime. Large files may exceed the memory available to a browser tab.

The standalone build uses the same form as the HTTP workbench. Choose a raw EDR CSV, a mapped Stage 1 CSV, or an FSM-ready Stage 2 CSV. For raw inputs, confirm the channel mappings, source units, and any verified bit-size settings before running. Stage 2 QC, exploratory classification, labeled CSVs, intervals, dashboards, and run manifests use the same pipeline as the Python workbench.

To compare an output with the native workbench, use the same CSV and settings in each, then compare the downloaded labeled CSV and state intervals. A run manifest records the dependency versions. Use matching versions when checking for byte-for-byte parity. The browser pins NumPy 2.0.2, pandas 2.2.3, and Plotly 5.24.1. Environment fields in the manifest may differ because the browser runs WebAssembly.

The initial parity check ran the standalone HTML in Chromium and the native Python pipeline with matching NumPy, pandas, and Plotly versions. Both the synthetic Stage 2 case (900 samples) and the first six hours of the 78B-32 Stage 2 field export (2,160 samples) produced byte-identical labeled CSV and state interval CSV files. This compares execution environments using the same classifier and does not measure classification accuracy.

## GitHub Pages

In the repository, open **Settings → Pages**. Under **Build and deployment**, select **GitHub Actions** as the source. The **Browser demo and v1.1.0 release** workflow builds the single-file page and deploys it after each push to `main`. To publish an existing commit after enabling Pages, run that workflow manually against `main` from the **Actions** tab.
