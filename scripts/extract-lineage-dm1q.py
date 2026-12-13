#!/usr/bin/env python3
"""Extract the official dm1q nightly's guest partitions for a OneOS build."""
import argparse
import hashlib
from pathlib import Path
import tempfile
from zipfile import ZipFile

import brotli


OTA_SHA256 = "6e2c5e0453bee7e479981e7306cbdf2d7040f3ba7c11fb7f24359d23684e301a"
OTA_SIZE = 1_656_224_011
BLOCK_SIZE = 4096
GUEST_PARTITIONS = ("system", "system_ext", "product")


def new_ranges(transfer_list):
    version, blocks, stash_entries, stash_blocks, *commands = transfer_list.splitlines()
    if version != "4" or (int(stash_entries), int(stash_blocks)) != (0, 0):
        raise ValueError("expected a full version 4 transfer list without stashes")
    ranges = []
    written_blocks = 0
    for command in commands:
        operation, raw = command.split()
        if operation not in {"new", "zero", "erase"}:
            raise ValueError(f"unsupported transfer operation: {operation}")
        count, *ends = map(int, raw.split(","))
        if count != len(ends) or count == 0 or count % 2:
            raise ValueError(f"invalid transfer ranges: {raw}")
        for start, end in zip(ends[::2], ends[1::2]):
            if not 0 <= start < end:
                raise ValueError(f"invalid transfer range: {start}, {end}")
            if operation != "erase":
                written_blocks += end - start
            if operation == "new":
                ranges.append((start, end))
    ordered = sorted(ranges)
    if (not ordered or written_blocks != int(blocks)
            or any(left[1] > right[0] for left, right in zip(ordered, ordered[1:]))):
        raise ValueError("transfer list has an incorrect block count or overlapping new ranges")
    return ranges


def extract_partition(archive, partition, destination):
    transfers = archive.read(f"{partition}.transfer.list").decode("ascii")
    ranges = new_ranges(transfers)
    decoder = brotli.Decompressor()
    remaining = 0
    with archive.open(f"{partition}.new.dat.br") as source, destination.open("xb") as image:
        image.truncate(max(end for _, end in ranges) * BLOCK_SIZE)
        targets = iter(ranges)
        while compressed := source.read(64 * 1024):
            chunk = memoryview(decoder.process(compressed))
            while chunk:
                if not remaining:
                    target = next(targets, None)
                    if target is None:
                        raise ValueError(f"{partition}: surplus decompressed data")
                    start, end = target
                    image.seek(start * BLOCK_SIZE)
                    remaining = (end - start) * BLOCK_SIZE
                size = min(remaining, len(chunk))
                image.write(chunk[:size])
                chunk = chunk[size:]
                remaining -= size
        if not decoder.is_finished() or remaining or next(targets, None) is not None:
            raise ValueError(f"{partition}: incomplete compressed data")


def extract(ota, output):
    if output.exists() or output.is_symlink():
        raise ValueError(f"output path already exists: {output}")
    with ota.open("rb") as source:
        if (ota.stat().st_size != OTA_SIZE
                or hashlib.file_digest(source, "sha256").hexdigest() != OTA_SHA256):
            raise ValueError("archive does not match the official 2026-12-10 dm1q nightly")
        source.seek(0)
        with ZipFile(source) as archive, tempfile.TemporaryDirectory(dir=output.parent) as directory:
            metadata = dict(line.split("=", 1) for line in
                            archive.read("META-INF/com/android/metadata").decode("ascii").splitlines())
            if metadata.get("pre-device") != "dm1q" or metadata.get("ota-type") != "BLOCK":
                raise ValueError("expected a full dm1q block OTA")
            images = Path(directory) / "images"
            images.mkdir()
            for partition in GUEST_PARTITIONS:
                extract_partition(archive, partition, images / f"{partition}.img")
            images.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ota", type=Path)
    parser.add_argument("output", type=Path, help="new directory for extracted guest images")
    args = parser.parse_args()
    try:
        extract(args.ota, args.output)
    except (OSError, ValueError, brotli.error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
