import Link from "next/link";
import { appPath } from "../../paths";

export default function ConstructiveRegisterPage() {
  return (
    <main className="auth-screen constructive-login">
      <div className="auth-shell">
        <Link className="lh-brand" href="/">
          <img className="constructive-brand-logo" src={appPath("/command-center/constructive.webp")} alt="Constructive" />
          <span><strong>CONSTRUCTIVE</strong><small>ProMan WORKSPACE</small></span>
        </Link>
        <section className="auth-card constructive-auth-standalone">
          <p className="cabinet-kicker">CONSTRUCTIVE / РЕГИСТРАЦИЯ</p>
          <h1>Создать доступ</h1>
          <p>Регистрация в кабинете выдаётся по персональному приглашению от Создателя</p>
          <p>Если у вас уже есть приглашение, откройте ссылку из него. Для получения доступа обратитесь к Создателю рабочей области</p>
          <Link className="cabinet-primary-action" href="/login">Перейти ко входу</Link>
          <Link className="auth-back" href="/">← Вернуться в Constructive</Link>
        </section>
      </div>
    </main>
  );
}
