import { Button, Group, NativeSelect, Stack, Text, TextInput } from '@mantine/core';
import { Fragment, useRef, useState, type SubmitEvent } from 'react';
import { highlightSearch } from './SearchHighlight';
import { groupKinds, type GroupFilter, type Groups } from './groups';
import { Empty, ErrorNotice, itemHref, Loading, PageTitle, useResource } from './views';

type Criteria = { q: string } & Record<GroupFilter, string>;
type SearchMode = { kind: 'standard' | 'expanded' } | { kind: 'other-sources'; detail: string };
type Cursor = { score: number | string; item_id: string };
type Evidence = { source: string; snippet: string; locator?: unknown; provenance?: unknown };
type Verification = { answer: 'yes' | 'no'; quotes: string[] };
type Result = {
  item_id: string;
  title: string;
  score: number | string;
  evidence: Evidence[];
  verification?: Verification;
};
type SearchPage = {
  results: Result[];
  next_cursor: Cursor | null;
  match_kind?: 'standard' | 'partial' | 'other_sources';
  ranking?: 'lexical' | 'bge' | 'deep_context' | 'local_lexical' | 'local_bge';
  can_expand?: boolean;
  quote_check?: { status: 'checked' | 'unavailable' };
  evidence_status?: 'insufficient';
};

const sourceLabels: Record<string, string> = {
  item: 'Mục thư viện',
  title: 'Tiêu đề',
  note: 'Ghi chú',
  description: 'Mô tả',
  derived: 'Nội dung đã trích',
  derived_content: 'Nội dung đã trích',
  capture: 'Lượt tiếp nhận',
  capture_annotation: 'Ghi chú kèm lượt gửi',
};

function criteriaFor(params = new URLSearchParams()): Criteria {
  return {
    q: params.get('q') ?? '',
    topic_id: params.get('topic_id') ?? '',
    project_id: params.get('project_id') ?? '',
    tag_id: params.get('tag_id') ?? '',
  };
}

function hasCriteria(criteria: Criteria) {
  return Boolean(criteria.q.trim() || groupKinds.some((group) => criteria[group.filter]));
}

function parameters(criteria: Criteria, mode: SearchMode = { kind: 'standard' }) {
  const params = new URLSearchParams({ q: criteria.q.trim() });
  for (const group of groupKinds) {
    if (criteria[group.filter]) params.set(group.filter, criteria[group.filter]);
  }
  if (mode.kind === 'expanded') params.set('expand', 'true');
  if (mode.kind === 'other-sources') {
    params.set('other_sources', 'true');
    if (mode.detail) params.set('detail', mode.detail);
  }
  return params;
}

function searchHref(criteria: Criteria, mode?: SearchMode) {
  return `#/tim-kiem?${parameters(criteria, mode)}`;
}

function formatLocator(value: unknown) {
  if (typeof value === 'string') return value;
  if (value && typeof value === 'object') {
    if ('page' in value && typeof value.page === 'number') return `Trang ${value.page}`;
    if ('sheet' in value && typeof value.sheet === 'string') return `Trang tính ${value.sheet}`;
  }
}

function deepLocator(value: unknown) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return;
  const loc = value as Record<string, unknown>;
  if (loc.schema_version !== undefined && loc.schema_version !== 1) return;
  const fields: string[] = [];
  const positive = (n: unknown) => typeof n === 'number' && Number.isSafeInteger(n) && n > 0;
  const text = (s: unknown) => typeof s === 'string' && !/[<>]/.test(s) ? s.trim().slice(0, 160) : '';
  if (positive(loc.page)) fields.push(`Trang ${loc.page}`);
  if (text(loc.sheet)) fields.push(`Trang tính ${text(loc.sheet)}`);
  if (positive(loc.row)) fields.push(`Dòng ${loc.row}`);
  if (text(loc.section)) fields.push(text(loc.section));
  if (positive(loc.block)) fields.push(`Đoạn ${loc.block}`);
  const start = loc.start_seconds;
  const end = loc.end_seconds;
  if (typeof start === 'number' && Number.isFinite(start) && start >= 0 && start <= 1e9 &&
      !('start_ms' in loc) && (end === undefined || (typeof end === 'number' && Number.isFinite(end) && end >= start))) {
    const seconds = Math.floor(start);
    const clock = [Math.floor(seconds / 60) % 60, seconds % 60];
    if (seconds >= 3600) clock.unshift(Math.floor(seconds / 3600));
    fields.push(clock.map(n => String(n).padStart(2, '0')).join(':'));
  }
  if (positive(loc.cue)) fields.push(`Phụ đề ${loc.cue}`);
  return fields.join(' · ');
}

