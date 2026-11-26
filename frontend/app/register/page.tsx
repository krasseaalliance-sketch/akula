"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import Image from "next/image";
import { appPath } from "../paths";
import { apiFetch } from "../api-client";
import ConstructiveRegisterPage from "../constructive/register/page";

export default function RegisterPage() {
  if (process.env.NEXT_PUBLIC_APP_PRODUCT === "core") return <CoreRegisterNotice />;
  if (process.env.NEXT_PUBLIC_APP_PRODUCT === "constructive") return <ConstructiveRegisterPage />;
  return <LeadHunterRegister module="SCOUT" destination="/cabinet" loginPath="/login" />;
}

export function LeadHunterRegister({ module, destination, loginPath }: { module: "SCOUT" | "OPPORTUNITY"; destination: string; loginPath: string }) {
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(`Создаём кабинет ${module}…`);
    const normalizedLogin = login.trim().toLowerCase();
    try {
      const accountResponse = await apiFetch("/customer/account", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ email: normalizedLogin, name: normalizedLogin, password, organization_name: module === "SCOUT" ? "Scout" : "Opportunity" }),
      });
      if (!accountResponse.ok) {
        if (accountResponse.status === 409) throw new Error("LOGIN_TAKEN");
        throw new Error("ACCOUNT_CREATE_FAILED");
      }

      const loginResponse = await fetch(appPath("/api/auth/login"), {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ email: normalizedLogin, password }),
      });
      if (!loginResponse.ok) throw new Error("LOGIN_FAILED");
      window.location.assign(appPath(destination));
    } catch (error) {
      setMessage(error instanceof Error && error.message === "LOGIN_TAKEN" ? "Этот логин уже занят — выберите другой" : "Не удалось создать кабинет — попробуйте ещё раз");
    } finally {
      setBusy(false);
    }
  }

  const brandLogo = module === "SCOUT" ? "/brand/scout-master-1254.png" : "/command-center/opportunity.png";
  return <main className="auth-screen"><div className="auth-shell"><Link className="lh-brand" href={appPath("/lead-hunter")}><img className="scout-brand-logo" src={appPath(brandLogo)} alt={module} width={44} height={44} /><span><strong>{module}</strong><small>РАБОЧЕЕ ПРОСТРАНСТВО</small></span></Link><div className="auth-grid"><div className="auth-intro"><p className="lh-eyebrow">{module} / НОВЫЙ КАБИНЕТ</p><h1>Начните<br /><em>{module === "SCOUT" ? "поиск" : "оценку возможностей"}</em></h1><p>Создайте отдельный кабинет {module === "SCOUT" ? "Scout для поиска потенциальных клиентов" : "Opportunity для работы с деловыми возможностями"}.</p><div className="auth-product-line"><span className="cabinet-live-dot" /> {module} WORKSPACE</div></div><section className="auth-card"><p className="cabinet-kicker">РЕГИСТРАЦИЯ {module}</p><h2>Создать кабинет {module}</h2><form onSubmit={submit}><label>Логин<input type="text" value={login} onChange={(event) => setLogin(event.target.value)} placeholder="Придумайте логин" autoComplete="username" minLength={3} required /></label><label>Пароль<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Не менее 8 символов" autoComplete="new-password" minLength={8} required /></label><button className="cabinet-primary-action" type="submit" disabled={busy}>{busy ? "Создаём…" : `Создать и открыть кабинет ${module}`}</button></form>{message && <p className="auth-message" role="status">{message}</p>}<Link className="auth-back" href={appPath(loginPath)}>← Уже есть кабинет? Войти</Link></section></div></div></main>;
}

export function CoreRegisterNotice() {
  return <main className="core-auth core-access-denied"><section className="core-access-denied-panel"><div className="core-access-denied-art"><Image src="/core-access-denied.webp" alt="А вот зачем тебе нечего ловить" width={768} height={768} sizes="(max-width: 700px) 88vw, 56vw" priority /></div><div className="core-access-denied-copy"><span className="core-kicker">CORE / РЕГИСТРАЦИЯ</span><h1>Тут ловить нечего</h1><p>Регистрация в Ядре закрыта. Войти может только Создатель.</p><Link className="core-register-back" href={appPath("/core")}>Ко входу Создателя <span aria-hidden="true">→</span></Link></div></section></main>;
}
