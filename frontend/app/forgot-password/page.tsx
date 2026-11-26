import Link from "next/link";
import { appPath } from "../paths";
import ConstructiveForgotPasswordPage from "../constructive/forgot-password/page";

export default function ForgotPasswordPage() {
  if (process.env.NEXT_PUBLIC_APP_PRODUCT === "constructive") {
    return <ConstructiveForgotPasswordPage />;
  }

  return (
    <main className="auth-screen">
      <div className="auth-shell">
        <Link className="lh-brand" href="/">
          <img
            className="scout-brand-logo"
            src={appPath("/brand/scout-master-1254.png")}
            alt="Scout"
            width={44}
            height={44}
          />
          <span>
            <strong>SCOUT</strong>
            <small>РАБОЧЕЕ ПРОСТРАНСТВО</small>
          </span>
        </Link>
        <section className="auth-card constructive-auth-standalone">
          <p className="cabinet-kicker">SCOUT / ВОССТАНОВЛЕНИЕ</p>
          <h1>Забыли пароль?</h1>
          <p>
            Восстановление доступа выполняется через владельца рабочего
            пространства, чтобы сохранить данные кабинета и историю поиска
          </p>
          <p>
            Обратитесь к владельцу Scout и запросите новый пароль или ссылку на
            восстановление
          </p>
          <Link className="cabinet-primary-action" href="/login">
            Вернуться ко входу
          </Link>
          <Link className="auth-back" href="/">
            ← Вернуться к Scout
          </Link>
        </section>
      </div>
    </main>
  );
}
