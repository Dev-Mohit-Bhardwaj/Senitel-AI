"""Dataset acquisition, safe ZIP extraction, CSV discovery, and inspection utilities."""

from __future__ import annotations

import os
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


DATASET_CATALOG: Dict[str, Dict[str, Any]] = {
    "cicids2017": {
        "name": "CICIDS2017",
        "role": "Primary Supervised Training & Temporal Progression Dataset",
        "official_url": "https://www.unb.ca/cic/datasets/ids-2017.html",
        "expected_files": [
            "Monday-WorkingHours.pcap_ISCX.csv",
            "Tuesday-WorkingHours.pcap_ISCX.csv",
            "Wednesday-workingHours.pcap_ISCX.csv",
            "Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv",
            "Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv",
            "Friday-WorkingHours-Morning.pcap_ISCX.csv",
            "Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv",
            "Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv",
        ],
        "zip_candidates": ["CICIDS2017.zip", "CICIDS2017 (2).zip"],
        "notes": (
            "TrafficLabelling archive includes Flow ID, Source/Destination IPs, Ports, "
            "Protocol, and Timestamp alongside 78 flow features, enabling both supervised "
            "ML classification and temporal attack progression analysis."
        ),
        "manual_instructions": (
            "Download GeneratedLabelledFlows.zip (TrafficLabelling) or MachineLearningCSV.zip "
            "from https://www.unb.ca/cic/datasets/ids-2017.html and place the ZIP or CSV files "
            "under data/raw/cicids2017/ or Datasets/."
        ),
    },
    "cicids2018": {
        "name": "CSE-CIC-IDS2018",
        "role": "Secondary Cross-Dataset Evaluation Dataset",
        "official_url": "https://www.unb.ca/cic/datasets/ids-2018.html",
        "expected_files": [
            "02-14-2018.csv",
            "02-15-2018.csv",
            "02-16-2018.csv",
            "02-20-2018.csv",
            "02-21-2018.csv",
            "02-22-2018.csv",
            "02-23-2018.csv",
            "02-28-2018.csv",
            "03-01-2018.csv",
            "03-02-2018.csv",
        ],
        "zip_candidates": ["CICIDS2018.zip"],
        "notes": (
            "Uses abbreviated column names (e.g., Dst Port, Tot Fwd Pkts) and separate "
            "collection dates. Must undergo feature compatibility verification before "
            "cross-dataset evaluation; never merge blindly with CICIDS2017."
        ),
        "manual_instructions": (
            "Obtain the Processed Traffic Data for ML Algorithms CSVs from "
            "https://www.unb.ca/cic/datasets/ids-2018.html and place under data/raw/cicids2018/."
        ),
    },
    "unsw_nb15": {
        "name": "UNSW-NB15",
        "role": "Cross-Dataset Generalization Benchmark",
        "official_url": "https://research.unsw.edu.au/projects/unsw-nb15-dataset",
        "expected_files": [
            "UNSW_NB15_training-set.csv",
            "UNSW_NB15_testing-set.csv",
        ],
        "zip_candidates": ["UNSW-NB-15.zip"],
        "notes": (
            "Contains 45 features with categorical proto/service/state and attack_cat labels "
            "(Fuzzers, Analysis, Backdoors, DoS, Exploits, Generic, Reconnaissance, Shellcode, Worms). "
            "Incompatible feature schema with CICIDS2017; evaluated separately."
        ),
        "manual_instructions": (
            "Download UNSW-NB15 CSV files from https://research.unsw.edu.au/projects/unsw-nb15-dataset "
            "and place under data/raw/unsw_nb15/."
        ),
    },
    "ctu13": {
        "name": "CTU-13",
        "role": "Optional Botnet & Temporal Progression Complementary Dataset",
        "official_url": "https://www.stratosphereips.org/datasets-ctu13",
        "expected_files": [],
        "zip_candidates": ["CTU-13.zip"],
        "notes": "Botnet binetflow captures for complementary temporal botnet analysis.",
        "manual_instructions": (
            "Download labeled binetflow captures from https://www.stratosphereips.org/datasets-ctu13 "
            "if conducting botnet-specific experiments."
        ),
    },
    "ciciot2023": {
        "name": "CICIoT2023",
        "role": "Optional IoT Security Extension Dataset",
        "official_url": "https://www.unb.ca/cic/datasets/iotdataset-2023.html",
        "expected_files": [],
        "zip_candidates": ["CIC_IOT_DATASET_2023.zip"],
        "notes": "IoT attack topology dataset; kept separate from primary enterprise CICIDS2017 model.",
        "manual_instructions": (
            "Download CICIoT2023 CSV archive from https://www.unb.ca/cic/datasets/iotdataset-2023.html."
        ),
    },
}


