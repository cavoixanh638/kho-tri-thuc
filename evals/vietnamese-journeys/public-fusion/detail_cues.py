"""Generate cues from anonymized questions and WebFAQ publication hostnames."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit


BLIND_ID = re.compile(r"q-[0-9a-f]{32}\Z")
WORD = re.compile(r"[^\W_]+(?:['’\-][^\W_]+)*")
STOP = set(
    "ai bạn bao bằng bị bên biết bốn bởi cách cần các cái cho có còn của cũng "
    "cùng cứ chỉ đã đang đây để đến đều đi điều đó do được em gì giữa hay hơn "
    "họ khi khiến không là lại làm lần lên lẫn liệu mà mặt mấy mình một muốn "
    "nào này nay nếu nên những như nhằm nhất nơi nữa phải qua ra rằng rồi rất "
    "sao sau sẽ so sự tại theo thế thì thứ thường từ tôi tới trên trong trước "
    "từng và vào về vì việc với vậy vừa người xin ạ".split()
)


def fold(text):
    return unicodedata.normalize("NFC", text).casefold()


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def load_projection(path):
    seen = set()
    with path.open(encoding="utf-8-sig") as handle:
        for number, line in enumerate(handle, 1):
            row = json.loads(line, object_pairs_hook=unique_object)
            if not isinstance(row, dict) or row.keys() != {"id", "question"}:
                raise ValueError(f"Line {number} must have exactly id and question")
            key = row["id"]
            if not isinstance(key, str) or not BLIND_ID.fullmatch(key) or key in seen:
                raise ValueError(f"Line {number} must have a unique opaque q-<32 lowercase hex> ID")
            question = row["question"]
            if not isinstance(question, str) or not question.strip():
                raise ValueError(f"Line {number} must have a nonempty question")
            seen.add(key)
            yield row


def content_words(question):
    return [word for word in WORD.findall(fold(question)) if word not in STOP]


def emphasize(question, frequencies, population):
    tokens = list(WORD.finditer(question))
    words = [fold(token.group()) for token in tokens]
    best = None
    for start in range(len(tokens)):
        if words[start] in STOP:
            continue
        for end in range(start, min(start + 5, len(tokens))):
            if end > start and not question[tokens[end - 1].end():tokens[end].start()].isspace():
                break
            if words[end] in STOP:
                continue
            keywords = {word for word in words[start:end + 1] if word not in STOP}
            if not any(any(char.isalpha() for char in word) for word in keywords):
                continue
            cue = question[tokens[start].start():tokens[end].end()]
            score = sum(math.log((population + 1) / (1 + frequencies[word])) for word in sorted(keywords))
            score = score / len(keywords) + min(len(keywords) - 1, 2) * 0.6
            candidate = (score, -len(cue), -start, cue)
            if best is None or candidate > best:
                best = candidate
    return best[-1] if best else None


def emphasis_rows(rows):
    frequencies = Counter(word for row in rows for word in set(content_words(row["question"])))
    for row in rows:
        question = row["question"]
        cue = emphasize(question, frequencies, len(rows))
        yield cue_row(row, cue, "verbatim_question", "repeat_question_phrase")


def cue_row(row, cue, source, method):
    question = row["question"]
    return {
        "id": row["id"],
        "cue": cue,
        "source": source,
        "method": method,
        "query_before": question,
        "query_after": question + "\n" + cue if cue else question,
    }


def hostname(url):
    if not isinstance(url, str):
        return None
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return None
        host = parsed.hostname.removesuffix(".").encode("idna").decode("ascii").lower()
    except (UnicodeError, ValueError):
        return None
    if re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host) and "." in host:
        return host
    return None


def archive_matches(path, questions):
    hosts = set()
    matches = {question: Counter() for question in questions}
    digest = sha256()
    count = 0
    with path.open("rb") as handle:
        for line in handle:
            digest.update(line)
            row = json.loads(line)
            question = unicodedata.normalize("NFC", row["question"])
            host = hostname(row.get("url"))
            if host is not None:
                hosts.add(host)
            if question in matches:
                matches[question][host] += 1
            count += 1
    return matches, sorted(hosts), digest.hexdigest(), count


def eligible_hostname(counts):
    if len(counts) == 1 and None not in counts:
        return next(iter(counts))
    return None


def wrong_host(opaque_id, correct, hosts):
    if correct is not None:
        comparable = correct.removeprefix("www.")
        candidates = [host for host in hosts if host.removeprefix("www.") != comparable]
        if candidates:
            digest = sha256(f"wrong-host-v2:{opaque_id}".encode("ascii")).digest()
            return candidates[int.from_bytes(digest, "big") % len(candidates)]
    return None


def archive_rows(rows, matches, hosts):
    for row in rows:
        question = unicodedata.normalize("NFC", row["question"])
        counts = matches[question]
        valid_hosts = counts.keys() - {None}
        if not counts:
            status = "unmatched"
        elif None in counts:
            status = "invalid_hostname"
        elif len(valid_hosts) > 1:
            status = "ambiguous_hostname"
        else:
            status = "unique_hostname"
        correct = eligible_hostname(counts)
        details = {"status": status, "matching_rows": counts.total(), "distinct_valid_hosts": len(valid_hosts)}
        observed = cue_row(row, correct, "webfaq_v1_vie", "nfc_exact_question_unique_hostname")
        contrast = cue_row(row, wrong_host(row["id"], correct, hosts), "webfaq_v1_vie", "fixed_other_hostname")
        yield observed | details, contrast | details


def write_rows(path, rows):
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, required=True, help="JSONL of opaque IDs and original questions")
    parser.add_argument("--webfaq", type=Path, required=True, help="Full WebFAQ Vietnamese v1 JSONL archive")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    rows = list(load_projection(args.questions))
    if not rows:
        parser.error("The question projection is empty")
    emphasis_path = args.output_dir / "blind-emphasis.jsonl"
    hostname_path = args.output_dir / "blind-hostname.jsonl"
    wrong_path = args.output_dir / "blind-wrong-hostname.jsonl"
    provenance_path = args.output_dir / "blind-provenance.json"
    paths = (emphasis_path, hostname_path, wrong_path, provenance_path)
    if any(path.exists() for path in paths):
        parser.error("Output filenames must be free")
    questions = {unicodedata.normalize("NFC", row["question"]) for row in rows}
    matches, archive_hosts, archive_digest, archive_count = archive_matches(args.webfaq, questions)
    eligible_hosts = sorted({host for counts in matches.values() if (host := eligible_hostname(counts)) is not None})
    observations, contrasts = zip(*archive_rows(rows, matches, eligible_hosts))
    emphasis = list(emphasis_rows(rows))
    provenance = {
        "questions": len(rows),
        "emphasis_with_cue": sum(row["cue"] is not None for row in emphasis),
        "hostname_status": dict(Counter(row["status"] for row in observations)),
        "wrong_hostname_with_cue": sum(row["cue"] is not None for row in contrasts),
        "projection_sha256": sha256(args.questions.read_bytes()).hexdigest(),
        "archive_sha256": archive_digest,
        "archive_rows": archive_count,
        "archive_distinct_valid_hosts": len(archive_hosts),
        "wrong_hostname_pool_size": len(eligible_hosts),
        "match_rule": "Exact entire question after NFC; all matching rows must resolve to one valid hostname",
        "wrong_hostname_rule": "SHA-256 of wrong-host-v2 plus opaque ID chooses among sorted unique matched hostnames, excluding the same hostname with or without www.",
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_rows(emphasis_path, emphasis)
    write_rows(hostname_path, observations)
    write_rows(wrong_path, contrasts)
    with provenance_path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(provenance, handle, indent=2)
        handle.write("\n")
    print(json.dumps(provenance))


if __name__ == "__main__":
    main()
