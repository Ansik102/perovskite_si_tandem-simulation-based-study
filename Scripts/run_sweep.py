"""
run_sweep.py - запускает серии расчётов OghmaNano для тандема
(верхняя ячейка: толщина x N_t; нижняя ячейка: только толщина).

Как пользоваться (Windows, Командная строка):
    python run_sweep.py test     <- сначала! 1 расчёт верха + 1 расчёт низа
    python run_sweep.py top      <- серия верхней ячейки (толщина x N_t)
    python run_sweep.py bottom   <- серия нижней ячейки (толщина)
    python run_sweep.py all      <- обе серии подряд
    python run_sweep.py ntest    <- чувствительность к показателю преломления n перовскита
    python run_sweep.py eqe      <- спектры EQE верхней и нижней ячеек (толщины EQE_D_NM)
    python run_sweep.py meshtest <- проверка оптической сетки нижней ячейки
    python run_sweep.py meshtest2 <- проверка: мелкая сетка в верхних слоях + число длин волн
    python run_sweep.py meshtest3 <- проверка: ещё больше длин волн (600/1200/2400)

Что делает для каждого расчёта:
  1. копирует исходную папку симуляции в RUNS_DIR\\top\\d0300_Nt1.0e+19 (и т.п.);
     ОРИГИНАЛЬНЫЕ папки не изменяются;
  2. в копии меняет в sim.json только:
       верх: толщину перовскита (+ длину его участка электрической сетки) и его N_t;
       низ:  толщину оптического перовскита (сетка кремния не трогается);
  3. запускает oghma_core.exe в этой папке и ждёт окончания;
  4. проверяет, что появился jv.csv; если нет - пишет в sweep_log.txt.
Уже посчитанные точки (есть jv.csv) при повторном запуске пропускаются.

(По правилам Lumiere: скрипт сделан с помощью ИИ (Claude) - указать в отчёте.)
"""
import json
import os
import shutil
import subprocess
import sys
import time

# ======================= НАСТРОЙКИ =======================
# Путь к OghmaNano (стандартная установка); можно задать переменной окружения OGHMA_CORE
CORE_EXE = os.environ.get("OGHMA_CORE", r"C:\Program Files (x86)\OghmaNano\oghma_core.exe")
CORE_ARGS = []   # если программа потребует флаги - добавим сюда после теста

# Пути считаются от папки репозитория (папка выше Scripts), поэтому скрипты
# работают на любом компьютере. Папку с результатами можно задать переменной
# окружения SWEEP_RUNS, иначе используется <репозиторий>/SWEEP_RUNS.
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS_DIR = os.environ.get("SWEEP_RUNS", os.path.join(REPO, "SWEEP_RUNS"))
TOP_BASE = os.path.join(REPO, "Oghma_models", "TPSC TOP CELL LEAD FREE (ITO INSTEAD OF AU)(WORKING) Copy")
BOTTOM_BASE = os.path.join(REPO, "Oghma_models", "tpsc bottom cell v2  (WORKING)")

