"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch, setAuthScope } from "../api-client";
import { appPath } from "../paths";

type PioneerSlot = "pioneer01" | "pioneer02" | "pioneer03" | "pioneer04";

export default function PioneerRegisterForm({ slot }: { slot: PioneerSlot }) {
  const slotNumber = slot.slice(-2);
  const [login, setLogin] = useState("");
  const [name, setName] = useState("");
  const [telegram, setTelegram] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setAuthScope(slot);
  }, [slot]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage("Создаём кабинет Пионера…");
    try {
      const response = await apiFetch("/customer/pioneer01/register", {
        method: "POST",
        headers: { "content-type": "application/json", "x-auth-scope": slot },
        body: JSON.stringify({ login: login.trim(), name: name.trim(), telegram_recipient: telegram.trim(), password }),
      });
      const payload = await response.json() as { detail?: string };
      if (!response.ok) throw new Error(payload.detail || "REGISTER_FAILED");
      setAuthScope(slot);
      window.location.assign(appPath(`/cabinet/${slot}`));
    } catch (error) {
      setMessage(error instanceof Error && error.message !== "REGISTER_FAILED" ? error.message : "Не удалось создать кабинет. Проверьте логин, пароль и Telegram");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-screen pioneer-auth">
      <div className="auth-shell">
        <Link className="lh-brand" href={appPath("/")}>
          <img className="scout-brand-logo" src={appPath("/brand/scout-master-1254.png")} alt="Scout" width={44} height={44} />
          <span><strong>SCOUT</strong><small>КАБИНЕТ ПИОНЕРА</small></span>
        </Link>
        <div className="auth-grid">
          <div className="auth-intro">
            <p className="lh-eyebrow">SCOUT / PIONEER {slotNumber}</p>
            <h1>Пионер получает<br /><em>свой запрос</em></h1>
            <div className="auth-product-line"><span className="cabinet-live-dot" /> ОДНА КАМПАНИЯ · БЕЗ EMAIL</div>
          </div>
          <section className="auth-card">
            <p className="cabinet-kicker">РЕГИСТРАЦИЯ ПИОНЕРА</p>
            <h2>Создать кабинет</h2>
            <form onSubmit={submit}>
              <label>Логин<input type="text" value={login} onChange={(event) => setLogin(event.target.value)} autoComplete="username" required /></label>
              <label>Имя и фамилия<input type="text" value={name} onChange={(event) => setName(event.target.value)} autoComplete="name" required /></label>
              <label>Telegram для отчётов<input type="text" value={telegram} onChange={(event) => setTelegram(event.target.value)} placeholder="@username" autoComplete="off" required /></label>
              <label>Пароль<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="new-password" required /></label>
              <button className="cabinet-primary-action" type="submit" disabled={busy}>{busy ? "Создаём…" : "Зарегистрировать Пионера"}</button>
            </form>
            {message && <p className="auth-message" role="status">{message}</p>}
            <div className="constructive-auth-links"><Link href={appPath(`/login?scope=${slot}`)}>Войти</Link><Link href={appPath("/forgot-password")}>Забыли пароль?</Link></div>
            <p className="pioneer-terms">После окончания первого цикла сканирования начинаются 3 бесплатных дня. Затем можно оплатить 12 500 ₽ за настройку и 14 дней работы или закрыть кабинет, если Scout не подошёл</p>
          </section>
        </div>
      </div>
    </main>
  );
}
