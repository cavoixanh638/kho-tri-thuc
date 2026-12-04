"""Build a self-contained Vietnamese QA catalog from a local benchmark corpus."""

import argparse
import hashlib
import json
from pathlib import Path


RANKINGS = ("default", "approximate", "qlvb", "three_plus_two")


def read_positions(path, cases, items, corpus_sha=None):
    case_ids = {case["id"] for case in cases}
    positions = {}
    with path.open(encoding="utf-8-sig") as source:
        for number, line in enumerate(source, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            case_id = row["id"]
            if corpus_sha is not None and row.get("corpus_sha256") != corpus_sha:
                raise ValueError(f"{path}:{number} dùng kết quả của một bản kho khác")
            if case_id not in case_ids or case_id in positions:
                raise ValueError(f"{path}:{number} có mã câu hỏi lạ hoặc bị lặp")
            ranks = {}
            for field in RANKINGS:
                if field not in row or row[field] is None:
                    continue
                ids = row[field]
                if (not isinstance(ids, list) or len(ids) > 5
                        or any(not isinstance(note_id, str) or note_id not in items for note_id in ids)
                        or len(ids) != len(set(ids))):
                    raise ValueError(f"{path}:{number} có danh sách {field} không hợp lệ")
                ranks[field] = ids
            positions[case_id] = ranks
    if positions.keys() != case_ids:
        raise ValueError(f"{path} thiếu kết quả của một số câu")
    return positions


def build_html(corpus, positions_path=None, corpus_sha=None):
    cases = corpus["cases"]
    items = {item["id"]: item for item in corpus["items"]}
    data = {
        "cases": cases,
        "items": items,
        "positions": read_positions(positions_path, cases, items, corpus_sha) if positions_path else None,
    }
    # JSON inside a script element must never contain a literal markup opener.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return TEMPLATE.replace("__CATALOG_DATA__", payload, 1)


TEMPLATE = r"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Tra cứu câu hỏi tiếng Việt · Kho Tri Thức</title>
<style>
:root { color-scheme:light; --paper:#f4f2eb; --surface:#fff; --ink:#202920; --muted:#586257; --line:#ccd1c7; --accent:#24583e; --quote:#edf3ea; }
* { box-sizing:border-box; }
body { margin:0; background:var(--paper); color:var(--ink); font:1rem/1.55 system-ui,"Segoe UI",sans-serif; }
main { width:min(100% - 2rem, 62rem); margin:auto; padding:2rem 0 3rem; }
header { border-top:4px solid var(--accent); border-bottom:1px solid var(--line); margin-bottom:1rem; padding:1.15rem 0 .9rem; }
h1 { margin:0; font:700 clamp(1.45rem,4vw,1.9rem)/1.2 Georgia,serif; }
h2,h3 { margin:0 0 .4rem; font-size:1rem; }
p { margin:.35rem 0; }
label { display:block; margin:0 0 .35rem; font-weight:600; }
input,select,button { min-height:2.65rem; border:1px solid var(--line); border-radius:.25rem; background:var(--surface); color:inherit; font:inherit; padding:.45rem .65rem; }
input,select { width:100%; }
button:not(:disabled),summary { cursor:pointer; }
button:disabled { opacity:.6; }
:focus-visible { outline:3px solid var(--accent); outline-offset:3px; }
.filters { display:grid; grid-template-columns:2fr 1fr 1fr; gap:.75rem; }
.filters > div { min-width:0; }
.pagination { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:.6rem; padding:.85rem 0; }
.pagination span { font-variant-numeric:tabular-nums; }
.page-controls { display:flex; align-items:center; gap:.45rem; }
.muted { color:var(--muted); }
.case { border-top:1px solid var(--line); background:var(--surface); }
.case:last-child { border-bottom:1px solid var(--line); }
.case > summary { list-style-position:outside; margin-left:2rem; padding:.85rem 1rem .85rem .15rem; }
.case > summary::marker { color:var(--accent); }
.case[open] > summary { background:var(--surface); }
.question { font-weight:650; overflow-wrap:anywhere; }
.meta { display:block; color:var(--muted); font-size:.875rem; overflow-wrap:anywhere; margin-top:.2rem; }
.details { padding:.3rem 1.25rem 1.25rem 2.15rem; overflow-wrap:anywhere; }
.details section { margin-bottom:1rem; }
.text { white-space:pre-wrap; }
.source-links { display:flex; flex-wrap:wrap; gap:.6rem 1.15rem; }
a { color:var(--accent); text-underline-offset:.18em; }
blockquote { margin:.4rem 0; border-left:3px solid var(--accent); padding:.6rem .75rem; background:var(--quote); }
.disclosure { border-top:1px solid var(--line); padding:.5rem 0; }
.disclosure summary { padding:.25rem 0; font-weight:600; }
dl { margin:.45rem 0; }
dt { font-weight:600; }
dd { margin:0 0 .4rem; color:var(--muted); }
ol { margin:.5rem 0; padding-left:1.6rem; }
li + li { margin-top:.35rem; }
.choices { list-style-type:upper-alpha; }
.correct { font-weight:700; color:var(--accent); }
.rankings { margin-top:.7rem; display:grid; grid-template-columns:1fr 1fr; gap:.75rem 1rem; }
.rankings section { margin:0; padding-top:.5rem; border-top:1px solid var(--line); }
.rankings summary { font-weight:500; }
.empty { border:1px solid var(--line); padding:1rem; background:var(--surface); }
@media (max-width:43rem) { .filters { grid-template-columns:1fr 1fr; } .filters > div:first-child { grid-column:1/-1; } }
@media (max-width:28rem) { main { width:calc(100% - 1.2rem); padding-top:.7rem; } .rankings { grid-template-columns:1fr; } .details { padding-left:1rem; } }
</style>
</head>
<body>
<main>
  <header>
    <h1 id="title">Tra cứu câu hỏi tiếng Việt</h1>
    <p class="muted">Kho Tri Thức · Đáp án và căn cứ từ nguồn công khai</p>
  </header>
  <section class="filters" aria-label="Bộ lọc câu hỏi">
    <div><label for="search">Tìm từ khóa</label><input id="search" type="search" placeholder="Có thể gõ không dấu"></div>
    <div><label for="source">Nguồn</label><select id="source"><option value="">Tất cả nguồn</option></select></div>
    <div><label for="kind">Loại câu</label><select id="kind"><option value="">Tất cả loại</option></select></div>
  </section>
  <nav class="pagination" aria-label="Trang câu hỏi">
    <span id="count" class="muted" role="status"></span>
    <div class="page-controls">
      <button id="prev" type="button">Trang trước</button>
      <span id="page"></span>
      <button id="next" type="button">Trang sau</button>
    </div>
  </nav>
  <section id="results" aria-label="Danh sách câu hỏi"></section>
  <noscript><p>Hãy bật JavaScript để mở danh mục ngoại tuyến.</p></noscript>
</main>
<script type="application/json" id="catalog-data">__CATALOG_DATA__</script>
<script>
"use strict";
const byId = id => document.getElementById(id);
const data = JSON.parse(byId("catalog-data").textContent);
const items = new Map(Object.entries(data.items));
const positions = new Map(Object.entries(data.positions ?? {}));
const search = byId("search");
const source = byId("source");
const kind = byId("kind");
const results = byId("results");
const prev = byId("prev");
const next = byId("next");
const number = new Intl.NumberFormat("vi-VN");
const pageSize = 16;
let page = 0;

const kinds = new Map([
  ["lookup", "Tra cứu"], ["yes", "Có"], ["no", "Không"], ["withheld", "Đã giữ nguồn ngoài kho"],
]);
const categories = {education:"Giáo dục", electronics:"Điện tử và công nghệ", everyday:"Đời sống", services:"Dịch vụ", travel:"Du lịch"};
const locatorLabels = {file:"Tệp", id:"Mã gốc", split:"Tập dữ liệu", article:"Chỉ số bài", paragraph:"Chỉ số đoạn",
  question:"Chỉ số câu", question_number:"Câu số", line:"Dòng (đếm từ 1)", row:"Chỉ số dòng (đếm từ 0)", revision:"Phiên bản"};
const evidenceTypes = {published_span:"Tác giả đánh dấu vị trí đáp án trong đoạn.",
  published_answer:"Trang hỏi đáp cung cấp trực tiếp câu trả lời.",
  passage_with_correct_choice:"Tác giả chỉ định một trong bốn lựa chọn là đáp án cho đoạn này."};
const rankingNames = [
  ["default", "Tìm mặc định"], ["approximate", "Tìm gần đúng khi có nút"],
  ["qlvb", "Tìm theo cách của QLVB"], ["three_plus_two", "Ba mục của app, xem thêm hai mục"],
];
const asText = value => typeof value === "string" ? value : JSON.stringify(value) ?? "";
const fold = value => asText(value).toLocaleLowerCase("vi").normalize("NFD")
  .replace(/\p{M}/gu, "").replaceAll("đ", "d").replace(/[^\p{L}\p{N}]+/gu, " ").trim();
const indexed = data.cases.map(row => ({
  row,
  searchable: fold([row.id, row.query, row.source_name, categories[row.category], row.group,
    ...(row.answers ?? []), ...(row.choices ?? [])].filter(Boolean).join(" ")),
}));

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = asText(value);
  if (className) node.className = className;
  return node;
}

function section(parent, label) {
  const block = element("section");
  block.append(element("h3", label));
  parent.append(block);
  return block;
}

function disclosure(parent, label, fill) {
  const details = element("details", undefined, "disclosure");
  details.append(element("summary", label));
  function firstOpen() {
    if (!details.open) return;
    details.removeEventListener("toggle", firstOpen);
    fill(details);
  }
  details.addEventListener("toggle", firstOpen);
  parent.append(details);
  return details;
}

function link(raw, label) {
  if (typeof raw !== "string" || !/^https?:\/\//i.test(raw)) return null;
  try {
    const url = new URL(raw);
    if (!["https:", "http:"].includes(url.protocol) || !url.hostname || url.username || url.password) return null;
    const node = element("a", label);
    node.href = url.href;
    node.target = "_blank";
    node.rel = "noopener noreferrer";
    return node;
  } catch {
    return null;
  }
}

function appendRanks(parent, row) {
  const ranks = positions.get(row.id);
  if (!ranks) {
    if (data.positions) parent.append(element("p", "Chưa có kết quả đo cho câu này.", "muted"));
    return;
  }
  disclosure(parent, "Xem thứ hạng tìm kiếm", details => {
    const grid = element("div", undefined, "rankings");
    for (const [field, label] of rankingNames) {
      const block = section(grid, label);
      if (!(field in ranks)) {
        block.append(element("p", "Chưa có số đo.", "muted"));
      } else if (!ranks[field].length) {
        block.append(element("p", "Không trả về ghi chú.", "muted"));
      } else {
        const list = element("ol");
        for (const id of ranks[field]) {
          const item = items.get(id);
          const entry = element("li");
          const matched = (row.accept ?? []).includes(id) ? " · ghi chú đối chiếu" : "";
          disclosure(entry, `${item.title || id}${matched}`, details => {
            details.append(element("p", id, "meta"), element("p", item.note, "text"));
          });
          list.append(entry);
        }
        block.append(list);
      }
    }
    details.append(grid);
  });
}

function appendDetails(parent, row) {
  const content = element("div", undefined, "details");
  if (row.choices?.length) {
    const list = element("ol", undefined, "choices");
    row.choices.forEach((choice, index) => {
      const correct = index + 1 === row.correct_choice;
      const option = element("li", undefined, correct ? "correct" : "");
      if (correct) option.append(element("strong", "Đáp án đúng — "));
      option.append(element("span", choice, "text"));
      list.append(option);
    });
    section(content, "Các lựa chọn trong nguồn").append(list);
  }
  if (!row.choices?.length) {
    const answer = section(content, "Đáp án theo nguồn");
    for (const value of row.answers ?? []) answer.append(element("p", value, "text"));
  }

  const evidence = section(content, "Căn cứ đối chiếu");
  const reference = items.get(row.reference_doc);
  if (row.kind === "withheld") {
    evidence.append(element("p", "Tài liệu chứa đáp án được giữ ngoài kho khi đo tìm kiếm. Văn bản gốc vẫn có thể đọc bên dưới.", "muted"));
  } else if (reference) {
    evidence.append(element("p", reference.title, "question"), element("p", row.reference_doc, "meta"));
  }
  if (row.answers?.includes(row.reference_note)) {
    evidence.append(element("p", "Phần đáp án ở trên là toàn văn câu trả lời của nguồn.", "muted"));
  } else if (row.reference_note) {
    disclosure(evidence, "Đọc nguyên đoạn nguồn", details => {
      const passage = element("p", undefined, "text");
      const span = row.spans?.[0];
      if (span) {
        // The original offsets count Unicode code points; JavaScript strings index UTF-16 units.
        const chars = Array.from(row.reference_note);
        passage.append(chars.slice(0, span.start).join(""), element("mark", span.text),
          chars.slice(span.start + Array.from(span.text).length).join(""));
      } else {
        passage.textContent = row.reference_note;
      }
      details.append(passage);
    });
  }

  const links = element("p", undefined, "source-links");
  const datasetLink = link(row.source_url, "Mở nguồn câu hỏi");
  const originalLink = row.origin_url !== row.source_url ? link(row.origin_url, "Mở tài liệu gốc") : null;
  if (datasetLink) links.append(datasetLink);
  if (originalLink) links.append(originalLink);
  if (row.dataset === "webfaq") {
    links.append(link("https://huggingface.co/datasets/PaDaS-Lab/webfaq/blob/692dd5d911a9f0172215e82e5fa1fb1fc2cc9c6e/data/vie.jsonl", "Bản lưu WebFAQ"));
  }
  if (links.childElementCount) content.append(links);
  if (row.locator || row.evidence_type) {
    disclosure(content, "Vị trí trong nguồn", details => {
      if (row.locator && typeof row.locator === "object") {
        const list = element("dl");
        for (const [key, value] of Object.entries(row.locator)) {
          list.append(element("dt", locatorLabels[key] || key), element("dd", value));
        }
        details.append(list);
      } else if (row.locator) {
        details.append(element("p", row.locator, "text"));
      }
      if (evidenceTypes[row.evidence_type]) details.append(element("p", evidenceTypes[row.evidence_type], "meta"));
    });
  }
  appendRanks(content, row);
  parent.append(content);
}

function renderCase(row) {
  const label = [row.source_name || row.dataset, kinds.get(row.kind), categories[row.category], row.id].filter(Boolean).join(" · ");
  const details = disclosure(results, row.query, parent => appendDetails(parent, row));
  details.className = "case";
  details.firstChild.replaceChildren(element("span", row.query, "question"), element("span", label, "meta"));
}

function render() {
  const terms = fold(search.value).split(" ").filter(Boolean);
  const matches = indexed.filter(({row, searchable}) =>
    (!source.value || source.value === row.dataset) && (!kind.value || kind.value === row.kind)
    && terms.every(term => searchable.includes(term)));
  const pages = Math.ceil(matches.length / pageSize);
  page = Math.min(page, Math.max(0, pages - 1));
  const start = page * pageSize;
  const shown = matches.slice(start, start + pageSize);
  prev.disabled = page === 0;
  next.disabled = page + 1 >= pages;
  byId("page").textContent = pages ? `${number.format(page + 1)} / ${number.format(pages)}` : "";
  byId("count").textContent = shown.length
    ? `${number.format(start + 1)}–${number.format(start + shown.length)} trong ${number.format(matches.length)} câu`
    : "0 câu phù hợp";
  results.replaceChildren();
  if (!shown.length) results.append(element("p", "Thử từ khóa khác hoặc mở rộng bộ lọc.", "empty"));
  for (const {row} of shown) renderCase(row);
}

function addOption(select, value, label) {
  const option = element("option", label);
  option.value = value;
  select.append(option);
}

const sources = new Map(data.cases.map(row => [row.dataset, row.source_name || row.dataset]));
for (const [value, label] of [...sources].sort((a, b) => a[1].localeCompare(b[1], "vi"))) {
  addOption(source, value, label);
}
for (const [value, label] of kinds) addOption(kind, value, label);
byId("title").textContent = `${number.format(data.cases.length)} câu hỏi tiếng Việt`;
function resetPage() {
  page = 0;
  render();
}
search.addEventListener("input", resetPage);
source.addEventListener("change", resetPage);
kind.addEventListener("change", resetPage);
prev.addEventListener("click", () => { page -= 1; render(); });
next.addEventListener("click", () => { page += 1; render(); });
render();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--positions", type=Path)
    args = parser.parse_args()
    content = args.corpus.read_bytes()
    corpus = json.loads(content.decode("utf-8-sig"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    page = build_html(corpus, args.positions, hashlib.sha256(content).hexdigest())
    args.out.write_text(page, encoding="utf-8", newline="\n")
    print(f"{len(corpus['cases'])} câu · {args.out}")


if __name__ == "__main__":
    main()