PEROVSKITE_NAME = "FASn"           # слой перовскита ищется по части имени
THICKNESSES_NM = list(range(100, 601, 25))   # 100, 125, ... 600 нм (21 толщина)
NT_M3 = [1e18, 3.16e18, 1e19, 3.16e19, 1e20, 3.16e20, 1e21, 3.16e21, 1e22, 3.16e22, 1e23]
PEROVSKITE_MESH_POINTS = 40        # точек сетки в перовските (одинаково во всех расчётах)
# Оптические сетки (выбраны по проверке сходимости meshtest/meshtest2/meshtest3):
BOTTOM_TOP_STEP_NM = 2            # нижняя ячейка: шаг 2 нм в слоях до конца n-nc-SiOx
BOTTOM_SI_POINTS = 4000           # нижняя ячейка: 4000 точек в толстом кремнии
BOTTOM_LAM_POINTS = 2400          # нижняя ячейка: 2400 длин волн (300-1500 нм, шаг 0.5 нм)
TOP_OPT_STEP_NM = 2               # верхняя ячейка: равномерный шаг 2 нм
TOP_LAM_POINTS = 600              # верхняя ячейка: 600 длин волн (300-900 нм, шаг 1 нм)
MESHTEST_POINTS = [200, 2000, 8000, 32000]
MESHTEST_D = [250, 300, 350, 400]
# Проверка чувствительности к показателю преломления n перовскита (режим ntest).
# Названия материалов = папки в базе материалов OghmaNano (см. инструкцию).
NK_VARIANTS = {
    "n25": "Perovskites/FASn(I_0.75Br_0.25)3/Tahir_digitized_n25",
    "n31": "Perovskites/FASn(I_0.75Br_0.25)3/Tahir_digitized_n31",
}
NT_BASE_M3 = 1e19                  # N_t для режима ntest (как у Tahir, 1e13 см^-3)
# Спектры EQE (режим eqe): те же сетки, но меньше длин волн (EQE считается для каждой длины волны отдельно)
EQE_D_NM = [225, 325, 425]          # толщины перовскита для EQE
EQE_NT_M3 = 1e19                    # N_t верхней ячейки для EQE (базовое)
EQE_LAM_TOP = 200                   # верх: 300-900 нм -> шаг 3 нм
EQE_LAM_BOTTOM = 300                # низ: 300-1500 нм -> шаг 4 нм
EQE_VOLTAGE = 0.0                   # EQE при 0 В (короткое замыкание), как Jsc
SIM_MODE = "jv"                     # не менять: переключается автоматически в режиме eqe
RESULT_FILE = "jv.csv"
TIMEOUT_S = 1800                   # если один расчёт идёт дольше 30 мин - считаем зависшим
SKIP_DIRS = {"optical_output", "snapshots", "cache", "SWEEP_RUNS"}  # не копировать
# =========================================================

