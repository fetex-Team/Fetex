"""손님 1.5배일 때 d04 vs 일반 헝가리안 — 순찰, 택시 55대, 실제 도로 (학습 없음).

준성님 실험에서 d04 효과가 가장 컸던 조건(수요 ×1.5)을 실제 도로에서 다시 본다.
수요 배율: real_demand_scale 0.77(기본) × 1.5 = 1.155
날짜: 9/07(준성님과 같은 날) + 바쁜 평일 3일(9/10, 9/18, 10/13)
결과: taxi55_experiment/결과_수요1.5배_d04.md

실행: python taxi55_experiment/demand15_d04.py
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import taxi55 as t
from dispatch_sweep import compare, load, table
from forecast_d04 import notify

DATES = ["2026-09-07", "2026-09-10", "2026-09-18", "2026-10-13"]
SCALE = round(0.77 * 1.5, 4)
RUNS = [("hungarian", "taxi55_x15_hungarian"), ("hungarian_d04", "taxi55_x15_d04")]


def run(algo, name):
    cmd = [t.PY, os.path.join(t.ROOT, "module4_dispatch", "experiments", "repeat_experiments.py"),
           "--dates", *DATES, "--strategies", "patrol", "--name", name, "--jobs", "4",
           "--set", f"taxi_dispatch_algorithm={algo}", f"real_demand_scale={SCALE}"]
    t.say(f"{name} 시작")
    rc = subprocess.call(cmd, cwd=t.ROOT, env=t.run_env("default"))
    if rc != 0:
        notify(f"수요 1.5배 실험 실패: {name} (종료 코드 {rc})")
        raise SystemExit(rc)


def main():
    for algo, name in RUNS:
        run(algo, name)
    base = load(RUNS[0][1])
    rows = [("헝가리안 (기준)", compare(base, base, DATES)),
            ("d04", compare(load(RUNS[1][1]), base, DATES))]
    n_pax = {d: base[d].get("n_total_passengers") for d in DATES}
    md = ["# 손님 1.5배일 때 d04 vs 일반 헝가리안 (순찰, 택시 55대, 실제 도로)", "",
          f"- 수요 배율 real_demand_scale = {SCALE} (기본 0.77 × 1.5). 학습 없음.",
          "- '대기(벌점 포함)'는 못 탄 손님을 600초로 쳐서 대기와 놓친 손님을 한 숫자로 본 값 — 낮을수록 좋음.",
          f"- 날짜별 손님 수: {', '.join(f'{d[5:]} {v}명' for d, v in n_pax.items() if v)}", ""]
    md += table("결과", rows, DATES)
    md += ["### 날짜별", "", "| 날짜 | 헝가리안 대기(벌점 포함) | d04 | 차이 | 못 탄 손님 (헝가리안 → d04) |",
           "|---|---:|---:|---:|---:|"]
    d04 = load(RUNS[1][1])
    for d in DATES:
        a, b = base[d], d04[d]
        k = "true_avg_wait_sec_with_penalty"
        md.append(f"| {d} | {a[k]:.1f}초 | {b[k]:.1f}초 | {b[k] - a[k]:+.1f}초 | "
                  f"{a['n_timeout_removed']} → {b['n_timeout_removed']}명 |")
    out = os.path.join(t.HERE, "결과_수요1.5배_d04.md")
    open(out, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))
    m = rows[1][1]
    notify(f"수요 1.5배 d04 실험 끝: 헝가리안 대비 {m['diff_pen']:+.1f}초(벌점 포함), "
           f"나았던 날 {m['better_days']}/{len(DATES)}, 못 탄 손님 {rows[0][1]['n_timeout_removed']:.0f} → "
           f"{m['n_timeout_removed']:.0f}명/일")
    t.say(f"저장: {out}")


if __name__ == "__main__":
    main()
