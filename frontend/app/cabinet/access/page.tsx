"use client";

import { useEffect, useState } from "react";
import { appPath } from "../../paths";
import { strictApiFetch } from "../../api-client";

type Access = {
  user_id: string;
  login: string;
  name: string;
  telegram_recipient?: string | null;
  role: string;
  status: string;
  password: string;
};

type ReportSource = {
  url: string | null;
  title: string;
  platform?: string | null;
  object_kind?: string | null;
  status?: string | null;
  activity_status?: string | null;
  evidence_url?: string | null;
  adapter?: string | null;
  query?: string | null;
  scan_status?: string | null;
  scan_error?: string | null;
  results?: number | null;
  read_messages?: number | null;
  new_messages?: number | null;
  checked_at?: string | null;
  access_mode?: string | null;
  community_type?: string | null;
};

type ReportLead = {
  id?: string;
  title: string;
  summary?: string;
  need?: string;
  location?: string | null;
  budget?: string | null;
  contact_url?: string | null;
  status?: string;
  feedback_reason?: string | null;
  source: ReportSource;
};

type ReportSourceCoverage = {
  id?: string;
  title?: string;
  url?: string | null;
  query?: string;
  results?: number;
  adapter?: string;
  status?: string;
  error?: string;
  read_messages?: number;
  new_messages?: number;
  checked_at?: string;
  access_mode?: string;
  community_type?: string;
  read_status?: string;
  records_read?: number;
  new_records?: number;
};

type CycleReport = {
  id: string;
  campaign_id: string;
  campaign_name: string;
  cycle_number: number;
  completed_at: string;
  counts: { leads: number; sources: number; scanned_sources?: number; configured_sources?: number; source_failures?: number; read_sources?: number; fresh_sources?: number; read_messages?: number; fresh_messages?: number; contacted: number; interesting: number; active_demand?: number; prospects_with_signal?: number; prospect_needs_review?: number };
  leads: ReportLead[];
  sources: ReportSource[];
  source_coverage?: Array<{ adapter: string; configured: number; succeeded: number; failed: number; sources?: ReportSourceCoverage[] }>;
  pipeline_stats?: {
    signals_seen?: number;
    signals_analyzed?: number;
    qualified_hot_demand?: number;
    rejected?: number;
    needs_review?: number;
    duplicates?: number;
    existing_opportunity_duplicates?: number;
    campaign_mismatch?: number;
    older_than_cycle?: number;
    unknown_publication_time?: number;
    rejected_breakdown?: Record<string, number>;
    metrics?: { signals_last_72h?: number; fresh_demand?: number; actionable_demand?: number };
  };
  track_blocks?: {
    active_demand?: { qualified_count?: number; new_count?: number; opportunities?: ReportLead[] };
    prospects_with_signal?: { qualified_count?: number; new_count?: number; opportunities?: ReportLead[] };
    prospect_needs_review_count?: number;
  };
};

type UserReport = Access & { reports: CycleReport[] };

type UserReportsPayload = {
  summary: { users: number; cycles: number; leads: number; sources: number; latest_configured_sources: number; latest_scanned_sources: number; latest_source_failures: number; contacted: number; interesting: number };
  users: UserReport[];
};

function sourceErrorLabel(error?: string | null) {
  switch (error) {
    case "HTTPStatusError":
      return "источник отклонил автоматический запрос";
    case "ReadTimeout":
      return "источник не ответил вовремя";
    case "ConnectError":
      return "соединение с источником недоступно";
    case "TimeoutError":
      return "источник не ответил вовремя";
    default:
      return error ? "источник не обработан" : "причина не указана";
  }
}

