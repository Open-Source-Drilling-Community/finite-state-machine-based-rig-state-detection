## Rig-state FSM 1.1.0

- Run the workbench in a browser without installing Python or starting a local server. Open the [hosted browser demo](https://open-source-drilling-community.github.io/finite-state-machine-based-rig-state-detection/) or download `rig-state-workbench.html` from this release.
- Run raw EDR or prepared CSV data, detect the sampling interval, and download state labels, intervals, dashboards, and quality reports. CSV data is processed on your device. The standalone app downloads its runtime and dependencies on first use.
- Record settings and input fingerprints with a run manifest, then verify the labeled output on replay.
- Improve raw Pason Memo parsing and distinguish circulation at fixed depth from drilling when weight on bit persists.

### Verification

With matching NumPy, pandas, and Plotly versions, the Chromium standalone build and native Python produced byte-identical labeled and interval CSVs for a 900-sample synthetic case and a 2,160-sample Utah FORGE 78B-32 field interval. The 78B-32 field validation was exploratory. The 16A stimulation run checked input compatibility. Cross-well drilling classification accuracy remains unverified.

Use **Try synthetic example** to test the browser with built-in data. The expected output is **900 classified samples**.
