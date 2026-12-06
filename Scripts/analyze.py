"""
analyze.py - считает Jsc, Voc, FF, PCE по кривым JV из SWEEP_RUNS,
собирает тандем и рисует графики для статьи.

Как пользоваться:
    pip install numpy matplotlib scipy
    python analyze.py
Картинки и таблицы появятся в папке data\\figures

Что получается:
  current_matching.png           - Jsc верха и низа против толщины (как Fig. 11 у Mondol)
  tandem_params_vs_thickness.png - Voc, Jsc, FF, PCE тандема против толщины
  jv_tandem_best.png             - JV верха, низа и тандема при лучшей толщине (как Fig. 13 у Mondol)
  map_top_pce.png / map_top_4panel.png       - карты верхней ячейки (толщина x N_t)
  map_tandem_pce.png / map_tandem_4panel.png - карты тандема (толщина x N_t)
  summary_top.csv, summary_bottom.csv, summary_tandem.csv - все цифры

Тандем: ячейки соединены последовательно -> при одинаковом токе напряжения
складываются (как у Mondol et al., разд. III.E).
Карты плавные за счёт интерполяции между рассчитанными точками (крестики).
В подписи к рисунку укажи число симуляций (печатается ниже).

(По правилам Lumiere: скрипт сделан с помощью ИИ (Claude) - указать в отчёте.)
"""
import glob
import os
import re
import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.interpolate import griddata

# ======================= НАСТРОЙКИ =======================
# Пути считаются от папки репозитория (папка выше Scripts), поэтому скрипты
# работают на любом компьютере. Папку с результатами можно задать переменной
# окружения SWEEP_RUNS, иначе используется <репозиторий>/SWEEP_RUNS.
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS_DIR = os.environ.get("SWEEP_RUNS", os.path.join(REPO, "SWEEP_RUNS"))
FIG_DIR = os.path.join(REPO, "data", "figures")   # графики и summary_*.csv
NT_BASE_M3 = 1e19      # N_t для графиков согласования токов (как у Tahir)
P_IN = 100.0           # мВт/см^2 (AM1.5G, 1 солнце)
CMAP = "turbo"         # "turbo" или "jet"
N_LEVELS = 60
SHOW_POINTS = True
# =========================================================

OUT = FIG_DIR
plt.rcParams.update({
    "font.family": "serif", "font.size": 11, "axes.linewidth": 1.2,
    "xtick.direction": "in", "ytick.direction": "in",
    "lines.linewidth": 1.8, "lines.markersize": 5,
    "legend.frameon": False, "savefig.dpi": 300, "savefig.bbox": "tight",
})
LAB = {"PCE": "PCE (%)", "Jsc": "$J_{sc}$ (mA cm$^{-2}$)",
       "Voc": "$V_{oc}$ (V)", "FF": "FF (%)"}


# ---------- чтение и параметры ----------
def load_jv(path):
    V, J = [], []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            p = s.replace(",", " ").split()
            try:
                V.append(float(p[0])); J.append(float(p[1]))
            except (ValueError, IndexError):
                pass
    V, J = np.array(V), np.array(J) / 10.0           # А/м^2 -> мА/см^2
    o = np.argsort(V); V, J = V[o], J[o]
    if np.interp(0, V, J) < 0:                        # фототок делаем положительным
        J = -J
    return V, J


def metrics(V, J):
    Jsc = float(np.interp(0, V, J))
    if J.min() > 0:                                   # не дошли до Voc
        return {"Jsc": Jsc, "Voc": np.nan, "FF": np.nan, "PCE": np.nan}
    o = np.argsort(J)
    Voc = float(np.interp(0, J[o], V[o]))
    Vg = np.linspace(0, Voc, 400)
    P = Vg * np.interp(Vg, V, J)
    Pmax = P.max()
    return {"Jsc": Jsc, "Voc": Voc, "FF": 100 * Pmax / (Jsc * Voc), "PCE": 100 * Pmax / P_IN}


def combine(Vt, Jt, Vb, Jb, n=800):
    lo, hi = max(Jt.min(), Jb.min()), min(Jt.max(), Jb.max())
    Jg = np.linspace(max(lo, -2 * hi), hi, n)   # нужна только область около Voc и ниже
    ot, ob = np.argsort(Jt), np.argsort(Jb)
    V = np.interp(Jg, Jt[ot], Vt[ot]) + np.interp(Jg, Jb[ob], Vb[ob])
    s = np.argsort(V)
    V, Jg = V[s], Jg[s]
    # Ток выше Jsc ограничивающей ячейки невозможен: от 0 В до первой точки
    # ограничивающая ячейка в обратном смещении, ток ~ её Jsc (идеальное приближение).
    if V[0] > 0:
        V, Jg = np.r_[0.0, V], np.r_[hi, Jg]
    return V, Jg


