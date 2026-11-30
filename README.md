# FeTex — 강남역 택시 수요 예측 · 동적 배차 디지털 트윈

과제 12 「카카오모빌리티 택시 수요 예측 및 동적 배차」 (FeTex 6팀)

**문제:** 택시는 충분해 보여도 필요한 곳에 없다. 카카오모빌리티 탑승 성공률은 약 94%(2025 상반기), 앱 손님의 98.2%가 10분 안에 타지만(서울연구원 2024),
강남역은 호출의 46.7%가 한 칸에 몰린다. **빈 택시를 언제, 어디에 두어야 손님이 덜 기다릴까?**

SUMO로 만든 **강남역 1km² 디지털 트윈**에 **실측 택시 승차 통계(TIMS 2025)·서울시 2025 통계·실측 날씨로 보정한 호출**을 흘려 보내고,
H3 격자별 10~60분 앞 수요를 XGBoost로 예측해 빈 택시를 미리 보내는 전략(순찰 / 시간표 선배치 / 예측 재배치 / 강화학습 재배치)과
손님–택시 짝짓기(헝가리안, 도로 이동시간), 수급에 따른 동적 호출비를 **같은 손님 목록**에서 공정하게 비교한다.
결과는 웹 대시보드와 Unity(카카오 3D 에셋)에서 차선을 따라 재생한다.

**한눈에 보는 결론**
- 가장 확실한 개선은 **짝짓기 비용을 직선 거리 → 실제 도로 이동시간**으로 바꾼 것 (모든 전략 평균 대기 16~21초 단축. 빠른 도로 A/B에서 그리디·routeExtension보다 약 30초 빠름).
- 수요 예측은 데이터가 허락하는 한계 근처까지 왔다 (WAPE 26.3%, 잡음 한계 24.8%).
- 재배치 전략(순찰·예측·RL) 간 차이는 1~2초. RL은 순찰보다 15초 느리던 원인을 찾아 순찰 수준으로 고쳤다.
- 지역이 1km²로 좁아 **"어디에 두느냐"보다 "몇 대 있느냐"** 가 결과를 좌우한다 (택시 11대 차이 −21%p vs 전략 차이 0.3%p). 재배치 효과를 보려면 지역 확장이 다음 단계.

```
OSM 강남역 지도 ─ build_env ─▶ SUMO 도로망 + POI 구역 + H3(res 8) 칸
TIMS 500m 격자 + 서울 2025 통계 + 실측 날씨 ─ demand_model ─▶ 하루 호출 스케줄(시드 고정, 외생 수요)
            │                                  └─▶ 학습용 8주 호출 로그 ─ Module 2 ─▶ XGBoost 30분 예측
            ▼
measure_wait_time: SUMO 실행 · 헝가리안 배차 · 전략(patrol / prepositioned / forecast / rl_prepositioned) · 동적 호출비
            ▼
export_unity_replay ─▶ map.json + 전략별 재생 파일(v2, .json.gz) ─▶ Unity FetexReplayPlayer + ReplayMotion
```

