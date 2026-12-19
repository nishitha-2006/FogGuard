import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile, mkdtemp
from threading import Lock

MAX_MODEL_BYTES = 64 * 1024 * 1024


class S3ModelArtifact:
    """Resolve a deployment-pinned trusted joblib object to a local file."""

    def __init__(self, client, bucket: str, key: str, sha256: str, version: str | None = None, directory=None):
        self.client = client
        self.location = {"Bucket": bucket, "Key": key}
        if version:
            self.location["VersionId"] = version
        self.sha256 = sha256.lower()
        self.directory = Path(directory) if directory is not None else Path(mkdtemp(prefix="fogguard-model-"))
        self.lock = Lock()
        self.resolved: Path | None = None

    def resolve(self) -> Path:
        with self.lock:
            if self.resolved and self.resolved.is_file():
                return self.resolved
            self.directory.mkdir(parents=True, exist_ok=True)
            target = self.directory / f"fogguard-{self.sha256}.joblib"
            if target.is_file():
                with target.open("rb") as existing:
                    if hashlib.file_digest(existing, "sha256").hexdigest() == self.sha256:
                        self.resolved = target
                        return target

            response = self.client.get_object(**self.location)
            body = response["Body"]
            tmp = None
            try:
                if not 0 < response.get("ContentLength", 0) <= MAX_MODEL_BYTES:
                    raise ValueError("Invalid model object size")
                digest = hashlib.sha256()
                size = 0
                with NamedTemporaryFile(dir=self.directory, delete=False) as output:
                    tmp = Path(output.name)
                    for chunk in body.iter_chunks(chunk_size=1024 * 1024):
                        size += len(chunk)
                        if size > MAX_MODEL_BYTES:
                            raise ValueError("Model object exceeded size limit")
                        digest.update(chunk)
                        output.write(chunk)
                if size != response["ContentLength"] or digest.hexdigest() != self.sha256:
                    raise ValueError("S3 model does not match the configured SHA-256")
                os.replace(tmp, target)
                self.resolved = target
                return target
            finally:
                body.close()
                if tmp:
                    tmp.unlink(missing_ok=True)
