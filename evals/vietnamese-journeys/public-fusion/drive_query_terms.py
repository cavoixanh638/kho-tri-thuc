"""Export one corpus-derived search term per frozen Google Drive benchmark question."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
from unicodedata import normalize

import google_reference as reference


BUNDLE_MANIFEST_SHA256 = "562f6e6f1816437a5f8c5a5b709ed4c3c2adab0cf5ea0bdcc742dbe5a57ef237"
TOKEN = re.compile(r"[^\W_]{2,}")


def read_frozen_bundle(bundle, *names):
    if sha256((bundle / reference.MANIFEST).read_bytes()).hexdigest() != BUNDLE_MANIFEST_SHA256:
        raise ValueError("The local bundle manifest must match the frozen 1,000-query export")
    return reference.read_bundle(bundle, *names)


def tokens(text):
    return TOKEN.findall(normalize("NFC", text).casefold())


def query_terms(documents, queries):
    frequency = Counter()
    for document in documents:
        fields = document["structData"]
        frequency.update(set(tokens(fields["title"]) + tokens(fields["text"])))

    for row in queries:
        query = row["query"]
        indexed = (token for token in tokens(query) if frequency[token] > 0)
        yield {"id": row["id"], "term": min(indexed, key=frequency.__getitem__, default=query)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True, help="Local frozen export directory")
    parser.add_argument("--out", type=Path, required=True, help="Destination NDJSON file")
    args = parser.parse_args()
    try:
        documents, queries = read_frozen_bundle(args.bundle, reference.DOCUMENTS, reference.QUERIES)
        args.out.write_bytes(reference.encode_rows(query_terms(documents, queries)))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
