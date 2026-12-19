"""raw/followers/dt=.../part_*.json (MinIO) -> twitch.streamer_followers (ClickHouse).

Идемпотентно: вставляются только пары (tracking_date, user_id), которых в таблице ещё нет.
Ничего не удаляется. Повторный запуск за тот же день вставляет 0 строк.
"""
import argparse
import json
import os
import sys
from datetime import date, datetime, timezone

import boto3
import clickhouse_connect

from ingest_streams import BUCKET, MINIO_ENDPOINT, MINIO_PASSWORD, MINIO_USER

TABLE = "twitch.streamer_followers"
UINT32_MAX = 4_294_967_295


def read_raw(prefix: str) -> tuple[dict[int, int], int, int]:
    """Возвращает ({user_id: total}, число частей, число отброшенных записей)."""
    s3 = boto3.client(
        "s3",
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_USER,
        aws_secret_access_key=MINIO_PASSWORD,
        region_name="us-east-1",
    )
    data: dict[int, int] = {}
    parts = bad = 0
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=BUCKET, Prefix=prefix):
        for obj in page.get("Contents", []):
            parts += 1
            body = s3.get_object(Bucket=BUCKET, Key=obj["Key"])["Body"].read()
            for r in json.loads(body)["results"]:
                total = r.get("total")
                if not isinstance(total, int) or isinstance(total, bool) or not 0 <= total <= UINT32_MAX:
                    bad += 1
                    continue
                data[int(r["user_id"])] = total
    return data, parts, bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="tracking_date YYYY-MM-DD (UTC), по умолчанию сегодня")
    ap.add_argument("--test", action="store_true", help="читать raw/followers_test/ (только локально)")
    args = ap.parse_args()

    dt = args.date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    day = date.fromisoformat(dt)
    root = "raw/followers_test" if args.test else "raw/followers"
    prefix = f"{root}/dt={dt}/"

    data, parts, bad = read_raw(prefix)
    print(f"raw {prefix}: частей {parts}, уникальных user_id {len(data)}, отброшено записей {bad}")
    if not data:
        print("ОШИБКА: в raw нет данных за этот день")
        return 1

    ch = clickhouse_connect.get_client(
        host=os.getenv("CLICKHOUSE_HOST", "localhost"),
        port=8123,
        username=os.getenv("CLICKHOUSE_USER"),
        password=os.getenv("CLICKHOUSE_PASSWORD"),
    )

    existing = {
        r[0]
        for r in ch.query(
            f"SELECT user_id FROM {TABLE} WHERE tracking_date = %(d)s", parameters={"d": day}
        ).result_rows
    }
    rows = [[day, uid, total] for uid, total in data.items() if uid not in existing]
    print(f"В таблице за {dt} уже {len(existing)}, к вставке {len(rows)}")

    if rows:
        ch.insert(TABLE, rows, column_names=["tracking_date", "user_id", "followers"])

    cnt, uniq = ch.query(
        f"SELECT count(), uniqExact(user_id) FROM {TABLE} WHERE tracking_date = %(d)s",
        parameters={"d": day},
    ).result_rows[0]
    print(f"Итог в таблице за {dt}: строк {cnt}, уникальных user_id {uniq}, ожидалось {len(data)}")

    if cnt != uniq:
        print("ОШИБКА: в таблице дубли")
        return 1
    if cnt != len(data):
        print("ОШИБКА: число строк в таблице не равно числу уникальных user_id в raw")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())