"use client";

import { useEffect, useMemo, useState } from "react";
import { strictApiFetch } from "../api-client";
import { appPath } from "../paths";

type Source = {
  registry_id: number;
  name: string;
  market?: string | null;
  region?: string | null;
  source_type?: string | null;
  priority?: string | null;
  url?: string | null;
  disposition?: string | null;
  relevant_pioneers: string[];
  readiness: string;
  access_tier: string;
  match_reasons?: string[];
};

type RegistryResponse = {
  summary: { catalog_sources: number; working_sources: number; by_priority: Record<string, number> };
  operational?: { named_sources: number; active: number; potentially_useful: number; permission_required: number; unverified: number; by_status: Record<string, number> };
  source_worker?: { status: string; active_adapter_keys: string[]; last_success_at?: string | null; last_error?: string | null };
  sources: Source[];
};

type LatestCoverage = {
  campaign_id: string;
  cycle_number: number | null;
  completed_at: string | null;
  counts: { configured_sources?: number; scanned_sources?: number; source_failures?: number; read_sources?: number; fresh_sources?: number; read_messages?: number; fresh_messages?: number; fresh_candidates?: number | null; needs_review?: number | null; manual_review?: number | null; unverified_saved_opportunities?: number; verified_commercial_leads?: number; actionable_leads?: number } | null;
  source_coverage: Array<{ adapter: string; sources?: Array<{ title?: string; url?: string | null; status?: string; read_status?: string; records_read?: number; new_records?: number }> }>;
};

