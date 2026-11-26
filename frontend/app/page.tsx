import Image from "next/image";
import CorePage from "./core/page";
import { ConstructiveLanding } from "./constructive-landing";
import { appPath } from "./paths";

export default function Page() {
  if (process.env.NEXT_PUBLIC_APP_PRODUCT === "core") return <CorePage />;
  if (process.env.NEXT_PUBLIC_APP_PRODUCT === "constructive") return <ConstructiveLanding />;
  return <ScoutLanding />;
}

function ScoutLanding() {
  return (
    <main className="lh-site">
      <header className="lh-nav">
        <a className="lh-brand" href="#top" aria-label="Scout, на главную">
          <Image className="scout-brand-logo" src={appPath("/brand/scout-master-1254.png")} alt="Scout" width={44} height={44} priority />
          <span><strong>SCOUT</strong><small>ПОИСК ВОЗМОЖНОСТЕЙ</small></span>
        </a>
        <nav className="lh-nav-links" aria-label="Основная навигация">
          <a href="#how">Как работает</a>
          <a href="#pilot">3-дневный тест</a>
          <a href={appPath("/login")}>Войти</a>
          <a className="lh-nav-cta" href="#pilot">Запустить тест</a>
        </nav>
      </header>

      <section className="lh-hero" id="top">
        <Image className="lh-hero-brand-logo" src={appPath("/brand/scout-master-1254.png")} alt="Scout" width={2508} height={2508} priority unoptimized sizes="(max-width: 900px) 90vw, 430px" quality={100} />
        <div className="lh-hero-copy">
          <p className="lh-eyebrow">SCOUT <span>LIVE</span></p>
          <h1>Клиент уже ищет вас<br /><em>Scout найдёт его первым</em></h1>
          <p className="lh-hero-lead">Scout — интеллектуальная система поиска новых возможностей для бизнеса. Он помогает находить клиентов, заказы и точки роста — вовремя и по заданным критериям. Scout круглосуточно отбирает только те возможности, которые подходят именно вашему бизнесу</p>
          <div className="lh-hero-actions">
            <a className="lh-button lh-button-primary" href="#pilot">Запустить бесплатный 3-дневный тест</a>
            <a className="lh-text-link" href="#result">Сначала увидеть результат</a>
          </div>
          <div className="lh-offer-line"><span>3 дня Scout бесплатно</span><i /> <span>настройка под вашу задачу</span><i /> <span>без рекламного бюджета</span></div>
        </div>
        <div className="lh-hero-aside" aria-label="Ключевое предложение Scout">
          <Image className="lh-hero-logo" src={appPath("/brand/scout-master-1254.png")} alt="Scout" width={250} height={250} />
          <div className="lh-scan-line" />
          <strong>SCOUT<br /><b>ВИДИТ РЫНОК</b></strong>
          <strong>SCOUT<br /><b>НАХОДИТ КЛИЕНТА ДЛЯ ВАС</b></strong>
          <small>Персональный поиск по вашему профилю</small>
        </div>
      </section>

      <section className="lh-statement" id="result">
        <p className="lh-eyebrow">НЕ ПРОЦЕСС · РЕЗУЛЬТАТ</p>
        <h2>Мы не создаём спрос рекламой<br /><span>Мы находим уже существующий спрос</span></h2>
        <div className="lh-statement-foot">
          <p>Пока вы ищете клиентов, Scout ищет людей, которые уже ищут вас</p>
          <a className="lh-button lh-button-dark" href="#pilot">Посмотреть, что входит в тест</a>
        </div>
      </section>

      <section className="lh-comparison" aria-labelledby="comparison-title">
        <div className="lh-section-intro">
          <p className="lh-eyebrow">ДРУГАЯ МЕХАНИКА</p>
          <h2 id="comparison-title">Не больше лидов<br /><em>Больше подходящих возможностей</em></h2>
        </div>
        <div className="lh-compare-grid">
          <div className="lh-compare-column lh-compare-muted">
            <div className="lh-compare-head"><span>Обычная реклама</span><b>01</b></div>
            <p><span>×</span>Создаёт внимание</p><p><span>×</span>Платите за показы и клики</p><p><span>×</span>Нужно создавать объявления</p><p><span>×</span>Клиент может быть холодным</p><p><span>×</span>Конкуренция в рекламном аукционе</p><p><span>×</span>Нужно угадывать аудиторию</p>
          </div>
          <div className="lh-compare-column lh-compare-scout">
            <div className="lh-compare-head"><span>Scout</span><b>02</b></div>
            <p><span>+</span>Находит уже существующий спрос</p><p><span>+</span>Рекламный бюджет не нужен</p><p><span>+</span>Ищет постоянно</p><p><span>+</span>Работает с выраженной потребностью</p><p><span>+</span>Конкурирует скоростью обнаружения</p><p><span>+</span>Фильтрует по реальным параметрам заказа</p>
          </div>
        </div>
      </section>

      <section className="lh-process" id="how">
        <div className="lh-section-intro">
          <p className="lh-eyebrow">КАК ЭТО РАБОТАЕТ</p>
          <h2>Вы задаёте направление<br /><em>Scout делает остальное</em></h2>
        </div>
        <div className="lh-process-list">
          <article className="lh-process-step"><span className="lh-step-number">01</span><div><h3>Настраиваем профиль</h3><p>Что ищете, где работаете, какой заказ интересен и что точно не подходит</p></div></article>
          <article className="lh-process-step"><span className="lh-step-number">02</span><div><h3>Scout начинает поиск</h3><p>Scout собирает реальные сигналы существующего спроса, пока вы занимаетесь бизнесом</p></div></article>
          <article className="lh-process-step"><span className="lh-step-number">03</span><div><h3>Scout фильтрует</h3><p>География, бюджет, тип задачи, сроки и ограничения — остаётся только подходящее</p></div></article>
          <article className="lh-process-step"><span className="lh-step-number">04</span><div><h3>Уточняется контакт</h3><p>Если контакт уже есть — передаём. Если нет — продолжаем уточнение возможности</p></div></article>
          <article className="lh-process-step"><span className="lh-step-number">05</span><div><h3>Возможность приходит вам</h3><p>В личный кабинет, Telegram, CRM, email или webhook — в удобный рабочий канал</p></div></article>
        </div>
      </section>

      <section className="lh-opportunity" aria-labelledby="opportunity-title">
        <div className="lh-opportunity-head"><p className="lh-eyebrow">КАРТОЧКА ВОЗМОЖНОСТИ</p><span className="lh-status">ПОДХОДИТ</span></div>
        <div className="lh-opportunity-grid">
          <div><h2 id="opportunity-title">Монтаж системы вентиляции</h2><p className="lh-opportunity-summary">Коммерческий объект · исполнитель ещё не выбран</p><div className="lh-opportunity-meta"><span><small>География</small><b>Красноярск</b></span><span><small>Бюджет</small><b>2,4–3,1 млн ₽</b></span><span><small>Старт</small><b>Сентябрь</b></span></div></div>
          <div className="lh-contact"><small>КОНТАКТ УТОЧНЁН</small><strong>Алексей</strong><span>ООО «...»<br />+7 ..</span><button type="button">Открыть в кабинете</button></div>
        </div>
        <p className="lh-privacy-note">Источники, площадки и технические детали обнаружения скрыты. Вы получаете только коммерческий контекст и контакт</p>
      </section>

      <section className="lh-pilot" id="pilot">
        <div><p className="lh-eyebrow">SCOUT PILOT / 3 ДНЯ</p><h2>Первые три дня<br /><em>Scout работает бесплатно</em></h2><p>Вы смотрите не презентацию и не демо. Вы смотрите, что Scout реально найдёт для вашего бизнеса за первые 3 дня</p></div>
        <div className="lh-pilot-offer"><span>Настройка профиля · первые 3 дня работы бесплатно</span><strong>25 000 ₽</strong><a className="lh-button lh-button-primary" href={appPath("/login")}>Запустить бесплатный тест</a></div>
      </section>

      <section className="lh-included">
        <p className="lh-eyebrow">ЧТО ВХОДИТ</p>
        <div className="lh-included-grid"><h2>Первый результат<br /><em>за три дня</em></h2><ul><li><span>+</span>Настройка профиля</li><li><span>+</span>Запуск поиска</li><li><span>+</span>3 дня реальной работы</li><li><span>+</span>Найденные возможности</li><li><span>+</span>Передача контактов</li><li><span>+</span>Личный кабинет и уведомления</li></ul></div>
      </section>

      <footer className="lh-footer">
        <a className="lh-brand" href="#top" aria-label="Scout, на главную"><Image className="scout-brand-logo" src={appPath("/brand/scout-master-1254.png")} alt="Scout" width={44} height={44} /><span><strong>SCOUT</strong><small>ПОИСК ВОЗМОЖНОСТЕЙ</small></span></a>
        <p>Scout находит существующий спрос</p>
        <a className="lh-footer-login" href={appPath("/login")}>Войти в кабинет</a>
      </footer>
    </main>
  );
}
