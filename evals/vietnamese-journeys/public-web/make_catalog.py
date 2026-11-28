"""Create an offline, searchable catalogue from the Vietnamese QA corpus."""

import json
import argparse
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPECTED_VERSION = "public-vi-20261128-1"
EXPECTED_CASES = 604
DEFAULT_CORPUS = HERE / "corpus.json"
DEFAULT_OUTPUT = HERE / "bo-cau-hoi.html"

def read_corpus(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_positions(path, cases, items):
    expected_ids = {case["id"] for case in cases}
    positions = {}
    with path.open(encoding="utf-8-sig") as source:
        for number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{number}: JSON không hợp lệ.") from error
            key = row.get("id") if isinstance(row, dict) else None
            if not isinstance(key, str) or key not in expected_ids or key in positions:
                raise ValueError(f"{path}:{number}: ID câu hỏi lạ hoặc bị lặp: {key!r}.")
            if not isinstance(row.get("offered"), bool):
                raise ValueError(f"{path}:{number}: offered phải là true hoặc false.")
            selected = {"offered": row["offered"]}
            for field in ("default", "approx", "three_plus_two", "qlvb", "quote"):
                ranks = row.get(field)
                if ranks is None and field in ("qlvb", "quote"):
                    continue
                if (not isinstance(ranks, list) or len(ranks) > 5
                        or any(not isinstance(note, str) or note not in items for note in ranks)
                        or len(set(ranks)) != len(ranks)):
                    raise ValueError(f"{path}:{number}: danh sách {field} không hợp lệ.")
                selected[field] = ranks
            verified = row.get("first_verified_source")
            if verified is not None and (not isinstance(verified, str) or verified not in items):
                raise ValueError(f"{path}:{number}: ID của nguồn có trích dẫn không hợp lệ.")
            checks = {}
            for result in row.get("verifications", []):
                note_id = result["id"]
                if note_id not in selected.get("quote", []) or note_id in checks or result["answer"] not in ("yes", "no"):
                    raise ValueError(f"{key}: nguồn hoặc nhãn của bộ đọc không hợp lệ.")
                quotes = []
                for span in result["spans"]:
                    field, start, end = span["field"], span["start"], span["end"]
                    original = items[note_id].get(field, "")
                    if field not in ("title", "note", "description") or not 0 <= start < end <= len(original):
                        raise ValueError(f"{key}: vị trí trích dẫn nằm ngoài văn bản.")
                    quotes.append(original[start:end])
                if not quotes:
                    raise ValueError(f"{key}: thiếu phần văn bản làm căn cứ.")
                checks[note_id] = {"answer": result["answer"], "quotes": quotes}
            selected["checks"] = checks
            positions[key] = selected
    if len(expected_ids) != EXPECTED_CASES or positions.keys() != expected_ids:
        raise ValueError(f"{path}: cần đủ {EXPECTED_CASES} ID câu hỏi khác nhau; có {len(positions)}.")
    return positions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS,
                        help="Corpus public-vi đã dựng (mặc định: corpus.json cạnh script)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT,
                        help="Tệp HTML đầu ra (mặc định: bo-cau-hoi.html cạnh script)")
    parser.add_argument("--positions", type=Path,
                        help="JSONL thứ hạng của mọi câu; bỏ qua để chỉ dựng danh mục câu hỏi")
    args = parser.parse_args()
    source = args.corpus
    corpus = read_corpus(source)
    if corpus.get("version") != EXPECTED_VERSION:
        raise ValueError(f"Corpus phải có version {EXPECTED_VERSION!r}; nhận {corpus.get('version')!r}.")
    cases = corpus.get("cases")
    if not isinstance(cases, list) or len(cases) != EXPECTED_CASES:
        raise ValueError(f"{source} phải có đúng {EXPECTED_CASES} câu; hiện có {len(cases) if isinstance(cases, list) else 'không có'}.")
    data = {
        "cases": cases,
        "items": {item["id"]: item for item in corpus.get("items", [])
                  if isinstance(item, dict) and item.get("id")},
        "topics": corpus.get("topics", []),
    }
    if args.positions:
        data["positions"] = read_positions(args.positions, cases, data["items"])
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(TEMPLATE.replace("__CATALOG_DATA__", payload), encoding="utf-8", newline="\n")
    print(f"Wrote {args.out.name}: {len(cases)} questions from {source.name}")

