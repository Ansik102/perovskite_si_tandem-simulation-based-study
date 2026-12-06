"""
plot_eqe.py - спектры EQE верхней и нижней ячеек тандема + проверка:
ток, посчитанный из EQE, должен совпадать с Jsc из JV-кривых.

Как пользоваться (Командная строка в папке со скриптами):
    py run_sweep.py eqe     <- сначала расчёты EQE
    py plot_eqe.py          <- потом этот скрипт
Нужен файл am15g.csv (спектр AM1.5G, ASTM G173-03) в той же папке, что и скрипт.
Результат: data\\figures\\eqe_tandem.png / .pdf и таблица в окне.

(По правилам Lumiere: скрипт сделан с помощью ИИ (Claude) - указать в отчёте.)
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ======================= НАСТРОЙКИ =======================
# Пути считаются от папки репозитория (папка выше Scripts), поэтому скрипты
# работают на любом компьютере. Папку с результатами можно задать переменной
# окружения SWEEP_RUNS, иначе используется <репозиторий>/SWEEP_RUNS.
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS_DIR = os.environ.get("SWEEP_RUNS", os.path.join(REPO, "SWEEP_RUNS"))
FIG_DIR = os.path.join(REPO, "data", "figures")   # графики и summary_*.csv
EQE_D_NM = [225, 325, 425]       # как в run_sweep.py
NT_TAG = "Nt1.00e+19"            # N_t верхней ячейки (как в run_sweep.py, EQE_NT_M3)
SI_CUTOFF_NM = 1180              # дальше край поглощения кремния: EQE ~ 0, значения там - численный шум
COLORS = ["tab:blue", "tab:red", "tab:green", "tab:purple", "tab:orange"]
# =========================================================

HERE = os.path.dirname(os.path.abspath(__file__))
Q, H, C = 1.602176634e-19, 6.62607015e-34, 2.99792458e8

plt.rcParams.update({"font.family": "serif", "font.size": 11, "axes.linewidth": 1.2,
                     "xtick.direction": "in", "ytick.direction": "in",
                     "savefig.dpi": 300, "savefig.bbox": "tight"})


def read_xy(path):
    """Две колонки чисел; строки с # пропускаются."""
    pts = []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            p = line.replace(",", " ").split()
            if line.startswith("#") or len(p) < 2:
                continue
            try:
                pts.append((float(p[0]), float(p[1])))
            except ValueError:
                continue
    return np.array(pts)


def read_eqe(folder):
    d = read_xy(os.path.join(folder, "eqe.csv"))
    return d[:, 0] * 1e9, d[:, 1]          # нм, %


def jsc_jv(folder):
    """Jsc (мА/см^2) из jv.csv при V = 0."""
    p = os.path.join(folder, "jv.csv")
    if not os.path.exists(p):
        return float("nan")
    d = read_xy(p)
    return -np.interp(0.0, d[:, 0], d[:, 1]) / 10


def jsc_eqe(lam, eqe, am_lam, am_g, cutoff=None):
    """J = q * интеграл( EQE * поток фотонов AM1.5G ) d(lambda), мА/см^2."""
    grid = np.arange(max(lam[0], am_lam[0]), min(lam[-1], am_lam[-1]), 0.5)
    e = np.interp(grid, lam, eqe) / 100.0
    if cutoff:
        e[grid > cutoff] = 0.0
    flux = np.interp(grid, am_lam, am_g) * grid * 1e-9 / (H * C)   # фотонов / (м^2 с нм)
    return Q * np.trapezoid(e * flux, grid) / 10.0


def main():
    am = read_xy(os.path.join(HERE, "am15g.csv"))
    out = FIG_DIR
    os.makedirs(out, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.0, 3.8))
    print("толщина | Jsc верх: EQE / JV | Jsc низ: EQE / JV  (мА/см^2)")
    for d, c in zip(EQE_D_NM, COLORS):
        ft = os.path.join(RUNS_DIR, "eqe", "top", f"d{d:04d}_{NT_TAG}")
        fb = os.path.join(RUNS_DIR, "eqe", "bottom", f"d{d:04d}")
        if not (os.path.exists(os.path.join(ft, "eqe.csv")) and os.path.exists(os.path.join(fb, "eqe.csv"))):
            print(f"{d} нм: нет eqe.csv - пропускаю")
            continue
        lt, et = read_eqe(ft)
        lb, eb = read_eqe(fb)
        eb_plot = np.where(lb > SI_CUTOFF_NM, np.nan, eb)
        ax.plot(lt, et, "-", color=c, lw=1.8, label=f"{d} nm, top")
        ax.plot(lb, eb_plot, "--", color=c, lw=1.8, label=f"{d} nm, bottom")
        jt_e = jsc_eqe(lt, et, am[:, 0], am[:, 1])
        jb_e = jsc_eqe(lb, eb, am[:, 0], am[:, 1], SI_CUTOFF_NM)
        jt_v = jsc_jv(os.path.join(RUNS_DIR, "top", f"d{d:04d}_{NT_TAG}"))
        jb_v = jsc_jv(os.path.join(RUNS_DIR, "bottom", f"d{d:04d}"))
        print(f"{d:5d}   | {jt_e:6.2f} / {jt_v:6.2f}      | {jb_e:6.2f} / {jb_v:6.2f}")
    ax.set(xlabel="Wavelength (nm)", ylabel="EQE (%)", xlim=(300, 1200), ylim=(0, 100))
    ax.legend(fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.18), frameon=False)
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(out, f"eqe_tandem.{ext}"))
    print(f"(EQE нижней ячейки за {SI_CUTOFF_NM} нм не учитывается: там численный шум)")
    print("-> eqe_tandem.png / .pdf")


if __name__ == "__main__":
    main()
