# A2 Wind Diaphragm — Design Basis and Preliminary Submission

## Status
**Preliminary engineering package — not approved for construction.** The L2 ASD model results and source-based schedules are recorded for review. The L2-to-L3 W01 reaction convergence criterion is not satisfied. Final member, connection, anchorage, panel stability, foundation, and delegated design review remain required.

## Table 1 — Governing basis

| item | value | source |
|---|---:|---|
| q_h_psf | 33.1513 psf | WT-2026-07 / ASCE 7-16 pressure reproduction |
| screen_wall_top_ft | 36 ft | A-301 Rev C / WT-2026-07 mechanical screen |
| asbuilt_opening_panel | E06, N107, N108, N109, N203, S06, S08, S10, S14, W04, W12 | IFC roof plan / A-101 Rev C |
| asd_combination | 0.6W | EOR Rev2 §3.3 |
| omega_d | 2.35 | CDS-B36 Table 3 notes |
| analysis_method | Q4 bilinear membrane; 2x2 Gauss integration; chord/collector bar elements; discrete pier springs | EOR Rev2 §§9.2–9.6 |
| mesh_level | L2; 5 ft nominal mesh | EOR Rev2 §9.1 |

## Table 2 — Governing ASD wall-line scenario

| wall line | governing scenario | equivalent line load (plf) | summed spring reaction (kip) |
|---|---|---:|---:|
| E | W03 | 161.585 | 22.6218 |
| E2 | W10 | -116.601 | -4.6640 |
| N1 | W01 | 210.316 | 37.8569 |
| N2 | W10 | 159.523 | 9.5714 |
| S | W05 | -171.763 | -41.2231 |
| W | W07 | -157.873 | -28.4171 |


## Wind and geometry basis

The AHJ letter NDDC-AHJ-014 dated 11 June 2026 establishes the 2021 IBC / ASCE 7-16 basis, Risk Category III, 115 mph 3-second gust wind speed, Exposure C, and Kd=0.85. The later authority letter supersedes the earlier 2024 pre-application wind basis. TS-2026-02 establishes Kzt=1.19 across the A2 footprint.

WT-2026-07 is the final boundary-layer wind study. Its wall Cp values are referenced to qh at mean roof height; wall patch pressure is qh multiplied by Cp. The study's parapet coefficients are net GCpn values and use qp at the parapet top. The north mechanical screen reaches +36 ft; typical parapets reach +31 ft. No additional height adjustment is applied to wall Cp because the wind-tunnel coefficients already include the height variation.

The IFC roof outline is (0,0), (240,0), (240,140), (180,140), (180,180), (0,180) ft. Gross roof area is 43,200 sf; the generator-yard notch and mechanical well reduce the diaphragm area to 39,600 sf. Wind exposed wall area is not reduced for openings where EOR Rev2 §6.3 requires gross wall area.

The eleven as-built opening panels are E06, N107, N108, N109, N203, S06, S08, S10, S14, W04, W12. Panel legs are treated using the EOR Rev2 §5.4 segmentation rule; legs narrower than 2 ft are neglected. Pier spring stiffness uses EOR Rev2 §5.5, with each spring attached to the mesh node nearest its leg midpoint as required by §9.4.

## Analysis and design trial

The reported ASD cases use L2 (5 ft nominal) mesh and 0.6W. The L2 model contains 1682 nodes, 1584 Q4 elements, 260 chord/collector bars, and 73 individual pier springs. The trial chord section is PL6x1/2 (3.0 in2); the input bar geometry file itself identifies the section as SECTION_TO_BE_DESIGNED, so PL6x1/2 is not represented as an approved final selection.

The uniform deck trial is D22-36/4-2. The procurement manual lists nominal shear strength 980 plf, omega_d=2.35, ASD allowable 417.0213 plf, G-prime 17.8 kip/in, and installed cost $3.05/sf. The manual notes that G-prime is span-dependent and that the 4 ft span adjustment is 1.15; the applicable span basis must be confirmed against the actual framing. The capacity-screen export contains a stiffness value inconsistent with the D22-36/4-2 catalog entry. This discrepancy is not silently reconciled in this package.

## Verified analyses and limitations

- L2 solver equilibrium residual and force balance were within the reported numerical tolerances.
- The L2 deck capacity screen reported all 19,008 element/scenario checks passing against the 417.0213 plf allowable. This is a trial selection screen, not a final deck design.
- The L2 PL6 bar force screen reported the trial section below its tabulated ASD tension and compression allowables. This does not constitute final section selection or connection design.
- The separate EOR §8.2 relative deflection audit and §8.3 pier drift audit reported passing checks. The Drift worksheet's directional values are absolute nodal displacement maxima and must not be confused with those support-relative checks.
- The L2-to-L3 W01 wall-line reaction changes from 15.0728 kip to 13.9596 kip, approximately 7.9745%, exceeding the EOR §9.7 limit of 5%. The convergence requirement therefore remains **not satisfied**. L2 results are retained as the prescribed reporting level, but the failed convergence criterion is not waived.
- The preliminary E1 schedule covers 63 panels and 197 embeds at $185/embed ($36,445). Its panel-level demand, capacity, and spacing checks pass under the stated assumptions. It does not establish complete connection, anchorage, foundation, panel stability, or overturning adequacy. Tie-down status remains pending.
- The VE-1 benchmark reproduces the supplied reference tolerances; the verification implementation shares solver formulation/code paths and is not fully independent software verification.

## Source conflict resolutions

1. The AHJ letter supersedes the 2024 pre-application wind speed and risk category.
2. TS-2026-02 supersedes the preliminary topographic factor of 1.00 with Kzt=1.19.
3. IFC / Rev C geometry governs the roof notch, mechanical well, panel openings, and mechanical screen arrangement over superseded archive drawings.
4. WT-2026-07 wall Cp uses qh at mean roof height; parapet GCpn uses qp at the parapet top. They are not interchanged.
5. EOR §6.3 requires gross wall wind area for the wall reaction reconstruction; opening deductions are not applied to the exposed wall wind area.
6. The deck catalog's D22-36/4-2 G-prime of 17.8 kip/in is retained as the catalog value. The inconsistent value in the separate capacity-screen export is flagged for reconciliation.
7. The L2-to-L3 convergence failure is reported as a failure; no artificial spring redistribution or interpolated reaction is used to force a pass.

## Required closeout before design release

Resolve the deck span/stiffness discrepancy; complete a documented convergence disposition; finalize chord/collector sizes and splices; complete E1 embed and B1 base connection design; perform panel self-weight and overturning/tie-down checks; verify anchors, foundations, and local wall/pier capacities; and obtain engineer-of-record review.
