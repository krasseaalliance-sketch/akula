"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { strictApiFetch } from "./api-client";

type WorkObject = { id: string; name: string; status: string };
type FinanceRow = { id: string; object_id: string | null; entry_type: string; category: string | null; occurred_on: string; amount: string; counterparty: string | null; description: string; source: string; source_reference: string | null };
type EconomicsObject = { id: string; name: string; status: string; contract_value: string | null; billed: string | null; receipts: string | null; receivable: string | null; hours: string | null; labor_cost: string | null; employee_payments: string | null; employee_count: number; missing_rate_rows: number; other_expenses: string | null; total_expenses: string | null; obligations: string | null; payable: string | null; registered_result: string | null; completeness: Record<string, string>; finance_entries: FinanceRow[] };
type EconomicsPayload = { period_start: string | null; period_end: string | null; company: { receipts: string | null; labor_cost: string | null; employee_payments: string | null; unallocated_employee_payments: string | null; other_expenses: string | null; overhead_expenses: string | null; registered_result: string | null; scope_note: string }; objects: EconomicsObject[]; review_entries: FinanceRow[]; expense_categories: string[] };

const categoryLabels: Record<string, string> = { MATERIALS: "Материалы", TOOL: "Инструмент", EQUIPMENT: "Техника", SUBCONTRACT: "Субподряд", TRANSPORT: "Транспорт", RENT: "Аренда", OTHER: "Прочее", ADMIN_PAYROLL: "Общая зарплата / управление" };
const typeLabels: Record<string, string> = { CONTRACT: "Договор", BILLED: "Предъявлено заказчику", RECEIPT: "Поступление от заказчика", EXPENSE: "Расход", OBLIGATION: "Обязательство" };
const sourceLabels: Record<string, string> = { manual: "Вручную", import: "Импорт", chat: "Рабочий чат", cash: "Касса", bank: "Банк", legacy: "Старый источник", other: "Другое" };
const money = (value: string | null) => value === null ? "Нет данных" : `${new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(Number(value))} ₽`;
const label = (value: string | null, dict: Record<string, string>) => value ? dict[value] ?? value : "—";

