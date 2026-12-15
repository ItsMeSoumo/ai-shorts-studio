"""Copy a folder to and from an S3 prefix (ADR-0016: a job folder travels between the web server and a Fargate task).

A file is copied when it is new, its size differs, or the source is newer than the copy. Downloads take the
object's LastModified as the file's mtime, so a file that came down is not sent straight back up.
A remote key never writes outside the target folder. `s3` is a boto3 S3 client (or a stand-in with the same calls).
"""
from __future__ import annotations

import os
from pathlib import Path, PurePosixPath
from typing import Any

SKIP_NAMES = frozenset({".DS_Store"})


class SyncError(Exception):
    """A remote key that would land outside the target folder."""


def _prefix(prefix: str) -> str:
    return prefix.strip("/") + "/"


def remote_objects(s3: Any, bucket: str, prefix: str) -> dict[str, tuple[int, float]]:
    """Key -> (size, LastModified as epoch seconds) for every object under the prefix."""
    out: dict[str, tuple[int, float]] = {}
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=_prefix(prefix)):
        for obj in page.get("Contents", []):
            out[obj["Key"]] = (int(obj["Size"]), obj["LastModified"].timestamp())
    return out


def local_path(root: Path, prefix: str, key: str) -> Path:
    """Where a remote key lands under root; refuses absolute keys and `..`."""
    rel = PurePosixPath(key[len(_prefix(prefix)):])
    if not rel.parts or rel.is_absolute() or ".." in rel.parts:
        raise SyncError(f"refusing key outside the folder: {key!r}")
    return root.joinpath(*rel.parts)


def upload_dir(s3: Any, bucket: str, folder: Path, prefix: str) -> list[str]:
    """Upload new or changed files of folder to prefix. Returns the uploaded keys."""
    if not folder.is_dir():
        return []
    have = remote_objects(s3, bucket, prefix)
    sent = []
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and p.name not in SKIP_NAMES):
        key = _prefix(prefix) + path.relative_to(folder).as_posix()
        st = path.stat()
        remote = have.get(key)
        if remote and remote[0] == st.st_size and remote[1] >= st.st_mtime:
            continue
        s3.upload_file(str(path), bucket, key)
        sent.append(key)
    return sent


def download_prefix(s3: Any, bucket: str, prefix: str, folder: Path) -> list[str]:
    """Download new or changed objects under prefix into folder. Returns the downloaded keys."""
    got = []
    for key, (size, modified) in sorted(remote_objects(s3, bucket, prefix).items()):
        if key.endswith("/"):                     # "folder" placeholder objects
            continue
        dest = local_path(folder, prefix, key)
        if dest.is_file():
            st = dest.stat()
            if st.st_size == size and st.st_mtime >= modified:
                continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        s3.download_file(bucket, key, str(dest))
        os.utime(dest, (modified, modified))
        got.append(key)
    return got


def delete_key(s3: Any, bucket: str, key: str) -> None:
    s3.delete_object(Bucket=bucket, Key=key)
