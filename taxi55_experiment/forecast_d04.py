"""forecast 재배치 + d04 배차 조합 확인 — 택시 55대, 실제 도로, 7일 (학습 없음).

발표 결론 "forecast + d04"가 실제 도로 조건에서도 맞는지 본다. 기준 결과는 이미 있는 것을 같은 날짜로 비교:
  - results/repeat/taxi55_7d_base       : 순찰·forecast × 일반 hungarian
  - results/repeat/taxi55_7d_d04_patrol : 순찰 × d04
새로 돌리는 것: forecast × d04 → results/repeat/taxi55_7d_d04_forecast
결과: taxi55_experiment/결과_forecast_d04.md

실행: python taxi55_experiment/forecast_d04.py
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import taxi55 as t
from dispatch_sweep import compare, load, table

NAME = "taxi55_7d_d04_forecast"


def notify(msg):
    try:
        subprocess.run(["curl", "-s", "-m", "20", "-H", "Title: taxi55", "--data-binary", msg,
                        "https://ntfy.sh/fetex-taxi-021021"], check=False, capture_output=True)
    except Exception:
        pass


def main():
    cmd = [t.PY, os.path.join(t.ROOT, "module4_dispatch", "experiments", "repeat_experiments.py"),
           "--dates", *t.TEST_DATES, "--strategies", "forecast", "--name", NAME, "--jobs", "4",
           "--set", "taxi_dispatch_algorithm=hungarian_d04"]
    t.say("forecast × d04, 7일 시작")
    rc = subprocess.call(cmd, cwd=t.ROOT, env=t.run_env("default"))
    if rc != 0:
        notify(f"forecast+d04 7일 실패 (종료 코드 {rc})")
        raise SystemExit(rc)

    # load()는 날짜를 키로 쓰므로 전략별로 따로 읽는다
    patrol = load("taxi55_7d_base", "*_patrol.json")
    fc = load("taxi55_7d_base", "*_forecast.json")
    rows = [("순찰 × hungarian (기준)", compare(patrol, patrol, t.TEST_DATES)),
            ("forecast × hungarian", compare(fc, patrol, t.TEST_DATES)),
            ("순찰 × d04", compare(load("taxi55_7d_d04_patrol"), patrol, t.TEST_DATES)),
            ("forecast × d04 (새로 돌림)", compare(load(NAME), patrol, t.TEST_DATES))]
    md = ["# forecast + d04 조합 확인 (택시 55대, 실제 도로, 7일)", "",
          "- 기준 = 순찰 × 일반 hungarian. 모든 줄이 같은 날짜·같은 손님 목록.",
          "- '대기(벌점 포함)'는 못 탄 손님을 600초로 쳐서 대기와 놓친 손님을 한 숫자로 본 값 — 낮을수록 좋음.",
          "- 학습 없음. forecast는 지금 saved_models의 수요 예측 모델 사용.", ""]
    md += table("결과", rows, t.TEST_DATES)
    out = os.path.join(t.HERE, "결과_forecast_d04.md")
    open(out, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))
    m = rows[-1][1]
    notify(f"forecast+d04 7일 끝: 평균 대기 {m['avg_wait_sec']:.1f}초, 못 탄 손님 {m['n_timeout_removed']:.0f}명/일, "
           f"기준 대비(벌점 포함) {m['diff_pen']:+.1f}초")
    t.say(f"저장: {out}")


if __name__ == "__main__":
    main()
