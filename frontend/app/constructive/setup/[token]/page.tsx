"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { appPath } from "../../../paths";
import { apiFetch } from "../../../api-client";

export default function CreatorPasswordSetupPage() {
  const params = useParams<{ token: string }>();
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (password !== confirmation) {
      setMessage("Пароли не совпадают");
      return;
    }
    setBusy(true);
    setMessage("Сохраняем пароль…");
    try {
      const response = await apiFetch(`/auth/setup/${params.token}`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ password }),
      });
      if (!response.ok) throw new Error("SETUP_FAILED");
      window.location.assign(appPath("/cabinet"));
    } catch {
      setMessage("Ссылка недействительна или уже использована");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-screen constructive-login">
      <div className="auth-shell">
        <Link className="lh-brand" href="/">
          <img className="constructive-brand-logo" src={appPath("/command-center/constructive.webp")} alt="Constructive" />
          <span><strong>CONSTRUCTIVE</strong><small>ProMan WORKSPACE</small></span>
        </Link>
        <div className="auth-grid">
          <div className="auth-intro">
            <img className="constructive-auth-logo" src={appPath("/command-center/constructive.webp")} alt="" />
            <p className="lh-eyebrow">CONSTRUCTIVE / CREATOR</p>
            <h1>Создайте<br /><em>свой пароль</em></h1>
            <p>Пароль сохранится только в защищённом виде. После сохранения откроется личный кабинет</p>
            <div className="auth-product-line"><span className="cabinet-live-dot" /> ОДНОРАЗОВАЯ ССЫЛКА</div>
          </div>
          <section className="auth-card">
            <p className="cabinet-kicker">CREATOR / ДОСТУП</p>
            <h2>Новый пароль</h2>
            <form onSubmit={submit}>
              <label>Пароль<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={8} autoComplete="new-password" required /></label>
              <label>Повторите пароль<input type="password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} minLength={8} autoComplete="new-password" required /></label>
              <button className="cabinet-primary-action" type="submit" disabled={busy}>{busy ? "Сохраняем…" : "Открыть кабинет"}</button>
            </form>
            {message && <p className="auth-message" role="status">{message}</p>}
            <Link className="auth-back" href="/login">Вернуться ко входу</Link>
          </section>
        </div>
      </div>
    </main>
  );
}