def collect():
    top, bot = {}, {}
    for p in glob.glob(os.path.join(RUNS_DIR, "top", "*", "jv.csv")):
        m = re.match(r"d(\d+)_Nt([0-9.e+\-]+)", os.path.basename(os.path.dirname(p)))
        if m:
            top[(int(m.group(1)), float(m.group(2)))] = load_jv(p)
    for p in glob.glob(os.path.join(RUNS_DIR, "bottom", "*", "jv.csv")):
        m = re.match(r"d(\d+)$", os.path.basename(os.path.dirname(p)))
        if m:
            bot[int(m.group(1))] = load_jv(p)
    return top, bot


# ---------- графики ----------
def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".png"))
    fig.savefig(os.path.join(OUT, name + ".pdf"))
    plt.close(fig)
    print("  ->", name)


def draw_map(ax, d, nt_cm3, z, label):
    ok = np.isfinite(z)
    d, nt_cm3, z = d[ok], nt_cm3[ok], z[ok]
    lx = np.log10(nt_cm3)
    X, Y = np.meshgrid(np.linspace(d.min(), d.max(), 300), np.linspace(lx.min(), lx.max(), 300))
    Z = griddata((d, lx), z, (X, Y), method="cubic")
    Z = np.where(np.isnan(Z), griddata((d, lx), z, (X, Y), method="linear"), Z)
    Z = np.clip(Z, z.min(), z.max())
    cf = ax.contourf(X, 10 ** Y, Z, levels=N_LEVELS, cmap=CMAP)
    ax.set_yscale("log")
    ax.set_xlabel("Perovskite thickness (nm)")
    ax.set_ylabel("Defect density $N_t$ (cm$^{-3}$)")
    if SHOW_POINTS:
        ax.plot(d, nt_cm3, "k+", ms=4, mew=0.6, alpha=0.5, clip_on=False)
    i = int(np.argmax(z))
    ax.plot(d[i], nt_cm3[i], "*", ms=13, mfc="white", mec="k", clip_on=False, zorder=5)
    cb = plt.colorbar(cf, ax=ax); cb.set_label(label)
    cb.locator = plt.MaxNLocator(7); cb.update_ticks()


def maps(rows, prefix):
    d = np.array([r["d"] for r in rows], float)
    nt = np.array([r["Nt_cm3"] for r in rows], float)
    if len(np.unique(d)) < 2 or len(np.unique(nt)) < 2:
        return
    fig, ax = plt.subplots(figsize=(5.2, 4.0))
    draw_map(ax, d, nt, np.array([r["PCE"] for r in rows], float), LAB["PCE"])
    save(fig, f"map_{prefix}_pce")
    fig, axs = plt.subplots(2, 2, figsize=(10, 7.6))
    for ax, k, letter in zip(axs.flat, ("Jsc", "Voc", "FF", "PCE"), "abcd"):
        draw_map(ax, d, nt, np.array([r[k] for r in rows], float), LAB[k])
        ax.set_title(f"({letter})", loc="left")
    fig.tight_layout()
    save(fig, f"map_{prefix}_4panel")
    print(f"     карта '{prefix}' построена из {len(rows)} симуляций")


def write_csv(name, rows, keys):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    print("  ->", name)