function SearchHighlighted({ text, query }: { text: string; query: string }) {
  return <>{highlightSearch(text, query).map((part, index) => part.match
    ? <mark key={index}>{part.text}</mark>
    : <Fragment key={index}>{part.text}</Fragment>)}</>;
}

function ResultEvidence({ result, checked, query, deep = false }: { result: Result; checked: boolean; query: string; deep?: boolean }) {
  const verification = checked && result.verification;
  if (verification) {
    return <div className="search-evidence search-verification">
      <p>Câu trả lời theo nguồn <strong>{verification.answer === 'yes' ? 'Có' : 'Không'}</strong></p>
      <span className="list-meta">Trích nguyên văn từ mục này</span>
      {verification.quotes.map((quote, index) => <blockquote className="search-quote" cite={itemHref(result.item_id)} key={index}>
        <p>{quote}</p>
      </blockquote>)}
    </div>;
  }
  return result.evidence.map((evidence, index) => {
    const label = Object.hasOwn(sourceLabels, evidence.source) ? sourceLabels[evidence.source] : 'Nội dung đã lưu';
    const locator = deep ? deepLocator(evidence.locator) : formatLocator(evidence.locator);
    return <div className="search-evidence" key={index}>
      <span className="list-meta">{label}{locator && ` · ${locator}`}</span>
      {evidence.snippet && <p><SearchHighlighted text={evidence.snippet} query={query} /></p>}
    </div>;
  });
}

const OTHER_SOURCE_LIMIT = 5;
const DETAIL_LIMIT = 120;

function OtherSourceControls({ criteria, detail }: { criteria: Criteria; detail?: string }) {
  const [editing, setEditing] = useState(false);
  const [detailError, setDetailError] = useState<string>();
  const editButton = useRef<HTMLButtonElement>(null);
  const detailInput = useRef<HTMLInputElement>(null);
  const active = detail !== undefined;

  function closeEditor() {
    setEditing(false);
    setDetailError(undefined);
    editButton.current?.focus();
  }

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = detailInput.current?.value.trim() ?? '';
    if (Array.from(value).length > DETAIL_LIMIT) {
      setDetailError(`Nhập tối đa ${DETAIL_LIMIT} ký tự.`);
      detailInput.current?.focus();
      return;
    }
    window.location.hash = searchHref(criteria, { kind: 'other-sources', detail: value });
    closeEditor();
  }

  return <Stack gap="xs" my="sm">
    {detail && <Text size="sm" style={{ overflowWrap: 'anywhere' }}>
      Chi tiết đã nhập <strong>{detail}</strong>
    </Text>}
    <Group gap="xs">
      <Button ref={editButton} variant="default" aria-expanded={editing}
        aria-controls={editing ? 'search-other-source-form' : undefined}
        onClick={() => {
          if (editing) closeEditor();
          else if (!active) window.location.hash = searchHref(criteria, { kind: 'other-sources', detail: '' });
          else setEditing(true);
        }}>
        {active ? (detail ? 'Sửa chi tiết' : 'Thêm chi tiết') : 'Tìm nguồn khác'}
      </Button>
      {active && <Button component="a" variant="subtle" href={searchHref(criteria)}>Về kết quả ban đầu</Button>}
    </Group>
    {editing && <form id="search-other-source-form" aria-label="Tìm nguồn khác" onSubmit={submit}>
      <Stack gap="xs">
        <TextInput ref={detailInput} name="detail" label="Chi tiết còn nhớ"
          description="Không bắt buộc. Có thể nhập tên, mốc thời gian hoặc một cụm từ."
          defaultValue={detail} error={detailError} onChange={() => setDetailError(undefined)} autoFocus />
        <Group gap="xs">
          <Button type="submit">Tìm nguồn</Button>
          <Button type="button" variant="subtle" onClick={closeEditor}>Hủy</Button>
        </Group>
      </Stack>
    </form>}
  </Stack>;
}

