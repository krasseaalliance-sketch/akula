"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { strictApiFetch } from "./api-client";
import { appPath } from "./paths";
import { constructiveObjectImages } from "./constructive-object-images";
import { ConstructiveObjectImage } from "./constructive-object-image";
import { ConstructiveIntegrations } from "./constructive-integrations";
import { ConstructiveSettlementsView } from "./constructive-settlements-view";
import { ConstructiveEconomicsView } from "./constructive-economics-view";
import { filterTimesheetRows, summarizeTimesheetRows } from "./constructive-timesheet-model.mjs";
import { groupPromanMessages, type PromanConversationCatalog, type PromanMessage } from "./constructive-promman-dialogs";

type Organization = { id: string; name: string; role: string; role_label?: string | null; legal_name?: string | null; inn?: string | null; registration_number?: string | null; legal_address?: string | null; registration_location?: string | null; manual_address?: string | null; registration_date?: string | null; primary_activity?: string | null; primary_okved?: string | null; director_name?: string | null; registry_source_url?: string | null; registry_checked_at?: string | null };
type Contact = { user_id: string; name: string; email: string; role: string; role_label: string; master_level: number | null; max_user_id_masked: string | null };
type ConstructiveObject = { id: string; name: string; address: string | null; status: string; work_types?: string[]; image_urls?: string[]; source_chat_id?: string | null };
type Employee = { id: string; user_id?: string | null; full_name: string; display_name?: string; role: string; status?: string; telegram_username: string | null };
type Warehouse = { id: string; name: string; address: string | null; status: string };
type Rate = { id: string; work_type: string; amount: number; currency: string };
type LedgerRow = { id: string; source_message_id: string | null; object_id?: string | null; employee_id?: string | null; work_date: string; work_type: string; quantity: number; rate: number; amount: number; raw_line: string };
type WorkHourEntry = { id: string; work_date: string; employee_id: string | null; employee_name: string | null; object_id: string | null; object_name: string | null; niche_name?: string | null; hours: number | string | null; rate: number | string | null; amount: number | string | null; status: string; review_reason: string | null; source_chat_id: string; source_message_id: string; raw_line: string };
type CabinetData = { organization: Organization[]; organizations?: Organization[]; objects: ConstructiveObject[]; employees: Employee[]; archived_objects?: ConstructiveObject[]; archived_employees?: Employee[]; warehouses: Warehouse[]; rates: Rate[]; contacts: Contact[]; ledger: LedgerRow[]; work_hours?: WorkHourEntry[] };
type AsmetMessage = PromanMessage & { historical: boolean; rejections: Array<{ reason?: string }>; processed_at?: string | null };
type PromanHistoryPage = { messages: AsmetMessage[]; next_offset: number | null; total_count: number; offset: number; limit: number };
type MaxRawEvent = { id: string; update_type: string; external_chat_id: string | null; external_message_id: string | null; external_sender_id: string | null; external_sender_name: string | null; reply_to_external_id: string | null; attachments: Array<Record<string, unknown>> | null; raw_payload: Record<string, unknown>; handling_status: string; handling_error: string | null; created_at: string | null };
type MaxDryRun = { messages_scanned: number; candidate_rows: number; messages_with_differences: number; messages_without_candidates: number; writes_performed: number; preview_hash: string; parser_version: string; safe_apply_enabled: boolean; safe_apply_gate_error: string | null; apply_impact: { auto_safe_message_count: number; auto_safe_entry_count: number; auto_safe_hours: number; affected_employee_names: string[]; affected_object_names: string[]; estimated_labor_cost: number; estimated_labor_cost_complete: boolean; rows_needing_rate: number; messages_needing_creator_review: number }; proposed_rows: Array<{ message_id: string; chat_id: string; status: string; review_reason: string; work_date: string; employee_id: string | null; employee_name: string | null; object_id: string | null; object_name: string | null; hours: number | null; raw_line: string }>; discrepancy_type_counts: Record<string, number>; discrepancy_severity_counts: Record<string, number>; message_classification_counts: Record<string, number>; legacy_status_counts: Record<string, number>; potential_work_candidates_by_status: Record<string, number>; differences: Array<{ message_id: string; source_text?: string; saved_recorded_rows: number; candidate_rows: number; saved: unknown[][]; proposed: unknown[][]; discrepancies: Array<{ type: string; severity: string }> }>; unparsed: Array<{ message_id: string; reason: string }> };
type MaxReplayDiscrepancy = { id: string; source_chat_id: string; source_message_id: string; source_text: string; discrepancy_type: string; severity: string; current_rows: Array<Record<string, unknown>>; proposed_rows: Array<Record<string, unknown>>; review_status: string; decision: string | null; comment: string | null; processing_attempts: Array<{ id: string; parser_version: string; outcome: string; error: string | null; created_at: string | null }>; audit_history: Array<{ id: string; action: string; actor_id: string; before: Record<string, unknown> | null; after: Record<string, unknown> | null; metadata: Record<string, unknown> | null; created_at: string | null }> };
type MaxReplayResult = { replay_batch_id: string; status: string; entries_created: number; entries_unchanged: number; discrepancies_created: number; hours_delta: number; idempotent_reuse: boolean };
type ReplayCorrectionRow = { work_date: string; employee_id: string; object_id: string; hours: string; raw_line: string };
type CurrentUser = { id: string; email: string; name: string; status: string };

const sections = ["Обзор", "Организации", "Контакты", "Объекты", "Сотрудники", "Склады", "Ведомость", "Расчёты", "Экономика объектов", "Журнал", "Интеграции", "ProMan"] as const;
type Section = (typeof sections)[number];
const selectedOrganizationStorageKey = "constructive.selectedOrganizationId";
const selectedOrganizationStorageVersionKey = "constructive.selectedOrganizationStorageVersion";
const personalOrganizationId = "__personal__";

function money(value: number | string) {
  return `${new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(Number(value))} ₽`;
}

function encodeOrganizationId(organizationId: string) {
  return encodeURIComponent(organizationId);
}

function roleLabel(role: string | undefined, _label?: string | null) {
  if (role === "CREATOR") return "Создатель";
  if (role === "MASTER") return "Мастер";
  if (role === "BRIGADIER") return "Бригадир";
  if (role === "WORKER") return "Работник";
  if (role === "ACCOUNTANT") return "Бухгалтер";
  if (role === "STOREKEEPER") return "Кладовщик";
  if (role === "OTHER") return "Сотрудник";
  if (role === "PERSONAL") return "Личный дашборд";
  return role ?? "Пользователь";
}