## 과제 요구사항 대응
| 요구사항 | 구현 | 위치 |
|---|---|---|
| 디지털 트윈(실제 지역) | 강남역 OSM → SUMO, 회전·차선·신호, POI 구역 | `module1_simulation/`, `module1_simulation/real_map_fetch.py`, `module2_preprocessing/poi_extractor.py` |
| 수요 데이터 | **TIMS 2025 격자별 승차 실측 + 서울시 2025 시간대·강남구 월별 통계 + 실측 시간별 날씨, 카카오 T 몫 0.77**(가정값 모드도 유지) | `module1_simulation/demand_model.py`, `module1_simulation/weather_history.py`, `data/external/` |
| 공간 인덱싱 | H3 res 8(실측 500m 해상도와 일치) + Geohash | `module2_preprocessing/spatial_indexing.py` |
| 시계열 전처리·외부 데이터 | 10분 칸, lag/이동평균/지난주 동일 칸, 날씨·공휴일 병합, 누수 방지 | `module2_preprocessing/` |
| 수요 예측 | MultiOutput XGBoost(t+1~t+6, 시뮬레이션용 demand_v2) vs CNN-LSTM, 기준선 대비 평가 | `module3_prediction/train.py`, `notebooks/02_Model_Experiments.ipynb` |
| 동적 배차 | 헝가리안 매칭(비용 = 다익스트라 도로 이동시간) + 시간표 선배치/예측 재배치/RL 재배치 | `module4_dispatch/`, `module4_dispatch/network_cost.py`, `module4_dispatch/forecast_repositioner.py` |
| 수급 불균형 지표 · 인센티브 | 칸별 혼잡도 r = (대기 손님 + 5분 예측) ÷ (빈 택시 + 1), 동적 호출비 0~3,000원(기사 80%) — 아래 「전략과 동적 호출비」 | `module4_dispatch/surge_pricing.py` |
| 성능 비교 | 같은 손님 목록(수요 지문)에서 7일 반복 비교 + 통계 검정(신뢰구간·부호 검정), 결과 재현성 보장 | `module4_dispatch/experiments/repeat_experiments.py`, `module4_dispatch/experiments/check_determinism.py`, `module1_simulation/unity/export_unity_replay.py` |
| 시각화 | Unity 3D 재생(차선 경로 보간), 결과 대시보드 | Unity 브랜치 `KJS-UNITY`, `dashboard/` |

## 빠른 시작 (Windows PowerShell 기준)
```powershell
python -m venv venv
venv\Scripts\activate
$env:PYTHONUTF8="1"; chcp 65001; [Console]::OutputEncoding=[System.Text.Encoding]::UTF8   # 한글 출력 깨짐 방지
pip install -r requirements.txt          # eclipse-sumo 포함 (SUMO 별도 설치 불필요)

python config_gui.py                     # 1) 설정 화면에서 값 고르고 [▶ 플레이]·학습·A/B 실행
python main.py play                      #    또는 터미널에서: 지도 생성 → SUMO GUI로 보기
python measure_wait_time.py              # 3) 화면 없이 한 번 측정 (대기시간·서비스율·추정 매출)
```

### 주요 명령
| 목적 | 명령 |
|---|---|
| 지도 생성 + SUMO GUI 시뮬레이션 | `python main.py play` (`--config 설정.json`, 기존 지도로 바로: `--no-build`) |
| 학습 전체(지도 → 로그 → 수요예측 → v2 변환 → RL) | `python main.py train` |
| A/B 비교 · Unity 재생 · 로그 리포트 | `python main.py compare '<조합 JSON>'` · `python main.py unity --stride 5` · `python main.py analyze --logs <CSV...>` |
| 전략 3개 공정 비교 + Unity 재생 파일 | `python module1_simulation/unity/export_unity_replay.py --stride 5 --unity-dir <Unity>/Assets/StreamingAssets` |
| 택시 대수 산정 | `python module4_dispatch/experiments/fleet_sizing.py --taxis 50 70 --strategy prepositioned` · 공공 통계로 추정: `python module4_dispatch/experiments/estimate_taxi_supply.py` |
| 결과 대시보드(결과 비교·조건 바꿔 실행·Unity 재생 파일) | `python main.py dashboard` ([`docs/DASHBOARD.md`](docs/DASHBOARD.md)) |
| 실측 날씨 받기(네트워크 필요) | `python data/loaders/fetch_weather_history.py 2026-07-01 2026-10-27` |
| 학습용 8주 호출 생성(SUMO 불필요, 약 10초) | `python data/loaders/generate_demand_logs.py` |
| 수요 예측 학습(demand_v2 + CNN-LSTM 비교) | `python module3_prediction/train.py --logs "data/real_demand_logs/demand_log_*.csv"` → `saved_models/demand_v2.joblib`(시뮬레이션용), `results/module3/<freq>/`(지표·그래프). 5분 단위: `--freq 5min`, 비교표: `python module3_prediction/evaluate.py --compare-freq 5min 10min` |
| RL용 카테고리 예측 | `python module3_prediction/train_category_demand.py --logs "data/real_demand_logs/demand_log_*.csv"` |
| RL 재배치 정책 학습(약 3시간) | `python module4_dispatch/rl_train.py` |
| 7일 x 3전략 반복 실험 + 통계 | `python module4_dispatch/experiments/repeat_experiments.py --jobs 2` (`--scenario full_demand` / `network_dispatch` / `network_dispatch_full` / `external_away`) |
| 결과 재현성 검사 | `python module4_dispatch/experiments/check_determinism.py --hours 1` |
| 차량 궤적 검사 | `python module1_simulation/unity/verify_replay_motion.py --map results/unity_replay/map.json --replay results/unity_replay/patrol.json.gz` |
| 노트북 재생성(실행 결과 포함) | `python notebooks/build_notebooks.py` |
| 테스트 | `python tests/test_demand_model.py` · `python tests/test_weather_history.py` · `python tests/test_network_cost.py` · `python tests/test_replay_motion.py` · `python tests/test_module2.py` · `python module1_simulation/checks/verify_region_fallback.py` |

