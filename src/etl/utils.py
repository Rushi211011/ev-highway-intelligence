
import pandas as pd

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

PROCESSED_DIR = BASE_DIR / "data" / "processed"

LOG_DIR = BASE_DIR / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)


def clean_value(value):

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        return value.item()

    return value


def read_dataset(filename, required_columns):

    file_path = PROCESSED_DIR / filename

    if not file_path.exists():

        raise FileNotFoundError(
            f"Dataset not found: {filename}"
        )

    df = pd.read_csv(file_path)

    missing_columns = [

        column

        for column in required_columns

        if column not in df.columns
    ]

    if missing_columns:

        raise ValueError(
            f"Missing columns in {filename}: "
            f"{missing_columns}"
        )

    original_count = len(df)

    df = df.drop_duplicates()

    print(f"\nDataset: {filename}")

    print("Original records:", original_count)

    print("Valid unique rows:", len(df))

    print(
        "Duplicates removed:",
        original_count - len(df)
    )

    return df


def start_pipeline(cursor, pipeline_name):

    cursor.execute("""

        INSERT INTO pipeline_execution_logs (

            pipeline_name,

            execution_status

        )

        VALUES (%s, 'RUNNING')

        RETURNING execution_id;

    """, (pipeline_name,))

    return cursor.fetchone()[0]


def finish_pipeline(

    cursor,

    execution_id,

    status,

    extracted=0,

    loaded=0,

    rejected=0,

    error_message=None

):

    cursor.execute("""

        UPDATE pipeline_execution_logs

        SET

            completed_at = NOW(),

            execution_status = %s,

            records_extracted = %s,

            records_loaded = %s,

            records_rejected = %s,

            error_message = %s

        WHERE execution_id = %s;

    """, (

        status,

        extracted,

        loaded,

        rejected,

        error_message,

        execution_id

    ))
