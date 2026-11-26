"use client";

import { FormEvent, useEffect, useState } from "react";
import { strictApiFetch } from "../api-client";

type Account = { id: string; username?: string | null; authorization_status: string; connection_status: string; safety_status: string; pending_attempt_id?: string | null; pending_attempt_status?: string | null };
type Reporting = { workspace_id: string; recipient?: string | null; profile_id?: string | null; sender: { username?: string | null; authorization_status: string; connection_status: string; safety_status: string } };

export function TelegramReportingPanel() {
  const [reporting, setReporting] = useState<Reporting | null>(null);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [recipient, setRecipient] = useState("@Alexey_Mifanyuk");
  const [phone, setPhone] = useState("89135098673");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [attemptId, setAttemptId] = useState("");
  const [passwordRequired, setPasswordRequired] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const account = accounts.find((item) => item.id === reporting?.profile_id) ?? accounts[0];

  useEffect(() => {
    if (account?.pending_attempt_id) {
      setAttemptId(account.pending_attempt_id);
      setPasswordRequired(account.pending_attempt_status === "PASSWORD_REQUIRED");
    } else if (account?.authorization_status === "AUTHORIZED") {
      setAttemptId("");
      setPasswordRequired(false);
    }
  }, [account?.id, account?.pending_attempt_id, account?.pending_attempt_status, account?.authorization_status]);

  async function load() {
    const [settingsResponse, accountsResponse] = await Promise.all([strictApiFetch("/customer/telegram-reporting"), strictApiFetch("/integrations/telegram/accounts")]);
    if (!settingsResponse.ok || !accountsResponse.ok) throw new Error("Не удалось загрузить Telegram-настройки");
    const settings = await settingsResponse.json() as Reporting;
    setReporting(settings); setRecipient(settings.recipient ?? "@Alexey_Mifanyuk"); setAccounts(await accountsResponse.json() as Account[]);
  }
  useEffect(() => { void load().catch((cause) => setError(cause instanceof Error ? cause.message : "Telegram недоступен")); }, []);

  async function run(action: () => Promise<void>) { setBusy(true); setError(""); try { await action(); } catch (cause) { setError(cause instanceof Error ? cause.message : "Операция не выполнена"); } finally { setBusy(false); } }
  async function createAccount() { if (!reporting) return; await run(async () => { const response = await strictApiFetch("/integrations/telegram/accounts", { method: "POST", body: JSON.stringify({ workspace_id: reporting.workspace_id, display_name: "Scout · @UltramarinMan", phone }) }); if (!response.ok) throw new Error(((await response.json().catch(() => null)) as { detail?: string } | null)?.detail ?? "Профиль не создан"); await load(); }); }
  async function startAuthorization() { if (!account) return; await run(async () => { const response = await strictApiFetch(`/integrations/telegram/accounts/${account.id}/authorize/start`, { method: "POST", body: JSON.stringify({ phone }) }); const payload = await response.json() as { attempt_id?: string; detail?: string }; if (!response.ok || !payload.attempt_id) throw new Error(payload.detail ?? "Код Telegram не отправлен"); setAttemptId(payload.attempt_id); setPasswordRequired(false); }); }
  async function verify(event: FormEvent) { event.preventDefault(); if (!account || !attemptId) return; await run(async () => { const response = await strictApiFetch(`/integrations/telegram/accounts/${account.id}/authorize/code`, { method: "POST", body: JSON.stringify({ attempt_id: attemptId, code }) }); const payload = await response.json() as Account & { detail?: string }; if (!response.ok) { if (payload.detail === "PASSWORD_REQUIRED") { setPasswordRequired(true); return; } throw new Error(payload.detail ?? "Код не принят"); } setCode(""); setAttemptId(""); await load(); }); }
  async function verifyPassword(event: FormEvent) { event.preventDefault(); if (!account || !attemptId) return; await run(async () => { const response = await strictApiFetch(`/integrations/telegram/accounts/${account.id}/authorize/password`, { method: "POST", body: JSON.stringify({ attempt_id: attemptId, password }) }); const payload = await response.json() as Account & { detail?: string }; if (!response.ok) throw new Error(payload.detail ?? "Пароль не принят"); setPassword(""); setCode(""); setAttemptId(""); setPasswordRequired(false); await load(); }); }
  async function saveRecipient(event: FormEvent) { event.preventDefault(); await run(async () => { const response = await strictApiFetch("/customer/telegram-reporting", { method: "PATCH", body: JSON.stringify({ recipient, profile_id: account?.id ?? null }) }); const payload = await response.json() as Reporting & { detail?: string }; if (!response.ok) throw new Error(payload.detail ?? "Получатель не сохранён"); setReporting(payload); setRecipient(payload.recipient ?? recipient); }); }

  const authorized = account?.authorization_status === "AUTHORIZED" && account.connection_status === "CONNECTED";
  return <section className="cabinet-panel scout-telegram-reporting" aria-labelledby="telegram-reporting-title"><div className="cabinet-panel-head"><div><p className="cabinet-kicker">ОТЧЁТЫ ЦИКЛОВ</p><h2 id="telegram-reporting-title">Telegram</h2></div><span className={`telegram-route-status ${authorized ? "is-ready" : ""}`}>{authorized ? "ПОДКЛЮЧЁН" : "НЕ ПОДКЛЮЧЁН"}</span></div><div className="scout-telegram-grid"><div><p className="scout-telegram-copy">Отправитель: <strong>{account?.username ? `@${account.username}` : "@UltramarinMan"}</strong><br />Создателю отчёт приходит полностью, Пионеру и Клиенту — без источников и ссылок</p>{!account ? <button className="cabinet-primary-action" type="button" onClick={() => void createAccount()} disabled={busy}>Создать профиль отправителя</button> : <><label>Номер Telegram<input value={phone} onChange={(event) => setPhone(event.target.value)} inputMode="tel" /></label><button className="cabinet-secondary-action" type="button" onClick={() => void startAuthorization()} disabled={busy}>{attemptId ? "Код отправлен" : "Отправить код Telegram"}</button>{attemptId && !passwordRequired && <form className="scout-telegram-inline" onSubmit={verify}><label>Код<input value={code} onChange={(event) => setCode(event.target.value)} inputMode="numeric" autoComplete="one-time-code" required /></label><button className="cabinet-primary-action" disabled={busy}>Подтвердить</button></form>}{attemptId && passwordRequired && <form className="scout-telegram-inline" onSubmit={verifyPassword}><label>Пароль 2FA<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" required /></label><button className="cabinet-primary-action" disabled={busy}>Подтвердить 2FA</button></form>}</>}</div><form className="scout-telegram-recipient" onSubmit={saveRecipient}><label>Получатель отчётов Создателя<input value={recipient} onChange={(event) => setRecipient(event.target.value)} placeholder="@Alexey_Mifanyuk" required /></label><button className="cabinet-primary-action" disabled={busy || !recipient.trim()}>Сохранить маршрут</button><small>Сохраняется в кабинете Scout. Тестовое сообщение не отправляется</small></form></div>{error && <p className="cabinet-message" role="alert">{error}</p>}</section>;
}