TEMPLATE = r"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#f4f2eb">
<title>Danh mục câu hỏi tiếng Việt</title>
<style>
:root { color-scheme: light; --paper:#f4f2eb; --ink:#202920; --muted:#586257; --line:#bcc2b8; --accent:#24583e; --panel:#fff; }
* { box-sizing:border-box; }
body { margin:0; background:var(--paper); color:var(--ink); font:16px/1.55 system-ui,"Segoe UI",sans-serif; }
main { width:min(100% - 2rem, 62rem); margin:0 auto; padding:2rem 0 4rem; }
header { border-top:5px solid var(--accent); border-bottom:1px solid var(--line); padding:1rem 0; margin-bottom:1.3rem; }
h1,h2,h3,p { margin:0 0 .7rem; overflow-wrap:anywhere; }
h1 { font:700 clamp(1.65rem,4vw,2.3rem)/1.2 Georgia,serif; }
h2 { font-size:1.2rem; }
label { display:block; font-weight:650; margin:.7rem 0 .3rem; }
input,select { width:100%; padding:.65rem .75rem; border:1px solid var(--line); background:white; border-radius:.3rem; font:inherit; color:inherit; }
.filters { display:grid; grid-template-columns:2fr 1fr 1fr 1fr; gap:.75rem; padding:1rem; background:#e9ece5; border:1px solid var(--line); }
#count { margin:1rem 0; color:var(--muted); font-variant-numeric:tabular-nums; }
.card { margin:0 0 .75rem; padding:1rem; background:var(--panel); border:1px solid var(--line); border-left:4px solid var(--accent); }
.meta { display:flex; flex-wrap:wrap; gap:.35rem .7rem; color:var(--muted); font-size:.9rem; margin-bottom:.35rem; }
.question { font-size:1.08rem; font-weight:650; }
.links { display:flex; flex-wrap:wrap; gap:.3rem 1rem; margin:.6rem 0; }
a { color:#174f37; text-underline-offset:.16em; }
details { margin-top:.55rem; border-top:1px solid #e1e4dc; padding-top:.45rem; }
summary { font-weight:650; min-height:2.4rem; padding:.35rem 0; cursor:pointer; }
.answer { white-space:pre-wrap; overflow-wrap:anywhere; background:#f8f8f5; padding:.65rem; margin:.45rem 0; }
.found-group + .found-group { margin-top:1rem; }
.found-group h3 { margin-bottom:.25rem; font-size:1rem; }
.found-list { margin:.25rem 0 0; padding-inline-start:1.55rem; }
.found-list li + li { border-top:1px solid #e1e4dc; }
.found-list details { border:0; padding:0; margin:0; }
.found-list summary { font-weight:500; overflow-wrap:anywhere; }
.found-reference { color:var(--accent); display:inline-block; font-size:.85em; font-weight:650; margin-inline-start:.45rem; }
.found-group .muted { margin-bottom:0; }
.empty { padding:2rem; background:white; text-align:center; color:var(--muted); }
.muted { color:var(--muted); }
:focus-visible { outline:3px solid #32744e; outline-offset:2px; }
@media (max-width:800px) { .filters { grid-template-columns:1fr 1fr; } }
@media (max-width:520px) { main { width:min(100% - 1.2rem,62rem); padding-top:1rem; } .filters { grid-template-columns:1fr; } }
</style>
</head>
<body>
<main>
<header>
  <h1>604 câu hỏi tiếng Việt</h1>
  <p class="muted">Chọn một câu để xem đáp án, đọc đoạn làm căn cứ hoặc mở tài liệu gốc.</p>
</header>
<section class="filters" aria-label="Bộ lọc câu hỏi">
  <div><label for="search">Tìm câu hỏi</label><input id="search" type="search" placeholder="Gõ một từ hoặc cụm từ"></div>
  <div><label for="topic">Nguồn câu hỏi</label><select id="topic"><option value="">Tất cả nguồn</option></select></div>
  <div><label for="suite">Bộ kiểm thử</label><select id="suite"><option value="">Tất cả các bộ</option></select></div>
  <div><label for="kind">Loại câu</label><select id="kind"><option value="">Tất cả các loại</option></select></div>
</section>
<p id="count" role="status" aria-live="polite"></p>
<section id="results" aria-label="Kết quả tìm kiếm"></section>
<footer class="muted"><p>Ba bộ dữ liệu do các nhóm nghiên cứu công bố và tám câu từ các trang hỏi đáp chính thức. XQuAD của Mikel Artetxe, Sebastian Ruder và Dani Yogatama sử dụng <a href="https://creativecommons.org/licenses/by-sa/4.0/" rel="noopener noreferrer" target="_blank">giấy phép CC BY-SA 4.0</a>.</p></footer>
</main>
<script type="application/json" id="catalog-data">__CATALOG_DATA__</script>
<script>
"use strict";
const data = JSON.parse(document.getElementById("catalog-data").textContent);
const results = document.getElementById("results");
const search = document.getElementById("search");
const topicSelect = document.getElementById("topic");
const suiteSelect = document.getElementById("suite");
const kindSelect = document.getElementById("kind");
const count = document.getElementById("count");
const text = value => value == null ? "" : typeof value === "string" ? value : JSON.stringify(value);
const fold = value => text(value).normalize("NFD").replace(/\p{Diacritic}/gu, "")
  .replace(/[đĐ]/g, ch => ch === "Đ" ? "D" : "d").toLocaleLowerCase("vi");
const unique = values => [...new Set(values.filter(Boolean).map(text))].sort((a,b) => a.localeCompare(b,"vi"));
const sources = {rhe:"Quy định đại học", review:"Nhận xét về quán ăn và điện thoại",
  xquad:"Kiến thức phổ thông", faq:"Hỏi đáp của các đơn vị"};
const kinds = {lookup:"Tra cứu thông tin", yes:"Có căn cứ trả lời “Có”",
  no:"Có căn cứ trả lời “Không”", withheld:"Đã bỏ tài liệu chứa đáp án"};
function addOptions(select, values, label) {
  for (const value of unique(values)) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label(value);
    select.append(option);
  }
}
addOptions(topicSelect, data.cases.map(row => row.dataset), value => sources[value]);
addOptions(suiteSelect, data.cases.map(row => row.suite), value => "Bộ " + value + " câu");
addOptions(kindSelect, data.cases.map(row => row.kind), value => kinds[value]);
function makeLink(url, label) {
  if (typeof url !== "string" || !/^https?:\/\//i.test(url)) return null;
  const link = document.createElement("a");
  link.href = url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = label;
  return link;
}
function addDisclosure(parent, heading, values) {
  if (values == null || values === "" || (Array.isArray(values) && values.length === 0)) return;
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = heading;
  details.append(summary);
  const parts = Array.isArray(values) ? values : [values];
  for (const value of parts) {
    const block = document.createElement("p");
    block.className = "answer";
    block.textContent = typeof value === "object" ? text(value.text || value.answer || value.excerpt || value.note || value) : value;
    details.append(block);
  }
  parent.append(details);
}
function openOnce(details, renderContent) {
  function onToggle() {
    if (!details.open) return;
    details.removeEventListener("toggle", onToggle);
    renderContent();
  }
  details.addEventListener("toggle", onToggle);
}
function foundDocument(id, referenceIds, verification) {
  const note = data.items[id];
  const entry = document.createElement("li");
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = note.title || "Tài liệu không có tiêu đề";
  if (referenceIds.has(id)) {
    const marker = document.createElement("span");
    marker.className = "found-reference";
    marker.textContent = "Tài liệu đối chiếu";
    summary.append(marker);
  }
  details.append(summary);
  openOnce(details, () => {
    if (verification) {
      const label = document.createElement("p");
      label.textContent = "Bộ đọc trả lời “" + (verification.answer === "yes" ? "Có" : "Không") + "”. Phần trích được hiển thị lúc tìm kiếm";
      details.append(label);
      for (const quote of verification.quotes) {
        const excerpt = document.createElement("blockquote");
        excerpt.textContent = quote;
        details.append(excerpt);
      }
    }
    const body = document.createElement("p");
    body.className = "answer";
    body.textContent = note.note || note.description || "Không có nội dung để xem.";
    details.append(body);
    const source = makeLink(note.source_url, "Mở nguồn tài liệu");
    if (source) details.append(source);
  });
  entry.append(details);
  return entry;
}
function addFoundDocuments(parent, row) {
  const position = data.positions && data.positions[row.id];
  if (!position) return;
  const details = document.createElement("details");
  details.className = "found-documents";
  const summary = document.createElement("summary");
  summary.textContent = "Xem tài liệu mà ứng dụng đã tìm";
  details.append(summary);
  openOnce(details, () => {
    const referenceIds = new Set(row.accept || []);
    const groups = [
      ["Tìm mặc định", position.default],
      ["Sau khi bấm Tìm gần đúng", position.offered ? position.approx : null],
      ["Tối đa ba tài liệu ban đầu và hai tài liệu bổ sung từ QLVB", position.three_plus_two],
    ];
    if (position.qlvb) groups.push(["Chỉ dùng cách tìm của QLVB", position.qlvb]);
    if (position.quote) groups.push(["Khi bật trích dẫn", position.quote, position.checks]);
    for (const [heading, ids, checks] of groups) {
      const group = document.createElement("section");
      group.className = "found-group";
      const title = document.createElement("h3");
      title.textContent = heading;
      group.append(title);
      if (ids && ids.length) {
        const list = document.createElement("ol");
        list.className = "found-list";
        for (const id of ids) list.append(foundDocument(id, referenceIds, checks?.[id]));
        group.append(list);
      } else {
        const status = document.createElement("p");
        status.className = "muted";
        status.textContent = ids === null ? "Ứng dụng không hiện nút Tìm gần đúng cho câu này."
          : "Không có tài liệu trong lượt này.";
        group.append(status);
      }
      details.append(group);
    }
  });
  parent.append(details);
}
function render() {
  const query = fold(search.value.trim());
  const topic = topicSelect.value;
  const suite = suiteSelect.value;
  const kind = kindSelect.value;
  const rows = data.cases.filter(row => {
    const rowSuite = row.suite || row.topic || row.category || "";
    const rowTopic = row.dataset;
    return (!topic || text(rowTopic) === topic)
      && (!suite || text(row.suite || "") === suite)
      && (!kind || text(row.kind) === kind)
      && (!query || [row.query,row.title,row.suite,row.topic,row.category,row.dataset,
        row.context_label,row.source_name,row.source_id,row.locator,sources[row.dataset],kinds[row.kind]]
        .some(value => fold(value).includes(query)));
  });
  count.textContent = "Hiện " + rows.length + " / " + data.cases.length + " câu hỏi";
  results.replaceChildren();
  if (!rows.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "Không tìm thấy câu phù hợp. Thử từ khóa khác hoặc xóa bộ lọc.";
    results.append(empty);
    return;
  }
  for (const row of rows) {
    const card = document.createElement("article");
    card.className = "card";
    card.id = text(row.id);
    const meta = document.createElement("div");
    meta.className = "meta";
    for (const value of [sources[row.dataset], "Bộ " + row.suite + " câu", kinds[row.kind]]) {
      if (!value) continue;
      const span = document.createElement("span");
      span.textContent = text(value);
      meta.append(span);
    }
    const question = document.createElement("h2");
    question.className = "question";
    question.textContent = row.query || row.title || "(Chưa có câu hỏi)";
    card.append(meta, question);
    const links = document.createElement("div");
    links.className = "links";
    const source = makeLink(row.source_url, row.source_name || "Mở nguồn câu hỏi");
    if (source) links.append(source);
    const answerSource = row.answer_source_url && row.answer_source_url !== row.source_url
      ? makeLink(row.answer_source_url, row.answer_source_name || "Mở nguồn đáp án")
      : null;
    if (answerSource) links.append(answerSource);
    if (links.childNodes.length) card.append(links);
    addFoundDocuments(card, row);
    addDisclosure(card, row.kind === "withheld" ? "Xem đáp án của nguồn đã bỏ khỏi kho" : "Xem đáp án", row.answers);
    addDisclosure(card, row.pilot ? "Đọc ghi chú tóm tắt từ trang hỏi đáp" : "Đọc đoạn làm căn cứ", row.evidence);
    addDisclosure(card, "Xem vị trí câu hỏi trong nguồn", [row.locator, "Mã đối chiếu " + row.id]);
    results.append(card);
  }
}
for (const control of [search,topicSelect,suiteSelect,kindSelect]) control.addEventListener("input", render);
for (const control of [topicSelect,suiteSelect,kindSelect]) control.addEventListener("change", render);
render();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
