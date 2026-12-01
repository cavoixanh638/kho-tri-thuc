#!/usr/bin/env node
"use strict";

const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");

const LANES = ["early", "previous", "universal", "slot_previous", "slot_universal"];
const DEPTHS = [1, 3, 5];
const PRIOR_PASSAGE_POLICY = "7dd54ed5a47d6c89adcf37eeb70472988f8013cbd287fad76df3759db83a24cf";
// The published base policy 2efbf91f…59f840 adds one reciprocal square-root rank per lane.
const HASH = /^[0-9a-f]{64}$/;
const REPLICATES = 10000;
const SEED = 20261201;

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function readArtifact(path) {
  const bytes = readFileSync(path);
  return {
    data: JSON.parse(bytes.toString("utf8").replace(/^\uFEFF/, "")),
    sha256: createHash("sha256").update(bytes).digest("hex"),
  };
}

function byId(entries, name) {
  check(Array.isArray(entries), `${name}: expected an array`);
  const map = new Map();
  for (const entry of entries) {
    check(typeof entry?.id === "string" && entry.id.length > 0, `${name}: invalid ID`);
    check(!map.has(entry.id), `${name}: duplicate ID ${entry.id}`);
    map.set(entry.id, entry);
  }
  return map;
}

function checkPage(page, itemIds, limit, name) {
  check(Array.isArray(page) && page.length <= limit, `${name}: invalid list length`);
  check(new Set(page).size === page.length, `${name}: duplicate document`);
  check(page.every(id => itemIds.has(id)), `${name}: document absent from corpus`);
}

function sameOrder(left, right) {
  return left.length === right.length && left.every((id, i) => id === right[i]);
}

function frozenUniversal(signal, itemIds) {
  const { id, ids, logits, app, qlvb } = signal;
  checkPage(app, itemIds, 25, `${id}/signals.app`);
  checkPage(qlvb, itemIds, 25, `${id}/signals.qlvb`);
  checkPage(ids, itemIds, 11, `${id}/signals.ids`);
  const pool = [...new Set([...qlvb.slice(0, 8), ...app.slice(0, 3)])];
  check(sameOrder(ids, pool), `${id}: inconsistent historical candidate pool`);
  check(Array.isArray(logits) && logits.length === ids.length && logits.every(Number.isFinite),
    `${id}/signals.logits: inconsistent scores`);
  const rankBonus = (list, doc) => {
    const position = list.indexOf(doc);
    return position < 0 ? 0 : 1 / Math.sqrt(position + 1);
  };
  const scored = ids.map((doc, i) => ({
    doc, i, score: logits[i] + rankBonus(app, doc) + rankBonus(qlvb, doc),
  }));
  scored.sort((left, right) => right.score - left.score || left.i - right.i);
  return scored.slice(0, 5).map(({ doc }) => doc);
}

function checkSlot(base, slot, label) {
  const protectedPrefix = base.slice(0, 4);
  check(sameOrder(protectedPrefix, slot.slice(0, protectedPrefix.length)), `${label}: changed prefix`);
  const fits = slot.length >= base.length && slot.length <= Math.min(base.length + 1, 5);
  check(fits, `${label}: only a fifth-place replacement or a single append is allowed`);
}

function checkOtherPage(row, signal) {
  if (!row.early.length) {
    check(sameOrder(row.other_three, row.previous), `${row.id}: empty early page must open previous`);
    return;
  }
  const remaining = new Map();
  signal.ids.forEach((id, i) => {
    if (!row.early.includes(id)) remaining.set(id, signal.logits[i]);
  });
  const scores = [...remaining.values()].sort((left, right) => right - left).slice(0, 3);
  check(row.other_three.length === scores.length, `${row.id}: wrong number of additional documents`);
  check(row.other_three.every((id, i) => remaining.has(id) && remaining.get(id) === scores[i]),
    `${row.id}: additional documents do not follow descending raw BGE scores`);
}

function emptyCounts() {
  return { supported: 0, missing: 0, hit1: 0, hit3: 0, hit5: 0, missing_shown: 0, missing_empty: 0 };
}

