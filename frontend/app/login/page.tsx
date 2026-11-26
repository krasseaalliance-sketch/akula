"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { setAuthScope } from "../api-client";
import { appPath } from "../paths";
import ConstructiveLoginPage from "../constructive/login/page";

export default function LoginPage() {
  if (process.env.NEXT_PUBLIC_APP_PRODUCT === "constructive") return <ConstructiveLoginPage />;
  return <LeadHunterLogin module="SCOUT" destination="/cabinet" registerPath="/register" />;
}

export function LeadHunterLogin({ module, destination, registerPath }: { module: "SCOUT" | "OPPORTUNITY"; destination: string; registerPath: string }) {
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(`Проверяем доступ к ${module}…`);
    try {
      const requestedScope = new URLSearchParams(window.location.search).get("scope") ?? "base";
      const scope = module === "SCOUT" && /^pioneer0[1-4]$/.test(requestedScope)
        ? requestedScope
        : "base";
      setAuthScope(scope);
      const response = await fetch(appPath("/api/auth/login"), {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "x-auth-product": "scout",
          "x-auth-scope": scope,
        },
        credentials: "same-origin",
        body: JSON.stringify({ email: login.trim(), password }),
      });
      if (!response.ok) throw new Error("INVALID_CREDENTIALS");
      window.location.assign(appPath(scope.startsWith("pioneer") ? `/cabinet/${scope}` : destination));
    } catch {
      setMessage("Не удалось войти — проверьте логин и пароль");
    } finally {
      setBusy(false);
    }
  }

  const isScout = module === "SCOUT";
  const logo = isScout ? "/brand/scout-master-1254.png" : "/command-center/opportunity.png";
  return <main className={`auth-screen ${isScout ? "constructive-login" : "lead-hunter-auth"}`}><div className="auth-shell"><Link className="lh-brand" href={`/lead-hunter/${module.toLowerCase()}`}><img className={isScout ? "constructive-brand-logo" : "scout-brand-logo"} src={appPath(logo)} alt={module} width={64} height={64} /><span><strong>{module}</strong><small>РАБОЧЕЕ ПРОСТРАНСТВО</small></span></Link><div className="auth-grid"><div className="auth-intro">{isScout && <img className="constructive-auth-logo" src={appPath(logo)} alt="" />}<p className="lh-eyebrow">{module} / ЛИЧНЫЙ КАБИНЕТ</p><h1>{isScout ? <>Вход в<br /><em>Scout</em></> : <>Запросы рынка<br /><em>Opportunity находит точки роста</em></>}</h1><p>{isScout ? "Откройте кабинет, чтобы продолжить работу со своими направлениями и контактами." : "Войдите, чтобы открыть рабочее пространство Opportunity и продолжить работу со своим направлением."}</p><div className="auth-product-line"><span className="cabinet-live-dot" /> {module} WORKSPACE</div></div><section className="auth-card"><p className="cabinet-kicker">ВОЙТИ В {module}</p><h2>Добро пожаловать</h2><form onSubmit={submit}><label>Логин<input type="text" value={login} onChange={(event) => setLogin(event.target.value)} placeholder="Введите логин" autoComplete="username" required /></label><label>Пароль<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Введите пароль" autoComplete="current-password" required /></label><button className="cabinet-primary-action" type="submit" disabled={busy}>{busy ? "Проверяем…" : `Открыть кабинет ${module}`}</button></form>{message && <p className="auth-message" role="status">{message}</p>}<div className="constructive-auth-links"><Link href={registerPath}>Регистрация</Link><Link href="/forgot-password">Забыли пароль?</Link></div><Link className="auth-back" href={`/lead-hunter/${module.toLowerCase()}`}>← Вернуться к {module}</Link></section></div></div></main>;
}
