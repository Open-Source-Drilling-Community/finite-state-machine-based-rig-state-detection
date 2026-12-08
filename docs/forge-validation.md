# Utah FORGE 78B-32 pilot validation

This pilot evaluates the updated classifier against nine intervals from the 78B-32 daily drilling reports, reports 2–4. It uses the supplied `78B-32 10 sec data 27200701.csv` export and the reported clock times. Hole and bit depth were used as alignment checks. The pilot uses its own reference windows and does not reproduce the thesis event list or report a percentage of events correct.

## Reproduce the run

In the workbench choose **Raw EDR CSV**, enter well name **78B-32**, and choose **Classify usable rows if Stage 2 flags the file** to reproduce the exploratory pipeline. Keep the original 10-second timestamps as detected by the workbench. Use these source mappings and verify the units against the export headers.

| Input | Export header |
| --- | --- |
| Date and time | YYYY/MM/DD, HH:MM:SS |
| Bit and hole depth | Bit Depth (feet), Hole Depth (feet) |
| Hook load and block position | Hook Load (klbs), Block Height (feet) |
| Rotary speed and torque | Rotary RPM (RPM), Convertible Torque (kft_lb) |
| Pump output and standpipe pressure | Total Pump Output (gal_per_min), Standpipe Pressure (psi) |
| Recorded WOB, ROP and differential pressure | Weight on Bit (klbs), Rate Of Penetration (ft_per_hr), Differential Pressure (psi) |

No borehole-wide bit program was supplied. This run evaluates state classification. Use verified bit sizes by measured-depth section for MSE analysis.

Stage 1 parsed 322,646 samples after repairing 87 rows containing surplus fields in the terminal Memos channel. Stage 2 evaluated 377,344 grid rows, including 54,698 time slots absent from the original export. The Stage 2 coverage check returned 75.93% and the critical residual-spike check returned 23 events, 22 in selected ROP and one in bit depth. These findings apply to input quality and are carried forward in the exploratory report. The full export produced 286,490 classified samples at the detected 10-second interval and generated the interactive dashboard, state intervals, labeled CSV and Stage 2 QC files.

## Compare against the DDR windows

Use start-inclusive, end-exclusive windows. Match rotary and slide drilling to the drilling family. Match circulating and rotating circulation to the circulating family. Match Trip-Out, Pull Up + Pump, Pull Up + Rotate, and Backreaming to the upward-movement family for a DDR pull-out. Report samples in the expected family divided by usable samples alongside coverage. Do not treat fractions of samples within a mixed DDR window as event-level accuracy.

| Date in 2021 | Reported window | DDR operation | Expected grid samples | Usable samples | Expected-family samples |
| --- | --- | --- | ---: | ---: | ---: |
| June 28 | 01:30–05:00 | Drill 128–421 ft | 1,260 | 1,260 | 633 |
| June 28 | 05:00–05:30 | Circulate clean | 180 | 180 | 87 |
| June 28 | 06:00–06:30 | Pull out | 180 | 179 | 27 |
| June 29 | 20:45–21:00 | Circulate for FIT | 90 | 90 | 57 |
| June 29 | 22:00–23:30 | Pull out from 433 ft | 540 | 540 | 201 |
| June 30 | 03:30–04:15 | Drill 433–665 ft | 270 | 251 | 112 |
| June 30 | 06:00–10:00 | Drill 858–2,077 ft | 1,440 | 1,433 | 956 |
| June 30 | 21:15–22:00 | Circulate clean and pump slug | 270 | 270 | 230 |
| June 30 | 22:00–00:00 | Pull out toward 951 ft | 720 | 720 | 537 |

The pilot classifier was run over the Stage-2-ready data through June 30 so that classifications retained context between evaluated windows. Recorded clock times were used without a constant offset. Depth agreed near the ends of the June 30 morning drilling windows. During the late pull-out, measured bit depth moved from about 2,698 to 955 ft, close to the reported 2,699 to 951 ft. The report uses rounded times and mixed operations can occur within a window.

## Circulation regression

In the June 30 21:15–22:00 window, hole depth stayed at 2,699.7 ft, smoothed ROP was zero and pumps were on throughout. The prior rule let static WOB alone trigger the drilling mask and assigned drilling labels to 250 of 270 samples. The revised mask requires positive ROP or hole advance with pumps on and the bit on bottom. The revised window has zero drilling labels and 230 circulating-family labels. The other 40 samples contain movement, connection or unknown labels.

The change also reduces drilling-family labels in both June 30 morning drilling windows. The remaining discrepancies, especially the June 28 and 29 pull-out windows, need independent review before making well-wide performance claims.
