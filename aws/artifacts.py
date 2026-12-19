"""Publish reproducible FogGuard datasets and the trusted deployment model to S3."""

import argparse
import hashlib
import json
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def upload(client, bucket: str, model: Path, dataset: Path, manifest: Path, prefix: str = ""):
    required = [model, dataset, manifest]
    if any(not path.is_file() for path in required):
        raise FileNotFoundError("Build the model and prepared dataset before uploading artifacts.")
    prefix = prefix.strip("/")
    prefix = prefix + "/" if prefix else ""
    dataset_hash = digest(dataset)
    manifest_data = json.loads(manifest.read_text(encoding="utf-8"))
    if manifest_data["prepared_sha256"] != dataset_hash:
        raise ValueError("Prepared dataset does not match its manifest.")
    model_hash = digest(model)
    model_key = f"{prefix}models/{model_hash}/fog_model.joblib"
    dataset_key = f"{prefix}datasets/{dataset_hash}/fog_observations.csv.gz"

    def put_versioned(path, key, sha256):
        try:
            result = client.head_object(Bucket=bucket, Key=key)
            if result["Metadata"].get("sha256") == sha256 and result["ContentLength"] == path.stat().st_size:
                return result.get("VersionId")
        except ClientError as exc:
            # The deployment helper needs PutObject; a write-only operator can re-upload content-addressed files.
            if exc.response["Error"]["Code"] not in {"404", "403", "NoSuchKey", "AccessDenied", "NotFound"}:
                raise
        with path.open("rb") as handle:
            result = client.put_object(Bucket=bucket, Key=key, Body=handle, Metadata={"sha256": sha256})
        return result.get("VersionId")

    put_versioned(dataset, dataset_key, dataset_hash)
    put_versioned(manifest, f"{prefix}datasets/{dataset_hash}/manifest.json", digest(manifest))
    model_version = put_versioned(model, model_key, model_hash)
    return {
        "FOGGUARD_MODEL_BUCKET": bucket, "FOGGUARD_MODEL_KEY": model_key,
        "FOGGUARD_MODEL_SHA256": model_hash, "FOGGUARD_MODEL_VERSION_ID": model_version,
        "dataset_uri": f"s3://{bucket}/{dataset_key}",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--region")
    parser.add_argument("--prefix", default="")
    parser.add_argument("--model", type=Path, default=ROOT / "ml" / "artifacts" / "fog_model.joblib")
    parser.add_argument("--dataset", type=Path, default=ROOT / "dataset" / "processed" / "fog_observations.csv.gz")
    parser.add_argument("--manifest", type=Path, default=ROOT / "dataset" / "processed" / "manifest.json")
    args = parser.parse_args()
    client = boto3.Session(region_name=args.region).client("s3")
    print(json.dumps(upload(client, args.bucket, args.model, args.dataset, args.manifest, args.prefix), indent=2))


if __name__ == "__main__":
    main()