## 설정 GUI와 프리셋
- `python config_gui.py` — **기본** 탭(프리셋 버튼 + 자주 쓰는 값)과 **세부 설정** 탭(섹션별 전체 설정, 항목에 마우스를 올리면 설명).
- 실행 버튼(플레이·학습·A/B·Unity)은 지금 화면 값을 `results/run_configs/<종류>_<시각>.json`에 저장하고 `python main.py <명령> --config <그 파일>`을 새 콘솔 창에서 실행한다. `config.json`은 그대로.
  진행 단계는 GUI 아래 상태 줄에, 자세한 로그는 콘솔 창에 나오고, 학습이 끝나면 완료 팝업이 뜬다 (`results/run_status/`의 진행 기록을 GUI가 1초마다 읽음).
- **[적용하기]** 를 눌러야 내 설정 `config.json`이 바뀐다 (개인 파일, git 제외).
- 세부 설정의 **현재 화면을 프리셋으로 저장** → `presets/user/`(개인 프리셋, 지금은 git에 올림)에 저장되고 기본 탭 버튼(★)에 나타난다.
- 팀 기본값을 바꾸려면 `presets/default/기본.json`을 고쳐 커밋한다.
- 팀 프리셋 **「근거기반_현실화」**(`presets/default/근거기반_현실화.json`): 도로 현실화(중앙버스차로 버스 전용·안전속도 5030·경찰청 신호 계획·TOPIS 속도 배율) +
  칸 안 승차 위치 생활인구(250m)·영역 안 하차 5.4%(택시 기종점 실측)·택시 61대·대기 한도 600초. 기본 탭 프리셋 버튼으로 고르거나
  `python main.py play --config presets/default/근거기반_현실화.json`. 근거는 `docs/design/07_road_realism.md`·`08_evidence_register.md`.

## 주요 설정
| 키 | 기본 | 의미 |
|---|---|---|
| `demand_source` | `real` | `real` = TIMS 실측 보정 외생 수요 / `synthetic` = 예전 카테고리 가정 모델 |
| `real_demand_scale` | 0.77 | 영역 실측 호출량 중 카카오 T 몫 (앱 호출 80% × 카카오 점유율 96%) |
| `use_historical_weather` | true | 그날의 실측 시간별 강수로 호출량 조정 (1mm당 +1.99%) |
| `taxi_external_away` | false | true면 밖으로 나간 택시가 늦게 돌아오는 민감도 시나리오 |
| `real_internal_trip_km` | 1.0 | 이보다 짧은 운행만 영역 안 하차(나머지는 경계 도로로 나감) |
| `h3_resolution` | 8 | 예측·재배치 격자 (근거: `docs/real_data_calibration.md` 4절) |
| `dispatch_cost` | `network` | 헝가리안 비용: 도로망 최단 이동시간(다익스트라) / `euclidean` = 예전 직선 거리 |
| `num_taxis` | 50 | 택시 대수 (「근거기반_현실화」는 61대 — 국토부 통행량·영업통계로 추정, `module4_dispatch/experiments/estimate_taxi_supply.py`) |
| `passenger_wait_timeout` | 500 | 손님이 기다리는 최대 시간(초). 「근거기반_현실화」는 600초 |
| `taxi_strategy` | `prepositioned` | `patrol` / `prepositioned` / `rl_prepositioned` |
| `taxi_dispatch_algorithm` | `hungarian` | 현재 호출 매칭 방식 (`hungarian_d04` 등 거리 가중치는 현실화 도로에서 효과 없음 — 결과 요약 참고) |
| `rl_idle_roam` | true | RL이 옮기지 않은 빈 택시를 순찰처럼 돌아다니게 함 |
| `sim_date`, `run_date_mode` | 2026-09-07, `alternate` | 비교 실험은 `sim_date`로 날짜 고정 |

