const STATUS_COPY = {
  PENDING_CAPTAIN: "Заявка отправлена — ожидаем ответа капитана.",
  CONFIRMED: "Прогулка подтверждена капитаном.",
  DECLINED: "Капитан не смог подтвердить этот интервал.",
  EXPIRED: "Срок ожидания ответа истёк.",
  PAYMENT_NOT_CONFIGURED: "Оплата пока недоступна — владелец ещё не подключил платёжный сервис.",
};

function requestKey() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return `yacht-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function ensureMarkup(root) {
  if (root.querySelector("form")) return root.querySelector("form");
  root.innerHTML = `
    <form class="yacht-booking-form" data-booking-form>
      <label>Дата и время начала <input required type="datetime-local" name="start_at" /></label>
      <label>Дата и время окончания <input required type="datetime-local" name="end_at" /></label>
      <label>Имя <input required maxlength="160" name="customer_name" autocomplete="name" /></label>
      <label>Телефон <input required maxlength="40" name="customer_phone" autocomplete="tel" inputmode="tel" /></label>
      <button type="submit" data-booking-submit>Забронировать</button>
      <button type="button" data-booking-payment hidden>Оплатить предоплату</button>
      <p data-booking-status aria-live="polite" role="status"></p>
    </form>`;
  return root.querySelector("form");
}

export function renderBookingState(root, state) {
  const status = root.querySelector("[data-booking-status]");
  const payment = root.querySelector("[data-booking-payment]");
  if (!status) return;
  const copy = STATUS_COPY[state?.status] || state?.detail || "Проверьте выбранный интервал.";
  const confirmed = ["CONFIRMED", "PAYMENT_PENDING", "PAYMENT_FAILED"].includes(state?.status);
  const hasPrepayment = confirmed && state?.prepayment_amount;
  status.textContent = hasPrepayment
    ? `${copy} Предоплата: ${state.prepayment_amount} ${state.prepayment_currency || "RUB"}.`
    : copy;
  if (payment) {
    payment.hidden = !hasPrepayment;
    payment.dataset.bookingId = state?.id || "";
  }
}

export function mountYachtBookingWidget(root) {
  const form = ensureMarkup(root);
  const submit = form.querySelector("[data-booking-submit]");
  const payment = form.querySelector("[data-booking-payment]");
  const apiBase = (root.dataset.apiBase || "").replace(/\/$/, "");
  const yachtId = root.dataset.yachtId;
  if (!yachtId) {
    renderBookingState(root, { detail: "Яхта временно недоступна для бронирования." });
    return;
  }
  payment.addEventListener("click", async () => {
    const bookingId = payment.dataset.bookingId;
    if (!bookingId || payment.disabled) return;
    payment.disabled = true;
    try {
      const response = await fetch(`${apiBase}/api/yacht-booking/public/requests/${bookingId}/payment`, { method: "POST" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Оплата пока недоступна.");
      if (payload.checkout_url) globalThis.location.assign(payload.checkout_url);
    } catch (error) {
      renderBookingState(root, { detail: error instanceof Error ? error.message : "Ошибка оплаты." });
    } finally {
      payment.disabled = false;
    }
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    submit.disabled = true;
    renderBookingState(root, { detail: "Отправляем заявку…" });
    const data = new FormData(form);
    try {
      const response = await fetch(`${apiBase}/api/yacht-booking/public/requests`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": requestKey() },
        body: JSON.stringify({
          yacht_id: yachtId,
          customer_name: data.get("customer_name"),
          customer_phone: data.get("customer_phone"),
          start_at: data.get("start_at"),
          end_at: data.get("end_at"),
        }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Не удалось отправить заявку.");
      renderBookingState(root, payload);
      if (payload.id && payload.status === "PENDING_CAPTAIN") {
        const poll = async (attempt = 0) => {
          if (attempt >= 30) return;
          await new Promise((resolve) => setTimeout(resolve, 10000));
          const current = await fetch(`${apiBase}/api/yacht-booking/public/requests/${payload.id}`);
          if (!current.ok) return;
          const state = await current.json();
          renderBookingState(root, state);
          if (state.status === "PENDING_CAPTAIN") await poll(attempt + 1);
        };
        void poll();
      }
      form.reset();
    } catch (error) {
      renderBookingState(root, { detail: error instanceof Error ? error.message : "Ошибка отправки заявки." });
    } finally {
      submit.disabled = false;
    }
  });
}

if (typeof document !== "undefined") {
  document.querySelectorAll("[data-yacht-booking]").forEach(mountYachtBookingWidget);
}