export function ConstructiveView({ initialSection = "Обзор" }: { initialSection?: Section }) {
  const router = useRouter();
  const [data, setData] = useState<CabinetData | null>(null);
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [messages, setMessages] = useState<AsmetMessage[]>([]);
  const [conversationCatalog, setConversationCatalog] = useState<PromanConversationCatalog[]>([]);
  const [prommanSyncBusy, setPrommanSyncBusy] = useState(false);
  const [rawEvents, setRawEvents] = useState<MaxRawEvent[]>([]);
  const [dryRunReport, setDryRunReport] = useState<MaxDryRun | null>(null);
  const [dryRunBusy, setDryRunBusy] = useState(false);
  const [replayScopeReviewed, setReplayScopeReviewed] = useState(false);
  const [replayDiscrepancies, setReplayDiscrepancies] = useState<MaxReplayDiscrepancy[]>([]);
  const [replayDiscrepancyOffset, setReplayDiscrepancyOffset] = useState(0);
  const [replayDiscrepancyTotal, setReplayDiscrepancyTotal] = useState(0);
  const [replayResult, setReplayResult] = useState<MaxReplayResult | null>(null);
  const [replayBusy, setReplayBusy] = useState(false);
  const [section, setSection] = useState<Section>(initialSection);
  useEffect(() => setSection(initialSection), [initialSection]);
  function navigateSection(next: Section) {
    setSection(next);
    const slug = next === "Обзор" ? "overview" : ({ "Организации": "organizations", "Контакты": "contacts", "Объекты": "objects", "Сотрудники": "employees", "Склады": "warehouses", "Ведомость": "timesheet", "Расчёты": "settlements", "Экономика объектов": "economics", "Журнал": "journal", "Интеграции": "integrations", "ProMan": "asmet" } as const)[next];
    const href = appPath(`/cabinet/${slug}`);
    if (process.env.NEXT_PUBLIC_APP_PRODUCT === "core") window.location.assign(href);
    else router.push(`/cabinet/${slug}`);
  }
  const [selectedOrganizationId, setSelectedOrganizationId] = useState("");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [accessDenied, setAccessDenied] = useState(false);
  const [profileError, setProfileError] = useState("");
  const [notice, setNotice] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [inviteName, setInviteName] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("MASTER");
  const [inviteUrl, setInviteUrl] = useState("");

  async function load(organizationId?: string) {
    const hasExistingData = data !== null;
    if (hasExistingData) setRefreshing(true);
    else setLoading(true);
    setError("");
    setProfileError("");
    setAccessDenied(false);
    try {
      let storedOrganizationId = "";
      if (typeof window !== "undefined") {
        if (window.localStorage.getItem(selectedOrganizationStorageVersionKey) === "2") {
          storedOrganizationId = window.localStorage.getItem(selectedOrganizationStorageKey) ?? "";
        } else {
          window.localStorage.removeItem(selectedOrganizationStorageKey);
          window.localStorage.setItem(selectedOrganizationStorageVersionKey, "2");
        }
      }
      const requestedOrganizationId = (organizationId ?? storedOrganizationId) || personalOrganizationId;
      const encodedOrganizationId = encodeOrganizationId(organizationId || requestedOrganizationId);
      const query = requestedOrganizationId ? `?organization_id=${encodedOrganizationId}&include_work_hours=${section === "Ведомость"}` : `?include_work_hours=${section === "Ведомость"}`;
      const response = await strictApiFetch(`/constructive/cabinets/me${query}`);
      if (response.status === 401) {
        window.location.assign(appPath("/login"));
        return;
      }
      if (response.status === 404 || response.status === 403) {
        setAccessDenied(true);
        setError("Для этой учётной записи нет доступа к организациям Constructive");
        return;
      }
      if (!response.ok) throw new Error("CABINET_UNAVAILABLE");
      const payload = await response.json() as CabinetData;
      setData(payload);
      const availableOrganizations = payload.organizations ?? payload.organization;
      setOrganizations(availableOrganizations);
      const activeOrganizationId = payload.organization[0]?.id ?? requestedOrganizationId ?? "";
      setSelectedOrganizationId(activeOrganizationId);
      if (activeOrganizationId && typeof window !== "undefined") window.localStorage.setItem(selectedOrganizationStorageKey, activeOrganizationId);
      setLoading(false);
      const creatorOrg = payload.organization[0]?.role === "CREATOR" && payload.organization[0]?.id !== personalOrganizationId ? payload.organization[0].id : null;
      const rawEventsRequest = creatorOrg
        ? strictApiFetch(`/constructive/asmet/max/raw-events?organization_id=${encodeURIComponent(creatorOrg)}&limit=50`)
        : Promise.resolve(null);
      const discrepanciesRequest = creatorOrg
        ? strictApiFetch(`/constructive/asmet/max/replay/discrepancies?organization_id=${encodeURIComponent(creatorOrg)}&limit=100&offset=0`)
        : Promise.resolve(null);
      const [profileResponse, conversationsResponse, rawHistory, discrepanciesResponse] = await Promise.all([
        strictApiFetch("/auth/me"),
        strictApiFetch(`/constructive/asmet/conversations?organization_id=${encodeURIComponent(payload.organization[0]?.id ?? "")}`),
        rawEventsRequest,
        discrepanciesRequest,
      ]);
      if (profileResponse.ok) setCurrentUser(await profileResponse.json() as CurrentUser);
      else setProfileError("Не удалось загрузить данные аккаунта для интеграций.");
      if (conversationsResponse?.ok) setConversationCatalog((await conversationsResponse.json() as { conversations: PromanConversationCatalog[] }).conversations);
      else setConversationCatalog([]);
      setMessages([]);
      if (rawHistory?.ok) setRawEvents((await rawHistory.json() as { events: MaxRawEvent[] }).events);
      else setRawEvents([]);
      if (discrepanciesResponse?.ok) {
        const page = await discrepanciesResponse.json() as { discrepancies: MaxReplayDiscrepancy[]; total_count: number; offset: number };
        setReplayDiscrepancies(page.discrepancies);
        setReplayDiscrepancyTotal(page.total_count);
        setReplayDiscrepancyOffset(page.offset);
      } else {
        setReplayDiscrepancies([]);
        setReplayDiscrepancyTotal(0);
        setReplayDiscrepancyOffset(0);
      }
    } catch {
      setError("Рабочий кабинет недоступен. Проверьте соединение с сервером");
    } finally {
      if (hasExistingData) setRefreshing(false);
      else setLoading(false);
    }
  }

  async function loadPromanHistory(dialogId: string, offset = 0): Promise<PromanHistoryPage> {
    if (!organization || organization.id === personalOrganizationId) {
      return { messages: [], next_offset: null, total_count: 0, offset, limit: 100 };
    }
    const query = new URLSearchParams({
      organization_id: organization.id,
      dialog_id: dialogId,
      limit: "100",
      offset: String(Math.max(0, offset)),
    });
    const response = await strictApiFetch(`/constructive/asmet/conversations/history?${query.toString()}`);
    if (!response.ok) throw new Error("PROMAN_HISTORY_UNAVAILABLE");
    return await response.json() as PromanHistoryPage;
  }

  async function selectOrganization(organizationId: string) {
    if (organizationId === selectedOrganizationId) {
      setSection("Организации");
      return;
    }
    setDryRunReport(null);
    setReplayScopeReviewed(false);
    setReplayResult(null);
    setSelectedOrganizationId(organizationId);
    if (typeof window !== "undefined") window.localStorage.setItem(selectedOrganizationStorageKey, organizationId);
    setSection("Организации");
    await load(organizationId);
  }

  async function moveOrganization(organizationId: string, direction: -1 | 1) {
    const currentIndex = organizations.findIndex((item) => item.id === organizationId);
    const nextIndex = currentIndex + direction;
    if (currentIndex < 0 || nextIndex < 0 || nextIndex >= organizations.length) return;
    const nextOrganizations = [...organizations];
    [nextOrganizations[currentIndex], nextOrganizations[nextIndex]] = [nextOrganizations[nextIndex], nextOrganizations[currentIndex]];
    setOrganizations(nextOrganizations);
    const response = await strictApiFetch("/constructive/cabinets/organization-order", { method: "PATCH", body: JSON.stringify({ organization_ids: nextOrganizations.map((item) => item.id) }) });
    if (!response.ok) {
      setOrganizations(organizations);
      setNotice("Не удалось сохранить порядок организаций");
    }
  }

  useEffect(() => { void load(); }, []);

  useEffect(() => {
    if (section !== "Ведомость" || !data || data.work_hours) return;
    let cancelled = false;
    setRefreshing(true);
    const query = new URLSearchParams({ organization_id: selectedOrganizationId || personalOrganizationId, include_work_hours: "true" });
    void strictApiFetch(`/constructive/cabinets/me?${query}`).then(async (response) => {
      if (!response.ok) throw new Error("TIMESHEET_UNAVAILABLE");
      const payload = await response.json() as CabinetData;
      if (!cancelled) setData((current) => current ? { ...current, work_hours: payload.work_hours ?? [] } : current);
    }).catch(() => {
      if (!cancelled) setNotice("Не удалось загрузить записи табеля. Обновите раздел.");
    }).finally(() => { if (!cancelled) setRefreshing(false); });
    return () => { cancelled = true; };
  }, [section, data, selectedOrganizationId]);

  const organization = data?.organization[0];
  const accrualRows = useMemo(() => (data?.ledger ?? []).filter((row) => !(row.work_type.toLocaleLowerCase().includes("расход") && row.work_type.toLocaleLowerCase().includes("карт"))), [data]);
  const cardExpenseRows = useMemo(() => (data?.ledger ?? []).filter((row) => row.work_type.toLocaleLowerCase().includes("расход") && row.work_type.toLocaleLowerCase().includes("карт")), [data]);
  const totalAmount = useMemo(() => accrualRows.reduce((sum, row) => sum + row.amount, 0), [accrualRows]);
  const cardExpenseAmount = useMemo(() => cardExpenseRows.reduce((sum, row) => sum + row.amount, 0), [cardExpenseRows]);

  async function ask(event: FormEvent) {
    event.preventDefault();
    if (!organization || organization.id === personalOrganizationId || !question.trim()) return;
    setNotice("");
    const response = await strictApiFetch("/constructive/asmet/query", { method: "POST", body: JSON.stringify({ organization_id: organization.id, question }) });
    if (!response.ok) { setNotice("ProMan не смог обработать запрос"); return; }
    const payload = await response.json() as { answer: string };
    setAnswer(payload.answer);
  }

  async function runMaxDryRun() {
    if (!organization || organization.id === personalOrganizationId || organization.role !== "CREATOR") return;
    setDryRunBusy(true);
    setReplayScopeReviewed(false);
    setDryRunReport(null);
    setNotice("");
    try {
      const response = await strictApiFetch(`/constructive/asmet/max/replay/dry-run?organization_id=${encodeURIComponent(organization.id)}&limit=2000`);
      if (!response.ok) { setNotice("Не удалось выполнить безопасную перепроверку истории"); return; }
      setReplayScopeReviewed(false);
      setDryRunReport(await response.json() as MaxDryRun);
    } finally {
      setDryRunBusy(false);
    }
  }

  async function syncPromanConversations() {
    if (!organization || organization.id === personalOrganizationId || organization.role !== "CREATOR") return;
    setPrommanSyncBusy(true);
    setNotice("");
    try {
      const response = await strictApiFetch("/constructive/asmet/conversations/sync", {
        method: "POST",
        body: JSON.stringify({ organization_id: organization.id }),
      });
      const result = await response.json().catch(() => ({})) as { detail?: string; dialogs_discovered?: number; messages_inserted?: number; catalog_limitation?: string };
      if (!response.ok) {
        setNotice(result.detail ?? "Не удалось синхронизировать список диалогов ProMan");
        return;
      }
      setNotice(`ProMan: обнаружено ${result.dialogs_discovered ?? 0} диалогов, добавлено ${result.messages_inserted ?? 0} сообщений. ${result.catalog_limitation ?? ""}`);
      await load(organization.id);
    } finally {
      setPrommanSyncBusy(false);
    }
  }

  async function loadReplayDiscrepancyPage(offset: number) {
    if (!organization || organization.id === personalOrganizationId || organization.role !== "CREATOR") return;
    const response = await strictApiFetch(`/constructive/asmet/max/replay/discrepancies?organization_id=${encodeURIComponent(organization.id)}&limit=100&offset=${Math.max(0, offset)}`);
    if (!response.ok) return;
    const page = await response.json() as { discrepancies: MaxReplayDiscrepancy[]; total_count: number; offset: number };
    setReplayDiscrepancies(page.discrepancies);
    setReplayDiscrepancyTotal(page.total_count);
    setReplayDiscrepancyOffset(page.offset);
  }

  async function applySafeMaxReplay() {
    if (!organization || organization.id === personalOrganizationId || organization.role !== "CREATOR" || !dryRunReport?.preview_hash || !dryRunReport.safe_apply_enabled || !replayScopeReviewed || dryRunReport.writes_performed !== 0) return;
    setReplayBusy(true);
    setNotice("");
    try {
      const response = await strictApiFetch("/constructive/asmet/max/replay/safe-apply", {
        method: "POST",
        body: JSON.stringify({ organization_id: organization.id, preview_hash: dryRunReport.preview_hash, limit: 2000 }),
      });
      const result = await response.json().catch(() => ({})) as MaxReplayResult & { detail?: string };
      if (!response.ok) { setNotice(result.detail ?? "Safe replay не применён; сверка устарела или недоступна"); return; }
      setReplayResult(result);
      setNotice(`Replay ${result.status}: добавлено ${result.entries_created} строк, конфликтов ${result.discrepancies_created}; часы не перезаписывались`);
      await loadReplayDiscrepancyPage(replayDiscrepancyOffset);
    } finally {
      setReplayBusy(false);
    }
  }

  async function decideMaxReplayDiscrepancy(discrepancyId: string, payload: { decision: "KEEP_CURRENT" | "ACCEPT_PARSER" | "MANUAL_CORRECTION" | "EXCLUDE" | "DEFER"; comment?: string; rows?: Array<{ work_date: string; employee_id: string; object_id: string; hours: number; raw_line: string }> }) {
    if (!organization || organization.id === personalOrganizationId || organization.role !== "CREATOR") return;
    const response = await strictApiFetch(`/constructive/asmet/max/replay/discrepancies/${encodeURIComponent(discrepancyId)}/resolve`, {
      method: "POST",
      body: JSON.stringify({ organization_id: organization.id, ...payload }),
    });
    const result = await response.json().catch(() => ({})) as { detail?: string; decision?: string; hours_delta?: number; estimated_labor_cost_delta?: number };
    if (!response.ok) {
      setNotice(result.detail ?? "Решение по расхождению не сохранено");
      return;
    }
    setNotice(`${result.decision}: Δ ${result.hours_delta ?? 0} ч · расчётное изменение затрат ${money(result.estimated_labor_cost_delta ?? 0)}`);
    await Promise.all([
      loadReplayDiscrepancyPage(replayDiscrepancyOffset),
      load(organization.id),
    ]);
  }

  async function resolveWorkHour(entryId: string, payload: { decision: "RECORD" | "IGNORE"; employee_id?: string; object_id?: string; hours?: number; reason?: string }) {
    const response = await strictApiFetch(`/constructive/asmet/max/work-hours/${encodeURIComponent(entryId)}/resolve`, { method: "POST", body: JSON.stringify(payload) });
    if (!response.ok) {
      const result = await response.json().catch(() => ({})) as { detail?: string };
      setNotice(result.detail ?? "Не удалось сохранить решение по строке");
      return;
    }
    setNotice("Решение сохранено и записано в аудит");
    await load(selectedOrganizationId);
  }

  async function inviteTeamMember(event: FormEvent) {
    event.preventDefault();
    if (!organization || organization.id === personalOrganizationId) return;
    const role = organization.role === "MASTER" && inviteRole === "MASTER" ? "BRIGADIER" : inviteRole;
    setNotice("Создаём приглашение…");
    const response = await strictApiFetch("/constructive/cabinets/invite", { method: "POST", body: JSON.stringify({ name: inviteName, email: inviteEmail, role }) });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({})) as { detail?: string };
      setNotice(payload.detail === "constructive.cabinet.cannot_invite_self" ? "Укажи адрес другого участника команды." : payload.detail === "constructive.cabinet.invite_role_forbidden" ? "Мастер не может приглашать другого Мастера." : "Не удалось создать приглашение. Проверьте доступ и повторите попытку.");
      return;
    }
    const payload = await response.json() as { url: string; max_message_id?: string | null };
    setInviteUrl(payload.url);
    setNotice(payload.max_message_id ? "Приглашение отправлено в MAX. Ссылка действует до первого использования." : "Ссылка создана без срока действия. Скопируйте её и отправьте приглашённому.");
    setInviteName("");
    setInviteEmail("");
  }

  if (loading) return <main className="customer-app cabinet-shell"><div className="customer-loading">Открываем рабочее пространство…</div></main>;
  if (error || !data || !organization) return <main className="customer-app cabinet-shell"><div className="cabinet-wrap"><div className="cabinet-message" role="alert">{error || "Организация не назначена"}</div>{accessDenied ? <a className="cabinet-primary-action" href={appPath("/login")}>Войти с другим аккаунтом</a> : <button className="cabinet-primary-action" type="button" onClick={() => void load()}>Повторить</button>}</div></main>;

  return (
    <main className="customer-app cabinet-shell constructive-app">
      <aside className="cabinet-sidebar" aria-label="Навигация кабинета">
        <a href={appPath("/")} className="constructive-sidebar-brand"><img className="constructive-sidebar-logo" src={appPath("/command-center/constructive.webp")} alt="Constructive" /><span><strong>CONSTRUCTIVE</strong><small>CONSTRUCTION OS</small></span></a>
        <div className="constructive-sidebar-label">РАБОЧИЙ КОНТУР</div>
        <nav className="constructive-sidebar-nav">{sections.filter((item) => (item !== "Расчёты" || organization.role === "CREATOR") && (item !== "Экономика объектов" || organization.role === "CREATOR")).map((item, index) => <button className={section === item ? "active" : ""} type="button" key={item} onClick={() => navigateSection(item)}><span className="constructive-sidebar-icon" aria-hidden="true">{["⌂", "◎", "◉", "▦", "▤", "▥", "▤", "₽", "◈", "⌁", "↗", "✳"][index]}</span>{item}</button>)}</nav>
        <div className="constructive-sidebar-profile"><strong>Аккаунт сессии</strong><small>{roleLabel(organization.role, organization.role_label)}</small></div>
        <button className="constructive-sidebar-org" type="button" onClick={() => navigateSection("Организации")}><span>Организации</span><small>{organizations.length}</small></button>
        <div className="constructive-sidebar-bottom"><div className="constructive-sidebar-label">БЕЗОПАСНОСТЬ</div><a href={appPath("/logout")}>↪&nbsp; Выйти</a></div>
      </aside>
      <div className="cabinet-main">
        <header className="cabinet-topbar"><div className="cabinet-top-actions"><span className="cabinet-live-dot" /><span className="constructive-session">Сессия активна</span><span className="constructive-session-role">{roleLabel(organization.role, organization.role_label)}</span></div></header>
        <div className="cabinet-wrap">
          {refreshing && <div className="constructive-refresh-status" role="status" aria-live="polite">Обновляем данные организации…</div>}
          <div className="cabinet-page-heading constructive-heading"><div><p className="cabinet-kicker">CONSTRUCTIVE / РАБОЧИЙ КОНТУР</p><h1>Личный кабинет</h1><p>Контроль доступа, команды и рабочих данных</p><p className="constructive-current-organization">{section === "Организации" ? <>Открыта карточка: <strong>{refreshing ? organizations.find((item) => item.id === selectedOrganizationId)?.name ?? organization.name : organization.name}</strong></> : "Рабочее пространство Constructive"}</p></div><div className="constructive-date"><span className="cabinet-live-dot" /> СЕССИЯ АКТИВНА<br /><small>{roleLabel(organization.role, organization.role_label)}</small></div></div>
          {notice && <div className="cabinet-message" role="status">{notice}</div>}
          {section === "Обзор" && <Overview data={data} currentUser={currentUser} organizationsCount={organizations.length} onInvite={inviteTeamMember} inviteName={inviteName} inviteEmail={inviteEmail} inviteRole={inviteRole} setInviteName={setInviteName} setInviteEmail={setInviteEmail} setInviteRole={setInviteRole} inviteUrl={inviteUrl} onNavigate={setSection} />}
          {section === "Организации" && <OrganizationList organizations={organizations} selectedId={organization.id} onSelect={selectOrganization} onMove={moveOrganization} />}
          {section === "Контакты" && <Contacts contacts={data.contacts} />}
          {section === "Объекты" && <DirectoryList title="Объекты" activeItems={data.objects.map((item) => ({ title: item.name, detail: [item.address, item.work_types?.length ? `Работы: ${item.work_types.join(", ")}` : ""].filter(Boolean).join(" · "), images: constructiveObjectImages(item.name, item.image_urls), status: item.status, href: `/cabinet/detail/object/${encodeURIComponent(item.id)}` }))} archivedItems={(data.archived_objects ?? []).map((item) => ({ title: item.name, detail: [item.address, item.work_types?.length ? `Работы: ${item.work_types.join(", ")}` : ""].filter(Boolean).join(" · "), images: constructiveObjectImages(item.name, item.image_urls), status: item.status, href: `/cabinet/detail/object/${encodeURIComponent(item.id)}` }))} empty="Объектов в общем справочнике нет." />}
          {section === "Сотрудники" && <DirectoryList title="Сотрудники" activeItems={data.employees.map((item) => ({ title: item.display_name ?? item.full_name, detail: "", status: item.role, href: `/cabinet/detail/employee/${encodeURIComponent(item.id)}` }))} archivedItems={(data.archived_employees ?? []).map((item) => ({ title: item.display_name ?? item.full_name, detail: "", status: "В архиве", href: `/cabinet/detail/employee/${encodeURIComponent(item.id)}` }))} empty="Сотрудников в общем справочнике нет." />}
          {section === "Склады" && <EntityList title="Склады" items={data.warehouses.map((item) => ({ title: item.name, detail: item.address || "Адрес не указан", status: item.status, href: `/cabinet/detail/warehouse/${encodeURIComponent(item.id)}` }))} empty="Складов в доступной области нет." />}
          {section === "Ведомость" && <Timesheet rows={data.work_hours ?? []} employees={[...data.employees, ...(data.archived_employees ?? [])]} objects={[...data.objects, ...(data.archived_objects ?? [])]} canReview={organization.role === "CREATOR"} onReview={resolveWorkHour} />}
          {section === "Расчёты" && (organization.role === "CREATOR" ? <ConstructiveSettlementsView organizationId={organization.id} employees={[...data.employees, ...(data.archived_employees ?? [])]} objects={[...data.objects, ...(data.archived_objects ?? [])]} /> : <div className="constructive-panel" role="alert">Расчёты с сотрудниками доступны владельцу рабочего пространства.</div>)}
          {section === "Экономика объектов" && (organization.role === "CREATOR" ? <ConstructiveEconomicsView organizationId={organization.id} objects={[...data.objects, ...(data.archived_objects ?? [])]} /> : <div className="constructive-panel" role="alert">Экономика объектов доступна владельцу рабочего пространства.</div>)}
          {section === "Журнал" && <Ledger data={data} />}
          {section === "Интеграции" && (currentUser ? <ConstructiveIntegrations key={organization.id} organizationId={organization.id} role={organization.role} userId={currentUser.id} onObjectsChanged={() => { void load(organization.id); }} /> : <div className="constructive-panel" role={profileError ? "alert" : "status"}>{profileError || "Загружаем данные аккаунта…"}{profileError && <button className="constructive-integration-quiet" type="button" onClick={() => void load(organization.id)}>Повторить</button>}</div>)}
      {section === "ProMan" && <Asmet messages={messages} conversationCatalog={conversationCatalog} loadPromanHistory={loadPromanHistory} rawEvents={rawEvents} dryRunReport={dryRunReport} runMaxDryRun={runMaxDryRun} dryRunBusy={dryRunBusy} canRunDryRun={organization.role === "CREATOR"} syncPromanConversations={syncPromanConversations} prommanSyncBusy={prommanSyncBusy} replayDiscrepancies={replayDiscrepancies} replayDiscrepancyOffset={replayDiscrepancyOffset} replayDiscrepancyTotal={replayDiscrepancyTotal} loadReplayDiscrepancyPage={loadReplayDiscrepancyPage} replayResult={replayResult} applySafeMaxReplay={applySafeMaxReplay} replayBusy={replayBusy} replayScopeReviewed={replayScopeReviewed} setReplayScopeReviewed={setReplayScopeReviewed} employees={[...data.employees, ...(data.archived_employees ?? [])]} objects={[...data.objects, ...(data.archived_objects ?? [])]} decideDiscrepancy={decideMaxReplayDiscrepancy} question={question} setQuestion={setQuestion} answer={answer} ask={ask} isPersonal={organization.id === personalOrganizationId} />}
        </div>
      </div>
    </main>
  );
}