## 전략과 동적 호출비
모든 전략이 같은 헝가리안 짝짓기를 쓰고, 다른 것은 "빈 택시를 어디에 두느냐"뿐이다.

| 전략 (`taxi_strategy`) | 빈 택시를 어떻게 두나 |
|---|---|
| `patrol` 순찰 | 지역 전체의 아무 도로나 골라 계속 돌아다님 |
| `prepositioned` 시간표 선배치 | 장소 종류별 피크 시간표로 고른 수요 구역에 70%(`taxi_primary_prob`), 나머지 30%는 다음 순위 구역 |
| `forecast` 예측 재배치 | 5분마다 칸별 다음 30분 수요를 예측 → 빈 택시를 예측 수요의 **2/3 제곱 비율**로 나눔(한쪽에 몰려 다른 칸이 비는 것 방지) → 3분 안에 갈 수 있는 칸만, 한 번에 빈 택시의 30%까지 이동. 빈 택시가 전체의 30% 미만이면 멈춤(`forecast_min_idle_ratio`) |
| `rl_prepositioned` RL 재배치 | PPO가 1분마다 장소 종류 6가지에 빈 택시를 나눔(관측 19개). 옮기지 않은 빈 택시는 순찰처럼 돌아다님(`rl_idle_roam`) |

**수급 불균형 지표와 동적 호출비** (`module4_dispatch/surge_pricing.py`, H3 칸마다 5분마다)
- 혼잡도 **r = D ÷ (S + 1)** — D = 기다리는 손님 + 다음 5분 예측 호출(Module 3), S = 빈 택시(그 칸으로 오는 중 포함). +1은 0으로 나누기와 작은 칸의 값 튐 방지.
- 호출비 = 1,000원 × (r − 1), 500원 단위로 내림, **0 ~ 3,000원**(과도한 요금 방지). 미터 요금(규제 요금)은 그대로, 카카오 T 블루처럼 호출비만 얹는다. 기사 80% · 플랫폼 20%, 탑승한 손님만 낸다.
- 예: 강남역 사거리 손님 6 · 빈 택시 2 → r = 6 ÷ 3 = 2.0 → 1,000원 / 뒷골목 손님 1 · 빈 택시 3 → r = 0.25 → 0원.
- 결과 지표: 불균형 비율(r > 1인 칸·5분의 비율), 평균 호출비, 호출비 낸 손님 비율, 빈 택시 비율 (택시 55대 결과는 아래).

## 결과 요약

### 팀 기본 설정 (7일 반복, 9~23시, 택시 50대 — 날짜마다 전략들이 같은 손님 목록)
| 전략 | 평균 대기 (카카오 몫)<br>직선 거리 → **도로 이동시간** | 타임아웃/일 (손님 100%)<br>직선 거리 → **도로 이동시간** |
|---|---|---|
| **patrol** | 80.6초 → **60.1초** | 306 → **266명** |
| prepositioned | 86.5초 → 69.6초 | 306 → 315명 |
| rl_prepositioned | 91.2초 → 75.5초 | 316 → 330명 |
| **forecast** (예측 재배치) | — → **59.4초** | — → 294명 |

