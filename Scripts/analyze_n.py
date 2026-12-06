"""
analyze_n.py - чувствительность результатов к показателю преломления n перовскита.
Сравнивает n = 2.5, 2.8 (базовый, из основной серии) и 3.1.

Как пользоваться (Командная строка в папке со скриптами, рядом лежит analyze.py):
    py run_sweep.py ntest      <- сначала расчёты (около 15 минут)
    py analyze_n.py            <- потом этот скрипт
Результат: data\\figures\\sensitivity_n.png / .pdf и таблица в окне.

(По правилам Lumiere: скрипт сделан с помощью ИИ (Claude) - указать в отчёте.)
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import analyze as A          # используем функции чтения и сложения кривых из analyze.py

BASE_RUNS = A.RUNS_DIR
VARIANTS = [("n = 2.5", os.path.join(BASE_RUNS, "ntest", "n25"), "tab:green", "^"),
            ("n = 2.8 (base)", BASE_RUNS, "k", "o"),
            ("n = 3.1", os.path.join(BASE_RUNS, "ntest", "n31"), "tab:purple", "s")]


def curves(root):
    A.RUNS_DIR = root
    top, bot = A.collect()
    if not top or not bot:
        return None
    nts = sorted({nt for _, nt in top})
    ntb = min(nts, key=lambda x: abs(np.log10(x) - np.log10(A.NT_BASE_M3)))
    ds = sorted(d for d, nt in top if nt == ntb and d in bot)
    jt = np.array([A.metrics(*top[(d, ntb)])["Jsc"] for d in ds])
    jb = np.array([A.metrics(*bot[d])["Jsc"] for d in ds])
    tm = [A.metrics(*A.combine(*top[(d, ntb)], *bot[d])) for d in ds]
    return np.array(ds), jt, jb, tm


def main():
    out = A.FIG_DIR
    os.makedirs(out, exist_ok=True)
    A.OUT = out
    data = []
    for lab, root, c, mk in VARIANTS:
        r = curves(root)
        if r is None:
            print(f"Нет данных для {lab} в {root} - пропускаю")
            continue
        data.append((lab, c, mk, *r))
    if len(data) < 2:
        print("Недостаточно данных."); return

    fig, axs = plt.subplots(1, 3, figsize=(11, 3.6))
    print("\nвариант          | лучшая d, нм | PCE тандема, % | Jsc тандема | пересечения токов (нм)")
    for lab, c, mk, ds, jt, jb, tm in data:
        axs[0].plot(ds, jb, mk + "-", color=c, ms=4, label=lab)
        axs[1].plot(ds, [m["Jsc"] for m in tm], mk + "-", color=c, ms=4, label=lab)
        axs[2].plot(ds, [m["PCE"] for m in tm], mk + "-", color=c, ms=4, label=lab)
        pce = np.array([m["PCE"] for m in tm]); i = int(np.nanargmax(pce))
        diff = jt - jb
        cross = [ds[k] + (ds[k + 1] - ds[k]) * (-diff[k]) / (diff[k + 1] - diff[k])
                 for k in np.where(np.sign(diff[:-1]) != np.sign(diff[1:]))[0]]
        print(f"{lab:<16} | {ds[i]:12.0f} | {pce[i]:14.2f} | {tm[i]['Jsc']:11.2f} | "
              + ", ".join(f"{x:.0f}" for x in cross))
    for ax, yl, t in zip(axs, ("Bottom $J_{sc}$ (mA cm$^{-2}$)", "Tandem $J_{sc}$ (mA cm$^{-2}$)", "Tandem PCE (%)"), "abc"):
        ax.set(xlabel="Perovskite thickness (nm)", ylabel=yl)
        ax.text(0.04, 0.9, f"({t})", transform=ax.transAxes)
    axs[0].legend(fontsize=8)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(out, f"sensitivity_n.{ext}"), dpi=300, bbox_inches="tight")
    print("\n-> sensitivity_n.png / .pdf")


if __name__ == "__main__":
    main()
