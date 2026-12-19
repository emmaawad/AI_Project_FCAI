import pandas as pd

RAW_PATH = "dataset.csv"
CLEAN_PATH = "dataset_clean.csv"

SELECTED_COLUMNS = [
    "instance_id",
    "instance_size",
    "num_jobs",
    "num_machines",
    "job_id",
    "operation_id",
    "operation_sequence",
    "processing_time",
    "machine_id",
    "job_dependencies",
]


def find_cycle_free(deps):
    state = {}

    def visit(job):
        if state.get(job) == 1:
            return False
        if state.get(job) == 2:
            return True
        state[job] = 1
        ok = all(visit(d) for d in deps.get(job, []))
        state[job] = 2
        return ok
    return all(visit(j) for j in deps)


def check_dependencies(df):
    for instance, rows in df.groupby("instance_id"):
        jobs = set(rows["job_id"])
        graph = {}
        for job, part in rows.groupby("job_id"):
            values = set(part["job_dependencies"])
            if len(values) != 1:
                raise ValueError(f"{instance} {job}: job_dependencies differ "
                                 "between its operations")
            deps = [d for d in values.pop().split(";") if d]
            for d in deps:
                if d not in jobs or d == job:
                    raise ValueError(f"{instance} {job}: bad dependency {d}")
            graph[job] = deps
        if not find_cycle_free(graph):
            raise ValueError(f"{instance}: job dependencies contain a cycle")


def check_clean(df):
    check_dependencies(df)
    missing = int(df.drop(columns=["job_dependencies"]).isnull().sum().sum())
    if missing:
        raise ValueError(f"{missing} missing values in the selected columns")

    if df.duplicated(["instance_id", "job_id", "operation_id"]).any():
        raise ValueError("Same operation appears twice in one instance")

    if not pd.api.types.is_integer_dtype(df["processing_time"]):
        raise ValueError("processing_time must be an integer column")
    if (df["processing_time"] < 1).any():
        raise ValueError("processing_time must be at least 1")

    for (instance, job), operations in df.groupby(["instance_id", "job_id"]):
        expected = list(range(1, len(operations) + 1))
        if sorted(operations["operation_sequence"]) != expected:
            raise ValueError(f"{instance} {job}: operation_sequence is not 1..n")

    for instance, rows in df.groupby("instance_id"):
        if rows["job_id"].nunique() != rows["num_jobs"].iloc[0]:
            raise ValueError(f"{instance}: num_jobs does not match the rows")
        if rows["num_machines"].nunique() != 1:
            raise ValueError(f"{instance}: num_machines is not constant")
        machine_numbers = rows["machine_id"].str[1:].astype(int)
        if machine_numbers.min() < 1 or machine_numbers.max() > rows["num_machines"].iloc[0]:
            raise ValueError(f"{instance}: machine_id outside 1..num_machines")


def preprocess(raw_path=RAW_PATH, clean_path=CLEAN_PATH):
    df = pd.read_csv(raw_path)
    print(f"Loaded {raw_path}: {df.shape[0]} rows, {df.shape[1]} columns")

    rows_before = len(df)
    df = df.drop_duplicates()
    print(f"Duplicate rows removed: {rows_before - len(df)}")

    absent = [c for c in SELECTED_COLUMNS if c not in df.columns]
    if absent:
        raise KeyError(f"Columns missing from {raw_path}: {absent}")
    keep = SELECTED_COLUMNS
    dropped = [c for c in df.columns if c not in keep]
    print(f"Columns kept: {len(keep)}, dropped: {len(dropped)}")
    print("Dropped:", dropped)
    df = df[keep]
    df = df.assign(job_dependencies=df["job_dependencies"].fillna("")
                   .astype(str))

    check_clean(df)
    print("All checks passed")

    df = df.assign(job_number=df["job_id"].str[1:].astype(int))
    df = df.sort_values(["instance_id", "job_number", "operation_sequence"])
    df = df.drop(columns="job_number").reset_index(drop=True)

    df.to_csv(clean_path, index=False)
    print(f"Saved {clean_path}: {df.shape[0]} rows, "
          f"{df['instance_id'].nunique()} instances")
    return df


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=RAW_PATH)
    ap.add_argument("--clean", default=CLEAN_PATH)
    args = ap.parse_args()
    preprocess(args.raw, args.clean)
