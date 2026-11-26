"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { constructiveApiFetch } from "../../api-client";
import { appPath, constructivePath } from "../../paths";

export default function ConstructiveLoginPage() {
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage("Проверяем доступ к рабочему кабинету…");
    try {
      const response = await constructiveApiFetch("/auth/login", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ email: login.trim(), password }),
      });
      if (!response.ok) throw new Error("INVALID_CREDENTIALS");
      const next = new URLSearchParams(window.location.search).get("next");
      const safeNext = next && next.startsWith("/constructive/") ? next : constructivePath("/cabinet");
      window.location.assign(safeNext);
    } catch {
      setMessage("Не удалось войти. Проверьте логин и пароль или запросите доступ у Creator");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-screen constructive-login">
      <div className="auth-shell">
        <Link className="lh-brand" href="/constructive">
          <img className="constructive-brand-logo" src={appPath("/command-center/constructive.webp")} alt="Constructive" />
          <span><strong>CONSTRUCTIVE</strong><small>ProMan WORKSPACE</small></span>
        </Link>
        <div className="auth-grid">
          <div className="auth-intro">
            <img className="constructive-auth-logo" src={appPath("/command-center/constructive.webp")} alt="" />
            <p className="lh-eyebrow">CONSTRUCTIVE / ЛИЧНЫЙ КАБИНЕТ</p>
            <h1>Вход в<br /><em>Constructive</em></h1>
            <p>Объекты, организации и рабочие данные Constructive собраны в одном защищённом кабинете.</p>
            <div className="auth-product-line"><span className="cabinet-live-dot" /> CONSTRUCTIVE WORKSPACE</div>
          </div>
          <section className="auth-card">
            <p className="cabinet-kicker">ВОЙТИ В CONSTRUCTIVE</p>
            <h2>Добро пожаловать</h2>
            <form onSubmit={submit}>
              <label>Логин<input type="text" value={login} onChange={(event) => setLogin(event.target.value)} placeholder="Введите логин" autoComplete="username" required /></label>
              <label>Пароль<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Введите пароль" required /></label>
              <button className="cabinet-primary-action" type="submit" disabled={busy}>{busy ? "Проверяем…" : "Открыть кабинет CONSTRUCTIVE"}</button>
            </form>
            {message && <p className="auth-message" role="status">{message}</p>}
            <div className="constructive-auth-links"><Link href="/constructive/register">Регистрация</Link><Link href="/constructive/forgot-password">Забыли пароль?</Link></div>
            <Link className="auth-back" href="/constructive">← Вернуться в Constructive</Link>
          </section>
        </div>
      </div>
    </main>
  );
}
