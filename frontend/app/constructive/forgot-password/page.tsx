import Link from "next/link";
import { appPath } from "../../paths";

export default function ConstructiveForgotPasswordPage() {
  return (
    <main className="auth-screen constructive-login">
      <div className="auth-shell">
        <Link className="lh-brand" href="/">
          <img className="constructive-brand-logo" src={appPath("/command-center/constructive.webp")} alt="Constructive" />
          <span><strong>CONSTRUCTIVE</strong><small>ProMan WORKSPACE</small></span>
        </Link>
        <section className="auth-card constructive-auth-standalone">
          <p className="cabinet-kicker">CONSTRUCTIVE / ВОССТАНОВЛЕНИЕ</p>
          <h1>Забыли пароль?</h1>
          <p>Сброс доступа выполняется Создателем рабочей области, чтобы не раскрывать рабочие данные организации</p>
          <p>Запросите новое приглашение или временный пароль у Создателя</p>
          <Link className="cabinet-primary-action" href="/login">Вернуться ко входу</Link>
          <Link className="auth-back" href="/">← Вернуться в Constructive</Link>
        </section>
      </div>
    </main>
  );
}