export function ConstructiveEconomicsView({ organizationId, objects }: { organizationId: string; objects: WorkObject[] }) {
  const [data, setData] = useState<EconomicsPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [periodStart, setPeriodStart] = useState("");
  const [periodEnd, setPeriodEnd] = useState("");
  const [objectFilter, setObjectFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [entryType, setEntryType] = useState("EXPENSE");
  const [showArchived, setShowArchived] = useState(false);
  const visibleObjects = (data?.objects ?? []).filter((item) => showArchived || item.status !== "ARCHIVED");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    const params = new URLSearchParams({ organization_id: organizationId });
    if (periodStart) params.set("period_start", periodStart);
    if (periodEnd) params.set("period_end", periodEnd);
    if (objectFilter) params.set("object_id", objectFilter);
    if (categoryFilter) params.set("category", categoryFilter);
    try {
      const response = await strictApiFetch(`/constructive/economics?${params.toString()}`);
      const payload = await response.json().catch(() => ({})) as EconomicsPayload & { detail?: string };
      if (!response.ok) throw new Error(payload.detail ?? "Экономику объектов загрузить не удалось");
      setData(payload);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Экономику объектов загрузить не удалось"); }
    finally { setLoading(false); }
  }, [organizationId, periodStart, periodEnd, objectFilter, categoryFilter]);

  useEffect(() => { void load(); }, [load]);

  async function createEntry(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setNotice("");
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const selectedObject = String(form.get("object_id") ?? "");
    const draft = {
      organization_id: organizationId, object_id: selectedObject || null,
      entry_type: String(form.get("entry_type")), category: String(form.get("category") ?? "") || null,
      occurred_on: String(form.get("occurred_on")), amount: String(form.get("amount")),
      counterparty: String(form.get("counterparty") ?? "") || null,
      description: String(form.get("description") ?? ""), source: String(form.get("source")),
      source_reference: String(form.get("source_reference") ?? "") || null,
    };
    try {
      const response = await strictApiFetch("/constructive/economics/entries", { method: "POST", body: JSON.stringify(draft) });
      const result = await response.json().catch(() => ({})) as { detail?: string };
      if (!response.ok) throw new Error(result.detail ?? "Запись не сохранена");
      formElement.reset(); setEntryType("EXPENSE"); setNotice("Финансовый факт сохранён с указанным источником."); await load();
    } catch (reason) { setNotice(reason instanceof Error ? reason.message : "Запись не сохранена"); }
    finally { setSaving(false); }
  }

  return <div className="constructive-economics">
    <div className="cabinet-page-heading constructive-heading"><div><p className="cabinet-kicker">УПРАВЛЕНЧЕСКИЙ УЧЁТ</p><h2>Экономика объектов</h2><p>Поступления и зарегистрированные расходы по объектам. Начисленный ФОТ берётся из подтверждённого табеля.</p></div></div>
    <section className="constructive-panel"><div className="constructive-section-head"><div><p className="cabinet-kicker">ИТОГО ПО ОРГАНИЗАЦИИ</p><h3>Результат по зарегистрированным данным</h3></div></div>
      {loading && !data ? <p role="status">Загружаем данные экономики…</p> : <><div className="constructive-live-summary"><span>Поступило<strong>{money(data?.company.receipts ?? null)}</strong></span><span>Начисленный ФОТ<strong>{money(data?.company.labor_cost ?? null)}</strong></span><span>Прочие расходы<strong>{money(data?.company.other_expenses ?? null)}</strong></span><span>Выплачено работникам · отдельно<strong>{money(data?.company.employee_payments ?? null)}</strong></span><span>Результат<strong>{money(data?.company.registered_result ?? null)}</strong></span></div><p className="constructive-muted">{data?.company.scope_note} Выплаты работникам показываются отдельным денежным потоком и не прибавляются к начисленному ФОТ. Общие расходы без объекта не распределяются между объектами.{data?.company.unallocated_employee_payments ? ` Не привязано к объектам выплат работникам: ${money(data.company.unallocated_employee_payments)}.` : ""}</p></>}
    </section>
    {error && <div className="cabinet-message" role="alert">{error}<button type="button" onClick={() => void load()}>Повторить</button></div>}
    {notice && <div className="cabinet-message" role="status">{notice}</div>}
    <section className="constructive-panel"><div className="constructive-section-head"><h3>Период и отбор</h3><span className="constructive-count">Пустые суммы означают отсутствие записи</span></div><div className="scout-form">
      <label>С даты<input type="date" value={periodStart} onChange={(event) => setPeriodStart(event.target.value)} /></label>
      <label>По дату<input type="date" value={periodEnd} onChange={(event) => setPeriodEnd(event.target.value)} /></label>
      <label>Объект<select value={objectFilter} onChange={(event) => setObjectFilter(event.target.value)}><option value="">Все объекты</option>{objects.filter((object) => showArchived || object.status !== "ARCHIVED").map((object) => <option key={object.id} value={object.id}>{object.name}</option>)}</select></label>
      <label>Статья расходов<select value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)}><option value="">Все статьи</option>{Object.entries(categoryLabels).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select></label>
      <label className="constructive-economics-archive-filter"><input type="checkbox" checked={showArchived} onChange={(event) => { setShowArchived(event.target.checked); setObjectFilter(""); }} /> Показывать архивные объекты</label>
    </div></section>
    <section className="constructive-panel"><div className="constructive-section-head"><div><p className="cabinet-kicker">ОБЪЕКТЫ</p><h3>Договоры, поступления и затраты</h3></div><span className="constructive-count">{visibleObjects.length} объектов</span></div>
      <div className="constructive-economics-table-wrap"><table className="constructive-economics-table"><thead><tr><th>Объект</th><th>Договор</th><th>Поступило</th><th>ФОТ начислено</th><th>Другие расходы</th><th>Всего расходов</th><th>Результат</th><th>Выплачено работникам · отдельно</th></tr></thead><tbody>{visibleObjects.map((item) => <tr key={item.id}><th><Link href={`/cabinet/detail/object/${encodeURIComponent(item.id)}`}>{item.name}</Link><small>{item.employee_count} сотрудников · {item.hours === null ? "нет данных по часам" : `${item.hours} ч`}{item.missing_rate_rows ? ` · без ставки: ${item.missing_rate_rows}` : ""}</small></th><td>{money(item.contract_value)}</td><td>{money(item.receipts)}{item.receivable !== null && <small>Дебиторка по предъявленному: {money(item.receivable)}</small>}</td><td>{money(item.labor_cost)}</td><td>{money(item.other_expenses)}</td><td>{money(item.total_expenses)}</td><td>{money(item.registered_result)}</td><td>{money(item.employee_payments)}</td></tr>)}</tbody></table></div>
    </section>
    <section className="constructive-panel"><div className="constructive-section-head"><div><p className="cabinet-kicker">ЗАПИСАТЬ ПОДТВЕРЖДЁННЫЙ ФАКТ</p><h3>Добавить сумму</h3></div></div><p className="constructive-muted">Не указывай сумму, если она неизвестна. Общая зарплата и другие расходы без привязки останутся расходами организации и не попадут в затраты конкретного объекта.</p>
      <form className="scout-form" onSubmit={createEntry}>
        <label>Тип записи<select name="entry_type" value={entryType} onChange={(event) => setEntryType(event.target.value)}>{Object.entries(typeLabels).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select></label>
        <label>Объект<select name="object_id" defaultValue=""><option value="">Общие расходы организации / без объекта</option>{objects.map((object) => <option key={object.id} value={object.id}>{object.name}</option>)}</select></label>
        <label>Статья расхода<select name="category" required={entryType === "EXPENSE"} disabled={entryType !== "EXPENSE"}><option value="">Выбрать статью</option>{Object.entries(categoryLabels).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select></label>
        <label>Дата<input name="occurred_on" type="date" required /></label>
        <label>Сумма, ₽<input name="amount" type="number" min="0" step="0.01" required /></label>
        <label>Плательщик / получатель<input name="counterparty" maxLength={240} /></label>
        <label>Источник<select name="source" required>{Object.entries(sourceLabels).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select></label>
        <label>Ссылка / номер документа<input name="source_reference" maxLength={500} /></label>
        <label className="scout-form-wide">Описание<input name="description" required minLength={1} maxLength={2000} placeholder="Например, зарплата Сергею за сентябрь" /></label>
        <button className="cabinet-primary-action" type="submit" disabled={saving}>{saving ? "Сохраняем…" : "Сохранить факт"}</button>
      </form>
    </section>
    <section className="constructive-panel"><div className="constructive-section-head"><h3>Зарегистрированные финансовые записи</h3></div>{visibleObjects.flatMap((item) => item.finance_entries.map((row) => ({ ...row, object_name: item.name }))).length ? <div className="constructive-detail-history">{visibleObjects.flatMap((item) => item.finance_entries.map((row) => ({ ...row, object_name: item.name }))).map((row) => <div key={row.id}><strong>{row.occurred_on.split("-").reverse().join(".")} · {label(row.entry_type, typeLabels)} · {row.object_name}</strong><span>{money(row.amount)} · {label(row.category, categoryLabels)} · {row.description} · Источник: {label(row.source, sourceLabels)}{row.counterparty ? ` · ${row.counterparty}` : ""}{row.source_reference ? ` · ${row.source_reference}` : ""}</span></div>)}</div> : <p className="constructive-muted">Фактов договора, поступлений и прочих расходов пока нет. Выплаты работникам здесь не считаются поступлениями заказчиков.</p>}</section>
    {data?.review_entries.length ? <section className="constructive-panel"><div className="constructive-section-head"><div><p className="cabinet-kicker">ПРИВЯЗКА НЕ ПОДТВЕРЖДЕНА</p><h3>Нужна проверка</h3></div><span className="constructive-count">{data.review_entries.length}</span></div><div className="constructive-detail-history">{data.review_entries.map((row) => <div key={row.id}><strong>{row.occurred_on.split("-").reverse().join(".")} · {label(row.entry_type, typeLabels)} · объект не определён</strong><span>{money(row.amount)} · {row.description} · Источник: {label(row.source, sourceLabels)}</span></div>)}</div></section> : null}
  </div>;
}
