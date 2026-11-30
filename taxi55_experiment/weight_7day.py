"""가중치 7일 확인 — 0 근처 후보(−0.01, −0.03)를 새로 돌리고 0 · +0.02 · +0.04와 비교 (순찰, 택시 55대, 실제 도로, 학습 없음).

결과: taxi55_experiment/결과_가중치_7일.md
실행: python taxi55_experiment/weight_7day.py
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import taxi55 as t
from dispatch_sweep import compare, load, table
from forecast_d04 import notify

NEW = ["hungarian_m01", "hungarian_m03"]
ROWS = [  # (표 이름, 결과 폴더, 파일 패턴)
    ("−0.03", "taxi55_sweep7_hungarian_m03", "*.json"),
    ("−0.01", "taxi55_sweep7_hungarian_m01", "*.json"),
    ("0 (기본 헝가리안, 기준)", "taxi55_7d_base", "*_patrol.json"),
    ("+0.02", "taxi55_sweep7_hungarian_d02", "*.json"),
    ("+0.04 (d04)", "taxi55_7d_d04_patrol", "*.json"),
]


def run(algo):
    cmd = [t.PY, os.path.join(t.ROOT, "module4_dispatch", "experiments", "repeat_experiments.py"),
           "--dates", *t.TEST_DATES, "--strategies", "patrol", "--name", f"taxi55_sweep7_{algo}", "--jobs", "4",
           "--set", f"taxi_dispatch_algorithm={algo}"]
    t.say(f"{algo} 7일 시작")
    rc = subprocess.call(cmd, cwd=t.ROOT, env=t.run_env("default"),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t.say(f"{algo} 끝 (종료 코드 {rc})")
    return rc


def main():
    with ThreadPoolExecutor(max_workers=2) as ex:
        rcs = list(ex.map(run, NEW))
    if any(rcs):
        notify(f"가중치 7일 실험 실패 {rcs}")
        raise SystemExit(1)
    base = load("taxi55_7d_base", "*_patrol.json")
    rows = [(label, compare(load(folder, pat), base, t.TEST_DATES)) for label, folder, pat in ROWS]
    md = ["# 헝가리안 거리 가중치 7일 확인 (순찰, 택시 55대, 실제 도로)", "",
          "- 3일 실험에서 가장 좋았던 0 근처(−0.03 ~ +0.02)와 팀이 쓰던 d04(+0.04)를 학습에 안 쓴 7일로 비교. 학습 없음.",
          "- '대기(벌점 포함)'는 못 탄 손님을 600초로 쳐서 대기와 놓친 손님을 한 숫자로 본 값 — 낮을수록 좋음.", ""]
    md += table("결과", rows, t.TEST_DATES)
    out = os.path.join(t.HERE, "결과_가중치_7일.md")
    open(out, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))
    notify("가중치 7일 끝: " + ", ".join(f"{l.split(' ')[0]} {m['diff_pen']:+.1f}초/{m['n_timeout_removed']:.0f}명"
                                       for l, m in rows))
    t.say(f"저장: {out}")


if __name__ == "__main__":
    main()