function SearchResults({ criteria, mode }: { criteria: Criteria; mode: SearchMode }) {
  const [cursors, setCursors] = useState<(Cursor | null)[]>([null]);
  const cursor = cursors.at(-1);
  const expanded = mode.kind === 'expanded';
  const otherSources = mode.kind === 'other-sources';
  const params = parameters(criteria, mode);
  params.set('limit', otherSources ? String(OTHER_SOURCE_LIMIT) : '25');
  if (!otherSources && cursor) {
    params.set('cursor_score', String(cursor.score));
    params.set('cursor_item_id', cursor.item_id);
  }
  const results = useResource<SearchPage>(`/search?${params}`);
  const hits = otherSources ? results.data?.results.slice(0, OTHER_SOURCE_LIMIT) : results.data?.results;
  const quoteStatus = mode.kind === 'standard' ? undefined : results.data?.quote_check?.status;
  const checked = quoteStatus === 'checked';
  const unavailable = quoteStatus === 'unavailable';
  const localFallback = results.data?.ranking === 'local_lexical' || results.data?.ranking === 'local_bge';
  const partial = !quoteStatus && results.data?.match_kind === 'partial' && Boolean(hits?.length);
  const weakEvidence = otherSources && Boolean(hits?.length) && results.data?.evidence_status === 'insufficient';
  const hasQuery = Boolean(criteria.q.trim());
  const showOtherSources = otherSources || (mode.kind === 'standard' && hasQuery && results.data);

  return <section className="panel search-results" aria-labelledby="search-results-title">
    <h2 id="search-results-title">{otherSources ? 'Nguồn khác' : hasQuery ? 'Kết quả tìm kiếm' : 'Mục trong nhóm'}</h2>
    {showOtherSources && <OtherSourceControls criteria={criteria} detail={otherSources ? mode.detail : undefined} />}
    {localFallback && <p role="status">Mô hình tìm sâu chưa sẵn sàng. Ứng dụng đang dùng cách tìm dự phòng trên máy.</p>}
    {partial && <p id="search-partial-match" role="status">Ghi chú khớp một phần từ khóa</p>}
    {otherSources && hits?.length ? (weakEvidence
      ? <p id="search-other-sources-warning" role="status"><strong>Chưa đủ căn cứ để trả lời.</strong> Hãy mở các ghi chú dưới đây để kiểm tra hoặc thêm một chi tiết bạn còn nhớ.</p>
      : <p id="search-other-sources-warning">Mở từng ghi chú để kiểm tra xem nội dung có trả lời đúng câu hỏi của bạn hay không.</p>) : null}
    {unavailable && <p id="search-quote-unavailable" role="status">Chưa kiểm tra được trích dẫn. Các gợi ý trên trang này chưa được đối chiếu với câu hỏi.</p>}
    {results.error ? <ErrorNotice retry={results.retry}>Chưa tải được kết quả tìm kiếm.</ErrorNotice>
      : !hits ? <Loading label={otherSources ? 'Đang tìm nguồn khác' : expanded ? 'Đang tải kết quả tìm gần đúng' : undefined} />
        : hits.length ? <ol className="search-list"
          aria-describedby={[unavailable && 'search-quote-unavailable', partial && 'search-partial-match',
            otherSources && hits?.length && 'search-other-sources-warning'].filter(Boolean).join(' ') || undefined}>
          {hits.map((result) => <li key={result.item_id} className="search-result">
            <h3><a href={itemHref(result.item_id)}><SearchHighlighted text={result.title || 'Mở mục trong thư viện'} query={criteria.q} /></a></h3>
            <ResultEvidence result={result} checked={checked} query={criteria.q} deep={otherSources && results.data?.ranking === 'deep_context'} />
          </li>)}
        </ol> : checked
          ? <div id="search-insufficient-evidence" role="status"><Empty>Chưa tìm thấy trích dẫn đủ để trả lời trên trang này.</Empty></div>
          : <Empty>{otherSources ? 'Chưa tìm thấy nguồn khác phù hợp.' : 'Không tìm thấy mục phù hợp.'}</Empty>}
    {expanded
      ? <Button component="a" variant="subtle" href={searchHref(criteria)}>Về kết quả ban đầu</Button>
      : !otherSources && hasQuery && results.data?.can_expand && <Button component="a" variant="default"
        href={searchHref(criteria, { kind: 'expanded' })}>Tìm gần đúng</Button>}
    {!otherSources && results.data && (cursors.length > 1 || results.data.next_cursor !== null) && <nav aria-label="Phân trang" className="paging">
      <Button variant="default" disabled={cursors.length === 1} onClick={() => setCursors((current) => current.slice(0, -1))}>Trang trước</Button>
      <Button variant="default" disabled={results.data.next_cursor === null} onClick={() => {
        const next = results.data?.next_cursor;
        if (next) setCursors((current) => [...current, next]);
      }}>Trang sau</Button>
    </nav>}
  </section>;
}

