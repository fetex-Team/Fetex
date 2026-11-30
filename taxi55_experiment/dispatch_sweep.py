"""배차 거리 가중치(헝가리안 dist_weight) 후보 비교 — 순찰, 택시 55대 (RL 학습 없음).

1단계: 후보마다 바쁜 평일 3일(9/10, 9/18, 10/13)로 추려 보기
2단계: 1단계에서 기준(일반 hungarian)보다 '벌점 포함 대기'가 좋은 상위 2개만 7일 전체로 확인
기준 결과는 이미 있는 results/repeat/taxi55_7d_base (patrol, hungarian)를 같은 날짜로 비교한다.
결과: taxi55_experiment/결과_배차가중치.md

실행: python taxi55_experiment/dispatch_sweep.py
"""
import glob
import json
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import taxi55 as t

CANDIDATES = [  # (설정값, 설명)
    ("hungarian_m05", "거리 가산점 0.05 (먼 손님 더 챙김)"),
    ("hungarian_m02", "거리 가산점 0.02"),
    ("hungarian_d01", "거리 벌점 0.01"),
    ("hungarian_d02", "거리 벌점 0.02"),
    ("adaptive_hungarian", "수급 비율에 따라 벌점 0.02~0.06 자동 조절"),
]
SCREEN_DATES = ["2026-09-10", "2026-09-18", "2026-10-13"]
RES = os.path.join(t.ROOT, "results", "repeat")
KEYS = ["true_avg_wait_sec_with_penalty", "avg_wait_sec", "n_timeout_removed", "service_rate", "est_revenue_won"]


def run(algo, dates, name):
    cmd = [t.PY, os.path.join(t.ROOT, "module4_dispatch", "experiments", "repeat_experiments.py"),
           "--dates", *dates, "--strategies", "patrol", "--name", name, "--jobs", "4",
           "--set", f"taxi_dispatch_algorithm={algo}"]
    rc = subprocess.call(cmd, cwd=t.ROOT, env=t.run_env("gravityVer"))
    if rc != 0:
        raise SystemExit(f"[중단] {name} 실패 (종료 코드 {rc})")


def load(folder, pattern="*.json"):
    out = {}
    for f in glob.glob(os.path.join(RES, folder, "runs", pattern)):
        d = json.load(open(f, encoding="utf-8"))
        out[d["run_date"]] = d
    return out


def compare(rows, base, dates):
    m = {k: float(np.mean([rows[d][k] for d in dates])) for k in KEYS}
    diff = [rows[d]["true_avg_wait_sec_with_penalty"] - base[d]["true_avg_wait_sec_with_penalty"] for d in dates]
    m["diff_pen"] = float(np.mean(diff))
    m["better_days"] = sum(x < 0 for x in diff)
    if len(dates) > 2:
        se = np.std(diff, ddof=1) / np.sqrt(len(dates))
        tcrit = {3: 4.303, 4: 3.182, 7: 2.447}.get(len(dates), 2.0)
        m["ci"] = (m["diff_pen"] - tcrit * se, m["diff_pen"] + tcrit * se)
    return m


def table(title, results, dates):
    lines = [f"### {title}", "", f"날짜: {', '.join(dates)}", "",
             "| 배차 방식 | 대기(못 탄 손님 벌점 포함) | 기준 대비 | 95% 신뢰구간 | 나았던 날 | 평균 대기 | 못 탄 손님/일 | 서비스율 | 매출/일 |",
             "|---|---:|---:|---|---:|---:|---:|---:|---:|"]
    for label, m in results:
        ci = f"{m['ci'][0]:+.1f} ~ {m['ci'][1]:+.1f}" if "ci" in m else "—"
        lines.append(f"| {label} | {m['true_avg_wait_sec_with_penalty']:.1f}초 | {m['diff_pen']:+.1f}초 | {ci} | "
                     f"{m['better_days']}/{len(dates)} | {m['avg_wait_sec']:.1f}초 | {m['n_timeout_removed']:.1f} | "
                     f"{m['service_rate'] * 100:.2f}% | {m['est_revenue_won'] / 1e4:,.0f}만 |")
    return lines + [""]


def main():
    base = load("taxi55_7d_base", "*_patrol.json")
    d04 = load("taxi55_7d_d04_patrol")
    # 1단계
    t.say("1단계: 후보 5개 × 바쁜 평일 3일")
    screen = [("hungarian (지금, 기준)", compare(base, base, SCREEN_DATES)),
              ("hungarian_d04 (이미 돌림)", compare(d04, base, SCREEN_DATES))]
    for algo, desc in CANDIDATES:
        name = f"taxi55_sweep3_{algo}"
        run(algo, SCREEN_DATES, name)
        screen.append((f"{algo} — {desc}", compare(load(name), base, SCREEN_DATES)))
    # 2단계: 기준보다 좋은 상위 2개
    ranked = sorted([(m["diff_pen"], label) for label, m in screen[2:] if m["diff_pen"] < 0])[:2]
    t.say(f"2단계 후보: {[l for _, l in ranked] or '없음'}")
    full = [("hungarian (지금, 기준)", compare(base, base, t.TEST_DATES)),
            ("hungarian_d04", compare(d04, base, t.TEST_DATES))]
    for _, label in ranked:
        algo = label.split(" — ")[0]
        name = f"taxi55_sweep7_{algo}"
        run(algo, t.TEST_DATES, name)
        full.append((label, compare(load(name), base, t.TEST_DATES)))
    md = ["# 배차 거리 가중치 비교 (순찰, 택시 55대)", "",
          "- 짝짓기 비용 = 도로 이동시간(초) + 가중치 × 직선 거리(m). d = 벌점(+), m = 가산점(−), adaptive = 수급 비율로 자동 조절.",
          "- 기준 = 지금 쓰는 일반 hungarian(가중치 0). '대기(벌점 포함)'는 못 탄 손님을 600초로 쳐서 대기와 놓친 손님을 한 숫자로 본 값 — 낮을수록 좋음.",
          "- RL은 학습하지 않았고, 순찰 전략으로만 비교했다.", ""]
    md += table("1단계: 추려 보기 (바쁜 평일 3일)", screen, SCREEN_DATES)
    md += table("2단계: 7일 전체 확인" if ranked else "2단계: 기준보다 좋은 후보가 없어 7일 확인 생략 (참고로 기준·d04만 표시)",
                full, t.TEST_DATES)
    out = os.path.join(t.HERE, "결과_배차가중치.md")
    open(out, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))
    t.say(f"저장: {out}")


if __name__ == "__main__":
    main()
