"""
plot_validation.py - график проверки модели: Jsc верхней ячейки против толщины
перовскита (наши расчёты) и значения Jsc из Tahir et al. 2025 (Fig. 4b).

Как пользоваться (Командная строка в папке со скриптами):
    py plot_validation.py
Читает  data\\figures\\summary_top.csv  (его создаёт analyze.py).
Рисует  data\\figures\\validation_jsc.png / .pdf

ВАЖНО: значения Tahir ниже считаны с цветовой шкалы рисунка Fig. 4b мелким
шрифтом. Перед использованием в статье СВЕРЬ их с оригиналом (увеличь рисунок)
и при необходимости поправь в списке TAHIR.

(По правилам Lumiere: скрипт сделан с помощью ИИ (Claude) - указать в отчёте.)
"""
import csv
import os
import numpy as np
import matplotlib.pyplot as plt

# ======================= НАСТРОЙКИ =======================
# Путь считается от папки репозитория (папка выше Scripts)
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG_DIR = os.path.join(REPO, "data", "figures")
NT_CM3 = 1e13   # у Tahir N_t = 1e13 см^-3 (у нас 1e19 м^-3)
# Tahir et al. 2025, Fig. 4b, FASn(I0.75Br0.25)3: (толщина нм, Jsc мА/см^2)
TAHIR = [(50, 5.48), (100, 9.42), (150, 12.35), (200, 14.55), (250, 16.23),
         (300, 17.51), (350, 18.51), (400, 19.30), (450, 19.93), (500, 20.44)]
# =========================================================

plt.rcParams.update({"font.family": "serif", "font.size": 11, "axes.linewidth": 1.2,
                     "xtick.direction": "in", "ytick.direction": "in",
                     "savefig.dpi": 300, "savefig.bbox": "tight"})


def main():
    rows = list(csv.DictReader(open(os.path.join(FIG_DIR, "summary_top.csv"), encoding="utf-8")))
    nts = sorted({float(r["Nt_cm3"]) for r in rows})
    nt = min(nts, key=lambda x: abs(np.log10(x) - np.log10(NT_CM3)))
    ours = sorted((float(r["d"]), float(r["Jsc"])) for r in rows if float(r["Nt_cm3"]) == nt)
    d_o, j_o = map(np.array, zip(*ours))
    d_t, j_t = map(np.array, zip(*TAHIR))

    fig, ax = plt.subplots(figsize=(4.8, 3.7))
    ax.plot(d_o, j_o, "o-", color="tab:red", label="This work (OghmaNano, TMM)")
    ax.plot(d_t, j_t, "s--", color="k", mfc="none", label="Tahir et al. (SCAPS)")
    ax.set(xlabel="Perovskite thickness (nm)", ylabel="$J_{sc}$ (mA cm$^{-2}$)")
    ax.legend(fontsize=9, loc="lower right")
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG_DIR, f"validation_jsc.{ext}"))
    print(f"Используем N_t = {nt:.0e} см^-3")
    print("толщина | наш Jsc | Tahir | разница, %")
    for d, jt in TAHIR:
        if d in d_o:
            jo = j_o[list(d_o).index(d)]
            print(f"{d:7.0f} | {jo:7.2f} | {jt:5.2f} | {100*(jo-jt)/jt:6.1f}")
    print("-> validation_jsc.png / .pdf")


if __name__ == "__main__":
    main()