export function ScoutSourceRegistryPanel({ campaignId }: { campaignId: string }) {
  const [registry, setRegistry] = useState<RegistryResponse | null>(null);
  const [matches, setMatches] = useState<Source[]>([]);
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(true);
  const [creator, setCreator] = useState(false);
  const [latestCoverage, setLatestCoverage] = useState<LatestCoverage | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setBusy(true);
      try {
        const [registryResponse, matchesResponse] = await Promise.all([
          strictApiFetch(`/customer/source-registry?limit=12${query ? `&q=${encodeURIComponent(query)}` : ""}`),
          campaignId && campaignId !== "onboarding" ? strictApiFetch(`/customer/campaigns/${campaignId}/source-matches`) : Promise.resolve(null),
        ]);
        if (cancelled) return;
        if (registryResponse.ok) setRegistry(await registryResponse.json() as RegistryResponse);
        if (matchesResponse?.ok) {
          const payload = await matchesResponse.json() as { sources?: Source[] };
          setMatches(payload.sources ?? []);
        }
      } finally {
        if (!cancelled) setBusy(false);
      }
    }
    void load();
    return () => { cancelled = true; };
  }, [campaignId, query]);

  useEffect(() => {
    void strictApiFetch("/customer/overview").then(async (response) => {
      if (!response.ok) return;
      const payload = await response.json() as { role?: string };
      setCreator(payload.role === "CREATOR");
    });
  }, []);

  useEffect(() => {
    if (!creator || !campaignId || campaignId === "onboarding") {
      setLatestCoverage(null);
      return;
    }
    let cancelled = false;
    void strictApiFetch(`/customer/campaigns/${campaignId}/latest-source-coverage`).then(async (response) => {
      if (!response.ok) return;
      const payload = await response.json() as LatestCoverage;
      if (!cancelled) setLatestCoverage(payload);
    });
    return () => { cancelled = true; };
  }, [campaignId, creator]);

  const displayedMatches = useMemo(() => matches.slice(0, 6), [matches]);
  const sources = registry?.sources ?? [];

  if (!creator) return null;
  return <section className="cabinet-panel scout-source-registry" aria-label="Реестр источников Scout">
    <div className="cabinet-panel-head">
      <div><p className="cabinet-kicker">БАЗА ИСТОЧНИКОВ</p><h2>Где Scout ищет спрос</h2></div>
      <span className="cabinet-count">{registry?.summary.catalog_sources ?? "—"} в каталоге</span>
    </div>
    <p className="scout-source-note">Каталог учитывает источники по всему миру и русскоязычные площадки. Активными считаются только коннекторы, прошедшие read-only проверку и разрешение доступа</p>
    <div className="scout-source-stats">
      <div><small>В каталоге</small><strong>{registry?.summary.catalog_sources ?? "—"}</strong></div>
      <div><small>Источников отмечено как активные</small><strong>{registry?.operational?.active ?? 0}</strong></div>
      <div><small>Высокий приоритет</small><strong>{registry?.summary.by_priority?.["Высокий"] ?? "—"}</strong></div>
    </div>
    <div className="scout-source-stats scout-source-operational-stats"><div><small>Источников отмечено как активные</small><strong>{registry?.operational?.active ?? 0}</strong></div><div><small>К проверке</small><strong>{registry?.operational?.unverified ?? 0}</strong></div><div><small>Требуют разрешения</small><strong>{registry?.operational?.permission_required ?? 0}</strong></div></div>
    <div className="scout-source-cycle-coverage">
      <div className="scout-source-subhead"><span>ФАКТИЧЕСКОЕ ЧТЕНИЕ ПОСЛЕДНЕГО ЦИКЛА</span><small>{latestCoverage?.cycle_number ? `цикл ${latestCoverage.cycle_number}` : "цикл не зафиксирован"}</small></div>
      {latestCoverage?.counts ? <>
        <p>В плане: {latestCoverage.counts.configured_sources ?? 0} · ответ адаптера успешен: {latestCoverage.counts.scanned_sources ?? 0} · источников с подтверждённым чтением: {latestCoverage.counts.read_sources ?? 0} · с новыми записями: {latestCoverage.counts.fresh_sources ?? 0} · прочитано записей: {latestCoverage.counts.read_messages ?? 0} · новых записей: {latestCoverage.counts.fresh_messages ?? 0} · ошибок чтения: {latestCoverage.counts.source_failures ?? 0}</p>
        <p>Результаты обработки: свежие кандидаты — {latestCoverage.counts.fresh_candidates ?? "—"} · ручная проверка — {latestCoverage.counts.manual_review ?? latestCoverage.counts.needs_review ?? "—"} · сохранено без достаточных доказательств — {latestCoverage.counts.unverified_saved_opportunities ?? 0} · подтверждённые коммерческие лиды — {latestCoverage.counts.verified_commercial_leads ?? 0} · пригодны к контакту — {latestCoverage.counts.actionable_leads ?? 0}</p>
        <div className="scout-source-cycle-rows">{latestCoverage.source_coverage.flatMap((group) => group.sources ?? []).map((source, index) => <div key={`${source.url ?? source.title ?? "source"}-${index}`}><span>{source.title ?? source.url ?? "Источник"}</span><small>{source.read_status === "READ_WITH_NEW_RECORDS" ? `прочитано ${source.records_read ?? 0}, новых ${source.new_records ?? 0}` : source.read_status === "READ" ? `прочитано ${source.records_read ?? 0}, новых 0` : source.read_status === "ACCESSIBLE" ? "доступ есть, чтение не подтверждено" : source.read_status === "FAILED" ? "ошибка чтения" : "чтение не подтверждено"}</small></div>)}</div>
      </> : <p>{latestCoverage ? "Последний сохранённый цикл не содержит счётчиков фактического чтения." : "Нет сохранённого цикла с наблюдаемыми результатами чтения."}</p>}
    </div>
    <label className="scout-source-search">Поиск по каталогу<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Например: закупки, IT, Telegram" /></label>
    {displayedMatches.length > 0 && <div className="scout-source-matches"><div className="scout-source-subhead"><span>ПОД КРИТЕРИИ КАМПАНИИ</span><small>{displayedMatches.length} совпадений</small></div>{displayedMatches.map((source) => <SourceRow key={`match-${source.registry_id}`} source={source} />)}</div>}
    <div className="scout-source-list"><div className="scout-source-subhead"><span>{query ? "РЕЗУЛЬТАТЫ ПОИСКА" : "ИСТОЧНИКИ ИЗ РЕЕСТРА"}</span><small>{busy ? "обновляем…" : `${sources.length} показано`}</small></div>{sources.map((source) => <SourceRow key={source.registry_id} source={source} />)}{!busy && sources.length === 0 && <p className="cabinet-empty">По этому запросу источники не найдены</p>}</div>
    {creator && <a className="creator-access-button source-registry-access" href={appPath("/cabinet/access")}>Учётные записи Пионеров и Клиентов <span>→</span></a>}
  </section>;
}

function SourceRow({ source }: { source: Source }) {
  return <article className="scout-source-row"><div><strong>{source.name}</strong><small>{[source.market, source.region, source.source_type].filter(Boolean).join(" · ")}</small></div><div className="scout-source-row-meta"><span className={`source-priority ${source.priority === "Высокий" ? "high" : ""}`}>{source.priority ?? "—"}</span><span>{source.disposition ?? "Каталог"}</span>{source.url && <a href={source.url} target="_blank" rel="noreferrer">Открыть ↗</a>}</div></article>;
}