// For each ordered pair, the later lane is the candidate and the earlier one the comparator.
const PAIRS = LANES.flatMap((candidate, i) => LANES.slice(0, i).map(baseline => ({
  candidate, baseline, name: `${candidate}_vs_${baseline}`,
})));

function emptyGroup() {
  return {
    questions: 0,
    counts: Object.fromEntries(LANES.map(lane => [lane, emptyCounts()])),
    paired_hit5: Object.fromEntries(PAIRS.map(({ name }) => [name, { gained: 0, lost: 0 }])),
    ever_other_three: { supported: 0, missing: 0, hit_either_page: 0, additional_hits_after_early: 0,
      missing_seen_on_either_page: 0 },
  };
}

function accumulate(group, row, supported, ranks, everHit) {
  group.questions++;
  for (const lane of LANES) {
    const counts = group.counts[lane];
    if (supported) {
      counts.supported++;
      for (const depth of DEPTHS) counts[`hit${depth}`] += Number(ranks[lane] <= depth);
    } else {
      counts.missing++;
      if (row[lane].length) counts.missing_shown++;
      else counts.missing_empty++;
    }
  }
  if (supported) {
    for (const { candidate, baseline, name } of PAIRS) {
      const newHit = ranks[candidate] <= 5, oldHit = ranks[baseline] <= 5;
      group.paired_hit5[name].gained += Number(newHit && !oldHit);
      group.paired_hit5[name].lost += Number(oldHit && !newHit);
    }
  }
  const ever = group.ever_other_three;
  if (supported) {
    ever.supported++;
    ever.hit_either_page += Number(everHit);
    ever.additional_hits_after_early += Number(everHit && ranks.early > 5);
  } else {
    ever.missing++;
    ever.missing_seen_on_either_page += Number(row.early.length > 0 || row.other_three.length > 0);
  }
}

function bootstrap(clusters) {
  const ordered = [...clusters.keys()].sort().map(key => clusters.get(key));
  const output = {
    unit: "reference_doc", supported_reference_groups: ordered.length, replicates: REPLICATES, seed: SEED,
    note: "Chênh lệch điểm phần trăm hit@5 trên câu có nguồn. Lấy mẫu lại các cụm ghi chú và giữ các câu cùng cụm. Kho cá nhân cần được đánh giá riêng.",
  };
  if (!ordered.length) return { ...output, estimates: null };
  let state = SEED;
  function drawIndex() {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return Math.floor((state / 0x100000000) * ordered.length);
  }
  const samples = { universal: [], previous: [] };
  for (let replicate = 0; replicate < REPLICATES; replicate++) {
    let n = 0, universal = 0, previous = 0;
    for (let draw = 0; draw < ordered.length; draw++) {
      const cluster = ordered[drawIndex()];
      n += cluster.n;
      universal += cluster.universal;
      previous += cluster.previous;
    }
    samples.universal.push(100 * universal / n);
    samples.previous.push(100 * previous / n);
  }
  function percentile(values, fraction) {
    const p = (values.length - 1) * fraction, lower = Math.floor(p), upper = Math.ceil(p);
    return values[lower] + (values[upper] - values[lower]) * (p - lower);
  }
  const total = ordered.reduce((n, c) => n + c.n, 0);
  const rounded = value => Number(value.toFixed(4));
  const estimates = {};
  for (const baseline of Object.keys(samples)) {
    const sorted = samples[baseline].sort((a, b) => a - b);
    estimates[`slot_universal_vs_${baseline}`] = {
      delta_pp: rounded(100 * ordered.reduce((sum, c) => sum + c[baseline], 0) / total),
      percentile_95_pp: [rounded(percentile(sorted, 0.025)), rounded(percentile(sorted, 0.975))],
      discordant_reference_groups: ordered.filter(c => c[`${baseline}_discordant`]).length,
    };
  }
  return { ...output, estimates };
}