def main():
    os.makedirs(OUT, exist_ok=True)
    top, bot = collect()
    print(f"Найдено: верх {len(top)} расчётов, низ {len(bot)} расчётов")
    if not top:
        print("Нет данных в", RUNS_DIR); return

    top_rows = []
    for (d, nt), (V, J) in sorted(top.items()):
        top_rows.append({"d": d, "Nt_m3": nt, "Nt_cm3": nt * 1e-6, **metrics(V, J)})
    write_csv("summary_top.csv", top_rows, ["d", "Nt_m3", "Nt_cm3", "Jsc", "Voc", "FF", "PCE"])
    maps(top_rows, "top")
    if not bot:
        print("Нет расчётов нижней ячейки - тандем пропущен."); return

    bot_rows = [{"d": d, **metrics(*bot[d])} for d in sorted(bot)]
    write_csv("summary_bottom.csv", bot_rows, ["d", "Jsc", "Voc", "FF", "PCE"])

    tand_rows = []
    for (d, nt), (Vt, Jt) in sorted(top.items()):
        if d in bot:
            m = metrics(*combine(Vt, Jt, *bot[d]))
            tand_rows.append({"d": d, "Nt_m3": nt, "Nt_cm3": nt * 1e-6, **m,
                              "Jsc_top": metrics(Vt, Jt)["Jsc"], "Jsc_bottom": metrics(*bot[d])["Jsc"]})
    write_csv("summary_tandem.csv", tand_rows,
              ["d", "Nt_m3", "Nt_cm3", "Jsc", "Voc", "FF", "PCE", "Jsc_top", "Jsc_bottom"])
    maps(tand_rows, "tandem")

    # --- графики при базовом N_t ---
    nts = sorted({nt for _, nt in top})
    ntb = min(nts, key=lambda x: abs(np.log10(x) - np.log10(NT_BASE_M3)))
    ds = sorted(d for d, nt in top if nt == ntb and d in bot)
    if len(ds) < 2:
        return
    jt = np.array([metrics(*top[(d, ntb)])["Jsc"] for d in ds])
    jb = np.array([metrics(*bot[d])["Jsc"] for d in ds])

    fig, ax = plt.subplots(figsize=(4.8, 3.7))
    ax.plot(ds, jt, "^-", color="tab:red", label="Top sub-cell (AM1.5G)")
    ax.plot(ds, jb, "s-", color="tab:blue", label="Bottom sub-cell (under top cell)")
    diff = jt - jb
    idx = np.where(np.sign(diff[:-1]) != np.sign(diff[1:]))[0]
    for i in idx:   # все пересечения (из-за интерференции их может быть несколько)
        dm_ = ds[i] + (ds[i + 1] - ds[i]) * (-diff[i]) / (diff[i + 1] - diff[i])
        print(f"     пересечение токов: {dm_:.0f} нм, {np.interp(dm_, ds, jt):.2f} мА/см^2")
    if len(idx):
        i = idx[0]
        dm = ds[i] + (ds[i + 1] - ds[i]) * (-diff[i]) / (diff[i + 1] - diff[i])
        jm = np.interp(dm, ds, jt)
        ax.axvline(dm, color="gray", ls="--", lw=1)
        ax.annotate(f"{dm:.0f} nm, {jm:.2f} mA cm$^{{-2}}$", (dm, jm), xytext=(10, 20),
                    textcoords="offset points", arrowprops=dict(arrowstyle="->"))
        print(f"     точка согласования токов: {dm:.0f} нм, {jm:.2f} мА/см^2")
    ax.set(xlabel="Perovskite thickness (nm)", ylabel=LAB["Jsc"])
    ax.legend(fontsize=9)
    save(fig, "current_matching")

    tm = [metrics(*combine(*top[(d, ntb)], *bot[d])) for d in ds]
    fig, axs = plt.subplots(2, 2, figsize=(7.5, 5.8))
    for ax, k, letter in zip(axs.flat, ("Voc", "Jsc", "FF", "PCE"), "abcd"):
        ax.plot(ds, [m[k] for m in tm], "o-", color="k")
        ax.set(xlabel="Perovskite thickness (nm)", ylabel=LAB[k])
        ax.text(0.04, 0.88, f"({letter})", transform=ax.transAxes)
    fig.tight_layout()
    save(fig, "tandem_params_vs_thickness")

    best = ds[int(np.nanargmax([m["PCE"] for m in tm]))]
    Vt, Jt = top[(best, ntb)]; Vb, Jb = bot[best]; Vtd, Jtd = combine(Vt, Jt, Vb, Jb)
    fig, ax = plt.subplots(figsize=(4.8, 3.7))
    jmax, vmax = 0, 0
    for (V, J), lab, c in [((Vt, Jt), "Top sub-cell", "tab:red"),
                           ((Vb, Jb), "Bottom sub-cell (under top cell)", "tab:blue"),
                           ((Vtd, Jtd), "Tandem", "k")]:
        m = metrics(V, J)
        jmax, vmax = max(jmax, m["Jsc"]), max(vmax, m["Voc"])
        ax.plot(V, J, color=c, label=f"{lab}: PCE {m['PCE']:.1f}%")
    ax.set(xlabel="Voltage (V)", ylabel="Current density (mA cm$^{-2}$)",
           title=f"Perovskite {best} nm, $N_t$ = {ntb*1e-6:.0e} cm$^{{-3}}$")
    ax.set_xlim(0, 1.08 * vmax); ax.set_ylim(0, 1.25 * jmax); ax.legend(fontsize=8, loc="lower left")
    save(fig, "jv_tandem_best")
    print(f"     лучшая толщина при N_t={ntb*1e-6:.0e} см^-3: {best} нм")


if __name__ == "__main__":
    main()
