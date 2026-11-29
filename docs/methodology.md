# SENTINEL AI — Academic Methodology

## 1. Leakage-Free Preprocessing
- Identifier columns (`Flow ID`, `Source IP`, `Destination IP`, `Timestamp`) are preserved in an auxiliary metadata frame for temporal progression analysis and simulation replay, but strictly excluded from the ML feature matrix $X$.
- Stratified train-test splitting (`80% / 20%`) occurs **before** constant-column removal, median imputation, scaling, and resampling.
- Hyperparameter selection and imbalance-handling comparisons are conducted on an internal `15%` stratified validation split carved solely from `X_train`.

## 2. Class Imbalance Handling
Network intrusion datasets exhibit severe skew between `BENIGN` traffic and minority exploits (`Web Attack`, `Infiltration`, `Bot`, `Heartbleed`). SENTINEL AI benchmarks five strategies on training splits only:
1. Original distribution (baseline)
2. Balanced `sample_weight` (`class_weight`)
3. Random Oversampling (with majority capping)
4. SMOTE (synthetic minority oversampling)
5. Random Undersampling

## 3. Model Selection Criterion
Raw accuracy is misleading under heavy class imbalance. Candidate classifiers (Random Forest, XGBoost, Decision Tree, Logistic Regression) are evaluated using **Macro F1**, **Weighted F1**, per-class precision/recall/F1, normalized confusion matrices, training time, and inference latency per 1,000 flows, selecting the top model by **Macro F1**.

## 4. Temporal Attack Progression Detection
Individual flow predictions are ordered chronologically and grouped within configurable sliding windows (`300s` default) by endpoint correlation keys (`source_ip -> destination_ip`, falling back gracefully when IPs or timestamps are absent). Rule-based behavioral transitions (e.g., `RECONNAISSANCE -> CREDENTIAL_ACCESS`, `RECONNAISSANCE -> EXPLOITATION`, `EXPLOITATION -> COMMAND_AND_CONTROL`) contribute to an evidence-based risk score and explicit supporting rationale.
