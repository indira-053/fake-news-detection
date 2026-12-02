"""Verify the displayed excerpts against three members of the pinned AVeriTeC archive."""

import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
from struct import unpack
import zlib

import certifi
import urllib3

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "candidate_documents.json"


def download_member(http, archive, filename, metadata):
    # All three pinned members have empty ZIP local-header extra fields.
    start = metadata["zip_header_offset"]
    end = start + 30 + len(filename) + metadata["compressed_bytes"] - 1
    url = archive.replace("/blob/", "/resolve/", 1) + f"?member={filename}"
    with http.request("GET", url, headers={"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"},
                      timeout=urllib3.Timeout(connect=12, read=60), preload_content=False) as response:
        expected = f"bytes {start}-{end}/"
        if response.status != 206 or not response.headers.get("Content-Range", "").startswith(expected):
            raise ValueError(f"The server did not return the requested range for {filename}.")
        local = response.read(end - start + 1)

    header = unpack("<4s5H3I2H", local[:30])
    name_length, extra_length = header[-2:]
    if (header[0] != b"PK\x03\x04" or header[3] != 8 or extra_length
            or local[30:30 + name_length].decode("ascii") != filename):
        raise ValueError(f"The archived header differs for {filename}.")
    return zlib.decompress(local[30 + name_length:], -15)


def verify(members_dir=None):
    manifest = json.loads(DATA.read_text(encoding="utf-8"))
    http = urllib3.PoolManager(ca_certs=certifi.where())
    checked = 0
    for name, metadata in manifest["members"].items():
        data = ((members_dir / name).read_bytes() if members_dir is not None
                else download_member(http, manifest["source"], name, metadata))
        if len(data) != metadata["uncompressed_bytes"] or sha256(data).hexdigest() != metadata["sha256"]:
            raise ValueError(f"The source fingerprint differs for {name}.")
        selected = {d["record_index"]: d for d in manifest["documents"] if d["member"] == name}
        for index, line in enumerate(io.BytesIO(data)):
            if index not in selected:
                continue
            document = selected[index]
            raw = json.loads(line)
            if (raw["url"] != document["url"] or raw["type"] != document["search_type"]
                    or raw["type"] in {"gold", "provenance", "answer"}
                    or document["passage"] not in raw["url2text"][document["segment_index"]]):
                raise ValueError(f"Candidate {name} record {index + 1} differs from its source.")
            checked += 1
    if checked != len(manifest["documents"]):
        raise ValueError("Some displayed excerpts were missing from the archive.")
    print(f"Verified {checked} candidate excerpts in {len(manifest['members'])} archive members.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--members-dir", type=Path, help="Use extracted JSONL members locally instead of HTTP.")
    verify(parser.parse_args().members_dir)