export default function AccessPage() {
  const [accounts, setAccounts] = useState<Access[]>([]);
  const [userReports, setUserReports] = useState<UserReportsPayload | null>(null);
  const [message, setMessage] = useState("Загружаем доступы…");
  const [temporary, setTemporary] = useState<{
    login: string;
    password: string;
  } | null>(null);

  async function load() {
    const [response, reportsResponse] = await Promise.all([
      strictApiFetch("/customer/access"),
      strictApiFetch("/customer/user-reports"),
    ]);
    if (response.status === 401) {
      window.location.assign(appPath("/login"));
      return;
    }
    const payload = (await response.json()) as {
      accounts?: Access[];
      detail?: string;
    };
    if (!response.ok) {
      setMessage(payload.detail ?? "Раздел доступен только Создателю");
      return;
    }
    setAccounts(payload.accounts ?? []);
    if (reportsResponse.ok) {
      setUserReports((await reportsResponse.json()) as UserReportsPayload);
    }
    setMessage("");
  }
  useEffect(() => {
    void load();
  }, []);

  async function reset(userId: string) {
    setTemporary(null);
    setMessage("Генерируем одноразовый пароль…");
    const response = await strictApiFetch("/customer/access/reset-password", {
      method: "POST",
      body: JSON.stringify({ user_id: userId }),
    });
    const payload = (await response.json()) as {
      login?: string;
      temporary_password?: string;
      detail?: string;
    };
    if (!response.ok || !payload.temporary_password || !payload.login) {
      setMessage(payload.detail ?? "Не удалось сбросить пароль");
      return;
    }
    setTemporary({
      login: payload.login,
      password: payload.temporary_password,
    });
    setMessage(
      "Новый пароль показывается один раз. Сохраните его и передайте пользователю",
    );
  }

  return (
    <main className="customer-app cabinet-shell">
      <header className="customer-topbar">
        <a className="customer-brand" href={appPath("/cabinet")}>
          <img
            className="scout-brand-logo"
            src={appPath("/brand/scout-master-1254.png")}
            alt="Scout"
            width={32}
            height={32}
          />
          <span>
            <strong>SCOUT</strong>
            <small>ДОСТУПЫ</small>
          </span>
        </a>
      </header>
      <div className="customer-wrap access-page">
        <div className="customer-hero">
          <div>
            <p className="customer-kicker">SCOUT / CREATOR ONLY</p>
            <h1>
              Доступы
              <br />
              <em>Пионеров и Клиентов</em>
            </h1>
            <p>
              Здесь видны логины, роли и статусы. Пароли не хранятся в открытом
              виде — для выдачи нового используйте одноразовый сброс
            </p>
          </div>
        </div>
        {message && <div className="customer-message">{message}</div>}
        {temporary && (
          <div className="access-secret">
            <strong>Одноразовый пароль</strong>
            <span>Логин: {temporary.login}</span>
            <code>{temporary.password}</code>
          </div>
        )}
        <section className="customer-panel">
          <div className="customer-panel-head">
            <div>
              <p className="customer-kicker">УЧЁТНЫЕ ЗАПИСИ</p>
              <h2>Пользователи Scout</h2>
            </div>
            <span className="customer-safe">{accounts.length}</span>
          </div>
          {accounts.length ? (
            accounts.map((account) => (
              <div className="access-row" key={account.user_id}>
                <div>
                  <strong>{account.name}</strong>
                  <small>
                    {account.login} · {account.role}
                  </small>
                </div>
                <span>{account.status}</span>
                <button
                  className="customer-button customer-button-light"
                  type="button"
                  onClick={() => reset(account.user_id)}
                >
                  Сбросить пароль
                </button>
              </div>
            ))
          ) : (
            <div className="customer-empty">
              Пионеры и Клиенты пока не зарегистрированы
            </div>
          )}
        </section>
        <section className="customer-panel creator-reports" id="user-reports">
          <div className="customer-panel-head">
            <div>
              <p className="customer-kicker">ПОЛЬЗОВАТЕЛИ / ПОЛНЫЕ ЦИКЛЫ</p>
              <h2>Отчёты по пользователям</h2>
            </div>
            <span className="customer-safe">{userReports?.summary.cycles ?? 0}</span>
          </div>
          <p className="creator-reports-note">Каждый отчёт хранит отдельный цикл Scout: лиды, источники, ссылки на аккаунты, контакты и текущую оценку интереса</p>
          <div className="creator-report-summary">
            <div><small>Пользователи</small><strong>{userReports?.summary.users ?? 0}</strong></div>
            <div><small>Циклы</small><strong>{userReports?.summary.cycles ?? 0}</strong></div>
            <div><small>Количество лидов</small><strong>{userReports?.summary.leads ?? 0}</strong></div>
            <div><small>Уникальные источники</small><strong>{userReports?.summary.sources ?? 0}</strong></div>
            <div><small>Обработано в последнем цикле</small><strong>{userReports?.summary.latest_scanned_sources ?? 0}</strong></div>
            <div><small>Ошибки последнего цикла</small><strong>{userReports?.summary.latest_source_failures ?? 0}</strong></div>
            <div><small>Связались</small><strong>{userReports?.summary.contacted ?? 0}</strong></div>
            <div><small>Посчитали интересным</small><strong>{userReports?.summary.interesting ?? 0}</strong></div>
          </div>
          {userReports?.users.length ? userReports.users.map((account) => (
            <article className="creator-user-report" key={account.user_id}>
              <div className="creator-user-report-head">
                <div><strong>{account.name}</strong><small>{account.login} · {account.role} · {account.telegram_recipient || "Telegram не указан"}</small></div>
                <span>{account.reports.length} циклов</span>
              </div>
              {account.reports.length ? account.reports.map((report) => (
                <details className="creator-cycle-report" key={report.id} open>
                  <summary>
                    <span>Цикл {report.cycle_number} · {report.campaign_name}</span>
                    <em>{report.counts.leads} лидов · {report.counts.read_sources ?? "—"} источников с записями · {report.counts.interesting} интересных</em>
                  </summary>
                  <div className="creator-cycle-meta">Завершён: {new Date(report.completed_at).toLocaleString("ru-RU")} · Связались: {report.counts.contacted} · Посчитали интересным: {report.counts.interesting}</div>
                  {report.counts.configured_sources ? <div className="creator-cycle-coverage">В плане: {report.counts.configured_sources} · страницы/поиски открылись: {report.counts.scanned_sources ?? 0} · с записями: {report.counts.read_sources ?? "нет данных"} · прочитано: {report.counts.read_messages ?? "нет данных"} · опубликовано за окно: {report.counts.fresh_messages ?? "нет данных"} · ошибок: {report.counts.source_failures ?? 0}</div> : null}
                  {report.source_coverage?.flatMap((coverage) => coverage.sources ?? []).length ? <div className="creator-cycle-coverage-list"><strong>Источники цикла</strong><div className="creator-cycle-coverage-items">{report.source_coverage?.flatMap((coverage) => coverage.sources ?? []).map((source) => {
                    const label = source.title ?? source.query ?? source.adapter ?? "Публичный источник";
                    const failed = source.read_status === "FAILED" || source.status === "FAILED";
                    const readCount = source.records_read ?? source.read_messages;
                    const newCount = source.new_records ?? source.new_messages;
                    const readState = source.read_status === "READ_WITH_NEW_RECORDS" ? `${readCount ?? 0} прочитано · новых: ${newCount ?? 0}`
                      : source.read_status === "READ" ? `${readCount ?? 0} прочитано · новых: 0`
                      : source.read_status === "ACCESSIBLE" ? "доступ есть, чтение не подтверждено"
                      : source.read_status === "FAILED" ? "чтение не удалось"
                      : "чтение не подтверждено";
                    const processed = source.read_status === "READ" || source.read_status === "READ_WITH_NEW_RECORDS";
                    return <div className={`creator-coverage-row ${failed ? "is-error" : processed ? "is-ok" : ""}`} key={`${report.id}-${source.id ?? source.url ?? source.query ?? label}`}>
                      <div className="creator-coverage-main">{source.url ? <a href={source.url} target="_blank" rel="noreferrer">{label} ↗</a> : <span>{label}</span>}<span className="creator-coverage-state">{failed ? `ошибка · ${readState}` : readState}</span></div>
                      {failed && <small>{sourceErrorLabel(source.error)}</small>}
                    </div>;
                  })}</div></div> : null}
                  {report.pipeline_stats && <div className="creator-cycle-coverage">В окне цикла: {report.pipeline_stats.signals_seen ?? 0} · предварительных кандидатов: {report.pipeline_stats.qualified_hot_demand ?? 0} · пригодных лидов: {report.counts.leads} · отсеяно по профилю: {report.pipeline_stats.campaign_mismatch ?? 0} · старше окна: {report.pipeline_stats.older_than_cycle ?? 0} · без даты: {report.pipeline_stats.unknown_publication_time ?? 0} · дублей: {(report.pipeline_stats.duplicates ?? 0) + (report.pipeline_stats.existing_opportunity_duplicates ?? 0)} · на проверке: {report.pipeline_stats.needs_review ?? 0}</div>}
                  {report.track_blocks && <div className="creator-cycle-coverage creator-cycle-tracks"><strong>Результат по типу возможности:</strong> запросы покупателей — {report.track_blocks.active_demand?.qualified_count ?? 0}; перспективные клиенты с сигналом — {report.track_blocks.prospects_with_signal?.qualified_count ?? 0}; сигналы на проверке — {report.track_blocks.prospect_needs_review_count ?? 0}. Эти категории не смешиваются.</div>}
                  <div className="creator-cycle-sources">
                    <h3>Источники ({report.sources.length})</h3>
                    {report.sources.length ? report.sources.map((source) => (
                      <div className="creator-source-line" key={`${report.id}-${source.url ?? source.title}`}>
                        <div>{source.url ? <a className="creator-source-title" href={source.url} target="_blank" rel="noreferrer">{source.title} ↗</a> : <strong>{source.title}</strong>}<small>{[source.adapter, source.query ? `запрос: ${source.query}` : null, source.platform, source.object_kind, source.scan_status ?? source.status, source.activity_status, source.results ? `результатов: ${source.results}` : null].filter(Boolean).join(" · ") || "Источник зафиксирован в цикле"}</small></div>
                        {source.url && <a href={source.url} target="_blank" rel="noreferrer">Открыть источник ↗</a>}
                      </div>
                    )) : <p className="creator-reports-empty">Источники в этом цикле не зафиксированы</p>}
                  </div>
                  <div className="creator-cycle-leads">
                    <h3>Лиды ({report.leads.length})</h3>
                    {report.leads.length ? report.leads.map((lead) => (
                      <div className="creator-lead-line" key={`${report.id}-${lead.id ?? lead.title}`}>
                        <div>{lead.contact_url ? <a className="creator-lead-title" href={lead.contact_url} target="_blank" rel="noreferrer">{lead.title} ↗</a> : <strong>{lead.title}</strong>}<p>{lead.summary || lead.need || "Описание не указано"}</p><small>{[lead.location, lead.budget, lead.status, lead.feedback_reason].filter(Boolean).join(" · ")}</small></div>
                        <div className="creator-lead-links">{lead.contact_url && <a href={lead.contact_url} target="_blank" rel="noreferrer">Аккаунт покупателя ↗</a>}{lead.source.url && <a href={lead.source.url} target="_blank" rel="noreferrer">Источник ↗</a>}</div>
                      </div>
                    )) : <p className="creator-reports-empty">В этом цикле лиды не найдены</p>}
                  </div>
                </details>
              )) : <div className="creator-reports-empty">Отчётов пока нет</div>}
            </article>
          )) : <div className="creator-reports-empty">Циклы ещё не завершались</div>}
        </section>
        <a
          className="customer-button customer-button-dark access-back"
          href={appPath("/cabinet")}
        >
          Вернуться в кабинет Создателя
        </a>
      </div>
    </main>
  );
}
