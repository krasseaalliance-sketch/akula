"use client";

import { useEffect, useMemo, useState } from "react";
import { constructiveApiFetch } from "../api-client";
import "./yacht-booking-admin.css";

type Booking = {
  booking_id: string;
  request_number: string;
  yacht_id: string;
  yacht_name: string;
  captain_name?: string | null;
  status: string;
  customer_name: string;
  customer_phone: string;
  start_at: string;
  end_at: string;
  source: string;
  internal_cost_amount?: string | null;
  internal_cost_currency?: string | null;
  public_price_amount?: string | null;
  public_price_currency?: string | null;
  payment_status: string;
};

export default function YachtBookingAdminPage() {
  const [items, setItems] = useState<Booking[]>([]);
  const [status, setStatus] = useState("");
  const [yachtId, setYachtId] = useState("");
  const [workspaceId, setWorkspaceId] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const query = useMemo(() => {
    const params = new URLSearchParams();
    if (workspaceId) params.set("workspace_id", workspaceId);
    if (status) params.set("status", status);
    if (yachtId) params.set("yacht_id", yachtId);
    return params.toString();
  }, [status, yachtId, workspaceId]);

  async function loadBookings() {
    if (!workspaceId) return;
    setLoading(true);
    setError("");
    try {
      const response = await constructiveApiFetch(`/yacht-booking/admin/requests?${query}`);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Не удалось загрузить заявки");
      setItems(payload);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Ошибка загрузки");
    } finally {
      setLoading(false);
    }
  }

  async function transfer(booking: Booking) {
    const target = window.prompt("ID свободной яхты для переноса");
    if (!target) return;
    const response = await constructiveApiFetch(
      `/yacht-booking/admin/requests/${booking.booking_id}/transfer?workspace_id=${encodeURIComponent(workspaceId)}`,
      {
        method: "POST",
        body: JSON.stringify({ target_yacht_id: target, reason: "Перенос владельцем" }),
      },
    );
    if (!response.ok) {
      const payload = await response.json();
      setError(payload.detail || "Перенос не выполнен");
      return;
    }
    await loadBookings();
  }

  useEffect(() => {
    const fromUrl = new URLSearchParams(window.location.search).get("workspace_id") || "";
    setWorkspaceId(fromUrl);
  }, []);

  return (
    <main className="yacht-admin-shell">
      <header>
        <p className="eyebrow">OWNER / YACHT OPERATIONS</p>
        <h1>Бронирования яхт</h1>
        <p>Внутренняя стоимость отображается только после серверной проверки прав владельца или администратора.</p>
      </header>
      <section className="yacht-admin-filters" aria-label="Фильтры">
        <label>Workspace ID<input value={workspaceId} onChange={(event) => setWorkspaceId(event.target.value)} /></label>
        <label>Статус<select value={status} onChange={(event) => setStatus(event.target.value)}><option value="">Все</option><option>PENDING_CAPTAIN</option><option>CONFIRMED</option><option>PAID</option><option>DECLINED</option><option>EXPIRED</option></select></label>
        <label>Яхта ID<input value={yachtId} onChange={(event) => setYachtId(event.target.value)} /></label>
        <button type="button" onClick={loadBookings} disabled={loading || !workspaceId}>{loading ? "Загрузка…" : "Показать"}</button>
      </section>
      {error && <p className="yacht-admin-error" role="alert">{error}</p>}
      <section className="yacht-admin-list" aria-live="polite">
        {items.map((booking) => (
          <article className="yacht-admin-card" key={booking.booking_id}>
            <div><strong>{booking.yacht_name}</strong><span>{booking.request_number} · {booking.status}</span></div>
            <div><span>{new Date(booking.start_at).toLocaleString("ru-RU")} — {new Date(booking.end_at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}</span><span>Капитан: {booking.captain_name || "не назначен"}</span></div>
            <div><span>{booking.customer_name}, {booking.customer_phone}</span><span>Оплата: {booking.payment_status}</span></div>
            <div className="yacht-admin-money"><span>Внутренняя стоимость: {booking.internal_cost_amount || "не задана"} {booking.internal_cost_currency || ""}</span><span>Публичная цена: {booking.public_price_amount || "не включена"} {booking.public_price_currency || ""}</span></div>
            {booking.status === "CONFIRMED" && <button type="button" onClick={() => transfer(booking)}>Перенести на другую яхту</button>}
          </article>
        ))}
        {!loading && items.length === 0 && <p className="yacht-admin-empty">Заявок по выбранным фильтрам нет.</p>}
      </section>
    </main>
  );
}
