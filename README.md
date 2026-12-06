# Lead-Free Perovskite/Si Tandem Solar Cell — Simulation Code and Data

This repository contains the simulation models, scripts and processed data for the paper

> **Effect of Absorber Thickness and Defect Density on Heterojunction Lead-Free Perovskite/Si Tandem Solar Cell: A Simulation Study** (under review)

The device is a two-terminal (monolithic) tandem: a FASn(I₀.₇₅Br₀.₂₅)₃ top cell on a silicon heterojunction bottom cell. The top and bottom cells are simulated separately in [OghmaNano](https://www.oghma-nano.com/), a drift-diffusion and optical solver. The scripts then combine their J–V curves into the series-connected tandem.

---

## Repository structure

```
.
├── Oghma_models/
│   ├── TPSC TOP CELL LEAD FREE (ITO INSTEAD OF AU)(WORKING) Copy/   # top cell (perovskite)
│   └── tpsc bottom cell v2  (WORKING)/                               # bottom cell (Si)
│       ├── sim.json      # full OghmaNano model (layers, electrical and optical settings)
│       ├── sim.oghma
│       └── *.csv         # example output of the base model (J–V, EQE, …)
│
├── Scripts/
│   ├── run_sweep.py        # runs the OghmaNano parameter sweeps
│   ├── analyze.py          # extracts Jsc, Voc, FF, PCE; builds the tandem; draws maps and plots
│   ├── analyze_n.py        # sensitivity to the perovskite refractive index n
│   ├── plot_eqe.py         # EQE spectra of the top and bottom cells
│   ├── plot_validation.py  # validation of the top cell against Tahir et al. (2025)
│   └── am15g.csv           # AM1.5G solar spectrum (ASTM G173-03)
│
└── data/
    ├── FASn(I_0.75Br_0.25)3/         # OghmaNano material for the perovskite absorber
    │   ├── FASn(I_0.75Br_0.25)3.lua
    │   ├── Tahir_digitized/          # n = 2.8 (base case)
    │   ├── Tahir_digitized_n25/      # n = 2.5 (sensitivity test)
    │   └── Tahir_digitized_n31/      # n = 3.1 (sensitivity test)
    ├── alpha_vs_wavelength_Tahir.csv # raw points digitized from Tahir et al. (2025)
    ├── alpha_fitted_table.csv        # absorption coefficient on a 5 nm grid, 300–1200 nm
    └── figures/                      # all figures of the paper + summary tables
        ├── summary_top.csv
        ├── summary_bottom.csv
        ├── summary_tandem.csv
        └── *.png / *.pdf
```

---

## Data description

### Summary tables (`data/figures/`)

These tables contain every number shown in the figures and maps of the paper.

| File | Rows | Columns |
|---|---|---|
| `summary_top.csv` | 231 (21 thicknesses × 11 defect densities) | `d`, `Nt_m3`, `Nt_cm3`, `Jsc`, `Voc`, `FF`, `PCE` |
| `summary_bottom.csv` | 21 thicknesses | `d`, `Jsc`, `Voc`, `FF`, `PCE` |
| `summary_tandem.csv` | 231 | `d`, `Nt_m3`, `Nt_cm3`, `Jsc`, `Voc`, `FF`, `PCE`, `Jsc_top`, `Jsc_bottom` |

Units:
- `d` is the perovskite thickness in nm (100–600 nm, step 25 nm).
- `Nt_m3` and `Nt_cm3` are the defect density of the perovskite in m⁻³ and cm⁻³ (10¹²–10¹⁷ cm⁻³).
- `Jsc` is in mA cm⁻², `Voc` in V, and `FF` and `PCE` in %.

### Optical data of the absorber

- The absorption coefficient α of FASn(I₀.₇₅Br₀.₂₅)₃ was digitized with WebPlotDigitizer from Tahir *et al.*, *Sci. Rep.* **15**, 20020 (2025), https://doi.org/10.1038/s41598-025-04637-6. That article is published under CC BY 4.0.
- `alpha_vs_wavelength_Tahir.csv` holds the raw digitized points: wavelength in nm and α in units of 10⁵ cm⁻¹. It uses a semicolon separator and decimal commas.
- `alpha_fitted_table.csv` holds α interpolated on a 5 nm grid, together with the photon energy (eV) and α in both cm⁻¹ and m⁻¹. It uses decimal commas. α = 0 below the band gap (λ > ~747 nm, E_g = 1.66 eV).
- The refractive index is taken as constant: n = 2.8 in the base case, with n = 2.5 and 3.1 used for the sensitivity test.

---

## Requirements

- **OghmaNano** (Windows), only needed to re-run the simulations. The scripts expect the solver at `C:\Program Files (x86)\OghmaNano\oghma_core.exe`. For a different location, set the environment variable `OGHMA_CORE`.
- **Python 3** with `numpy`, `matplotlib` and `scipy`:
  ```
  pip install numpy matplotlib scipy
  ```

All paths in the scripts are relative to the repository folder, so the scripts work from any location on any computer.

---

## How to reproduce

### Quick check (no OghmaNano needed)

The validation figure can be regenerated directly from the included summary table:

```
cd Scripts
python plot_validation.py
```

The output goes to `data/figures/validation_jsc.png`.

### Full reproduction

The full parameter sweep produces about 13 GB of raw OghmaNano output. That output is not included in this repository, and `run_sweep.py` recreates it in a new `SWEEP_RUNS/` folder.

1. Copy the folder `data/FASn(I_0.75Br_0.25)3` into the OghmaNano materials database under `Perovskites/`.
2. Run the sweeps:
   ```
   cd Scripts
   python run_sweep.py test      # 1 top + 1 bottom simulation, to check the setup
   python run_sweep.py all       # top cell (thickness × N_t) and bottom cell (thickness)
   python run_sweep.py ntest     # refractive-index sensitivity (n = 2.5, 3.1)
   python run_sweep.py eqe       # EQE spectra (d = 225, 325, 425 nm)
   ```
   To keep the raw output elsewhere, set the environment variable `SWEEP_RUNS` to that folder.
3. Analyze and plot:
   ```
   python analyze.py           # summary tables, tandem maps, J–V and current-matching plots
   python analyze_n.py         # refractive-index sensitivity plot
   python plot_eqe.py          # EQE plot
   python plot_validation.py   # validation plot
   ```
   All figures and tables are written to `data/figures/`.

**Tandem model.** The two sub-cells are connected in series. At each current density the voltages of the top and bottom cells are added, so the tandem current is limited by the weaker sub-cell.

---

## Notes

- Comments inside the scripts are written in Russian.
- The scripts were developed with the help of an AI assistant (Claude, Anthropic), as stated in the AI disclosure of the paper.

## License

- Code (`Scripts/`): MIT License.
- Optical data derived from Tahir *et al.* (2025) remain under the original CC BY 4.0 license; please cite the original article.

## Citation

If you use this code or data, please cite the accompanying paper (citation details will be added after publication).
