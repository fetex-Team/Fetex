"""헝가리안 거리 가중치 −0.10 ~ +0.20 전체(23개) — 순찰, 택시 55대, 실제 도로, 바쁜 평일 3일 (학습 없음).

이미 돌린 것(taxi55_7d_base의 0, taxi55_sweep3_*, taxi55_7d_d04_patrol)은 그대로 쓰고 나머지만 돌린다.
가중치 2개를 동시에 돌린다 (각 3일 병렬 → 시뮬레이션 6개 동시).
결과: taxi55_experiment/결과_가중치전체_3일.md

실행: python taxi55_experiment/weight_sweep_all.py
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import taxi55 as t
from dispatch_sweep import SCREEN_DATES, compare, load
from forecast_d04 import notify

WEIGHTS = [-(i / 100) for i in range(10, 0, -1)] + [0.0] + [i / 100 for i in range(1, 11)] + [0.15, 0.20]


def algo_of(w):
    if w == 0:
        return "hungarian"
    return f"hungarian_{'d' if w > 0 else 'm'}{round(abs(w) * 100):02d}"


def existing(algo):
    """이미 있는 결과 폴더와 파일 패턴."""
    if algo == "hungarian":
        return "taxi55_7d_base", "*_patrol.json"
    if algo == "hungarian_d04":
        return "taxi55_7d_d04_patrol", "*.json"
    if os.path.isdir(os.path.join(t.ROOT, "results", "repeat", f"taxi55_sweep3_{algo}", "runs")):
        return f"taxi55_sweep3_{algo}", "*.json"
    return None


def run(algo):
    name = f"taxi55_sweep3_{algo}"
    cmd = [t.PY, os.path.join(t.ROOT, "module4_dispatch", "experiments", "repeat_experiments.py"),
           "--dates", *SCREEN_DATES, "--strategies", "patrol", "--name", name, "--jobs", "3",
           "--set", f"taxi_dispatch_algorithm={algo}"]
    t.say(f"{algo} 시작")
    rc = subprocess.call(cmd, cwd=t.ROOT, env=t.run_env("default"),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t.say(f"{algo} 끝 (종료 코드 {rc})")
    return algo, rc


def main():
    todo = [algo_of(w) for w in WEIGHTS if existing(algo_of(w)) is None]
    t.say(f"새로 돌릴 가중치 {len(todo)}개: {todo}")
    with ThreadPoolExecutor(max_workers=2) as ex:
        failed = [a for a, rc in ex.map(run, todo) if rc != 0]

    base = load(*existing("hungarian"))
    rows = []
    for w in WEIGHTS:
        algo = algo_of(w)
        src = existing(algo)
        if src is None:
            continue
        data = load(*src)
        if not all(d in data for d in SCREEN_DATES):
            continue
        rows.append((w, algo, compare(data, base, SCREEN_DATES)))

    best = min(rows, key=lambda r: r[2]["true_avg_wait_sec_with_penalty"])
    md = ["# 헝가리안 거리 가중치 전체 비교 (−0.10 ~ +0.20, 순찰, 택시 55대, 실제 도로)", "",
          f"- 날짜: 바쁜 평일 3일 ({', '.join(SCREEN_DATES)}). 학습 없음.",
          "- 비용 = 도로 이동시간(초) + 가중치 × 직선 거리(m). 음수 = 먼 손님 가산점, 양수 = 먼 택시 벌점.",
          "- '대기(벌점 포함)'는 못 탄 손님을 600초로 쳐서 대기와 놓친 손님을 한 숫자로 본 값 — 낮을수록 좋음. 기준 = 가중치 0.",
          f"- **가장 낮은 값: 가중치 {best[0]:+.2f} ({best[1]}), {best[2]['true_avg_wait_sec_with_penalty']:.1f}초 "
          f"(기준 대비 {best[2]['diff_pen']:+.1f}초)**", ""]
    if failed:
        md += [f"- 실패한 가중치: {failed}", ""]
    md += ["| 가중치 | 대기(벌점 포함) | 기준 대비 | 95% 신뢰구간 | 나았던 날 | 평균 대기 | 못 탄 손님/일 | 서비스율 |",
           "|---:|---:|---:|---|---:|---:|---:|---:|"]
    for w, algo, m in rows:
        ci = f"{m['ci'][0]:+.1f} ~ {m['ci'][1]:+.1f}" if "ci" in m else "—"
        mark = " ◀ 최저" if algo == best[1] else ""
        md.append(f"| {w:+.2f}{mark} | {m['true_avg_wait_sec_with_penalty']:.1f}초 | {m['diff_pen']:+.1f}초 | {ci} | "
                  f"{m['better_days']}/3 | {m['avg_wait_sec']:.1f}초 | {m['n_timeout_removed']:.0f} | "
                  f"{m['service_rate'] * 100:.2f}% |")
    out = os.path.join(t.HERE, "결과_가중치전체_3일.md")
    open(out, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))
    notify(f"가중치 23개 3일 실험 끝: 최저 {best[0]:+.2f} ({best[2]['diff_pen']:+.1f}초, 기준 대비)"
           + (f", 실패 {len(failed)}개" if failed else ""))
    t.say(f"저장: {out}")


if __name__ == "__main__":
    main()
