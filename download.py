#!/usr/bin/env python3
"""Download and unlock the owner's encrypted JobApplier recovery bundle."""

import argparse
import concurrent.futures
import getpass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ARCHIVE = "JobApplier_Recovered_v3_8_3_p1_9_9_1.zip"
ROOT = ARCHIVE.removesuffix(".zip")
CIPHER_SIZE = 59805952
CIPHER_SHA256 = "51963cc75e6af9c1f94fb61fa4918f4a2e22b17641b711da4709e02d5161e85e"
ZIP_SHA256 = "c39386352cb058302f71a672aa8629d6483e0df15a7d537b0bd8991ecbe602a8"
DEFAULT_BASE = "https://raw.githubusercontent.com/waelalsayed07/AI-Orchestrator/transfer-jobapplier-20261227-86dd8d4e/"


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def fetch(base, relative, limit):
    url = urllib.parse.urljoin(base, relative)
    request = urllib.request.Request(url, headers={"User-Agent": "JobApplier-Recovery/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise RuntimeError("Unexpected download size: " + relative)
            return data
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def validate_manifest(manifest):
    if (manifest.get("bytes"), manifest.get("sha256"), manifest.get("original_sha256")) != (
        CIPHER_SIZE, CIPHER_SHA256, ZIP_SHA256
    ):
        raise RuntimeError("This manifest does not describe the reviewed recovery bundle.")
    parts = manifest.get("parts")
    if not isinstance(parts, list) or len(parts) != 80:
        raise RuntimeError("Expected exactly 80 encrypted parts.")
    for index, item in enumerate(parts):
        expected_size = min(750000, CIPHER_SIZE - index * 750000)
        if (item.get("path") != f"payload/part-{index:03d}.bin"
                or item.get("bytes") != expected_size
                or not re.fullmatch(r"[0-9a-f]{64}", item.get("sha256", ""))):
            raise RuntimeError("Invalid part metadata.")
    return parts


def extract_private(archive, target):
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.infolist()
        if not members or sum(item.file_size for item in members) > 200 * 1024 * 1024:
            raise RuntimeError("Unexpected archive size.")
        for item in members:
            name = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            if (name.is_absolute() or ".." in name.parts or "\\" in item.filename
                    or not name.parts or name.parts[0] != ROOT
                    or stat.S_ISLNK(mode)
                    or (stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR))):
                raise RuntimeError("Unsafe archive member: " + item.filename)
        for item in members:
            output = target.joinpath(*PurePosixPath(item.filename).parts)
            if item.is_dir():
                output.mkdir(parents=True, exist_ok=True, mode=0o700)
                continue
            output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with bundle.open(item) as source, output.open("xb") as destination:
                shutil.copyfileobj(source, destination)
            original_mode = item.external_attr >> 16
            output.chmod(0o700 if original_mode & 0o111 else 0o600)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=Path("/srv/dev/projects/jobapplier"))
    parser.add_argument("--base-url", default=DEFAULT_BASE)
    parser.add_argument("--password-file", type=Path, help="Optional private local password file; otherwise prompts.")
    args = parser.parse_args()
    os.umask(0o077)
    destination = args.destination.expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise RuntimeError(f"Destination already exists; nothing overwritten: {destination}")
    if not shutil.which("openssl"):
        raise RuntimeError("OpenSSL is required. Install it before retrying.")
    if urllib.parse.urlparse(args.base_url).scheme != "https":
        raise RuntimeError("An HTTPS download URL is required.")
    base = args.base_url.rstrip("/") + "/"
    destination.parent.mkdir(parents=True, exist_ok=True)
    zip_output = destination.parent / ARCHIVE
    if zip_output.exists() and (zip_output.is_symlink() or digest(zip_output) != ZIP_SHA256):
        raise RuntimeError(f"A different archive already exists; nothing overwritten: {zip_output}")
    manifest = json.loads(fetch(base, "manifest.json", 100000))
    parts = validate_manifest(manifest)
    if args.password_file:
        password = args.password_file.read_text().strip()
    else:
        password = getpass.getpass("Transfer password (hidden): ")
    if not password:
        raise RuntimeError("A transfer password is required.")
    with tempfile.TemporaryDirectory(prefix=".jobapplier-transfer-", dir=destination.parent) as temporary:
        work = Path(temporary)

        def download_part(item):
            data = fetch(base, item["path"], item["bytes"])
            if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise RuntimeError("Part checksum failed: " + item["path"])
            output = work / Path(item["path"]).name
            output.write_bytes(data)
            return output

        print("Downloading encrypted recovery bundle...", flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            downloaded = list(executor.map(download_part, parts))
        encrypted = work / (ARCHIVE + ".enc")
        with encrypted.open("xb") as output:
            for part in downloaded:
                with part.open("rb") as source:
                    shutil.copyfileobj(source, output)
        if encrypted.stat().st_size != CIPHER_SIZE or digest(encrypted) != CIPHER_SHA256:
            raise RuntimeError("Encrypted bundle checksum failed.")
        plain = work / ARCHIVE
        result = subprocess.run([
            "openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-md", "sha256",
            "-in", str(encrypted), "-out", str(plain), "-pass", "stdin"
        ], input=(password + "\n").encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        password = ""
        if result.returncode or digest(plain) != ZIP_SHA256:
            raise RuntimeError("Could not unlock the bundle. Check the transfer password.")
        extracted = work / "extracted"
        extracted.mkdir(mode=0o700)
        extract_private(plain, extracted)
        if destination.exists() or destination.is_symlink():
            raise RuntimeError(f"Destination appeared during download; nothing overwritten: {destination}")
        if not zip_output.exists():
            os.link(plain, zip_output)
        extracted.rename(destination)
    print("Recovery verified and extracted successfully.")
    print("Project: " + str(destination / ROOT / "JobApplier"))
    print("Saved ZIP: " + str(zip_output))
    print("Read HOSTINGER_UBUNTU_AR.md and ORCHESTRATOR_HANDOFF_AR.md in the recovered folder.")
    print("No application worker, browser or submissions were started.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as error:
        print("Transfer stopped: " + str(error), file=sys.stderr)
        sys.exit(1)