function Overview({ data, currentUser, organizationsCount, onInvite, inviteName, inviteEmail, inviteRole, setInviteName, setInviteEmail, setInviteRole, inviteUrl, onNavigate }: { data: CabinetData; currentUser: CurrentUser | null; organizationsCount: number; onInvite: (event: FormEvent) => void; inviteName: string; inviteEmail: string; inviteRole: string; setInviteName: (value: string) => void; setInviteEmail: (value: string) => void; setInviteRole: (value: string) => void; inviteUrl: string; onNavigate: (section: Section) => void }) {
  const creator = data.organization[0]?.role === "CREATOR";
  const master = data.organization[0]?.role === "MASTER";
  const availableInviteRoles = creator
    ? [["MASTER", "Мастер"], ["BRIGADIER", "Бригадир"], ["WORKER", "Работник"], ["ACCOUNTANT", "Бухгалтер"], ["STOREKEEPER", "Кладовщик"], ["OTHER", "Другой персонал"]]
    : [["BRIGADIER", "Бригадир"], ["WORKER", "Работник"], ["ACCOUNTANT", "Бухгалтер"], ["STOREKEEPER", "Кладовщик"], ["OTHER", "Другой персонал"]];
  const selectedInviteRole = availableInviteRoles.some(([value]) => value === inviteRole) ? inviteRole : "BRIGADIER";
  const personalEmployee = currentUser ? data.employees.find((item) => item.user_id === currentUser.id) : undefined;
  const personalLedger = personalEmployee ? data.ledger.filter((row) => row.employee_id === personalEmployee.id) : [];
  const personalAmount = personalLedger.reduce((sum, row) => sum + row.amount, 0);
  return <>
    <div className="constructive-dashboard-grid">
      <div>
        <section className="constructive-role-hero"><div><p className="cabinet-kicker">ТЕКУЩАЯ РОЛЬ</p><h2>{roleLabel(data.organization[0]?.role, data.organization[0]?.role_label)}</h2><p>{creator ? "Полный доступ к данным и настройкам рабочего пространства" : master ? "Общие справочники и управление приглашениями своей команды" : "Доступ к рабочим данным в пределах назначенной роли"}</p></div><div className="constructive-role-mark" aria-hidden="true"><img src={appPath("/command-center/constructive.webp")} alt="" /></div></section>
        <section className="constructive-profile-section"><div className="constructive-section-head"><div><p className="cabinet-kicker">ПРОФИЛЬ И ДОСТУП</p><h2>Мой дашборд</h2></div><span className="constructive-count">{creator ? "Создатель" : roleLabel(data.organization[0]?.role, data.organization[0]?.role_label)}</span></div><div className="constructive-profile-grid"><div className="constructive-profile-card"><div className="constructive-card-icon">◎</div><h3>Мой профиль</h3><strong>{currentUser?.name ?? "Текущий пользователь"}</strong><p>Логин: {currentUser?.email ?? "не определён"}</p><p>Статус: {currentUser?.status ?? "ACTIVE"}</p><p>Доступ к рабочему пространству: активен</p><p>Организации, объекты, сотрудники и склады — отдельные справочники</p></div><div className="constructive-profile-card constructive-security-card"><div className="constructive-card-icon">◉</div><h3>Пароль аккаунта</h3><p className="constructive-warning">Управление паролем учётной записи Constructive</p><label>Текущий пароль<input type="password" autoComplete="current-password" /></label><label>Новый пароль<input type="password" autoComplete="new-password" /></label></div></div></section>
        {(creator || master) && <section className="constructive-panel constructive-invite-panel"><div className="constructive-section-head"><h2>{master ? "Пригласить в свою команду" : "Пригласить участника"}</h2><span className="constructive-count">ДО ПЕРВОГО ИСПОЛЬЗОВАНИЯ</span></div><p className="constructive-muted">Приглашение не привязывает человека к организации. Ссылка бессрочная и одноразовая. Уже зарегистрированный участник подтверждает приглашение своим текущим паролем.</p><form className="scout-form" onSubmit={onInvite}><label>Роль участника<select value={selectedInviteRole} onChange={(event) => setInviteRole(event.target.value)}>{availableInviteRoles.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label><label>Имя<input value={inviteName} onChange={(event) => setInviteName(event.target.value)} required minLength={2} /></label><label>Email / логин<input type="email" value={inviteEmail} onChange={(event) => setInviteEmail(event.target.value)} required /></label><button className="cabinet-primary-action" type="submit">Создать приглашение</button></form>{inviteUrl && <p className="constructive-muted">Ссылка: <a href={inviteUrl}>{inviteUrl}</a></p>}</section>}
        <div className="constructive-live-summary"><span><strong>{organizationsCount}</strong> организаций доступно</span><span><strong>{personalEmployee ? personalEmployee.full_name : "—"}</strong> мой профиль в штате</span><span><strong>{personalLedger.length}</strong> моих строк журнала</span><span><strong>{money(personalAmount)}</strong> мои начисления</span></div>
      </div>
      <aside className="constructive-right-rail"><section className="constructive-access-panel"><div className="constructive-section-head"><div><p className="cabinet-kicker">МОЙ ДОСТУП</p><h2>Профиль Constructive</h2></div><strong className="constructive-team-count">{organizationsCount}</strong></div><AccessLevel active={creator} title={creator ? "Создатель" : roleLabel(data.organization[0]?.role, data.organization[0]?.role_label) ?? "Пользователь"} detail="Роль в рабочем пространстве Constructive" /><AccessLevel title="Справочник организаций" detail={`${organizationsCount} записей в независимом справочнике`} /></section><section className="constructive-quick-panel"><p className="cabinet-kicker">НАВИГАЦИЯ</p><h2>Общие справочники</h2><button type="button" onClick={() => onNavigate("Организации")}>Открыть организации<span>↗</span></button><p>Организации, объекты, сотрудники и склады ведутся как отдельные справочники.</p></section></aside>
    </div>
  </>;
}

function AccessLevel({ active = false, title, detail }: { active?: boolean; title: string; detail: string }) { return <div className={`constructive-access-level${active ? " active" : ""}`}><span className="constructive-access-dot" /> <div><strong>{title}</strong><small>{detail}</small></div></div>; }

function OrganizationList({ organizations, selectedId, onSelect, onMove }: { organizations: Organization[]; selectedId: string; onSelect: (organizationId: string) => void; onMove: (organizationId: string, direction: -1 | 1) => void }) {
  const selected = organizations.find((item) => item.id === selectedId);
  return <section className="constructive-panel">
    <div className="constructive-section-head"><h2>Организации</h2><span className="constructive-count">{organizations.length} записей</span></div>
    {selected && <div className="constructive-selected-org" aria-label={`Открыта организация ${selected.name}`}>
      <p className="cabinet-kicker">ОТКРЫТА ОРГАНИЗАЦИЯ</p>
      <h3>{selected.name}</h3>
      {selected.legal_name && selected.legal_name !== selected.name && <p>{selected.legal_name}</p>}
      <p>ИНН {selected.inn ?? "не указан"}{selected.registration_number ? ` · ${selected.name.startsWith("ИП ") ? "ОГРНИП" : "ОГРН"} ${selected.registration_number}` : ""}</p>
      {selected.legal_address && <p>{selected.legal_address}</p>}
      {selected.manual_address && <p>Точный адрес: {selected.manual_address}</p>}
      {selected.registration_location && <p>Место регистрации: {selected.registration_location}</p>}
      {selected.registration_date && <p>Дата регистрации: {selected.registration_date.split("-").reverse().join(".")}</p>}
      {selected.primary_activity && <p>Основной вид деятельности: {selected.primary_activity}{selected.primary_okved ? ` (${selected.primary_okved})` : ""}</p>}
      {selected.director_name && <p>Руководитель: {selected.director_name}</p>}
      {selected.registry_source_url && <a href={selected.registry_source_url} target="_blank" rel="noopener noreferrer">Карточка Rusprofile ↗</a>}
    </div>}
    {organizations.length ? <div className="constructive-list">{organizations.map((item, index) =>
      <div className={`constructive-list-row${item.id === selectedId ? " is-selected" : ""}`} key={item.id}>
        <div className="constructive-org-entry">
          <Link className={`constructive-list-button${item.id === selectedId ? " is-selected" : ""}`} href={`/cabinet/detail/organization/${encodeURIComponent(item.id)}`} aria-current={item.id === selectedId ? "page" : undefined}>
            <span className="constructive-org-name"><strong>{item.name}</strong><small>{item.inn ? `ИНН ${item.inn}` : item.role === "CREATOR" ? "Создатель" : item.role}</small></span>
            <em className="constructive-status">Подробнее&nbsp;↗</em>
          </Link>
          <button className="constructive-org-context-button" type="button" aria-label={`Выбрать ${item.name} для рабочего контекста`} aria-pressed={item.id === selectedId} onClick={() => void onSelect(item.id)}>{item.id === selectedId ? "Выбрана" : "Выбрать"}</button>
        </div>
        <div className="constructive-order-controls"><button type="button" aria-label={`Переместить ${item.name} вверх`} disabled={index === 0} onClick={() => onMove(item.id, -1)}>↑</button><button type="button" aria-label={`Переместить ${item.name} вниз`} disabled={index === organizations.length - 1} onClick={() => onMove(item.id, 1)}>↓</button></div>
      </div>
    )}</div> : <EmptyState text="Организаций в доступной области нет." />}
  </section>;
}

function Contacts({ contacts }: { contacts: Contact[] }) {
  return <section className="constructive-panel"><div className="constructive-section-head"><h2>Контакты</h2><span className="constructive-count">{contacts.length} записей</span></div>{contacts.length ? <div className="constructive-list">{contacts.map((item) => <Link className="constructive-entity-link" href={`/cabinet/detail/contact/${encodeURIComponent(item.user_id)}`} key={item.user_id}><strong>{item.name}</strong><span>{item.email} · MAX: {item.max_user_id_masked || "не привязан"}</span><em>{item.role_label} · Открыть карточку ↗</em></Link>)}</div> : <EmptyState text="Контактов в доступной области нет." />}</section>;
}

function EntityList({ title, items, empty }: { title: string; items: Array<{ title: string; detail: string; status: string; images?: string[]; href?: string }>; empty: string }) {
  return <section className="constructive-panel"><div className="constructive-section-head"><h2>{title}</h2><span className="constructive-count">{items.length} записей</span></div>{items.length ? <div className="constructive-list">{items.map((item) => item.href ? <Link className="constructive-entity-link" href={item.href} key={`${item.title}-${item.status}`}><strong>{item.title}</strong>{item.detail && <span>{item.detail}</span>}{item.images?.map((url) => <ConstructiveObjectImage className="constructive-object-image" key={url} src={url} alt={`Изображение объекта: ${item.title}`} />)}<em>Открыть карточку&nbsp;↗</em></Link> : <div key={`${item.title}-${item.status}`}><strong>{item.title}</strong>{item.detail && <span>{item.detail}</span>}<em className="constructive-status">{item.status}</em></div>)}</div> : <EmptyState text={empty} />}</section>;
}

type DirectoryItem = { title: string; detail: string; status: string; images?: string[]; href?: string };

function DirectoryList({ title, activeItems, archivedItems, empty }: { title: string; activeItems: DirectoryItem[]; archivedItems: DirectoryItem[]; empty: string }) {
  const [showArchived, setShowArchived] = useState(false);
  const items = showArchived ? archivedItems : activeItems;
  return <section className="constructive-panel">
    <div className="constructive-directory-head">
      <div className="constructive-section-head"><h2>{title}</h2><span className="constructive-count">{items.length} записей</span></div>
      <div className="constructive-directory-tabs" role="tablist" aria-label={`${title}: действующие и архив`}>
        <button type="button" role="tab" aria-selected={!showArchived} className={!showArchived ? "is-active" : ""} onClick={() => setShowArchived(false)}>Действующие <span>{activeItems.length}</span></button>
        <button type="button" role="tab" aria-selected={showArchived} className={showArchived ? "is-active" : ""} onClick={() => setShowArchived(true)}>Архив <span>{archivedItems.length}</span></button>
      </div>
    </div>
    {items.length ? <div className="constructive-list">{items.map((item) => <Link className="constructive-entity-link" href={item.href ?? "#"} key={`${item.title}-${item.status}`}><strong>{item.title}</strong>{item.detail && <span>{item.detail}</span>}{item.images?.map((url) => <ConstructiveObjectImage className="constructive-object-image" key={url} src={url} alt={`Изображение объекта: ${item.title}`} />)}<em>Открыть карточку&nbsp;↗</em></Link>)}</div> : <EmptyState text={showArchived ? `В архиве нет записей ${title.toLocaleLowerCase("ru-RU")}.` : empty} />}
  </section>;
}

function Ledger({ data }: { data: CabinetData }) {
  return <section className="constructive-panel"><div className="constructive-section-head"><h2>Журнал работ</h2><span className="constructive-count">{data.ledger.length} строк</span></div>{data.ledger.length ? <div className="constructive-list">{data.ledger.map((row) => <div key={row.id}><strong>{row.work_type} · {row.quantity}</strong><span>{new Date(row.work_date).toLocaleDateString("ru-RU")} · {money(row.amount)}</span><em className="constructive-status">Подтверждено</em></div>)}</div> : <EmptyState text="Распознанных строк работ пока нет." />}</section>;
}

function Timesheet({ rows, employees, objects, canReview, onReview }: { rows: WorkHourEntry[]; employees: Employee[]; objects: ConstructiveObject[]; canReview: boolean; onReview: (entryId: string, payload: { decision: "RECORD" | "IGNORE"; employee_id?: string; object_id?: string; hours?: number; reason?: string }) => void }) {
  const [drafts, setDrafts] = useState<Record<string, { employee_id: string; object_id: string; hours: string; reason: string }>>({});
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [employeeId, setEmployeeId] = useState("");
  const [objectId, setObjectId] = useState("");
  const [view, setView] = useState<"days" | "employees" | "objects">("days");
  const [page, setPage] = useState(0);
  const [pendingPage, setPendingPage] = useState(0);
  const filtered = filterTimesheetRows(rows, { from, to, employeeId, objectId });
  const totals = summarizeTimesheetRows(filtered);
  const accepted = filtered.filter((row) => row.status === "RECORDED" && row.hours !== null);
  const pending = filtered.filter((row) => row.status === "NEEDS_REVIEW");
  const ignored = filtered.filter((row) => row.status === "IGNORED");
  const pageSize = 100;
  const pageRows = accepted.slice(page * pageSize, (page + 1) * pageSize);
  const pendingPageRows = pending.slice(pendingPage * pageSize, (pendingPage + 1) * pageSize);
  const employeeGroups = new Map<string, WorkHourEntry[]>();
  const objectGroups = new Map<string, WorkHourEntry[]>();
  for (const row of accepted) {
    const employeeKey = row.employee_id ?? "unknown";
    employeeGroups.set(employeeKey, [...(employeeGroups.get(employeeKey) ?? []), row]);
    const objectKey = `${row.object_id ?? "unknown"}::${row.niche_name ?? ""}`;
    objectGroups.set(objectKey, [...(objectGroups.get(objectKey) ?? []), row]);
  }
  const setFilter = (setter: (value: string) => void, value: string) => { setter(value); setPage(0); setPendingPage(0); };
  const hoursText = (value: number | string | null) => value === null ? "—" : `${new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(Number(value))} ч`;
  const showRate = (value: number | string | null) => value === null ? "Нет ставки" : `${money(value)}/ч`;
  return <div className="constructive-overview-grid">
    <section className="constructive-panel constructive-timesheet-panel">
      <div className="constructive-section-head"><div><p className="cabinet-kicker">ПОДТВЕРЖДЁННЫЕ ЗАПИСИ РАБОЧЕГО ЧАТА</p><h2>Табель · начислено за работу</h2></div><span className="constructive-count">{accepted.length} строк · {pending.length} требуют проверки</span></div>
      <div className="constructive-timesheet-filters">
        <label>С даты<input type="date" value={from} onChange={(event) => setFilter(setFrom, event.target.value)} /></label>
        <label>По дату<input type="date" value={to} onChange={(event) => setFilter(setTo, event.target.value)} /></label>
        <label>Сотрудник<select value={employeeId} onChange={(event) => setFilter(setEmployeeId, event.target.value)}><option value="">Все сотрудники</option>{employees.map((person) => <option key={person.id} value={person.id}>{person.display_name ?? person.full_name}</option>)}</select></label>
        <label>Объект<select value={objectId} onChange={(event) => setFilter(setObjectId, event.target.value)}><option value="">Все объекты</option>{objects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      </div>
      <div className="constructive-live-summary">
        <span><strong>{totals.employeeCount}</strong> сотрудников</span>
        <span><strong>{new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(Number(totals.hours))}</strong> человеко-часов</span>
        <span><strong>{money(totals.amount)}</strong> начислено по ставкам</span>
        <span><strong>{totals.rowsWithoutRate}</strong> строк без ставки</span>
      </div>
      <div className="constructive-directory-tabs" role="tablist" aria-label="Вид табеля">
        <button type="button" role="tab" aria-selected={view === "days"} className={view === "days" ? "is-active" : ""} onClick={() => setView("days")}>По дням</button>
        <button type="button" role="tab" aria-selected={view === "employees"} className={view === "employees" ? "is-active" : ""} onClick={() => setView("employees")}>По сотрудникам</button>
        <button type="button" role="tab" aria-selected={view === "objects"} className={view === "objects" ? "is-active" : ""} onClick={() => setView("objects")}>По объектам</button>
      </div>
      {view === "days" && <>
        <p className="constructive-table-scroll-hint">На узком экране каждая запись раскрывается отдельной карточкой со ставкой и начислением.</p>
        <div className="constructive-timesheet-table-wrap"><table className="constructive-timesheet-table"><thead><tr><th>Дата</th><th>Сотрудник</th><th>Объект / ниша</th><th>Часы</th><th>Ставка</th><th>Начислено</th></tr></thead><tbody>
          {pageRows.map((row) => <tr key={row.id}>
            <td data-label="Дата">{row.work_date.split("-").reverse().join(".")}</td>
            <td data-label="Сотрудник">{row.employee_id ? <Link href={`/cabinet/detail/employee/${encodeURIComponent(row.employee_id)}`}>{employees.find((person) => person.id === row.employee_id)?.display_name ?? row.employee_name ?? "Сотрудник не указан"}</Link> : "Сотрудник не указан"}</td>
            <td data-label="Объект / ниша">{row.object_id ? <Link href={`/cabinet/detail/object/${encodeURIComponent(row.object_id)}`}>{row.object_name ?? "Объект не указан"}</Link> : "Объект не указан"}{row.niche_name ? ` · ${row.niche_name}` : ""}</td>
            <td data-label="Часы">{hoursText(row.hours)}</td><td data-label="Ставка">{showRate(row.rate)}</td><td data-label="Начислено">{row.amount === null ? "—" : money(row.amount)}</td>
          </tr>)}
        </tbody></table></div>
        {!accepted.length && <EmptyState text="В выбранном периоде нет подтверждённых строк." />}
        <div className="constructive-timesheet-pagination"><span>Показано {accepted.length ? page * pageSize + 1 : 0}–{Math.min((page + 1) * pageSize, accepted.length)} из {accepted.length}</span><button type="button" disabled={page === 0} onClick={() => setPage((current) => Math.max(0, current - 1))}>Назад</button><button type="button" disabled={(page + 1) * pageSize >= accepted.length} onClick={() => setPage((current) => current + 1)}>Далее</button></div>
      </>}
      {view === "employees" && <div className="constructive-list">{[...employeeGroups.entries()].map(([id, group]) => { const sum = summarizeTimesheetRows(group); const person = employees.find((item) => item.id === id); return <Link className="constructive-entity-link" href={person ? `/cabinet/detail/employee/${encodeURIComponent(id)}` : "#"} key={id}><strong>{person?.display_name ?? person?.full_name ?? "Сотрудник не указан"}</strong><span>{hoursText(sum.hours)} · {sum.rowsWithoutRate ? `${money(sum.amount)} начислено · ${sum.rowsWithoutRate} без ставки` : `${money(sum.amount)} начислено`}</span><em>Открыть записи сотрудника ↗</em></Link>; })}{!employeeGroups.size && <EmptyState text="Нет подтверждённых записей для выбранных фильтров." />}</div>}
      {view === "objects" && <div className="constructive-list">{[...objectGroups.entries()].map(([key, group]) => { const id = group[0].object_id ?? "unknown"; const sum = summarizeTimesheetRows(group); const item = objects.find((candidate) => candidate.id === id); const people = new Set(group.map((row) => row.employee_id).filter(Boolean)).size; const niche = group[0].niche_name; return <Link className="constructive-entity-link" href={item ? `/cabinet/detail/object/${encodeURIComponent(id)}` : "#"} key={key}><strong>{item?.name ?? "Объект не указан"}{niche ? ` · ${niche}` : ""}</strong><span>{people} чел. · {hoursText(sum.hours)} · {money(sum.amount)} ФОТ начислено{sum.rowsWithoutRate ? ` · ${sum.rowsWithoutRate} без ставки` : ""}</span><em>Открыть записи объекта ↗</em></Link>; })}{!objectGroups.size && <EmptyState text="Нет подтверждённых записей для выбранных фильтров." />}</div>}
      <p className="constructive-muted">Суммы показывают начисление по ставке, действовавшей на дату работы. Если ставки нет, часы остаются в табеле, а начисление не подставляется.</p>
    </section>
    <section className="constructive-panel"><div className="constructive-section-head"><div><p className="cabinet-kicker">НЕ ПОПАЛИ В НАЧИСЛЕНИЯ</p><h2>Требуют проверки</h2></div><span className="constructive-count">{pending.length} строк</span></div>{pending.length ? <><div className="constructive-list">{pendingPageRows.map((row) => { const draft = drafts[row.id] ?? { employee_id: row.employee_id ?? "", object_id: row.object_id ?? "", hours: row.hours?.toString() ?? "", reason: "" }; return <div key={row.id}><strong>{row.work_date.split("-").reverse().join(".")} · {row.object_name ?? "объект не определён"}</strong><span>{row.raw_line}</span><em className="constructive-status">{row.review_reason ?? "Проверьте запись"}</em>{canReview && <div className="scout-form"><label>Работник<select value={draft.employee_id} onChange={(event) => setDrafts((current) => ({ ...current, [row.id]: { ...draft, employee_id: event.target.value } }))}><option value="">Выбрать работника</option>{employees.map((person) => <option key={person.id} value={person.id}>{person.display_name ?? person.full_name}</option>)}</select></label><label>Объект<select value={draft.object_id} onChange={(event) => setDrafts((current) => ({ ...current, [row.id]: { ...draft, object_id: event.target.value } }))}><option value="">Выбрать объект</option>{objects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label>Часы<input type="number" min="0.01" max="24" step="0.25" value={draft.hours} onChange={(event) => setDrafts((current) => ({ ...current, [row.id]: { ...draft, hours: event.target.value } }))} /></label><button type="button" className="cabinet-primary-action" disabled={!draft.employee_id || !draft.object_id || !draft.hours} onClick={() => onReview(row.id, { decision: "RECORD", employee_id: draft.employee_id, object_id: draft.object_id, hours: Number(draft.hours) })}>Подтвердить часы</button><label>Причина исключения<input value={draft.reason} onChange={(event) => setDrafts((current) => ({ ...current, [row.id]: { ...draft, reason: event.target.value } }))} placeholder="Укажите причину" /></label><button type="button" disabled={draft.reason.trim().length < 3} onClick={() => onReview(row.id, { decision: "IGNORE", reason: draft.reason.trim() })}>Исключить с причиной</button></div>}</div>; })}</div><div className="constructive-timesheet-pagination"><span>Проверка: показано {pending.length ? pendingPage * pageSize + 1 : 0}–{Math.min((pendingPage + 1) * pageSize, pending.length)} из {pending.length}</span><button type="button" disabled={pendingPage === 0} onClick={() => setPendingPage((current) => Math.max(0, current - 1))}>Предыдущие проверки</button><button type="button" disabled={(pendingPage + 1) * pageSize >= pending.length} onClick={() => setPendingPage((current) => current + 1)}>Следующие проверки</button></div></> : <EmptyState text="Нет строк, ожидающих проверки." />}</section>
    <section className="constructive-panel"><div className="constructive-section-head"><div><p className="cabinet-kicker">ИСКЛЮЧЕНЫ ИЗ ИТОГОВ</p><h2>Исключено</h2></div><span className="constructive-count">{ignored.length} строк</span></div>{ignored.length ? <div className="constructive-list">{ignored.slice(0, 100).map((row) => <div key={row.id}><strong>{row.work_date.split("-").reverse().join(".")} · {row.object_name ?? "объект не определён"} · {row.employee_name ?? "работник не определён"}</strong><span>{row.raw_line}{row.hours !== null ? ` · ${row.hours} ч` : ""}</span><em className="constructive-status">{row.review_reason ?? "Причина исключения не сохранена"}</em></div>)}</div> : <EmptyState text="Исключённых строк нет." />}</section>
  </div>;
}
function Asmet({ messages, conversationCatalog, loadPromanHistory, rawEvents, dryRunReport, runMaxDryRun, dryRunBusy, canRunDryRun, syncPromanConversations, prommanSyncBusy, replayDiscrepancies, replayDiscrepancyOffset, replayDiscrepancyTotal, loadReplayDiscrepancyPage, replayResult, applySafeMaxReplay, replayBusy, replayScopeReviewed, setReplayScopeReviewed, employees, objects, decideDiscrepancy, question, setQuestion, answer, ask, isPersonal }: { messages: AsmetMessage[]; conversationCatalog: PromanConversationCatalog[]; loadPromanHistory: (dialogId: string, offset?: number) => Promise<PromanHistoryPage>; rawEvents: MaxRawEvent[]; dryRunReport: MaxDryRun | null; runMaxDryRun: () => void; dryRunBusy: boolean; canRunDryRun: boolean; syncPromanConversations: () => void; prommanSyncBusy: boolean; replayDiscrepancies: MaxReplayDiscrepancy[]; replayDiscrepancyOffset: number; replayDiscrepancyTotal: number; loadReplayDiscrepancyPage: (offset: number) => void; replayResult: MaxReplayResult | null; applySafeMaxReplay: () => void; replayBusy: boolean; replayScopeReviewed: boolean; setReplayScopeReviewed: (value: boolean) => void; employees: Employee[]; objects: ConstructiveObject[]; decideDiscrepancy: (id: string, payload: { decision: "KEEP_CURRENT" | "ACCEPT_PARSER" | "MANUAL_CORRECTION" | "EXCLUDE" | "DEFER"; comment?: string; rows?: Array<{ work_date: string; employee_id: string; object_id: string; hours: number; raw_line: string }> }) => void; question: string; setQuestion: (value: string) => void; answer: string; ask: (event: FormEvent) => void; isPersonal: boolean }) {
  const [correctionDrafts, setCorrectionDrafts] = useState<Record<string, ReplayCorrectionRow[]>>({});
  const [decisionComments, setDecisionComments] = useState<Record<string, string>>({});
  const [historyByDialog, setHistoryByDialog] = useState<Record<string, AsmetMessage[]>>({});
  const [historyNextOffset, setHistoryNextOffset] = useState<Record<string, number | null>>({});
  const [historyLoading, setHistoryLoading] = useState<Record<string, boolean>>({});
  const [historyErrors, setHistoryErrors] = useState<Record<string, string>>({});
  const loadedHistory = useMemo(() => Object.values(historyByDialog).flat(), [historyByDialog]);
  const conversations = useMemo(() => groupPromanMessages([...messages, ...loadedHistory], conversationCatalog), [messages, loadedHistory, conversationCatalog]);
  const [selectedDialogId, setSelectedDialogId] = useState("");
  async function ensureHistory(dialogId: string, offset = 0) {
    if (!dialogId || historyLoading[dialogId]) return;
    setHistoryLoading((current) => ({ ...current, [dialogId]: true }));
    setHistoryErrors((current) => ({ ...current, [dialogId]: "" }));
    try {
      const page = await loadPromanHistory(dialogId, offset);
      setHistoryByDialog((current) => ({
        ...current,
        [dialogId]: offset === 0 ? page.messages : [...(current[dialogId] ?? []), ...page.messages],
      }));
      setHistoryNextOffset((current) => ({ ...current, [dialogId]: page.next_offset }));
    } catch {
      setHistoryErrors((current) => ({ ...current, [dialogId]: "Не удалось загрузить историю этого диалога" }));
    } finally {
      setHistoryLoading((current) => ({ ...current, [dialogId]: false }));
    }
  }
  useEffect(() => {
    if (!conversations.some((conversation) => conversation.dialogId === selectedDialogId)) {
      setSelectedDialogId(conversations[0]?.dialogId ?? "");
    }
  }, [conversations, selectedDialogId]);
  useEffect(() => {
    if (selectedDialogId && !Object.prototype.hasOwnProperty.call(historyByDialog, selectedDialogId)) {
      void ensureHistory(selectedDialogId);
    }
  }, [selectedDialogId, historyByDialog]);
  const selectedConversation = conversations.find((conversation) => conversation.dialogId === selectedDialogId) ?? null;
  return <div className="constructive-overview-grid">
    <section className="constructive-panel"><div className="constructive-section-head"><h2>Запрос ProMan</h2><span className="constructive-count">РОЛЬ С УЧЁТОМ ДОСТУПА</span></div><form className="scout-form" onSubmit={ask}><label className="scout-form-wide">Вопрос<textarea value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Например: сколько начислено?" required /></label><button className="cabinet-primary-action" type="submit" disabled={isPersonal || !question.trim()}>{isPersonal ? "Выберите организацию для запроса" : "Получить ответ"}</button></form>{answer && <div className="cabinet-message" role="status">{answer}</div>}</section>
    <section className="constructive-panel constructive-promman-dialogs" aria-labelledby="promman-dialogs-heading"><div className="constructive-section-head"><div><p className="cabinet-kicker">ПОЛНАЯ ИСТОРИЯ PRO­MAN</p><h2 id="promman-dialogs-heading">Диалоги с ProMan</h2></div><div className="constructive-section-actions"><span className="constructive-count">{conversations.length} диалогов</span><button type="button" className="cabinet-primary-action" onClick={syncPromanConversations} disabled={!canRunDryRun || prommanSyncBusy}>{prommanSyncBusy ? "Синхронизируем…" : "Обновить все диалоги"}</button></div></div><p className="constructive-muted">Каталог строится по подключённым webhook-событиям MAX и настроенному рабочему чату. MAX не отдаёт отдельный список всех чатов, поэтому неизвестные API чаты не могут быть показаны до события от MAX.</p>{conversations.length ? <div className="constructive-promman-layout"><nav className="constructive-promman-nav" aria-label="Диалоги ProMan">{conversations.map((conversation) => <button key={conversation.dialogId} type="button" className={conversation.dialogId === selectedDialogId ? "is-selected" : ""} onClick={() => { setSelectedDialogId(conversation.dialogId); void ensureHistory(conversation.dialogId); }}><strong>{conversation.title}</strong><span>{conversation.dialogType === "PERSONAL" ? "Личный чат" : "Рабочий чат"} · {conversation.messageCount} сообщ.</span></button>)}</nav>{selectedConversation ? <div className="constructive-promman-history" aria-live="polite"><div className="constructive-section-head"><div><h3>{selectedConversation.title}</h3><span className="constructive-count">{selectedConversation.messageCount} сообщений</span></div></div>{historyLoading[selectedDialogId] && <p role="status">Загружаем историю диалога…</p>}{historyErrors[selectedDialogId] && <p role="alert">{historyErrors[selectedDialogId]}</p>}{selectedConversation.messages.length ? selectedConversation.messages.map((message) => <article key={message.id} className={`constructive-promman-message ${message.direction === "OUTBOUND" ? "is-outbound" : "is-inbound"}`}><div><strong>{message.direction === "OUTBOUND" ? "ProMan" : "Входящее сообщение"}</strong><span>{new Date(message.sent_at ?? message.created_at).toLocaleString("ru-RU")}</span></div><p>{message.text}</p><small>{message.status} · {message.external_message_id}</small></article>) : !historyLoading[selectedDialogId] && !historyErrors[selectedDialogId] && <EmptyState text="Диалог обнаружен, но сохранённой истории пока нет. Запустите обновление всех диалогов." />}{historyNextOffset[selectedDialogId] != null && <button type="button" onClick={() => void ensureHistory(selectedDialogId, historyNextOffset[selectedDialogId] ?? 0)} disabled={historyLoading[selectedDialogId]}>Загрузить ещё</button>}</div> : <EmptyState text="Выберите диалог для просмотра истории." />}</div> : <EmptyState text="Сохранённых или обнаруженных диалогов ProMan в доступной области нет." />}</section>
    <section className="constructive-panel"><div className="constructive-section-head"><h2>История обработки</h2><span className="constructive-count">{loadedHistory.length} сообщений</span></div>{loadedHistory.length ? <div className="constructive-list">{loadedHistory.map((message) => <div key={message.id}><strong>{message.status} · {message.external_message_id}</strong>{message.organization_name && <small>{message.organization_name}</small>}<span>{message.text}</span>{message.rejections.length > 0 && <em className="constructive-status">Причины: {message.rejections.map((item) => item.reason).join(", ")}</em>}</div>)}</div> : <EmptyState text="Выберите диалог, чтобы загрузить его историю ProMan." />}</section>
    <section className="constructive-panel"><div className="constructive-section-head"><h2>Сырые события MAX</h2><span className="constructive-count">{rawEvents.length} из последних 50</span></div>{rawEvents.length ? <div className="constructive-list">{rawEvents.map((event) => <details key={event.id}><summary><strong>{event.update_type} · {event.external_message_id ?? "без message_id"}</strong><span>{event.handling_status} · {event.external_sender_name ?? event.external_sender_id ?? "автор неизвестен"}</span><em className="constructive-status">{event.handling_error ?? (event.attachments?.length ? `${event.attachments.length} вложений` : "исходное событие сохранено")}</em></summary><pre>{JSON.stringify(event.raw_payload, null, 2)}</pre></details>)}</div> : <EmptyState text="События MAX доступны Создателю выбранной организации." />}</section>
    <section className="constructive-panel"><div className="constructive-section-head"><div><p className="cabinet-kicker">ИСТОРИЧЕСКИЕ MAX-СООБЩЕНИЯ</p><h2>Сверка parser с табелем</h2></div><button type="button" className="cabinet-primary-action" disabled={!canRunDryRun || dryRunBusy} onClick={runMaxDryRun}>{dryRunBusy ? "Сверяем…" : "Выполнить dry-run"}</button></div><p>Dry-run ничего не записывает. Перед safe replay ниже показывается весь охват строк parser; существующие часы не перезаписываются.</p>{dryRunReport && <><div className="constructive-live-summary"><span><strong>{dryRunReport.messages_scanned}</strong> сообщений</span><span><strong>{dryRunReport.candidate_rows}</strong> строк parser</span><span><strong>{dryRunReport.messages_with_differences}</strong> расхождений</span><span><strong>{dryRunReport.messages_without_candidates}</strong> без кандидата</span></div><div className="constructive-live-summary"><span><strong>{dryRunReport.apply_impact.auto_safe_entry_count}</strong> новых строк (без конфликтов)</span><span><strong>{dryRunReport.apply_impact.auto_safe_hours}</strong> ч к добавлению</span><span><strong>{money(dryRunReport.apply_impact.estimated_labor_cost)}{dryRunReport.apply_impact.estimated_labor_cost_complete ? "" : " + неизвестные ставки"}</strong> расчётные затраты</span><span><strong>{dryRunReport.apply_impact.messages_needing_creator_review}</strong> сообщений требуют решения Создателя</span></div><p>Сотрудники: {dryRunReport.apply_impact.affected_employee_names.join(", ") || "—"}. Объекты: {dryRunReport.apply_impact.affected_object_names.join(", ") || "—"}. Строк без однозначной часовой ставки: {dryRunReport.apply_impact.rows_needing_rate}.</p><div className="constructive-list">{Object.entries(dryRunReport.discrepancy_type_counts).map(([type, count]) => <div key={type}><strong>{type}</strong><span>{count} случаев</span></div>)}{dryRunReport.differences.map((difference, index) => <details key={`${difference.message_id}-${index}`}><summary><strong>MAX {difference.message_id}</strong><span>Табель: {difference.saved_recorded_rows} · parser: {difference.candidate_rows} · {difference.discrepancies.map((item) => item.type).join(", ")}</span></summary><p>{difference.source_text}</p><small>Текущие данные: {JSON.stringify(difference.saved)}</small><small>Предложение parser: {JSON.stringify(difference.proposed)}</small></details>)}</div><h3>Все строки preview ({dryRunReport.proposed_rows.length})</h3><div className="constructive-list">{dryRunReport.proposed_rows.map((row, index) => <details key={`${row.message_id}-${index}`}><summary><strong>{row.work_date} · {row.employee_name ?? "Сотрудник не распознан"} · {row.hours ?? "?"} ч</strong><span>{row.object_name ?? "Объект не распознан"} · {row.status}{row.review_reason ? ` · ${row.review_reason}` : ""} · MAX {row.message_id}</span></summary><p>{row.raw_line}</p></details>)}</div><em className="constructive-status">Записей изменено: {dryRunReport.writes_performed} · parser {dryRunReport.parser_version} · preview {dryRunReport.preview_hash.slice(0, 12)}</em>{canRunDryRun && <><label><input type="checkbox" checked={replayScopeReviewed} onChange={(event) => setReplayScopeReviewed(event.target.checked)} disabled={!dryRunReport.safe_apply_enabled || dryRunReport.proposed_rows.length === 0} /> Я просмотрел все {dryRunReport.proposed_rows.length} строк preview и подтверждаю этот охват.</label>{!dryRunReport.safe_apply_enabled && <p role="status">Safe replay выключен на сервере до завершения staging- и backup-проверок.</p>}<button type="button" className="cabinet-primary-action" disabled={!dryRunReport.safe_apply_enabled || !replayScopeReviewed || replayBusy || dryRunReport.writes_performed !== 0 || dryRunReport.proposed_rows.length === 0} onClick={applySafeMaxReplay}>{replayBusy ? "Применяем…" : "Применить safe replay по этому preview"}</button></>}{replayResult && <div role="status">Batch {replayResult.replay_batch_id}: создано {replayResult.entries_created}, без изменений {replayResult.entries_unchanged}, расхождений {replayResult.discrepancies_created}, Δ {replayResult.hours_delta} ч.</div>}</>}</section>
    <section className="constructive-panel"><div className="constructive-section-head"><div><p className="cabinet-kicker">ProMan → РАСХОЖДЕНИЯ</p><h2>Очередь ручной проверки</h2></div><span className="constructive-count">{replayDiscrepancyTotal} записей{replayDiscrepancyTotal > 0 ? ` · показаны ${replayDiscrepancyOffset + 1}–${Math.min(replayDiscrepancyOffset + replayDiscrepancies.length, replayDiscrepancyTotal)}` : ""}</span></div>{replayDiscrepancies.length ? <div className="constructive-list">{replayDiscrepancies.map((item) => {
      const suggestedRows = item.proposed_rows.map((row) => ({
        work_date: String(row.work_date ?? ""), employee_id: String(row.employee_id ?? ""),
        object_id: String(row.object_id ?? ""), hours: String(row.hours ?? ""), raw_line: String(row.raw_line ?? item.source_text),
      }));
      const correctionRows = correctionDrafts[item.id] ?? (suggestedRows.length ? suggestedRows : [{ work_date: "", employee_id: "", object_id: "", hours: "", raw_line: item.source_text }]);
      const comment = decisionComments[item.id] ?? "";
      const canAcceptParser = suggestedRows.length > 0 && item.proposed_rows.every((row) => row.status === "RECORDED" && row.employee_id && row.object_id && row.hours !== null);
      const canSubmitManual = correctionRows.length > 0 && correctionRows.every((row) => row.work_date && row.employee_id && row.object_id && Number(row.hours) > 0 && row.raw_line.trim());
      const updateCorrection = (rowIndex: number, field: keyof ReplayCorrectionRow, value: string) => setCorrectionDrafts((previous) => ({ ...previous, [item.id]: correctionRows.map((row, index) => index === rowIndex ? { ...row, [field]: value } : row) }));
      const pending = item.review_status === "OPEN" || item.review_status === "DEFERRED";
      return <details key={item.id}><summary><strong>{item.discrepancy_type} · {item.severity} · {item.review_status}</strong><span>MAX {item.source_message_id} · {item.source_chat_id}</span></summary><div><h4>Исходное сообщение</h4><p>{item.source_text}</p><h4>Текущий табель</h4>{item.current_rows.length ? item.current_rows.map((row, index) => <p key={index}>{String(row.work_date ?? "дата не указана")} · {String(row.employee_name ?? row.employee_id ?? "работник не определён")} · {String(row.object_name ?? row.object_id ?? "объект не определён")} · {String(row.hours ?? "?")} ч · {String(row.status ?? "")}</p>) : <p>Текущих строк нет.</p>}<h4>Предложение parser</h4>{item.proposed_rows.length ? item.proposed_rows.map((row, index) => <p key={index}>{String(row.work_date ?? "дата не указана")} · {String(row.employee_name ?? row.employee_id ?? "работник не определён")} · {String(row.object_name ?? row.object_id ?? "объект не определён")} · {String(row.hours ?? "?")} ч · {String(row.status ?? "")} · {String(row.raw_line ?? "")}</p>) : <p>Parser не предложил строк.</p>}{item.comment && <em className="constructive-status">Решение / комментарий: {item.comment}</em>}<h4>История parser</h4>{item.processing_attempts.length ? item.processing_attempts.map((attempt) => <p key={attempt.id}>{attempt.created_at ?? "время неизвестно"} · {attempt.parser_version} · {attempt.outcome}{attempt.error ? ` · ${attempt.error}` : ""}</p>) : <p>Записей обработки пока нет.</p>}<h4>Аудит решений</h4>{item.audit_history.length ? item.audit_history.map((event) => <details key={event.id}><summary>{event.created_at ?? "время неизвестно"} · {event.action} · {event.actor_id}</summary><pre>{JSON.stringify({ before: event.before, after: event.after, metadata: event.metadata }, null, 2)}</pre></details>) : <p>Действий по этой записи пока нет.</p>}
        {pending && canRunDryRun && <div className="constructive-list"><label>Комментарий к решению<input value={comment} onChange={(event) => setDecisionComments((previous) => ({ ...previous, [item.id]: event.target.value }))} placeholder="Причина или пояснение" /></label><div className="constructive-section-head"><h4>Ручная корректировка полного набора строк</h4><button type="button" onClick={() => setCorrectionDrafts((previous) => ({ ...previous, [item.id]: [...correctionRows, { work_date: "", employee_id: "", object_id: "", hours: "", raw_line: item.source_text }] }))}>Добавить строку</button></div>{correctionRows.map((row, index) => <div className="scout-form" key={index}><label>Дата<input type="date" value={row.work_date} onChange={(event) => updateCorrection(index, "work_date", event.target.value)} /></label><label>Сотрудник<select value={row.employee_id} onChange={(event) => updateCorrection(index, "employee_id", event.target.value)}><option value="">Выбрать</option>{employees.map((employee) => <option key={employee.id} value={employee.id}>{employee.display_name ?? employee.full_name}</option>)}</select></label><label>Объект<select value={row.object_id} onChange={(event) => updateCorrection(index, "object_id", event.target.value)}><option value="">Выбрать</option>{objects.map((object) => <option key={object.id} value={object.id}>{object.name}</option>)}</select></label><label>Часы<input type="number" min="0.01" max="24" step="0.25" value={row.hours} onChange={(event) => updateCorrection(index, "hours", event.target.value)} /></label><label className="scout-form-wide">Исходная строка<input value={row.raw_line} onChange={(event) => updateCorrection(index, "raw_line", event.target.value)} /></label></div>)}<div className="constructive-section-head"><button type="button" disabled={!canAcceptParser} onClick={() => decideDiscrepancy(item.id, { decision: "ACCEPT_PARSER", comment: comment || undefined })}>Принять parser</button><button type="button" disabled={!canSubmitManual} onClick={() => decideDiscrepancy(item.id, { decision: "MANUAL_CORRECTION", comment: comment || undefined, rows: correctionRows.map((row) => ({ ...row, hours: Number(row.hours) })) })}>Сохранить ручную корректировку</button><button type="button" onClick={() => decideDiscrepancy(item.id, { decision: "KEEP_CURRENT", comment: comment || undefined })}>Оставить текущие данные</button><button type="button" disabled={comment.trim().length < 3} onClick={() => decideDiscrepancy(item.id, { decision: "EXCLUDE", comment: comment.trim() })}>Исключить с причиной</button><button type="button" onClick={() => decideDiscrepancy(item.id, { decision: "DEFER", comment: comment || undefined })}>Отложить</button></div></div>}</div></details>;
    })}</div> : <EmptyState text="Сохранённых расхождений пока нет. Сначала выполните dry-run, затем safe apply." />}{replayDiscrepancyTotal > 100 && <div className="constructive-section-head"><button type="button" disabled={replayDiscrepancyOffset === 0} onClick={() => void loadReplayDiscrepancyPage(Math.max(0, replayDiscrepancyOffset - 100))}>Предыдущие 100</button><span>Страница {Math.floor(replayDiscrepancyOffset / 100) + 1} из {Math.ceil(replayDiscrepancyTotal / 100)}</span><button type="button" disabled={replayDiscrepancyOffset + replayDiscrepancies.length >= replayDiscrepancyTotal} onClick={() => void loadReplayDiscrepancyPage(replayDiscrepancyOffset + 100)}>Следующие 100</button></div>}</section>
  </div>;
}

function EmptyState({ text }: { text: string }) { return <div className="constructive-empty" role="status"><strong>Нет данных</strong><span>{text}</span></div>; }