- 헝가리안 매칭 비용을 직선 거리 → 다익스트라 도로 이동시간으로 바꿔 세 전략 모두 평균 대기 10~20초 단축 (`"dispatch_cost": "network"`, 기본값)
- 가장 좋은 조합: **순찰 + 헝가리안(도로 이동시간)**. 미리 옮겨 두는 전략(선배치·RL)은 7일 모두 평균 대기가 더 길다
- 수요 예측(H3 res 8, 10분 칸, 2026-11-12 재학습) 시험 WAPE **26.3%**·30분 합계 16.3% — 포아송 잡음 하한 24.8%, 나이브 36.2%, 같은 시각 평균 26.0%(학습 모델과 같은 수준)
- Unity 재생 회전 구간 도로 이탈 **56.0% → 0.6%**, 재생 파일 48MB → 8MB(gzip)

### 「근거기반_현실화」 프리셋 (ldk 실행, 7일, 택시 61대, 같은 손님 목록)
**결론: 배차 방법 간 차이는 없고(0.3%p 안), 결과는 택시 수가 좌우한다.** 전체 표는 [`docs/RESULTS_SUMMARY.md`](docs/RESULTS_SUMMARY.md).

| 전략 | 서비스율 | 평균 대기 |
|---|---:|---:|
| 순찰 `patrol` | 95.7% | 153초 |
| 예측 재배치 `forecast` | 95.8% | 154초 |
| 시간표 선배치 `prepositioned` | 95.5% | 166초 |
| RL `rl_prepositioned` | 95.7% | 180초 |

- 도로 속도 실측 대비 2.1배 → 0.93배 (버스차로·5030·경찰청 신호·TOPIS 정체). 같은 도로에 택시 50대면 순찰 79.7%
- 현실성 교차 확인: 순찰 탑승 성공률 95.7% vs 카카오모빌리티 발표 약 94%, 배차 이동시간은 한국교통연구원 택시 기종점 통행시간의 0.81배
- 근거 없던 값 교체: 손님 위치(생활인구 250m), 택시 61대, 포기 시간 600초, 구역 안 하차 5.4%. 설정 42개 근거 대장
- 민감도: 택시 61→50대 −21%p, 나간 택시 늦게 복귀 −22%p, 손님 쪽 가정 ±2.3%p
- RL·예측 재배치 수치는 ldk의 예전 모델 결과다. 수요 예측은 11-06에 다시 학습했다. RL은 아래 택시 55대 실험에서 다시 학습했다.

### 택시 55대 실험 (현실화 도로, 학습에 안 쓴 7일, 같은 손님 목록)
조건: 「근거기반_현실화」 도로(버스차로·5030·실제 신호·TOPIS 속도) + 택시 55대 + 포기 600초. 택시가 "조금 부족한" 상태라 전략 차이가 가장 잘 드러나는 구간이다.
실험 스크립트와 전체 표는 [`taxi55_experiment/`](taxi55_experiment/README.md).

**① 재배치 전략과 RL 수정**

| 전략 | 평균 대기 | 순찰 대비 |
|---|---:|---|
| 순찰 `patrol` | 191.4초 | 기준 |
| 예측 재배치 `forecast` | 190.3초 | −1.1초 (95% CI −2.3 ~ +0.2, 같은 수준) |
| RL (돌아다니기 + 재학습) | 192.1초 | +0.8초 (95% CI −1.8 ~ +3.3, 같은 수준) |
| 시간표 선배치 `prepositioned` | 198.4초 | +7.1초 (95% CI +0.2 ~ +13.9) |
| RL (수정 전, 3종) | 206.6 ~ 212.2초 | +15 ~ +21초 |

- RL이 순찰보다 느렸던 원인: RL이 옮기지 않은 빈 택시가 그 자리에 멈춰 있어, 손님 많은 곳이 아닌 엉뚱한 곳에 빈 택시가 남았다(호출 많은 10칸의 빈 택시 비율 순찰 16% → RL 9%).
- 수정: 옮기지 않은 빈 택시는 순찰처럼 돌아다니게 함(`rl_idle_roam`, 기본 켜짐) + 재학습 → 순찰 수준.
- 수급 불균형 비율(r > 1인 칸·5분)은 예측 재배치 48.4%로 가장 낮고(순찰 48.9%), 수정 전 RL은 51.6%.