LOG = None


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with open(os.path.join(RUNS_DIR, "sweep_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def find_perovskite(ep):
    hits = [k for k in ep if k.startswith("segment") and isinstance(ep[k], dict)
            and PEROVSKITE_NAME.lower() in str(ep[k].get("name", "")).lower()]
    if len(hits) != 1:
        raise RuntimeError(f"Ожидался ровно 1 слой с '{PEROVSKITE_NAME}' в имени, найдено: {hits}")
    return ep[hits[0]]


def set_mode(sim):
    """Режим расчёта: JV (по умолчанию) или EQE при напряжении EQE_VOLTAGE."""
    sim["sim"]["simmode"] = f"segment0@{SIM_MODE}"
    if SIM_MODE == "eqe":
        sim["sims"]["eqe"]["segment0"]["eqe_voltage"] = EQE_VOLTAGE


def edit_top(sim_path, d_nm, nt, nk=None):
    with open(sim_path, encoding="utf-8") as f:
        sim = json.load(f)
    ep = sim["epitaxy"]
    pv = find_perovskite(ep)
    old = pv["dy"]
    pv["dy"] = d_nm * 1e-9
    pv["shape_dos"]["ss_srh_Nt"] = nt
    if nk:
        pv["absorption"]["nk_data"] = nk
    # участок электрической сетки, длина которого совпадает со старой толщиной перовскита
    my = sim["electrical_solver"]["mesh"]["mesh_y"]
    seg = [my[f"segment{i}"] for i in range(int(my["segments"]))
           if abs(my[f"segment{i}"]["len"] - old) / old < 1e-6]
    if len(seg) != 1:
        raise RuntimeError("Не нашёл в электрической сетке участок перовскита (длина != толщине слоя)")
    seg[0]["len"] = d_nm * 1e-9
    seg[0]["len_u"] = "m"
    seg[0]["points"] = float(PEROVSKITE_MESH_POINTS)
    # мелкая оптическая сетка
    total = sum(ep[f"segment{i}"]["dy"] for i in range(int(ep["segments"])))
    om = sim["optical"]["mesh"]
    om["mesh_y"].pop("segment1", None)
    om["mesh_y"]["segments"] = 1
    om["mesh_y"]["segment0"]["len"] = total
    om["mesh_y"]["segment0"]["points"] = float(round(total * 1e9 / TOP_OPT_STEP_NM))
    om["mesh_l"]["segment0"]["points"] = TOP_LAM_POINTS
    set_mode(sim)
    with open(sim_path, "w", encoding="utf-8") as f:
        json.dump(sim, f, indent="\t")


def edit_bottom(sim_path, d_nm, opt_points=None, top_step_nm=None, si_points=None, lam_points=None, nk=None):
    """opt_points: равномерная оптическая сетка (старый способ).
    top_step_nm + si_points: сетка из двух зон - мелкая в верхних слоях (до конца n-nc-SiOx)
    и более редкая в толстом кремнии. lam_points: число длин волн."""
    with open(sim_path, encoding="utf-8") as f:
        sim = json.load(f)
    ep = sim["epitaxy"]
    pv = find_perovskite(ep)
    pv["dy"] = d_nm * 1e-9
    if nk:
        pv["absorption"]["nk_data"] = nk
    n_layers = int(ep["segments"])
    dys = [ep[f"segment{i}"]["dy"] for i in range(n_layers)]
    total = sum(dys)
    my = sim["optical"]["mesh"]["mesh_y"]
    if top_step_nm and si_points:
        k = [i for i in range(n_layers) if "SiOx" in str(ep[f"segment{i}"]["name"])]
        if len(k) != 1:
            raise RuntimeError("Не нашёл слой n-nc-SiOx в нижней ячейке")
        top_len = sum(dys[: k[0] + 1])              # всё до конца n-nc-SiOx
        seg0 = my["segment0"]
        seg1 = dict(seg0)
        seg0["len"] = top_len
        seg0["len_u"] = "m"
        seg0["points"] = float(round(top_len * 1e9 / top_step_nm))
        seg1["len"] = total - top_len
        seg1["len_u"] = "m"
        seg1["points"] = float(si_points)
        seg1["id"] = "id0ptic4lmeshsegment1"
        my["segment1"] = seg1
        my["segments"] = 2
    elif opt_points:
        my.pop("segment1", None)
        my["segments"] = 1
        my["segment0"]["points"] = float(opt_points)
        my["segment0"]["len"] = total
    if lam_points:
        sim["optical"]["mesh"]["mesh_l"]["segment0"]["points"] = lam_points
    set_mode(sim)
    with open(sim_path, "w", encoding="utf-8") as f:
        json.dump(sim, f, indent="\t")


def copy_base(src, dst):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=lambda d, names: [n for n in names if n in SKIP_DIRS])
    for stale in ("jv.csv", "eqe.csv", "sim_info.dat"):          # старые результаты из оригинала
        p = os.path.join(dst, stale)
        if os.path.exists(p):
            os.remove(p)


def run_core(folder):
    t0 = time.time()
    try:
        r = subprocess.run([CORE_EXE] + CORE_ARGS, cwd=folder, timeout=TIMEOUT_S,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, errors="ignore")
        out = r.stdout
    except subprocess.TimeoutExpired:
        out = "TIMEOUT"
    with open(os.path.join(folder, "core_output.txt"), "w", encoding="utf-8") as f:
        f.write(out or "")
    target = os.path.join(folder, RESULT_FILE)
    if not os.path.exists(target):                     # вдруг файл лежит во вложенной папке
        for r, _, files in os.walk(folder):
            if RESULT_FILE in files:
                shutil.copy(os.path.join(r, RESULT_FILE), target)
                break
    ok = os.path.exists(target)
    return ok, time.time() - t0, out


def jsc_from(folder):
    """Jsc (мА/см^2) из jv.csv: значение тока при V=0 (линейная интерполяция)."""
    pts = []
    with open(os.path.join(folder, "jv.csv"), encoding="utf-8", errors="ignore") as f:
        for line in f:
            p = line.split()
            if len(p) == 2 and not line.startswith("#"):
                pts.append((float(p[0]), float(p[1])))
    for (v1, j1), (v2, j2) in zip(pts, pts[1:]):
        if v1 <= 0 <= v2:
            return -(j1 + (j2 - j1) * (0 - v1) / (v2 - v1)) / 10
    return float("nan")


def meshtest():
    """Проверка сходимости оптической сетки нижней ячейки."""
    res = {}
    for n in MESHTEST_POINTS:
        for d in MESHTEST_D:
            dst = os.path.join(RUNS_DIR, "meshtest", f"pts{n}_d{d:04d}")
            if not os.path.exists(os.path.join(dst, "jv.csv")):
                copy_base(BOTTOM_BASE, dst)
                edit_bottom(os.path.join(dst, "sim.json"), d, n)
                ok, dt, out = run_core(dst)
                log(f"meshtest точек={n} d={d}: {'OK' if ok else 'ОШИБКА'} ({dt:.0f} c)")
            res[(n, d)] = jsc_from(dst) if os.path.exists(os.path.join(dst, "jv.csv")) else float("nan")
    print("\nJsc нижней ячейки (мА/см^2):")
    print("точек сетки | " + " | ".join(f"{d} нм" for d in MESHTEST_D))
    for n in MESHTEST_POINTS:
        print(f"{n:>11} | " + " | ".join(f"{res[(n, d)]:6.2f}" for d in MESHTEST_D))


MESHTEST2_VARIANTS = [  # (название, top_step_nm, si_points, lam_points)
    ("A_равн32000_lam100", None, None, None),
    ("B_2нм+Si4000_lam100", 2, 4000, None),
    ("C_2нм+Si4000_lam300", 2, 4000, 300),
    ("D_2нм+Si4000_lam600", 2, 4000, 600),
    ("E_1нм+Si8000_lam300", 1, 8000, 300),
]
MESHTEST3_VARIANTS = [
    ("D_2нм+Si4000_lam600", 2, 4000, 600),
    ("F_2нм+Si4000_lam1200", 2, 4000, 1200),
    ("G_2нм+Si4000_lam2400", 2, 4000, 2400),
]


def meshtest2(variants=MESHTEST2_VARIANTS):
    """Проверка: мелкая сетка только в верхних слоях + число длин волн."""
    res = {}
    for name, step, sip, lam in variants:
        for d in MESHTEST_D:
            dst = os.path.join(RUNS_DIR, "meshtest2", f"{name}_d{d:04d}")
            if not os.path.exists(os.path.join(dst, "jv.csv")):
                copy_base(BOTTOM_BASE, dst)
                if name.startswith("A_"):
                    edit_bottom(os.path.join(dst, "sim.json"), d, 32000)
                else:
                    edit_bottom(os.path.join(dst, "sim.json"), d, None, step, sip, lam)
                ok, dt, out = run_core(dst)
                log(f"meshtest2 {name} d={d}: {'OK' if ok else 'ОШИБКА'} ({dt:.0f} c)")
            res[(name, d)] = jsc_from(dst) if os.path.exists(os.path.join(dst, "jv.csv")) else float("nan")
    print("\nJsc нижней ячейки (мА/см^2):")
    print(f"{'вариант':<22}| " + " | ".join(f"{d} нм" for d in MESHTEST_D))
    for name, *_ in variants:
        print(f"{name:<22}| " + " | ".join(f"{res[(name, d)]:6.2f}" for d in MESHTEST_D))


def one(kind, d_nm, nt=None, root=None, nk=None):
    root = root or RUNS_DIR
    if kind == "top":
        name = f"d{d_nm:04d}_Nt{nt:.2e}"
        dst = os.path.join(root, "top", name)
    else:
        name = f"d{d_nm:04d}"
        dst = os.path.join(root, "bottom", name)
    if os.path.exists(os.path.join(dst, RESULT_FILE)):
        log(f"{kind} {name}: уже есть, пропускаю")
        return True
    copy_base(TOP_BASE if kind == "top" else BOTTOM_BASE, dst)
    sim_path = os.path.join(dst, "sim.json")
    if kind == "top":
        edit_top(sim_path, d_nm, nt, nk)
    else:
        edit_bottom(sim_path, d_nm, None, BOTTOM_TOP_STEP_NM, BOTTOM_SI_POINTS, BOTTOM_LAM_POINTS, nk)
    ok, dt, out = run_core(dst)
    if ok:
        log(f"{kind} {name}: OK ({dt:.0f} c)")
    else:
        tail = " | ".join((out or "").strip().splitlines()[-3:])
        log(f"{kind} {name}: ОШИБКА ({dt:.0f} c). Последние строки: {tail}")
    return ok


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("test", "top", "bottom", "all", "meshtest", "meshtest2", "meshtest3", "ntest", "eqe"):
        print(__doc__)
        return
    mode = sys.argv[1]
    os.makedirs(RUNS_DIR, exist_ok=True)
    for p in (CORE_EXE, TOP_BASE, BOTTOM_BASE):
        if not os.path.exists(p):
            print("Не найден путь:", p, "\nПоправь его в разделе НАСТРОЙКИ.")
            return
    if mode == "meshtest":
        meshtest()
        return
    if mode == "meshtest2":
        meshtest2()
        return
    if mode == "meshtest3":
        meshtest2(MESHTEST3_VARIANTS)
        return
    if mode == "ntest":
        for tag, nk in NK_VARIANTS.items():
            root = os.path.join(RUNS_DIR, "ntest", tag)
            os.makedirs(root, exist_ok=True)
            log(f"=== ntest {tag}: {nk}")
            for d in THICKNESSES_NM:
                one("bottom", d, None, root, nk)
            for d in THICKNESSES_NM:
                one("top", d, NT_BASE_M3, root, nk)
        log("Готово.")
        return
    if mode == "eqe":
        global SIM_MODE, RESULT_FILE, TOP_LAM_POINTS, BOTTOM_LAM_POINTS
        SIM_MODE, RESULT_FILE = "eqe", "eqe.csv"
        TOP_LAM_POINTS, BOTTOM_LAM_POINTS = EQE_LAM_TOP, EQE_LAM_BOTTOM
        root = os.path.join(RUNS_DIR, "eqe")
        os.makedirs(root, exist_ok=True)
        log("=== EQE")
        for d in EQE_D_NM:
            one("top", d, EQE_NT_M3, root)
            one("bottom", d, None, root)
        log("Готово.")
        return
    if mode == "test":
        a = one("top", 400, 1e19)
        b = one("bottom", 400)
        print("\nТЕСТ:", "верх OK" if a else "верх ОШИБКА", "/", "низ OK" if b else "низ ОШИБКА")
        print("Сравни Jsc в", os.path.join(RUNS_DIR, "top", "d0400_Nt1.00e+19"),
              "с тем, что давал OghmaNano вручную (тоже 400 нм).")
        return
    if mode in ("bottom", "all"):
        for d in THICKNESSES_NM:
            one("bottom", d)
    if mode in ("top", "all"):
        total = len(THICKNESSES_NM) * len(NT_M3)
        k = 0
        for nt in NT_M3:
            for d in THICKNESSES_NM:
                k += 1
                log(f"--- верх {k}/{total}")
                one("top", d, nt)
    log("Готово.")


if __name__ == "__main__":
    main()
