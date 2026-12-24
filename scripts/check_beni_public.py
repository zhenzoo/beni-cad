import argparse
import base64
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LFS = b"version https://git-lfs.github.com/spec/v1\n"
RULES = [
    ("private link", rb"(?:feishu\.cn|larksuite\.com|larkoffice\.com)/|lark[:]//|(?:^|[^a-z0-9])(?-i:ou|oc|om|cli)_[a-z0-9]{15,}"),
    ("local path", rb"(?:[a-z]:[\\/]+(?:users|projects)[\\/]|/(?:home|users)/[^/\\\r\n]+/(?:desktop|downloads|documents|\.config|\.ssh)/|file:///[a-z]:/|\x2ecodex-personal|\x2eclaude-personal)"),
    ("credential", rb"(?<![\w-])(?:github_pat_[a-z0-9_]{38,}|gh[pousr]_[a-z0-9]{30,}|sk-[a-z0-9_-]{30,}|(?-i:AKIA[A-Z0-9]{16}))(?![\w-])|-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
    ("embedded authentication", rb"(?:[?&](?:access_token|x-amz-signature|token|signature|jwt)=|authorization[^\w\r\n]{1,6}bearer\s+|(?:client_secret|app_secret|api_key)[^\w\r\n]{1,6})[a-z0-9_.~-]{14,}|https?://[^/\s:@]{1,50}:[^/\s@]{2,100}@"),
]
GROUPS = [
    (b"feishu", b"lark", b"ou_", b"oc_", b"om_", b"cli_"),
    (b"users", b"/home/", b"file:", b"personal", b"projects"),
    (b"ghp_", b"gho_", b"ghs_", b"ghu_", b"ghr_", b"github_pat", b"sk-", b"akia", b"private key"),
    (b"token=", b"signature=", b"jwt=", b"authorization", b"secret", b"api_key", b"://"),
]
PATTERNS = [(label, re.compile(pattern, re.I)) for label, pattern in RULES]
PHOTO = b"\x89PNG\r\n\x1a\n"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def scan_text(data):
    low = data.lower()
    paths = [os.environ.get("VIBECODING_ROOT", ""), str(Path.home())]
    for path in paths:
        if len(path) < 5:
            continue
        for value in {path, path.replace("\\", "/"), path.replace("\\", "\\\\")}:
            if value.lower().encode() in low:
                return "personal directory"
    for match in re.finditer(rb"[\x20-\x7e](?:\x00[\x20-\x7e]){11,}", data) if b":\0\\\0" in data or b"f\0e\0i\0s\0h\0u\0" in low else ():
        if scan_text(match[0][::2]):
            return "UTF-16 personal data"
    for (label, rx), tokens in zip(PATTERNS, GROUPS, strict=True):
        if any(key in low for key in tokens) and rx.search(data):
            return label
    return None


def check_name(name):
    p = Path(name)
    if p.name.lower().startswith("feishu_media_") or p.suffix.lower() in {".pfx", ".p12", ".key", ".pem"}:
        return "private file"
    if any(part in {".env", ".ssh", ".aws"} or part.startswith(".env.") and part not in {".env.example", ".env.sample"} for part in p.parts):
        return "local configuration"
    return scan_text(name.encode())


def photo_entries(data):
    pos = 8
    while pos + 12 <= len(data):
        size = int.from_bytes(data[pos:pos + 4], "big")
        kind = data[pos + 4:pos + 8]
        value = data[pos + 8:pos + size + 8]
        pos += size + 12
        if kind in (b"tEXt", b"eXIf"):
            yield value
        if kind == b"zTXt":
            yield zlib.decompress(value.split(b"\0", 1)[1][1:])
        if kind == b"iTXt":
            text = value.split(b"\0", 1)[1]
            chunk = text[2:].split(b"\0", 2)[2]
            yield zlib.decompress(chunk) if text[0] else chunk
        if kind == b"IEND":
            return
    raise ValueError("truncated PNG")


def check_content(name, data, depth=0):
    if depth > 5:
        raise ValueError("archive nesting")
    issue = check_name(name)
    if issue:
        return issue
    if data.startswith(b"PK\x03\x04"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for entry in archive.infolist():
                if entry.file_size > 536870912:
                    raise ValueError("archive member too large")
                issue = check_content(entry.filename, archive.read(entry), depth + 1)
                if issue:
                    return issue
        return None
    if data.startswith(b"\x28\xb5\x2f\xfd"):
        import zstandard
        with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data), read_across_frames=True) as stream:
            window = b""
            while chunk := stream.read(4 * 1024 * 1024):
                issue = scan_text(window + chunk)
                if issue:
                    return issue
                window = chunk[-2048:]
        return None
    if name.endswith(".js") and b"Z2xURg" in data:
        offset = 0
        for match in re.finditer(rb'"(Z2xURg[A-Za-z0-9+/=]{64,})"', data):
            decoded = base64.b64decode(match[1], validate=True)
            if decoded[:4] != b"glTF" or int.from_bytes(decoded[8:12], "little") != len(decoded):
                raise ValueError("invalid embedded glTF")
            issue = scan_text(data[offset:match.start()]) or scan_text(decoded)
            if issue:
                return issue
            offset = match.end()
        return scan_text(data[offset:])
    if data.startswith(PHOTO):
        for item in photo_entries(data):
            issue = scan_text(item)
            if issue:
                return issue
        return None
    return scan_text(data)


