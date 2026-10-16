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
      <p data-booking-status aria-live="polite" role="status"></p>
    </form>`;
  return root.querySelector("form");
}

export function renderBookingState(root, state) {
  const status = root.querySelector("[data-booking-status]");
  if (!status) return;
  const copy = STATUS_COPY[state?.status] || state?.detail || "Проверьте выбранный интервал.";
  status.textContent = state?.public_price_amount
    ? `${copy} Сумма к оплате: ${state.public_price_amount} ${state.public_price_currency || "RUB"}.`
    : copy;
}

export function mountYachtBookingWidget(root) {
  const form = ensureMarkup(root);
  const submit = form.querySelector("[data-booking-submit]");
  const apiBase = (root.dataset.apiBase || "").replace(/\/$/, "");
  const yachtId = root.dataset.yachtId;
  if (!yachtId) {
    renderBookingState(root, { detail: "Яхта временно недоступна для бронирования." });
    return;
  }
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
