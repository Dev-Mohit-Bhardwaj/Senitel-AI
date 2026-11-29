# SENTINEL AI — Dataset Guide

## Primary Dataset: CICIDS2017
- **Official Source:** https://www.unb.ca/cic/datasets/ids-2017.html
- **Recommended Archive:** `TrafficLabelling` (`CICIDS2017.zip`) — 8 daily CSV files containing 78 flow features plus `Flow ID`, `Source IP`, `Source Port`, `Destination IP`, `Destination Port`, `Protocol`, `Timestamp`, and `Label`.
- **Alternative Archive:** `MachineLearningCVE` (`CICIDS2017 (2).zip`) — 79 columns (features + `Label`, without IP/timestamp metadata).
- **Encoding Notes:** `Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv` uses `cp1252` characters in Web Attack labels and trailing blank rows; SENTINEL AI's `read_csv_robust` and `normalize_attack_label` handle both automatically.

## Secondary & Cross-Dataset Evaluation Sources
- **CSE-CIC-IDS2018:** https://www.unb.ca/cic/datasets/ids-2018.html (Uses abbreviated column names such as `Dst Port` and `Tot Fwd Pkts`; inspect compatibility via `/api/datasets/compatibility` rather than blindly merging.)
- **UNSW-NB15:** https://research.unsw.edu.au/projects/unsw-nb15-dataset (45 features with categorical `proto`, `service`, `state`; evaluated separately.)
- **CTU-13:** https://www.stratosphereips.org/datasets-ctu13 (Optional botnet temporal analysis.)
- **CICIoT2023:** https://www.unb.ca/cic/datasets/iotdataset-2023.html (Optional IoT extension.)