function verifyArtifacts(corpusFile, rowsFile, summaryFile, priorFile, signalsFile) {
  const corpus = corpusFile.data, receipt = rowsFile.data, summary = summaryFile.data;
  const prior = priorFile.data, signals = signalsFile.data;
  for (const [name, artifact] of Object.entries({ receipt, summary, prior, signals })) {
    check(artifact.corpus_sha256 === corpusFile.sha256, `${name}: corpus SHA-256 mismatch`);
  }
  check(HASH.test(receipt.policy_sha256) && receipt.policy_sha256 === summary.policy_sha256,
    "new receipt and summary must share the same policy SHA-256");
  check(prior.policy_sha256 === PRIOR_PASSAGE_POLICY, "unexpected historical passage policy");
  const cases = byId(corpus.cases, "corpus cases"), items = byId(corpus.items, "corpus items");
  const rows = byId(receipt.rows, "new rows"), baseline = byId(prior.rows, "prior rows");
  const signalRows = byId(signals.cases, "historical signals");
  for (const map of [rows, baseline, signalRows]) {
    check(map.size === cases.size && [...cases.keys()].every(id => map.has(id)), "case IDs differ");
  }
  // Check the policy outputs before reading any gold labels.
  for (const [id, row] of rows) {
    const old = baseline.get(id), signal = signalRows.get(id);
    for (const lane of [...LANES, "other_three"]) checkPage(row[lane], items, 5, `${id}/${lane}`);
    check(sameOrder(row.early, old.new_page) && sameOrder(row.previous, old.new_explore),
      `${id}: early or previous differs from the prior passage receipt`);
    check(sameOrder(row.universal, frozenUniversal(signal, items)), `${id}: universal reranking differs`);
    checkSlot(row.previous, row.slot_previous, `${id}/slot_previous`);
    checkSlot(row.universal, row.slot_universal, `${id}/slot_universal`);
    checkOtherPage(row, signal);
  }

  const overall = emptyGroup(), no = emptyGroup(), sources = new Map(), clusters = new Map();
  for (const [id, question] of cases) {
    const row = rows.get(id);
    checkPage(question.accept, items, Infinity, `${id}/accept`);
    for (const key of ["dataset", "kind", "reference_doc"]) {
      check(typeof question[key] === "string" && question[key].length > 0, `${id}: missing ${key}`);
    }
    const accepted = new Set(question.accept), supported = accepted.size > 0;
    const ranks = {};
    for (const lane of LANES) {
      const i = row[lane].findIndex(doc => accepted.has(doc));
      ranks[lane] = i < 0 ? Infinity : i + 1;
    }
    const everHit = ranks.early <= 5 || row.other_three.some(doc => accepted.has(doc));
    if (!sources.has(question.dataset)) sources.set(question.dataset, emptyGroup());
    const groups = [overall, sources.get(question.dataset)];
    if (question.kind === "no") groups.push(no);
    for (const group of groups) accumulate(group, row, supported, ranks, everHit);

    if (supported) {
      const key = question.reference_doc;
      if (!clusters.has(key)) clusters.set(key, { n: 0, universal: 0, previous: 0 });
      const cluster = clusters.get(key);
      cluster.n++;
      for (const comparator of ["universal", "previous"]) {
        const delta = Number(ranks.slot_universal <= 5) - Number(ranks[comparator] <= 5);
        cluster[comparator] += delta;
        if (delta !== 0) cluster[`${comparator}_discordant`] = true;
      }
    }
  }
  for (const lane of LANES) {
    for (const [field, value] of Object.entries(overall.counts[lane])) {
      check(value === summary.counts?.[lane]?.[field], `summary.counts.${lane}.${field} differs`);
    }
  }
  return {
    ok: true, corpus_sha256: corpusFile.sha256, policy_sha256: receipt.policy_sha256,
    prior_receipt_sha256: priorFile.sha256, historical_signals_sha256: signalsFile.sha256,
    ...overall, source_count: sources.size, by_source: Object.fromEntries(sources), no,
    cluster_bootstrap: bootstrap(clusters),
  };
}

if (require.main === module) {
  try {
    const files = process.argv.slice(2);
    check(files.length === 5, "usage: node verify_expert_choices.cjs corpus.json rows.json summary.json prior-passage-positions.json historical-signals.json");
    process.stdout.write(JSON.stringify(verifyArtifacts(...files.map(readArtifact)), null, 2) + "\n");
  } catch (error) {
    process.stderr.write(`Verification failed: ${error.message}\n`);
    process.exitCode = 1;
  }
}

module.exports = { verifyArtifacts };
