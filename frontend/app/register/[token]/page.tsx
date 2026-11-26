"use client";

import { FormEvent, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { appPath } from "../../paths";

export default function ConstructiveRegisterPage() {
  const params = useParams<{ token: string }>();
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage("Завершаем регистрацию…");
    try {
      const response = await fetch(appPath(`/api/constructive/invites/${params.token}/register`), {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ name: name.trim(), password }),
      });
      const payload = await response.json() as { detail?: string };
      if (!response.ok) throw new Error(payload.detail || "REGISTER_FAILED");
      window.location.assign(appPath("/cabinet"));
    } catch (error) {
      const reason = error instanceof Error ? error.message : "";
      if (reason === "INVITE_ALREADY_USED") setMessage("Эта ссылка уже использована. Попросите Создателя выдать новую.");
      else if (reason === "INVITE_NOT_FOUND") setMessage("Приглашение не найдено. Проверьте ссылку или запросите новую.");
      else if (reason === "INVITE_EXPIRED") setMessage("Срок действия этой ссылки истёк. Попросите Создателя выдать новую.");
      else if (reason === "INVITE_ACCOUNT_PASSWORD_INVALID") setMessage("Для этого логина уже есть аккаунт. Введите его действующий пароль, чтобы принять приглашение.");
      else setMessage("Не удалось проверить приглашение. Проверьте соединение и попробуйте ещё раз.");
    } finally {
      setBusy(false);
    }
  }

  return <main className="auth-screen"><div className="auth-shell"><Link className="lh-brand" href={appPath("/")}><span className="lh-brand-mark">C</span><span><strong>CONSTRUCTIVE</strong><small>ProMan WORKSPACE</small></span></Link><div className="auth-grid"><div className="auth-intro"><p className="lh-eyebrow">CONSTRUCTIVE / ПРИГЛАШЕНИЕ</p><h1>Ваша рабочая<br /><em>область</em></h1><p>Укажите имя и пароль, чтобы завершить регистрацию и открыть Constructive. Если аккаунт уже есть, используйте его текущий пароль.</p></div><section className="auth-card"><p className="cabinet-kicker">РЕГИСТРАЦИЯ CONSTRUCTIVE</p><h2>Создать доступ</h2><form onSubmit={submit}><label>Имя<input value={name} onChange={(event) => setName(event.target.value)} required minLength={2} autoComplete="name" /></label><label>Пароль<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={8} autoComplete="current-password" /></label><button className="cabinet-primary-action" type="submit" disabled={busy}>{busy ? "Создаём…" : "Завершить регистрацию"}</button></form>{message && <p className="auth-message" role="status">{message}</p>}</section></div></div></main>;
}