**② 헝가리안 거리 가중치 (`hungarian_dNN` / `mNN`)**

비용 = 도로 이동시간 + 가중치 × 직선 거리. 현실화 전 빠른 도로에서는 `d04`(0.04)가 9개 실험 모두 대기를 줄였지만, 현실화 도로에서는 효과가 없었다.

| 실험 (순찰, d04 − 기본 헝가리안) | 대기 | 못 탄 손님/일 |
|---|---:|---:|
| 평소 손님, 7일 | 같음 (−0.6초) | +32명 |
| forecast와 함께, 7일 | 같음 (+0.5초) | +32명 |
| 손님 1.5배, 바쁜 평일 4일 | +2.5초 (벌점 포함, 4일 모두 나쁨) | +59명 |

- 가중치 −0.10 ~ +0.20 **23개 전부**(바쁜 평일 3일): 0 근처(−0.04 ~ +0.03)가 평평하게 가장 좋고, +0.04부터 클수록 못 탄 손님이 늘어남(0: 630명 → 0.20: 805명/일).
- 0 근처 후보 7일 확인: −0.03 · −0.01 · 0 · +0.02 모두 1초 안(통계적으로 같음), +0.04만 못 탄 손님 +32명/일.
- 결론: **현실화 도로에서는 기본 헝가리안(가중치 0)을 유지**한다. 도로가 느려지면 먼 택시에 벌점을 줄 때 멀리 있는 손님이 밀려 포기하기 때문으로 본다.

자세한 수치·한계는 [`REPORT.md`](REPORT.md).

## 문서
- [`docs/RESULTS_SUMMARY.md`](docs/RESULTS_SUMMARY.md) — 결과 요약표 (항목·결과·근거·원자료)
- [`docs/DASHBOARD.md`](docs/DASHBOARD.md) — 대시보드: `python main.py dashboard` (결과 비교·조건 바꿔 실행·Unity 재생 파일)
- [`REPORT.md`](REPORT.md) — 통합 보고서
- [`docs/design/`](docs/design/README.md) — 설계 결정 기록 (무엇을 왜 바꿨는지, 근거 수치. 07 도로 현실화·08 근거 대장 포함)
- [`docs/real_data_calibration.md`](docs/real_data_calibration.md) — 실측 수요 보정 방법·검증
- [`docs/replay_motion.md`](docs/replay_motion.md) — Unity 차량 회전 궤적 문제와 수정
- [`docs/module1_map_verification.md`](docs/module1_map_verification.md) — 지도·외부데이터 검증 (1번)
- [`docs/weather_coefficient.md`](docs/weather_coefficient.md) — 날씨-수요 실측 계수
- [`docs/pipeline_flow.md`](docs/pipeline_flow.md) — 실행 흐름
- [`data/external/README.md`](data/external/README.md) — 외부 데이터 출처
- [`docs/setup.md`](docs/setup.md) — 설치 안내

