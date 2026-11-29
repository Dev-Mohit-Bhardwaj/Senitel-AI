# SENTINEL AI — Model Evaluation Report (CICIDS2017)

All metrics below were measured directly on the held-out `20%` stratified test split (`32,134` flows) from the authentic `CICIDS2017` `TrafficLabelling` dataset (`2,830,743` total raw records across 8 CSV files; `160,666` stratified flows sampled for laptop training; `128,532` train / `32,134` test split performed prior to fitting or resampling).

## 1. Model Comparison (Test Split, 15 Classes)

| Model | Macro F1 | Weighted F1 | Accuracy | Macro Precision | Macro Recall | Train Time (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **XGBoost (Selected)** | **0.9586** | **0.9984** | **0.9984** | **0.9480** | **0.9758** | **4.889** |
| Random Forest | 0.9324 | 0.9974 | 0.9973 | 0.9127 | 0.9585 | 0.905 |
| Decision Tree | 0.9007 | 0.9953 | 0.9951 | — | — | 0.601 |
| Logistic Regression | 0.6461 | 0.9559 | 0.9500 | — | — | 2.987 |

- **Selection Criterion:** Macro F1 (prioritizing minority attack detection over majority-dominated accuracy).
- **Selected Model Hyperparameters (XGBoost):** `n_estimators=180`, `max_depth=8`, `learning_rate=0.08`, `inference_latency=2.092 ms / 1,000 flows`.

## 2. Per-Class F1-Score Summary (XGBoost Champion)

| Attack Category | Precision | Recall | F1-Score | Support |
| --- | ---: | ---: | ---: | ---: |
| BENIGN | 0.9998 | 0.9987 | 0.9993 | 25,687 |
| Bot | 0.8000 | 1.0000 | 0.8889 | 60 |
| DDoS | 0.9993 | 1.0000 | 0.9997 | 1,447 |
| DoS GoldenEye | 0.9915 | 1.0000 | 0.9957 | 116 |
| DoS Hulk | 0.9958 | 0.9996 | 0.9977 | 2,611 |
| DoS Slowhttptest | 1.0000 | 1.0000 | 1.0000 | 62 |
| DoS slowloris | 1.0000 | 1.0000 | 1.0000 | 65 |
| FTP-Patator | 1.0000 | 1.0000 | 1.0000 | 90 |
| Heartbleed | 0.6667 | 1.0000 | 0.8000 | 2 |
| Infiltration | 1.0000 | 0.8571 | 0.9231 | 7 |
| PortScan | 0.9978 | 0.9989 | 0.9983 | 1,796 |
| SSH-Patator | 1.0000 | 1.0000 | 1.0000 | 67 |
| Web Attack - Brute Force | 0.8966 | 0.8667 | 0.8814 | 60 |
| Web Attack - Sql Injection | 1.0000 | 1.0000 | 1.0000 | 4 |
| Web Attack - XSS | 0.8730 | 0.9167 | 0.8943 | 60 |

## 3. Imbalance Handling Benchmark (Internal Training Validation Split)

| Strategy | Train Rows (Before → After) | Imbalance Ratio (Before → After) | Val Macro F1 | Val Weighted F1 | Time (s) |
| --- | --- | --- | ---: | ---: | ---: |
| `class_weight` | 109,252 → 109,252 | 10916.38:1 → 10916.38:1 | **0.9174** | 0.9968 | 1.810 |
| `original` | 109,252 → 109,252 | 10916.38:1 → 10916.38:1 | 0.8937 | 0.9969 | 2.316 |
| `random_oversample` | 109,252 → 40,401 | 10916.38:1 → 30.0:1 | 0.8821 | 0.9965 | 0.403 |
| `smote` | 109,252 → 40,401 | 10916.38:1 → 30.0:1 | 0.8802 | 0.9969 | 0.427 |
| `random_undersample` | 109,252 → 4,020 | 10916.38:1 → 62.5:1 | 0.7783 | 0.9823 | 0.140 |

## 4. Top Influential Flow Features (XGBoost)
1. `Subflow Bwd Bytes` (0.11224)
2. `Bwd Packet Length Min` (0.08962)
3. `act_data_pkt_fwd` (0.07347)
4. `Bwd Packet Length Max` (0.04499)
5. `PSH Flag Count` (0.04411)