def sanitize_zip_member_path(member_name: str, target_dir: Path) -> Optional[Path]:
    """Sanitize archive member path to prevent Zip Slip and Windows trailing-space bugs."""
    normalized = member_name.replace("\\", "/").strip("/")
    if not normalized:
        return None
    parts = []
    for part in normalized.split("/"):
        cleaned = part.strip()
        if not cleaned or cleaned == ".":
            continue
        if cleaned == ".." or ":" in cleaned:
            raise ValueError(f"Unsafe archive member path rejected: {member_name!r}")
        parts.append(cleaned)
    if not parts:
        return None
    dest = target_dir.joinpath(*parts).resolve()
    target_root = target_dir.resolve()
    if dest != target_root and target_root not in dest.parents:
        raise ValueError(f"Archive path escapes target directory: {member_name!r}")
    return dest


def safe_extract_zip(
    zip_path: Path,
    target_dir: Path,
    max_total_bytes: int = 8 * 1024 * 1024 * 1024,
    allowed_extensions: tuple[str, ...] = (".csv", ".txt", ".pdf", ".md"),
) -> List[Path]:
    """Safely extract files from a ZIP archive with traversal and size checks."""
    if not zip_path.exists():
        raise FileNotFoundError(f"ZIP archive not found: {zip_path}")

    target_dir.mkdir(parents=True, exist_ok=True)
    extracted: List[Path] = []
    total_size = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            total_size += info.file_size
            if total_size > max_total_bytes:
                raise ValueError(
                    f"Archive {zip_path.name} exceeds max extraction limit ({max_total_bytes} bytes)."
                )
            dest = sanitize_zip_member_path(info.filename, target_dir)
            if dest is None:
                continue
            if allowed_extensions and dest.suffix.lower() not in allowed_extensions:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists() and dest.stat().st_size == info.file_size:
                extracted.append(dest)
                continue
            with zf.open(info, "r") as src, open(dest, "wb") as out:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
            extracted.append(dest)

    return sorted(extracted)


def discover_csv_files(directory: Path) -> List[Path]:
    """Recursively discover CSV files under a directory."""
    if not directory.exists():
        return []
    return sorted(p for p in directory.rglob("*.csv") if p.is_file() and p.stat().st_size > 0)


def normalize_column_name(col: str) -> str:
    """Clean BOM markers, leading/trailing spaces, and repeated whitespace in CSV headers."""
    cleaned = col.replace("\ufeff", "").replace("ï»¿", "").strip()
    return re.sub(r"\s+", " ", cleaned)


def detect_label_column(columns: List[str]) -> Optional[str]:
    """Locate the target label column across supported intrusion datasets."""
    normalized = {normalize_column_name(c).lower(): normalize_column_name(c) for c in columns}
    for candidate in ("label", "attack_cat", "class", "target", "category"):
        if candidate in normalized:
            return normalized[candidate]
    return None


