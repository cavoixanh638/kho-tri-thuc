import { Button, Skeleton } from '@mantine/core';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { ApiError, request, type Capture, type Item } from './api';

const vietnamTime = new Intl.DateTimeFormat('vi-VN', {
  timeZone: 'Asia/Ho_Chi_Minh',
  hour: '2-digit',
  minute: '2-digit',
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hourCycle: 'h23',
});

export function ServerTime({ value }: { value: string }) {
  return <time dateTime={value} title="Giờ Việt Nam (UTC+7)">{vietnamTime.format(new Date(value))}</time>;
}

export function PageTitle({ title, description }: { title: string; description?: string }) {
  return <div className="page-title">
    <h1>{title}</h1>
    {description && <p>{description}</p>}
  </div>;
}

export function ErrorNotice({ children, retry }: { children: ReactNode; retry?: () => void }) {
  return <div className="notice notice-error" role="alert">
    <span>{children}</span>
    {retry && <Button variant="default" size="compact-sm" onClick={retry}>Thử lại</Button>}
  </div>;
}

export function Loading({ label = 'Đang tải dữ liệu' }: { label?: string }) {
  return <div role="status" aria-label={label} className="loading">
    <Skeleton animate={false} h={14} w="68%" />
    <Skeleton animate={false} h={14} w="96%" />
    <Skeleton animate={false} h={14} w="80%" />
  </div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty-state">{children}</div>;
}

type Resource<T> = { path: string; data?: T; error?: boolean; refreshError?: boolean; pollingPaused?: boolean };
type ResourceOptions<T> = {
  pollWhile?: (data: T) => boolean;
  intervalMs?: number;
  maxPollMs?: number;
  refreshKey?: string;
};

export function useResource<T>(path: string, options: ResourceOptions<T> = {}) {
  const [resource, setResource] = useState<Resource<T>>({ path });
  const [revision, setRevision] = useState(0);
  const current = resource.path === path ? resource : { path };
  const latestOptions = useRef(options);
  useEffect(() => { latestOptions.current = options; });

  useEffect(() => {
    const controller = new AbortController();
    let timer: number | undefined;
    let data = resource.path === path ? resource.data : undefined;
    let failures = 0;
    const deadline = Date.now() + (latestOptions.current.maxPollMs ?? 10 * 60_000);

    function schedule() {
      const config = latestOptions.current;
      if (!data || !config.pollWhile?.(data) || controller.signal.aborted) return;
      const delay = Math.min((config.intervalMs ?? 2_500) * 2 ** failures, 30_000);
      if (failures >= 3 || Date.now() + delay >= deadline) {
        setResource({ path, data, refreshError: failures > 0, pollingPaused: true });
        return;
      }
      timer = window.setTimeout(() => {
        if (document.visibilityState === 'hidden') schedule();
        else void load();
      }, delay);
    }

    async function load() {
      try {
        const result = await request<T>(path, { signal: controller.signal });
        if (controller.signal.aborted) return;
        data = result;
        failures = 0;
        setResource({ path, data });
        schedule();
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && [401, 403, 404].includes(error.status)) {
          setResource({ path, error: true });
          return;
        }
        failures += 1;
        setResource(data ? { path, data, refreshError: true } : { path, error: true });
        schedule();
      }
    }

    void load();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [path, revision, options.refreshKey]);

  return {
    ...current,
    retry() {
      setRevision((value) => value + 1);
    },
    replace(data: T) {
      setResource({ path, data });
      setRevision((value) => value + 1);
    },
  };
}

export const itemHref = (id: string) => `#/muc/${encodeURIComponent(id)}`;
export const kindLabels: Record<Item['kind'], string> = { link: 'Nguồn liên kết', text: 'Tri thức văn bản', file: 'Tài liệu nguồn' };

/** File media type comes from verified or pending Asset metadata, not AI/OCR. */
export function itemKindLabel(item: Item): string {
  if (item.kind !== 'file') return kindLabels[item.kind];
  const mime = item.assets[0]?.mime?.toLowerCase() ?? '';
  if (mime.startsWith('image/')) return 'Ảnh';
  if (mime.startsWith('video/')) return 'Video';
  if (mime.startsWith('audio/')) return 'Âm thanh';
  return kindLabels.file;
}

export function itemTitle(item: Item) {
  const label = item.title.trim() || (item.kind === 'link' ? item.original_url : item.note.trim().split('\n', 1)[0].replace(/^#{1,6}\s+/, ''));
  const characters = Array.from(label || kindLabels[item.kind]);
  return characters.length > 180 ? characters.slice(0, 179).join('') + '…' : characters.join('');
}

export function CaptureList({ rows, compact = false }: { rows: Capture[]; compact?: boolean }) {
  return <ol className={compact ? 'capture-list compact' : 'capture-list'}>
    {rows.map((entry) => <li key={entry.capture_id}>
      <a className="capture-entry" href={itemHref(entry.item_id)}>
        <span className="capture-main">
          <span className="capture-kind"><span className="entry-mark" aria-hidden="true" />{entry.raw_kind === 'file' ? 'Tệp' : kindLabels[entry.raw_kind]}</span>
          <span className={compact ? 'capture-preview' : 'capture-original'}>{entry.raw_kind === 'file' ? entry.raw_text : entry.original_url || entry.raw_text}</span>
          {entry.raw_kind !== 'file' && entry.original_url && entry.raw_text && !compact && <span className="capture-original capture-annotation">{entry.raw_text}</span>}
        </span>
        <ServerTime value={entry.received_at} />
      </a>
    </li>)}
  </ol>;
}

export function PageControls({ offset, nextOffset, onChange }: {
  offset: number;
  nextOffset: number | null;
  onChange: (offset: number) => void;
}) {
  if (offset === 0 && nextOffset === null) return null;
  return <nav aria-label="Phân trang" className="paging">
    <Button variant="default" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - 50))}>Trang trước</Button>
    <Button variant="default" disabled={nextOffset === null} onClick={() => {
      if (nextOffset !== null) onChange(nextOffset);
    }}>Trang sau</Button>
  </nav>;
}