def video_tags(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_entries", "format_tags:stream_tags:chapter_tags", "-of", "json", str(path)], stderr=subprocess.PIPE)
    return scan_text(out)


def blob(name, raw, media):
    if raw.startswith(LFS):
        digest = re.search(rb"^oid sha256:([0-9a-f]{64})$", raw, re.M)[1].decode()
        path = media / digest[:2] / digest[2:4] / digest
        size = int(re.search(rb"^size (\d+)$", raw, re.M)[1])
        with path.open("rb") as s:
            if path.stat().st_size != size or hashlib.file_digest(s, "sha256").hexdigest() != digest:
                return "LFS checksum mismatch"
        if name.lower().endswith((".mp4", ".mov", ".webm")):
            return video_tags(path)
        raw = path.read_bytes()
    elif name.lower().endswith((".mp4", ".mov", ".webm")):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ("media" + Path(name).suffix)
            path.write_bytes(raw)
            return video_tags(path)
    return check_content(name, raw)


def selftest():
    import zstandard
    fake = b"https://demo." + b"feishu.cn" + b"/docx/redacted"
    private = b"D:" + b"\\Users\\example\\test"
    token = b"ghp_" + b"t" * 36
    examples = [(fake, "private link"), (private, "local path"), (private.decode().encode("utf-16le"), "UTF-16 personal data"), (token, "credential"), (zstandard.ZstdCompressor().compress(private), "local path"), (b"Beni mechanical module", None)]
    header = b"glTF" + (2).to_bytes(4, "little") + (12 + 72 + len(fake)).to_bytes(4, "little")
    bundled = b'window.MODEL="' + base64.b64encode(header + b" " * 72 + fake) + b'";'
    if check_content("scene.js", bundled) != "private link":
        raise ValueError("embedded asset self-test failed")
    for counterexample in (b"OU_" + b"X" * 23, b"AKIA" + b"a" * 16):
        if scan_text(counterexample):
            raise ValueError("false positive on pixel or mesh data")
    if scan_text(b"ou_" + b"a" * 32) != "private link" or scan_text(b"AKIA" + b"A" * 16) != "credential":
        raise ValueError("identifier shape test failed")
    temp = io.BytesIO()
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Document.xml", fake)
    examples.append((temp.getvalue(), "private link"))
    for data, label in examples:
        if check_content("part", data) != label:
            raise ValueError("scan self-test failed")
    if not check_name(".env") or not check_name("deliveries/feishu_media_receipt.json") or check_name("cad/assembly.FCStd"):
        raise ValueError("filename self-test failed")
    print("Public-file checks verified")


def audit(base):
    media = Path(next(l.split("=", 1)[1] for l in git("lfs", "env").decode().splitlines() if l.startswith("LocalMediaDir=")))
    args = ["HEAD", "^" + git("rev-parse", "--verify", "--end-of-options", base + "^{commit}").strip().decode()] if base else ["--branches", "--tags"]
    entries = {}
    rejected = []
    for line in git("-c", "core.quotePath=false", "rev-list", "--objects", *args).decode().splitlines():
        oid, _, name = line.partition(" ")
        entries[oid] = name
        if check_name(name):
            rejected.append((oid, "private path"))
    for row in git("ls-files", "--stage", "-z").split(b"\0"):
        if not row:
            continue
        info, name = row.split(b"\t", 1)
        _, oid, stage = info.decode().split()
        if stage != "0":
            raise ValueError("unmerged entries")
        if check_name(name.decode()):
            rejected.append((oid, "private path"))
        entries[oid] = name.decode()
    checked = 0
    proc = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        for oid, name in entries.items():
            proc.stdin.write(oid.encode() + b"\n")
            proc.stdin.flush()
            actual, kind, size = proc.stdout.readline().split()
            data = proc.stdout.read(int(size))
            if len(data) != int(size) or actual.decode() != oid or proc.stdout.read(1) != b"\n":
                raise ValueError("incomplete object")
            if kind == b"tree":
                for item in re.finditer(rb"(?:100644|100755|120000|160000|40000) ([^\0]+)\0.{20}", data, re.S):
                    if check_name(item[1].decode()):
                        rejected.append((oid, "private tree entry"))
                continue
            try:
                if kind == b"blob":
                    reason = blob(name, data, media)
                else:
                    reason = scan_text(data)
                    if not reason and any(not a.endswith(b"@users.noreply.github.com") for a in re.findall(rb"^(?:author|committer|tagger) [^\n]*<([^>]+)>", data, re.M)):
                        reason = "review commit email"
                if reason:
                    rejected.append((oid, reason))
                checked += 1
            except Exception as err:
                rejected.append((oid, "unreadable " + type(err).__name__))
    finally:
        proc.stdin.close()
        proc.stdout.close()
        proc.wait()
    if proc.returncode or not checked:
        raise ValueError("empty or incomplete history")
    for oid, reason in sorted(set(rejected)):
        print(oid[:12], reason)
    print("Objects checked", checked, "review required", len(set(rejected)))
    return 1 if rejected else 0


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--selftest", action="store_true")
    cli.add_argument("--base", help="Existing upstream ref to exclude from the HEAD history check")
    args = cli.parse_args()
    if args.selftest:
        selftest()
    else:
        sys.exit(audit(args.base))