def read_csv_robust(
    csv_path: Path,
    nrows: Optional[int] = None,
    usecols: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Read a network-flow CSV safely handling encoding quirks and padded headers."""
    last_err: Optional[Exception] = None
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            df = pd.read_csv(
                csv_path,
                encoding=encoding,
                low_memory=False,
                nrows=nrows,
            )
            df.columns = [normalize_column_name(str(c)) for c in df.columns]
            if usecols is not None:
                available = [c for c in usecols if c in df.columns]
                df = df[available]
            return df
        except UnicodeDecodeError as exc:
            last_err = exc
            continue
    raise ValueError(f"Unable to decode {csv_path}: {last_err}")


def inspect_csv_dataset(
    csv_paths: List[Path],
    sample_rows_per_file: Optional[int] = None,
) -> Dict[str, Any]:
    """Inspect one or more CSV files and compute authentic data quality & label statistics."""
    if not csv_paths:
        raise ValueError("No CSV files provided for inspection.")

    total_rows = 0
    total_missing = 0
    total_inf = 0
    total_duplicates = 0
    label_counts: Dict[str, int] = {}
    file_summaries: List[Dict[str, Any]] = []
    column_sets: List[set[str]] = []
    primary_columns: List[str] = []
    label_col_name: Optional[str] = None
    total_size_bytes = 0

    for path in csv_paths:
        total_size_bytes += path.stat().st_size
        df = read_csv_robust(path, nrows=sample_rows_per_file)
        # Drop completely empty rows sometimes appended in CICIDS2017 Thursday files
        df = df.dropna(how="all")

        cols = list(df.columns)
        column_sets.append(set(cols))
        if not primary_columns:
            primary_columns = cols

        if label_col_name is None:
            label_col_name = detect_label_column(cols)

        # Drop repeated header rows embedded inside CSVs (e.g. CICIDS2018)
        if label_col_name and label_col_name in df.columns:
            df = df[df[label_col_name].astype(str).str.strip().str.lower() != label_col_name.lower()]

        rows = int(len(df))
        missing = int(df.isna().sum().sum())
        dups = int(df.duplicated().sum())

        numeric_df = df.select_dtypes(include=[np.number])
        inf_count = int(np.isinf(numeric_df.to_numpy(dtype=np.float64, copy=False)).sum()) if not numeric_df.empty else 0

        file_labels: Dict[str, int] = {}
        if label_col_name and label_col_name in df.columns:
            vc = df[label_col_name].astype(str).map(_clean_label_text).value_counts()
            for lbl, cnt in vc.items():
                file_labels[lbl] = int(cnt)
                label_counts[lbl] = label_counts.get(lbl, 0) + int(cnt)

        total_rows += rows
        total_missing += missing
        total_inf += inf_count
        total_duplicates += dups

        file_summaries.append(
            {
                "file": path.name,
                "path": str(path),
                "size_mb": round(path.stat().st_size / (1024 * 1024), 2),
                "rows": rows,
                "columns": len(cols),
                "missing_values": missing,
                "infinite_values": inf_count,
                "duplicate_rows": dups,
                "labels": file_labels,
            }
        )

    common_cols = set.intersection(*column_sets) if column_sets else set()
    all_cols = set.union(*column_sets) if column_sets else set()
    inconsistent_columns = sorted(all_cols - common_cols)

    return {
        "file_count": len(csv_paths),
        "total_size_mb": round(total_size_bytes / (1024 * 1024), 2),
        "total_rows": total_rows,
        "feature_count": len(primary_columns),
        "columns": primary_columns,
        "inconsistent_columns": inconsistent_columns,
        "label_column": label_col_name,
        "missing_values": total_missing,
        "infinite_values": total_inf,
        "duplicate_rows": total_duplicates,
        "class_distribution": dict(sorted(label_counts.items(), key=lambda kv: kv[1], reverse=True)),
        "files": file_summaries,
    }


def _clean_label_text(val: str) -> str:
    """Normalize corrupted cp1252/latin-1 characters in CICIDS2017 labels."""
    cleaned = val.replace("\x96", "-").replace("\ufffd", "-").replace("–", "-")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def load_dataset_dataframe(
    csv_paths: List[Path],
    max_rows_per_file: Optional[int] = None,
    stratified_sample_total: Optional[int] = None,
    random_state: int = 42,
) -> pd.DataFrame:
    """Load multiple authentic CSV files into a single validated DataFrame."""
    frames: List[pd.DataFrame] = []
    for path in csv_paths:
        df = read_csv_robust(path, nrows=max_rows_per_file)
        df = df.dropna(how="all")
        label_col = detect_label_column(list(df.columns))
        if label_col and label_col in df.columns:
            df = df[df[label_col].astype(str).str.strip().str.lower() != label_col.lower()]
            df[label_col] = df[label_col].astype(str).map(_clean_label_text)
        df["_source_file"] = path.name
        frames.append(df)

    if not frames:
        raise ValueError("No non-empty CSV files loaded.")

    combined = pd.concat(frames, ignore_index=True)

    if stratified_sample_total is not None and len(combined) > stratified_sample_total:
        label_col = detect_label_column(list(combined.columns))
        if label_col and label_col in combined.columns:
            # Preserve rare classes up to available count, sample majority classes proportionally
            rng = np.random.default_rng(random_state)
            sampled_indices: List[int] = []
            counts = combined[label_col].value_counts()
            min_keep = min(300, max(50, stratified_sample_total // max(1, len(counts) * 4)))
            remaining_budget = stratified_sample_total
            rare_classes = counts[counts <= min_keep].index.tolist()
            for cls in rare_classes:
                idx = combined.index[combined[label_col] == cls].to_numpy()
                sampled_indices.extend(idx.tolist())
                remaining_budget -= len(idx)

            other_classes = [c for c in counts.index if c not in rare_classes]
            if other_classes and remaining_budget > 0:
                other_total = int(counts[other_classes].sum())
                for cls in other_classes:
                    idx = combined.index[combined[label_col] == cls].to_numpy()
                    take = max(min_keep, int(round(remaining_budget * (len(idx) / other_total))))
                    take = min(take, len(idx))
                    chosen = rng.choice(idx, size=take, replace=False)
                    sampled_indices.extend(chosen.tolist())
            combined = combined.loc[sorted(set(sampled_indices))].reset_index(drop=True)
        else:
            combined = combined.sample(n=stratified_sample_total, random_state=random_state).reset_index(drop=True)

    return combined


def build_feature_compatibility_report(
    source_cols: List[str],
    target_cols: List[str],
    source_name: str,
    target_name: str,
) -> Dict[str, Any]:
    """Compare feature schemas between two datasets without blindly merging them."""
    src_norm = {normalize_column_name(c).lower(): normalize_column_name(c) for c in source_cols}
    tgt_norm = {normalize_column_name(c).lower(): normalize_column_name(c) for c in target_cols}

    exact_matches = sorted(src_norm[k] for k in set(src_norm) & set(tgt_norm))
    only_in_source = sorted(src_norm[k] for k in set(src_norm) - set(tgt_norm))
    only_in_target = sorted(tgt_norm[k] for k in set(tgt_norm) - set(src_norm))

    overlap_ratio = len(exact_matches) / max(1, len(set(src_norm) | set(tgt_norm)))
    compatible = overlap_ratio >= 0.85

    return {
        "source_dataset": source_name,
        "target_dataset": target_name,
        "source_feature_count": len(source_cols),
        "target_feature_count": len(target_cols),
        "exact_matching_features_count": len(exact_matches),
        "exact_matching_features": exact_matches,
        "only_in_source_count": len(only_in_source),
        "only_in_source_sample": only_in_source[:20],
        "only_in_target_count": len(only_in_target),
        "only_in_target_sample": only_in_target[:20],
        "jaccard_similarity": round(overlap_ratio, 4),
        "directly_compatible": compatible,
        "recommendation": (
            "Schemas match closely enough for aligned evaluation after verifying unit equivalence."
            if compatible
            else "Incompatible feature schemas: do NOT merge directly; evaluate via explicit feature mapping or separate models."
        ),
    }


def ensure_cicids2017_extracted(
    raw_dir: Path,
    source_zip_dir: Path,
    prefer_traffic_labelling: bool = True,
) -> Dict[str, Any]:
    """Locate existing CICIDS2017 CSVs or extract them safely from authentic user-supplied ZIPs."""
    existing_csvs = discover_csv_files(raw_dir)
    if existing_csvs:
        # Prefer TrafficLabelling folder if both exist
        tl_csvs = [p for p in existing_csvs if "trafficlabelling" in str(p).lower()]
        selected = tl_csvs if (prefer_traffic_labelling and tl_csvs) else existing_csvs
        return {
            "status": "ready",
            "source": "extracted",
            "csv_files": selected,
            "extracted_now": False,
        }

    candidates = (
        ["CICIDS2017.zip", "CICIDS2017 (2).zip"]
        if prefer_traffic_labelling
        else ["CICIDS2017 (2).zip", "CICIDS2017.zip"]
    )
    for zip_name in candidates:
        zpath = source_zip_dir / zip_name
        if zpath.exists():
            extracted = safe_extract_zip(zpath, raw_dir)
            csvs = [p for p in extracted if p.suffix.lower() == ".csv"]
            if csvs:
                return {
                    "status": "ready",
                    "source": str(zpath),
                    "csv_files": csvs,
                    "extracted_now": True,
                }

    return {
        "status": "missing",
        "source": None,
        "csv_files": [],
        "extracted_now": False,
        "instructions": DATASET_CATALOG["cicids2017"]["manual_instructions"],
    }