export function SearchScreen({ path }: { path: string }) {
  const params = new URLSearchParams(path.split('?', 2)[1]);
  const criteria = criteriaFor(params);
  let mode: SearchMode = { kind: 'standard' };
  if (criteria.q.trim()) {
    if (params.get('other_sources') === 'true') mode = { kind: 'other-sources', detail: params.get('detail')?.trim() ?? '' };
    else if (params.get('expand') === 'true') mode = { kind: 'expanded' };
  }
  const [draft, setDraft] = useState(criteria);
  const groups = useResource<Groups>('/groups');

  function search(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (hasCriteria(draft)) window.location.hash = searchHref(draft);
  }

  return <>
    <PageTitle title="Tìm kiếm" />
    <section className="panel">
      <form className="form-stack search-form" role="search" aria-label="Tìm trong kho tri thức" onSubmit={search}>
        <div className="search-input-row">
          <TextInput type="search" label="Từ khóa" value={draft.q} onChange={(event) => {
            setDraft({ ...draft, q: event.currentTarget.value });
          }} />
          <Button type="submit" disabled={!hasCriteria(draft)}>Tìm</Button>
        </div>
        <fieldset className="search-filters">
          <legend>Thu hẹp theo nhóm</legend>
          <div className="search-filter-grid">
            {groupKinds.map((group) => <NativeSelect key={group.kind} label={group.label} value={draft[group.filter]}
              disabled={!groups.data} onChange={(event) => {
                setDraft({ ...draft, [group.filter]: event.currentTarget.value });
              }} data={[
                { value: '', label: 'Tất cả' },
                ...(groups.data?.[group.field].map((entry) => ({ value: String(entry.id), label: entry.name })) ?? []),
              ]} />)}
          </div>
        </fieldset>
        {groups.error && <ErrorNotice retry={groups.retry}>Chưa tải được nhóm.</ErrorNotice>}
        {(hasCriteria(draft) || hasCriteria(criteria)) && <div>
          <Button variant="subtle" onClick={() => {
            setDraft(criteriaFor());
            window.location.hash = '#/tim-kiem';
          }}>Xóa bộ lọc</Button>
        </div>}
      </form>
    </section>
    {hasCriteria(criteria)
      ? <SearchResults criteria={criteria} mode={mode} />
      : <section className="panel search-results" aria-label="Kết quả tìm kiếm"><Empty>Nhập từ khóa hoặc chọn một nhóm để tìm mục.</Empty></section>}
  </>;
}
