"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { strictApiFetch } from "./api-client";

type DirectoryEmployee = { id: string; full_name: string; display_name?: string; status?: string };
type DirectoryObject = { id: string; name: string };
type SummaryRow = {
  employee_id: string; employee_name: string; employee_status: string;
  hours_period: string; hours_to_date: string; accrued_period: string; accrued_to_date: string;
  paid_period: string; paid_to_date: string; balance: string; status: string;
  first_work_date: string | null; last_work_date: string | null; last_payment_date: string | null; missing_rate_rows: number;
};
type PaymentRow = {
  id: string; employee_id: string; employee_name: string; paid_on: string; amount: string;
  source: string; payment_method: string; account: string | null; object_id: string | null; object_name: string | null;
  comment: string | null; source_reference: string | null; source_file: string | null; source_sheet: string | null;
  source_row: number | null; original_employee_name: string | null; source_object_name: string | null; status: string; void_reason: string | null;
  created_by: string; created_at: string | null;
};
type SettlementData = {
  period_start: string | null; period_end: string;
  totals: { employees: number; hours_period: string; accrued_period: string; accrued_to_date: string; paid_period: string; paid_to_date: string; owed: string; advances: string; missing_rate_rows: number };
  employees: SummaryRow[]; payments: PaymentRow[];
};
type PaymentDraft = { employee_id: string; paid_on: string; amount: string; source: string; payment_method: string; account: string; object_id: string; comment: string; source_reference: string };
type ReviewRow = { id: string; source_file: string; source_sheet: string; source_row: number; source_status: string; raw_data: Record<string, string>; status: string };

const sources = [["manual", "Вручную"], ["import", "Импорт"], ["chat", "Чат"], ["api", "API"], ["legacy", "Старая ведомость"], ["other", "Другое"]] as const;
const paymentMethods = [["unknown", "Не указан"], ["cash", "Наличные"], ["bank", "Банк / перевод"], ["card", "Карта"], ["other", "Другой"]] as const;
const reviewPageSize = 20;

function localToday() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}
function firstOfMonth() { return `${localToday().slice(0, 8)}01`; }
function money(value: string | number) { return `${new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(Number(value))} ₽`; }
function dateText(value: string | null) { return value ? value.split("-").reverse().join(".") : "—"; }
function statusText(value: string) { return ({ PAID: "Баланс сходится по реестру", OWED: "Положительный остаток", ADVANCE: "Отрицательная разница по реестру", NO_PAYMENTS: "Выплаты не зарегистрированы", MISSING_RATE: "Нет ставки для начисления" } as Record<string, string>)[value] ?? value; }
function sourceText(value: string) { return sources.find(([key]) => key === value)?.[1] ?? value; }
function paymentMethodText(value: string) { return paymentMethods.find(([key]) => key === value)?.[1] ?? value; }
function freshDraft(): PaymentDraft { return { employee_id: "", paid_on: localToday(), amount: "", source: "manual", payment_method: "unknown", account: "", object_id: "", comment: "", source_reference: "" }; }
function sortSettlementRowsByHireDate(rows: SummaryRow[]) {
  return [...rows].sort((left, right) => {
    const leftDate = left.first_work_date ?? "9999-12-31";
    const rightDate = right.first_work_date ?? "9999-12-31";
    return leftDate.localeCompare(rightDate) || left.employee_name.localeCompare(right.employee_name, "ru");
  });
}

