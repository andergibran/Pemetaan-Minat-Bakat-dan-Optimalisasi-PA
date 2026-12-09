"""Model CP-SAT untuk optimasi penugasan dosen PA (Modul D).

Memaksimalkan:
  Z = w_kecocokan * (total skor kecocokan)
    - w_pemerataan * (beban maks - beban min)
    - w_perubahan  * (jumlah mahasiswa yang berganti PA)
    - w_risiko     * sum_d (jumlah mhs berisiko di dosen d) * (beban dosen d)

Hard constraint: tiap mahasiswa tepat 1 dosen; beban dosen <= kapasitas.
Semua koefisien integer (syarat CP-SAT).
"""
from dataclasses import dataclass, asdict

import numpy as np
from ortools.sat.python import cp_model


@dataclass
class Bobot:
    """Bobot awal (BELUM dituning; akan diuji di analisis sensitivitas)."""
    kecocokan: int = 1
    pemerataan: int = 100
    perubahan: int = 20
    risiko: int = 1


def selesaikan(M, C, risiko, kapasitas, bobot=None,
            batas_waktu=30.0, seed=42, jumlah_worker=8, deterministik=True):
    """M, C: matriks (mahasiswa x dosen) dari matriks.py.
    risiko: array 0/1 per mahasiswa. kapasitas: array per dosen.
    Mengembalikan dict berisi status, penugasan (indeks dosen per mahasiswa),
    nilai objektif, batas objektif, dan waktu komputasi."""
    bobot = bobot or Bobot()
    n_s, n_d = M.shape
    risiko = np.asarray(risiko, dtype=int)
    kapasitas = np.asarray(kapasitas, dtype=int)

    model = cp_model.CpModel()

    # Variabel keputusan: x[s][d] = 1 jika mahasiswa s ditugaskan ke dosen d
    x = [[model.NewBoolVar(f"x_{s}_{d}") for d in range(n_d)] for s in range(n_s)]

    # Hard constraint 1: tiap mahasiswa tepat satu dosen PA
    for s in range(n_s):
        model.AddExactlyOne(x[s])

    # Beban tiap dosen + hard constraint 2: tidak melebihi kapasitas
    beban = []
    for d in range(n_d):
        b = model.NewIntVar(0, n_s, f"beban_{d}")
        model.Add(b == sum(x[s][d] for s in range(n_s)))
        model.Add(b <= int(kapasitas[d]))
        beban.append(b)

    # Pemerataan: selisih beban terbesar dan terkecil
    lmax = model.NewIntVar(0, n_s, "lmax")
    lmin = model.NewIntVar(0, n_s, "lmin")
    model.AddMaxEquality(lmax, beban)
    model.AddMinEquality(lmin, beban)

    # Kecocokan keahlian (soft): total skor
    skor = sum(int(M[s][d]) * x[s][d] for s in range(n_s) for d in range(n_d))

    # Perubahan PA: mahasiswa yang tidak tetap pada dosen lamanya
    tetap = sum(int(C[s][d]) * x[s][d] for s in range(n_s) for d in range(n_d))
    jumlah_ubah = n_s - tetap

    # Prioritas mahasiswa berisiko: hindari menumpuk di dosen yang beban beratnya
    # (perkalian dua variabel, dimodelkan per dosen)
    penalti_risiko = []
    for d in range(n_d):
        rl = model.NewIntVar(0, n_s, f"risk_load_{d}")
        model.Add(rl == sum(int(risiko[s]) * x[s][d] for s in range(n_s)))
        p = model.NewIntVar(0, n_s * n_s, f"penalti_{d}")
        model.AddMultiplicationEquality(p, [rl, beban[d]])
        penalti_risiko.append(p)

    model.Maximize(
        bobot.kecocokan * skor
        - bobot.pemerataan * (lmax - lmin)
        - bobot.perubahan * jumlah_ubah
        - bobot.risiko * sum(penalti_risiko)
    )

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(batas_waktu)
    solver.parameters.random_seed = int(seed)
    solver.parameters.num_workers = int(jumlah_worker)
    if deterministik:
       solver.parameters.interleave_search = True
    status = solver.Solve(model)

    hasil = {
        "status": solver.StatusName(status),
        "waktu_detik": solver.WallTime(),
        "bobot": asdict(bobot),
        "penugasan": None,
        "objektif": None,
        "batas_objektif": None,
    }
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        hasil["objektif"] = solver.ObjectiveValue()
        hasil["batas_objektif"] = solver.BestObjectiveBound()
        hasil["penugasan"] = np.array(
            [next(d for d in range(n_d) if solver.Value(x[s][d])) for s in range(n_s)]
        )
    return hasil