## 폴더 구조
과제 결과물 구조(data · module1~4 · notebooks · docs)를 그대로 따르고, 모듈 안의 하위 폴더는 그 모듈의 보조 도구다.
```
README.md · REPORT.md       실행 가이드 · 통합 분석 보고서
main.py                     실행 진입점 (play / train / compare / unity / analyze / dashboard — 실행 순서는 여기)
config_gui.py               설정 GUI (값 편집·프리셋·저장, 실행은 main.py에 맡기고 진행 상황만 표시)
config_loader.py · config_schema.py   설정 로더(기본값 = presets/default/기본.json) · GUI 항목 정의
measure_wait_time.py        공용 시뮬레이션 실행·측정 루프 (여러 도구가 import)

data/                       ① 데이터 + 데이터 로드 스크립트
  loaders/                    generate_demand_logs(실측 통계 → 호출 로그), fetch_weather_history(Open-Meteo),
                              fetch_weather_asos·fetch_signal_plans·fetch_all_external(공공데이터포털),
                              extract_living_pop·extract_taxi_od·extract_topis_speed·topis_links·build_signal_plans(프리셋용 실측 추출)
  external/                   실측 데이터 (TIMS, 서울시 2025 통계, 실측 날씨, 생활인구 250m, 택시 통행량·기종점, TOPIS 속도, 신호 계획)
  real_demand_logs/           학습용 8주 호출 로그   sim_logs/ 시뮬레이션 로그   features/ 전처리 저장본(git 제외)
module1_simulation/         ② 디지털 트윈: build_env·run_simulation, 택시/승객 매니저, 수요 모델(demand_model), 지도·날씨·공휴일,
                              신호 계획(signal_plans)·TOPIS 속도 배율(speed_profile)
  unity/                      Unity 재생 파일 내보내기·궤적 복원·궤적 검사
  checks/                     지도 변환 경고·회전 금지·지역 좌표 폴백·날씨 출처 검증, TOPIS 속도 비교·보정, 기종점 통행시간 검증
module2_preprocessing/      ③ 전처리: H3 인덱싱, 시계열 피처(43개), 외부 데이터 병합, 전처리 저장본, POI, 학습 로그 선택
  eda/                        8주 EDA, H3 해상도 비교, POI 구역 지도, 피처 효과 비교(ablation) 코드 → 결과는 results/eda/
module3_prediction/         ④ 예측: 학습 train.py(XGBoost vs CNN-LSTM → demand_v2)·train_category_demand.py, 평가 evaluate.py,
                              실시간 예측 h3_predictor.py(H3 격자, forecast 재배치용)·category_predictor.py(장소 종류별, RL용)
module4_dispatch/           ⑤ 배차: 헝가리안·커스텀 배차, 예측 재배치(forecast), RL 선배치, 할증
  experiments/                A/B 비교(multi_factor_compare + 워커), 7일 반복 실험, 택시 대수 산정(fleet_sizing·estimate_taxi_supply), 재현성 검사
dashboard/                  결과 대시보드 (python main.py dashboard, docs/DASHBOARD.md)
notebooks/                  ⑥ EDA·모델 실험 노트북
docs/                       ⑦ 설계·검증 문서
tools/                      여러 모듈에 걸친 도구: 수요 로그 분석기, 런타임 검증, GUI 지역 검색 위젯
tests/                      단위·통합 테스트
presets/                    팀 프리셋(default/, 기본.json = 팀 기본값, 근거기반_현실화.json = 도로·수요 실측 근거 설정)·개인 프리셋(user/)   config.json 내 설정(git 제외)
saved_models/               demand_v2.joblib · cnn_lstm_demand.pt · category_demand_*.pkl (Module 3)
results/                    eda/(Module 2 EDA 그림·표), repeat/(반복 실험), unity_replay/, module3/, fleet_sizing/, motion_eval/, ab_results/, runtime_validation/
```

## 역할
FeTex 6팀 (최종 발표 기준)

| 이름 | 역할 | 한 일 |
|---|---|---|
| 김준성 | 통합 · 강화학습 | PPO 재배치(관측 19개, 보상 5항목)와 전체 통합, A/B 비교 실험, 거리 가중·적응형 헝가리안 실험 |
| 전우영 | 수요 예측 · 호출비 | XGBoost와 CNN-LSTM 비교로 기준 모델 정리(WAPE 26.3%, 잡음 한계 24.8%), 동적 호출비, jwy 브랜치 통합, 택시 55대 RL 원인 수정·배차 가중치 검증 |
| 윤세빈 | 전처리 · EDA | H3 해상도 8 선정, 미래 정보 누수 방지 규칙과 피처 파이프라인, EDA (부록 A) |
| 송신화 | 데이터 · 평가 · Unity | 데이터 생성과 모델 평가 테스트, Unity 디지털 트윈 시각화 |
| 이동규 | 데이터 검증 · forecast | 지도·외부 데이터 검증과 검증 도구, 실측 수요 보정, 도로 현실화·도로 이동시간 배차, 예측 재배치(forecast), 재생 궤적, 좌표 조회 캐시 개선 |
