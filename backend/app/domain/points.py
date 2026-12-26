from typing import Literal

Bucket = Literal["0-5", "6-10", "11+"]
BUCKETS: tuple[Bucket, ...] = ("0-5", "6-10", "11+")


def bucket(total: int) -> Bucket:
    return BUCKETS[int(total > 5) + int(total > 10)]


def points(pick: Bucket, total: int) -> int:
    return (10, 3, 0)[abs(BUCKETS.index(pick) - BUCKETS.index(bucket(total)))]