export function ConstructiveSettlementsView({ organizationId, employees, objects }: { organizationId: string; employees: DirectoryEmployee[]; objects: DirectoryObject[] }) {
  const [periodStart, setPeriodStart] = useState(firstOfMonth);
  const [periodEnd, setPeriodEnd] = useState(localToday);
  const [employeeFilter, setEmployeeFilter] = useState("");
  const [objectFilter, setObjectFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [data, setData] = useState<SettlementData | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [createDraft, setCreateDraft] = useState<PaymentDraft>(freshDraft);
  const [editing, setEditing] = useState<PaymentRow | null>(null);
  const [editDraft, setEditDraft] = useState<PaymentDraft>(freshDraft);
  const [editReason, setEditReason] = useState("");
  const [voiding, setVoiding] = useState<PaymentRow | null>(null);
  const [voidReason, setVoidReason] = useState("");
  const [reviewRows, setReviewRows] = useState<ReviewRow[]>([]);
  const [reviewTotal, setReviewTotal] = useState(0);
  const [reviewDrafts, setReviewDrafts] = useState<Record<string, { employee_id: string; paid_on: string; amount: string; object_id: string; payment_method: string; reason: string }>>({});
  const [reviewSearch, setReviewSearch] = useState("");
  const [reviewOffset, setReviewOffset] = useState(0);

  const query = useMemo(() => {
    const params = new URLSearchParams({ organization_id: organizationId, period_start: periodStart, period_end: periodEnd });
    if (employeeFilter) params.set("employee_id", employeeFilter);
    if (objectFilter) params.set("object_id", objectFilter);
    if (sourceFilter) params.set("source", sourceFilter);
    return params.toString();
  }, [organizationId, periodStart, periodEnd, employeeFilter, objectFilter, sourceFilter]);

  const load = useCallback(async () => {
    setLoading(true);
    setNotice("");
    try {
      const [response, reviewResponse] = await Promise.all([
        strictApiFetch(`/constructive/settlements?${query}`),
        strictApiFetch(`/constructive/settlements/payment-import-review?organization_id=${encodeURIComponent(organizationId)}&q=${encodeURIComponent(reviewSearch)}&limit=${reviewPageSize}&offset=${reviewOffset}`),
      ]);
      const payload = await response.json().catch(() => ({})) as SettlementData & { detail?: string };
      if (!response.ok) throw new Error(response.status === 403 ? "Расчёты доступны только владельцу рабочего пространства." : payload.detail ?? "Не удалось получить расчёты.");
      setData(payload);
      const reviewPayload = await reviewResponse.json().catch(() => ({})) as { total?: number; rows?: ReviewRow[]; detail?: string };
      if (!reviewResponse.ok) throw new Error(reviewPayload.detail ?? "Не удалось загрузить строки для сверки.");
      setReviewRows(reviewPayload.rows ?? []); setReviewTotal(reviewPayload.total ?? 0);
      setReviewDrafts((current) => Object.fromEntries((reviewPayload.rows ?? []).map((row) => [row.id, current[row.id] ?? {
        employee_id: "", paid_on: row.raw_data.date ?? "", amount: row.raw_data.amount ?? "", object_id: "", payment_method: "unknown", reason: "",
      }])));
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Не удалось загрузить ведомость.");
      setData(null);
    } finally { setLoading(false); }
  }, [query, organizationId, reviewSearch, reviewOffset]);

  useEffect(() => { void load(); }, [load]);

  async function createPayment(event: FormEvent) {
    event.preventDefault();
    if (!createDraft.employee_id || !createDraft.amount || saving) return;
    setSaving(true);
    setNotice("");
    try {
      const response = await strictApiFetch("/constructive/settlements/payments", {
        method: "POST",
        body: JSON.stringify({
          organization_id: organizationId, employee_id: createDraft.employee_id, paid_on: createDraft.paid_on,
          amount: createDraft.amount, source: createDraft.source, payment_method: createDraft.payment_method, account: createDraft.account || null,
          object_id: createDraft.object_id || null, comment: createDraft.comment || null,
          source_reference: createDraft.source_reference || null,
        }),
      });
      const payload = await response.json().catch(() => ({})) as { detail?: string };
      if (!response.ok) throw new Error(payload.detail ?? "Не удалось сохранить выплату.");
      setCreateDraft(freshDraft());
      setNotice("Выплата сохранена отдельной финансовой записью.");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Не удалось сохранить выплату."); }
    finally { setSaving(false); }
  }

  function beginEdit(payment: PaymentRow) {
    setEditing(payment);
    setEditReason("");
    setEditDraft({ employee_id: payment.employee_id, paid_on: payment.paid_on, amount: payment.amount, source: payment.source, payment_method: payment.payment_method, account: payment.account ?? "", object_id: payment.object_id ?? "", comment: payment.comment ?? "", source_reference: payment.source_reference ?? "" });
    setVoiding(null);
  }

  async function saveEdit(event: FormEvent) {
    event.preventDefault();
    if (!editing || editReason.trim().length < 3 || saving) return;
    setSaving(true);
    try {
      const response = await strictApiFetch(`/constructive/settlements/payments/${encodeURIComponent(editing.id)}`, {
        method: "PATCH",
        body: JSON.stringify({ organization_id: organizationId, reason: editReason.trim(), employee_id: editDraft.employee_id, paid_on: editDraft.paid_on, amount: editDraft.amount, source: editDraft.source, payment_method: editDraft.payment_method, account: editDraft.account || null, object_id: editDraft.object_id || null, comment: editDraft.comment || null, source_reference: editDraft.source_reference || null }),
      });
      const payload = await response.json().catch(() => ({})) as { detail?: string };
      if (!response.ok) throw new Error(payload.detail ?? "Не удалось исправить выплату.");
      setEditing(null); setNotice("Изменение выплаты сохранено в журнале аудита."); await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Не удалось исправить выплату."); }
    finally { setSaving(false); }
  }

  async function voidPayment(event: FormEvent) {
    event.preventDefault();
    if (!voiding || voidReason.trim().length < 3 || saving) return;
    setSaving(true);
    try {
      const response = await strictApiFetch(`/constructive/settlements/payments/${encodeURIComponent(voiding.id)}/void`, {
        method: "POST", body: JSON.stringify({ organization_id: organizationId, reason: voidReason.trim() }),
      });
      const payload = await response.json().catch(() => ({})) as { detail?: string };
      if (!response.ok) throw new Error(payload.detail ?? "Не удалось отменить выплату.");
      setVoiding(null); setVoidReason(""); setNotice("Выплата помечена отменённой; запись и аудит сохранены."); await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Не удалось отменить выплату."); }
    finally { setSaving(false); }
  }

  async function decideReview(row: ReviewRow, action: "IMPORT" | "EXCLUDE") {
    const draft = reviewDrafts[row.id];
    if (!draft || saving || (action === "IMPORT" && (!draft.employee_id || !draft.paid_on || !draft.amount)) || draft.reason.trim().length < 3) return;
    setSaving(true); setNotice("");
    try {
      const response = await strictApiFetch(`/constructive/settlements/payment-import-review/${encodeURIComponent(row.id)}/decision`, {
        method: "POST", body: JSON.stringify({ organization_id: organizationId, action, employee_id: draft.employee_id || null,
          paid_on: draft.paid_on || null, amount: draft.amount || null, object_id: draft.object_id || null,
          payment_method: draft.payment_method, reason: draft.reason.trim() }),
      });
      const payload = await response.json().catch(() => ({})) as { detail?: string };
      if (!response.ok) throw new Error(payload.detail ?? "Не удалось сохранить решение сверки.");
      setNotice(action === "IMPORT" ? "Выплата внесена; решение и исходная строка записаны в аудит." : "Строка исключена из выплат; причина записана в аудит.");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Не удалось сохранить решение."); }
    finally { setSaving(false); }
  }

  const chosenEmployee = employees.find((item) => item.id === createDraft.employee_id);
  const chosenEditEmployee = employees.find((item) => item.id === editDraft.employee_id);
  const employeeDisplayName = (employeeId: string, fallback: string) => employees.find((item) => item.id === employeeId)?.display_name ?? fallback;
  const activeEmployees = employees.filter((item) => item.status === "ACTIVE");
  const archivedEmployees = employees.filter((item) => item.status && item.status !== "ACTIVE");
  const employeeOptionGroups = <>
    {activeEmployees.length > 0 && <optgroup label="Действующие сотрудники">{activeEmployees.map((item) => <option key={item.id} value={item.id}>{item.display_name ?? item.full_name}</option>)}</optgroup>}
    {archivedEmployees.length > 0 && <optgroup label="Архивные сотрудники">{archivedEmployees.map((item) => <option key={item.id} value={item.id}>{item.display_name ?? item.full_name}</option>)}</optgroup>}
    {activeEmployees.length === 0 && archivedEmployees.length === 0 && employees.map((item) => <option key={item.id} value={item.id}>{item.display_name ?? item.full_name}</option>)}
  </>;
  const activeSettlementRows = useMemo(() => sortSettlementRowsByHireDate((data?.employees ?? []).filter((row) => row.employee_status === "ACTIVE")), [data?.employees]);
  const archivedSettlementRows = useMemo(() => sortSettlementRowsByHireDate((data?.employees ?? []).filter((row) => row.employee_status !== "ACTIVE")), [data?.employees]);
  const renderSettlementTable = (rows: SummaryRow[], emptyLabel: string) => <div className="constructive-table-scroll"><table className="constructive-settlement-table"><thead><tr><th>Сотрудник</th><th>Часы периода</th><th>Начислено до даты</th><th>Выплачено до даты</th><th>Остаток на дату</th><th>Последняя выплата</th><th>Последняя работа</th><th>Статус</th></tr></thead><tbody>
    {rows.map((row) => <tr key={row.employee_id}>
      <th scope="row" data-label="Сотрудник"><a href={`/constructive/cabinet/detail/employee/${encodeURIComponent(row.employee_id)}`}>{employeeDisplayName(row.employee_id, row.employee_name)}</a>{row.missing_rate_rows > 0 && <small className="constructive-settlement-warning">{row.missing_rate_rows} строк без ставки</small>}</th>
      <td data-label="Часы периода">{row.hours_period} ч</td><td data-label="Начислено до даты">{money(row.accrued_to_date)}</td><td data-label="Выплачено до даты">{money(row.paid_to_date)}</td>
      <td data-label="Остаток на дату" className={Number(row.balance) < 0 ? "is-advance" : Number(row.balance) > 0 ? "is-owed" : ""}>{money(row.balance)}</td>
      <td data-label="Последняя выплата">{dateText(row.last_payment_date)}</td><td data-label="Последняя работа">{dateText(row.last_work_date)}</td><td data-label="Статус"><span className={`constructive-settlement-status is-${row.status.toLowerCase()}`}>{statusText(row.status)}</span></td>
    </tr>)}
    {!rows.length && <tr><td colSpan={8}>{emptyLabel}</td></tr>}
  </tbody></table></div>;

  return <div className="constructive-settlements">
    <section className="constructive-panel">
      <div className="constructive-section-head"><div><p className="cabinet-kicker">ТАБЕЛЬ → РАСЧЁТЫ</p><h2>Расчёты с сотрудниками</h2></div><span className="constructive-count">Баланс на {dateText(data?.period_end ?? periodEnd)}</span></div>
      <div className="constructive-settlement-filters">
        <label>Начало периода<input type="date" value={periodStart} max={periodEnd} onChange={(event) => setPeriodStart(event.target.value)} /></label>
        <label>Конец периода<input type="date" value={periodEnd} min={periodStart} onChange={(event) => setPeriodEnd(event.target.value)} /></label>
        <label>Сотрудник<select value={employeeFilter} onChange={(event) => setEmployeeFilter(event.target.value)}><option value="">Все сотрудники</option>{employeeOptionGroups}</select></label>
        <label>Объект выплаты<select value={objectFilter} onChange={(event) => setObjectFilter(event.target.value)}><option value="">Все объекты / без объекта</option>{objects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label>Источник выплаты<select value={sourceFilter} onChange={(event) => setSourceFilter(event.target.value)}><option value="">Все источники</option>{sources.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      </div>
      <div className="constructive-settlement-note">Остаток — это разница между начислениями по подтверждённому табелю и выплатами, зарегистрированными в реестре. Пока история выплат не сверена за весь период, этот остаток не является полной задолженностью. Фильтр объекта меняет только список выплат.</div>
      {notice && <div className="constructive-settlement-notice" role="status">{notice}</div>}
      {loading && <p role="status" className="constructive-muted">Загружаем расчёты…</p>}
      {!loading && data && <>
        <div className="constructive-settlement-metrics">
          <div><span>Начислено за период</span><strong>{money(data.totals.accrued_period)}</strong><small>{data.totals.hours_period} ч</small></div>
          <div><span>Выплачено за период</span><strong>{money(data.totals.paid_period)}</strong><small>Фактически зарегистрировано</small></div>
          <div><span>Положительный остаток по реестру</span><strong>{money(data.totals.owed)}</strong><small>Без утверждения о полной задолженности</small></div>
          <div><span>Отрицательная разница по реестру</span><strong>{money(data.totals.advances)}</strong><small>Не подтверждает переплату без полной истории начислений</small></div>
        </div>
        <p className="constructive-table-scroll-hint">На узком экране данные каждого сотрудника показываются отдельной карточкой.</p>
        <section className="constructive-settlement-group"><h3>Действующие сотрудники</h3>{renderSettlementTable(activeSettlementRows, "Нет действующих сотрудников с расчётными записями за выбранный период.")}</section>
        <section className="constructive-settlement-group"><h3>Архивные сотрудники</h3>{renderSettlementTable(archivedSettlementRows, "Нет архивных сотрудников с расчётными записями за выбранный период.")}</section>
        {data.totals.missing_rate_rows > 0 && <p className="constructive-settlement-warning">{data.totals.missing_rate_rows} подтверждённых строк до даты без ставки не включены в начисление.</p>}
      </>}
    </section>

    <section className="constructive-panel">
      <div className="constructive-section-head"><div><p className="cabinet-kicker">РУЧНАЯ СВЕРКА ИСТОЧНИКОВ</p><h2>Неоднозначные строки выплат</h2></div><span className="constructive-count">{reviewTotal} ожидают решения</span></div>
      <p className="constructive-settlement-note">Эти строки пока не входят в выплаты и баланс. Для импорта выбери существующего сотрудника, проверь дату и сумму, при необходимости укажи объект. Исключение тоже требует причины. Поиск работает по исходной строке и файлу.</p>
      <label className="constructive-review-search">Поиск<input value={reviewSearch} onChange={(event) => { setReviewOffset(0); setReviewSearch(event.target.value); }} placeholder="Сотрудник, объект, файл или комментарий" /></label>
      {!reviewRows.length ? <p className="constructive-muted">В этой выборке нет ожидающих строк сверки.</p> : <div className="constructive-payment-form">
        {reviewRows.map((row) => { const draft = reviewDrafts[row.id] ?? { employee_id: "", paid_on: "", amount: "", object_id: "", payment_method: "unknown", reason: "" }; return <article className="constructive-review-row" key={row.id}>
          <strong>{row.source_file} · {row.source_sheet}, строка {row.source_row} · {row.source_status}</strong>
          <pre>{Object.entries(row.raw_data).filter(([key, value]) => value && !["source_file_sha256"].includes(key)).map(([key, value]) => `${key}: ${value}`).join("\n")}</pre>
          <label>Сотрудник<select value={draft.employee_id} onChange={(event) => setReviewDrafts({ ...reviewDrafts, [row.id]: { ...draft, employee_id: event.target.value } })}><option value="">Выбери сотрудника</option>{employeeOptionGroups}</select></label>
          <label>Дата<input type="date" value={draft.paid_on} onChange={(event) => setReviewDrafts({ ...reviewDrafts, [row.id]: { ...draft, paid_on: event.target.value } })} /></label>
          <label>Сумма, ₽<input type="number" min="0.01" step="0.01" value={draft.amount} onChange={(event) => setReviewDrafts({ ...reviewDrafts, [row.id]: { ...draft, amount: event.target.value } })} /></label>
          <label>Объект<select value={draft.object_id} onChange={(event) => setReviewDrafts({ ...reviewDrafts, [row.id]: { ...draft, object_id: event.target.value } })}><option value="">Без объекта</option>{objects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label>Способ выплаты<select value={draft.payment_method} onChange={(event) => setReviewDrafts({ ...reviewDrafts, [row.id]: { ...draft, payment_method: event.target.value } })}>{paymentMethods.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
          <label className="is-wide">Причина решения<input required minLength={3} value={draft.reason} onChange={(event) => setReviewDrafts({ ...reviewDrafts, [row.id]: { ...draft, reason: event.target.value } })} placeholder="Почему подтверждаешь или исключаешь" /></label>
          <div className="constructive-payment-actions"><button type="button" disabled={saving || !draft.employee_id || !draft.paid_on || !draft.amount || draft.reason.trim().length < 3} onClick={() => void decideReview(row, "IMPORT")}>Подтвердить и внести выплату</button><button type="button" disabled={saving || draft.reason.trim().length < 3} onClick={() => void decideReview(row, "EXCLUDE")}>Исключить с причиной</button></div>
        </article>; })}
      </div>}
      {reviewTotal > reviewPageSize && <div className="constructive-payment-actions"><button type="button" disabled={reviewOffset === 0} onClick={() => setReviewOffset(Math.max(0, reviewOffset - reviewPageSize))}>Предыдущие</button><span>Строки {reviewOffset + 1}–{Math.min(reviewOffset + reviewRows.length, reviewTotal)} из {reviewTotal}</span><button type="button" disabled={reviewOffset + reviewPageSize >= reviewTotal} onClick={() => setReviewOffset(reviewOffset + reviewPageSize)}>Следующие</button></div>}
    </section>

    <section className="constructive-panel">
      <div className="constructive-section-head"><div><p className="cabinet-kicker">ОТДЕЛЬНЫЕ ФИНАНСОВЫЕ ФАКТЫ</p><h2>Добавить выплату</h2></div></div>
      <form className="constructive-payment-form" onSubmit={createPayment}>
        <label>Сотрудник<select required value={createDraft.employee_id} onChange={(event) => setCreateDraft({ ...createDraft, employee_id: event.target.value })}><option value="">Выберите сотрудника</option>{employeeOptionGroups}</select></label>
        <label>Дата выплаты<input required type="date" value={createDraft.paid_on} onChange={(event) => setCreateDraft({ ...createDraft, paid_on: event.target.value })} /></label>
        <label>Сумма, ₽<input required type="number" min="0.01" step="0.01" value={createDraft.amount} onChange={(event) => setCreateDraft({ ...createDraft, amount: event.target.value })} /></label>
        <label>Источник<select value={createDraft.source} onChange={(event) => setCreateDraft({ ...createDraft, source: event.target.value })}>{sources.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        <label>Способ выплаты<select value={createDraft.payment_method} onChange={(event) => setCreateDraft({ ...createDraft, payment_method: event.target.value })}>{paymentMethods.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        <label>Объект, если нужен<select value={createDraft.object_id} onChange={(event) => setCreateDraft({ ...createDraft, object_id: event.target.value })}><option value="">Без объекта</option>{objects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label>Счёт / касса<input value={createDraft.account} onChange={(event) => setCreateDraft({ ...createDraft, account: event.target.value })} maxLength={160} /></label>
        <label className="is-wide">Комментарий<input value={createDraft.comment} onChange={(event) => setCreateDraft({ ...createDraft, comment: event.target.value })} maxLength={2000} /></label>
        <label className="is-wide">Исходное сообщение / документ<input value={createDraft.source_reference} onChange={(event) => setCreateDraft({ ...createDraft, source_reference: event.target.value })} maxLength={500} /></label>
        <button className="cabinet-primary-action" type="submit" disabled={saving || !chosenEmployee}>{saving ? "Сохраняем…" : "Сохранить выплату"}</button>
      </form>
    </section>

    {editing && <section className="constructive-panel" aria-labelledby="edit-payment-heading">
      <div className="constructive-section-head"><div><p className="cabinet-kicker">ИЗМЕНЕНИЕ С АУДИТОМ</p><h2 id="edit-payment-heading">Исправить выплату · {employeeDisplayName(editing.employee_id, editing.employee_name)}</h2></div><button type="button" onClick={() => setEditing(null)}>Закрыть</button></div>
      <form className="constructive-payment-form" onSubmit={saveEdit}>
        <label>Сотрудник<select required value={editDraft.employee_id} onChange={(event) => setEditDraft({ ...editDraft, employee_id: event.target.value })}><option value="">Выберите</option>{employeeOptionGroups}</select></label>
        <label>Дата<input required type="date" value={editDraft.paid_on} onChange={(event) => setEditDraft({ ...editDraft, paid_on: event.target.value })} /></label>
        <label>Сумма<input required type="number" min="0.01" step="0.01" value={editDraft.amount} onChange={(event) => setEditDraft({ ...editDraft, amount: event.target.value })} /></label>
        <label>Источник<select value={editDraft.source} onChange={(event) => setEditDraft({ ...editDraft, source: event.target.value })}>{sources.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        <label>Способ выплаты<select value={editDraft.payment_method} onChange={(event) => setEditDraft({ ...editDraft, payment_method: event.target.value })}>{paymentMethods.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        <label>Объект<select value={editDraft.object_id} onChange={(event) => setEditDraft({ ...editDraft, object_id: event.target.value })}><option value="">Без объекта</option>{objects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label>Счёт / касса<input value={editDraft.account} onChange={(event) => setEditDraft({ ...editDraft, account: event.target.value })} /></label>
        <label className="is-wide">Комментарий<input value={editDraft.comment} onChange={(event) => setEditDraft({ ...editDraft, comment: event.target.value })} /></label>
        <label className="is-wide">Причина исправления<input required minLength={3} value={editReason} onChange={(event) => setEditReason(event.target.value)} /></label>
        <button className="cabinet-primary-action" type="submit" disabled={saving || !chosenEditEmployee}>Сохранить с аудитом</button>
      </form>
    </section>}

    {voiding && <section className="constructive-panel" aria-labelledby="void-payment-heading">
      <div className="constructive-section-head"><div><p className="cabinet-kicker">БЕЗ УДАЛЕНИЯ ЗАПИСИ</p><h2 id="void-payment-heading">Отменить выплату · {money(voiding.amount)}</h2></div><button type="button" onClick={() => setVoiding(null)}>Закрыть</button></div>
      <form className="constructive-payment-form" onSubmit={voidPayment}><label className="is-wide">Причина отмены<input required minLength={3} value={voidReason} onChange={(event) => setVoidReason(event.target.value)} /></label><button type="submit" disabled={saving || voidReason.trim().length < 3}>Отменить с сохранением истории</button></form>
    </section>}

    <section className="constructive-panel">
      <div className="constructive-section-head"><div><p className="cabinet-kicker">ИСТОРИЯ ФАКТИЧЕСКИХ ВЫПЛАТ</p><h2>Реестр выплат</h2></div><span className="constructive-count">{data?.payments.length ?? 0} записей · последние 1 000</span></div>
      {loading ? <p className="constructive-muted">Загружаем реестр…</p> : !data?.payments.length ? <p className="constructive-muted">За выбранные фильтры подтверждённых выплат нет. Нулевое значение не означает автоматически произведённую выплату.</p> : <><p className="constructive-table-scroll-hint">На узком экране каждая выплата показывается отдельной карточкой.</p><div className="constructive-table-scroll"><table className="constructive-settlement-table constructive-payment-table"><thead><tr><th>Дата</th><th>Сотрудник</th><th>Сумма</th><th>Источник / способ</th><th>Объект / счёт</th><th>Комментарий и источник</th><th>Статус / автор</th><th>Действия</th></tr></thead><tbody>
        {data.payments.map((payment) => <tr key={payment.id} className={payment.status === "VOIDED" ? "is-voided" : ""}>
          <td data-label="Дата">{dateText(payment.paid_on)}</td><th scope="row" data-label="Сотрудник">{employeeDisplayName(payment.employee_id, payment.employee_name)}</th><td data-label="Сумма">{money(payment.amount)}</td><td data-label="Источник / способ">{sourceText(payment.source)}<small className="constructive-payment-reference">Способ: {paymentMethodText(payment.payment_method)}</small></td>
          <td data-label="Объект / счёт">{payment.object_name ?? (payment.source_object_name ? `В источнике: ${payment.source_object_name}` : "Общий")}{payment.account ? ` · ${payment.account}` : ""}</td>
          <td data-label="Комментарий и источник">{payment.comment ?? "—"}{payment.original_employee_name && <small className="constructive-payment-reference">Имя в источнике: {payment.original_employee_name}</small>}{payment.source_reference && <small className="constructive-payment-reference">Источник: {payment.source_reference}</small>}{payment.source_file && <small className="constructive-payment-reference">Файл: {payment.source_file}{payment.source_sheet ? ` · ${payment.source_sheet}` : ""}{payment.source_row ? ` · строка ${payment.source_row}` : ""}</small>}{payment.void_reason && <small className="constructive-settlement-warning">Причина отмены: {payment.void_reason}</small>}</td>
          <td data-label="Статус / автор">{payment.status === "VOIDED" ? "Отменена" : "Активна"}<small className="constructive-payment-reference">Внёс: {payment.created_by}</small></td>
          <td data-label="Действия">{payment.status === "ACTIVE" ? <div className="constructive-payment-actions"><button type="button" onClick={() => beginEdit(payment)}>Исправить</button><button type="button" onClick={() => { setVoiding(payment); setVoidReason(""); setEditing(null); }}>Отменить</button></div> : "—"}</td>
        </tr>)}
      </tbody></table></div></>}
    </section>
  </div>;
}
