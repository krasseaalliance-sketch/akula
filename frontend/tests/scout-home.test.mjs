import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

const frontendRoot = join(dirname(fileURLToPath(import.meta.url)), "..");
const scoutHome = readFileSync(join(frontendRoot, "app", "page.tsx"), "utf8");
const scoutLogin = readFileSync(join(frontendRoot, "app", "login", "page.tsx"), "utf8");
const scoutRegister = readFileSync(join(frontendRoot, "app", "register", "page.tsx"), "utf8");
const scoutForgotPassword = readFileSync(join(frontendRoot, "app", "forgot-password", "page.tsx"), "utf8");
const scoutCabinet = readFileSync(join(frontendRoot, "app", "customer", "page.tsx"), "utf8");
const campaignLaunchStyles = readFileSync(join(frontendRoot, "app", "campaign-launch.css"), "utf8");
const cabinetDirectoryStyles = readFileSync(join(frontendRoot, "app", "cabinet-directory.css"), "utf8");
const publicDashboardStyles = readFileSync(join(frontendRoot, "app", "public-dashboard.css"), "utf8");
const constructiveConceptStyles = readFileSync(join(frontendRoot, "app", "constructive-concept.css"), "utf8");
const pioneerCabinet = readFileSync(join(frontendRoot, "app", "cabinet", "pioneer01", "page.tsx"), "utf8");
const pioneer02Cabinet = readFileSync(join(frontendRoot, "app", "cabinet", "pioneer02", "page.tsx"), "utf8");
const pioneer03Cabinet = readFileSync(join(frontendRoot, "app", "cabinet", "pioneer03", "page.tsx"), "utf8");
const pioneer04Cabinet = readFileSync(join(frontendRoot, "app", "cabinet", "pioneer04", "page.tsx"), "utf8");
const pioneerRegister = readFileSync(join(frontendRoot, "app", "cabinet", "pioneer01", "register", "page.tsx"), "utf8");
const pioneerRegisterForm = readFileSync(join(frontendRoot, "app", "cabinet", "pioneer-register-form.tsx"), "utf8");
const creatorAccess = readFileSync(join(frontendRoot, "app", "cabinet", "access", "page.tsx"), "utf8");
const sourceRegistryPanel = readFileSync(join(frontendRoot, "app", "customer", "source-registry-panel.tsx"), "utf8");
const apiClient = readFileSync(join(frontendRoot, "app", "api-client.ts"), "utf8");
const apiProxy = readFileSync(join(frontendRoot, "app", "api", "[...path]", "route.ts"), "utf8");
const scoutDockerfile = readFileSync(join(frontendRoot, "Dockerfile"), "utf8");
const landingStyles = readFileSync(join(frontendRoot, "app", "landing.css"), "utf8");
const dashboardStyles = readFileSync(join(frontendRoot, "app", "customer-dashboard.css"), "utf8");
const supportChat = readFileSync(join(frontendRoot, "app", "customer", "support-chat.tsx"), "utf8");
const supportStyles = readFileSync(join(frontendRoot, "app", "customer-dashboard.css"), "utf8");
const constructiveHome = readFileSync(join(frontendRoot, "app", "constructive-landing.tsx"), "utf8");

test("Scout homepage has its own description and pilot offer", () => {
  assert.match(scoutHome, /Scout — интеллектуальная система поиска новых возможностей для бизнеса/);
  assert.match(scoutHome, /Он помогает находить клиентов, заказы и точки роста — вовремя и по заданным критериям/);
  assert.match(scoutHome, /3 дня Scout бесплатно/);
  assert.doesNotMatch(scoutHome, /5 дней Scout бесплатно/);
  assert.doesNotMatch(constructiveHome, /Кампании в работе|Источники в работе/);
});

test("Scout header keeps the supplied mark compact", () => {
  assert.match(landingStyles, /\.lh-site \.lh-brand \.scout-brand-logo\{[^}]*flex-basis:36px;[^}]*width:36px;[^}]*height:36px/);
});

test("Scout homepage uses the clean Scout brand mark", () => {
  assert.match(scoutHome, /<Image className="scout-brand-logo" src=\{appPath\("\/brand\/scout-master-1254\.png"\)\} alt="Scout" width=\{44\} height=\{44\} priority/);
});

test("Scout production image includes the public raster assets", () => {
  assert.match(scoutDockerfile, /COPY --from=builder \/app\/public \.\/public/);
});

test("Scout trial is consistently three days across the homepage and cabinet", () => {
  assert.match(scoutHome, /SCOUT PILOT \/ 3 ДНЯ/);
  assert.match(scoutHome, /первые 3 дня/);
  assert.match(scoutCabinet, /<b>3<\/b> дня после первого цикла/);
  assert.match(scoutCabinet, /первые 3 дня работы Scout бесплатны/);
});

test("Scout cabinet has a development-only visual preview", () => {
  assert.match(scoutCabinet, /get\("preview"\) === "1"/);
  assert.match(scoutCabinet, /process\.env\.NODE_ENV !== "production"/);
  assert.match(scoutCabinet, /demoOverview/);
});

test("Scout public surface uses the cabinet route", () => {
  assert.match(scoutLogin, /<LeadHunterLogin module="SCOUT" destination="\/cabinet" registerPath="\/register"\s*\/>/);
  assert.match(scoutLogin, /scope\.startsWith\("pioneer"\)/);
  assert.match(scoutLogin, /window\.location\.assign\(appPath\(/);
  assert.match(scoutCabinet, /href=\{appPath\(homePath\)\}/);
  assert.doesNotMatch(scoutLogin, /appPath\("\/customer"\)/);
  assert.doesNotMatch(scoutCabinet, /href=\{appPath\("\/customer"\)\}/);
});

test("Scout exposes a login-only registration route", () => {
  assert.match(scoutLogin, /registerPath: string/);
  assert.match(scoutLogin, /<Link href=\{registerPath\}>Регистрация<\/Link>/);
  assert.match(scoutRegister, /Создать кабинет \{module\}/);
  assert.match(scoutRegister, /value=\{login\}/);
  assert.match(scoutRegister, /apiFetch\("\/customer\/account"/);
  assert.match(scoutRegister, /destination="\/cabinet"/);
  assert.match(scoutRegister, /window\.location\.assign\(appPath\(destination\)\)/);
  assert.match(scoutLogin, /<Link href="\/forgot-password">Забыли пароль\?<\/Link>/);
  assert.match(scoutForgotPassword, /Забыли пароль\?/);
});

test("New Scout account opens onboarding inside the cabinet", () => {
  assert.match(scoutCabinet, /OnboardingWorkspace/);
  assert.match(scoutCabinet, /Регистрация сохранена/);
  assert.ok((scoutCabinet.match(/Создать кампанию/g) ?? []).length >= 2);
  assert.ok(scoutCabinet.indexOf("return <OnboardingWorkspace") < scoutCabinet.indexOf("const visibleOpportunities"));
});

test("Creator cabinet keeps Pioneer campaigns out of the primary profile", () => {
  assert.match(scoutCabinet, /is_pioneer_campaign\?: boolean/);
  assert.match(scoutCabinet, /data\.role === "CREATOR"[\s\S]{0,220}find\(\(item\) => !item\.is_pioneer_campaign\)/);
  assert.match(scoutCabinet, /creator-approval-panel/);
  assert.match(scoutCabinet, /decidePioneerCampaign/);
});

test("Creator can open a pending customer campaign before deciding", () => {
  assert.match(scoutCabinet, /creator-approval-preview/);
  assert.match(scoutCabinet, /reviewCampaignId/);
  assert.match(scoutCabinet, /Полное описание кампании/);
});

test("Scout geography accepts a free-form search scope", () => {
  assert.match(scoutCabinet, /"region",\s*"География поиска"/);
  assert.ok(scoutCabinet.includes("Например: онлайн — Красноярск, офлайн — весь мир; возможен выезд; все русскоязычные ресурсы"));
});

test("Scout onboarding asks for the pioneer name instead of a company name", () => {
  assert.ok((scoutCabinet.match(/\[\"name\", \"Имя и фамилия\"\]/g) ?? []).length >= 2);
  assert.doesNotMatch(scoutCabinet, /Название компании/);
});

test("Scout onboarding action uses the cyan accent with readable dark text", () => {
  assert.match(dashboardStyles, /\.cabinet-shell \.scout-onboarding \.cabinet-primary-action\s*\{[^}]*background:\s*#19c8ff;[^}]*color:\s*#030507\s*!important/);
});

test("Scout removes lime accents from its shared surfaces and logo artwork", () => {
  const appStyles = [dashboardStyles, campaignLaunchStyles, cabinetDirectoryStyles, publicDashboardStyles, landingStyles, constructiveConceptStyles].join("\n");
  assert.doesNotMatch(appStyles, /--(?:cb|lh|scout)-lime|#(?:b8ff00|d4ff4d|d9ff3f|8fca00|82b600|d2ff4d|c8f23a|d5ff3f|e6ff78|42f51b|d6ea72|111b0b|3b591f|f3f9e8|d4e5a7|54a500|f5faea|b8df78)|(?:184,255,0|66,245,27|84,165,0)/i);
  assert.match(landingStyles, /hue-rotate\(120deg\)/);
  assert.match(landingStyles, /img\[src\*="\/brand\/scout-"\].*hue-rotate\(120deg\)/);
});

test("Scout action buttons share one rounded-corner token", () => {
  assert.match(dashboardStyles, /--scout-control-radius:\s*12px/);
  assert.match(dashboardStyles, /\.cabinet-shell:not\(\.constructive-app\)[\s\S]*?border-radius:\s*var\(--scout-control-radius\)/);
  assert.match(campaignLaunchStyles, /border-radius:\s*var\(--scout-control-radius(?:,\s*12px)?\)/);
  assert.match(landingStyles, /--scout-control-radius:\s*12px/);
});

test("Scout cabinet buttons keep one radius and cyan campaign-action hover state", () => {
  assert.match(dashboardStyles, /\.cabinet-shell:not\(\.constructive-app\)\s+button\s*\{[^}]*border-radius:\s*var\(--scout-control-radius,\s*12px\)\s*!important/);
  assert.match(dashboardStyles, /\.scout-campaign-actions button:hover,[\s\S]*?button:focus-visible\s*\{(?=[^}]*border-color:\s*#65ddff\s*!important)(?=[^}]*background:\s*#65ddff\s*!important)[^}]*\}/);
  assert.doesNotMatch(dashboardStyles, /\.scout-campaign-actions[^{]*\{[^}]*background:\s*(?:var\(--cb-lime\)|#d4ff4d)/i);
});

test("Scout onboarding keeps geography free-form", () => {
  assert.ok(scoutCabinet.includes("онлайн — Красноярск, офлайн — весь мир; возможен выезд"));
});

test("Scout onboarding preserves a profile draft between attempts", () => {
  assert.match(scoutCabinet, /localStorage\s*\.setItem\(\s*scoutOnboardingDraftKey/);
  assert.match(scoutCabinet, /localStorage\s*\.getItem\(scoutOnboardingDraftKey/);
  assert.match(scoutCabinet, /localStorage\s*\.removeItem\(scoutOnboardingDraftKey/);
});

test("Scout onboarding identifies the pioneer and their search task", () => {
  assert.ok(scoutCabinet.includes("Имя и фамилия"));
  assert.ok(scoutCabinet.includes("Сфера деятельности"));
  assert.ok(scoutCabinet.includes("Описание кампании"));
  assert.ok(scoutCabinet.includes("Минимальный бюджет запроса"));
  assert.ok(scoutCabinet.includes("возможен выезд"));
  assert.doesNotMatch(scoutCabinet, /Возможность выезда<select/);
});

test("Scout onboarding wordmark is upright", () => {
  assert.match(dashboardStyles, /\.cabinet-shell \.cabinet-page-heading h1 em\s*\{[^}]*font-style:\s*normal/);
});

test("Scout cabinet labels the navigation item as campaign", () => {
  assert.match(scoutCabinet, /<span>03<\/span>Кампания/);
  assert.doesNotMatch(scoutCabinet, /<span>03<\/span>Компания/);
});

test("Scout campaign launch action uses readable dark text on the cyan button", () => {
  assert.match(scoutCabinet, /Запустить кампанию/);
  assert.match(scoutCabinet, /scout-launch-button/);
  assert.match(campaignLaunchStyles, /color:\s*#101510\s*!important/);
});

test("Scout top bar does not show placeholder symbols", () => {
  const topbar = scoutCabinet.match(/<header className="cabinet-topbar">([\s\S]*?)<\/header>/)?.[1] ?? "";
  assert.doesNotMatch(topbar, /Запустить кампанию|cabinet-top-launch/);
  assert.doesNotMatch(topbar, /cabinet-icon-button|cabinet-avatar|◌|>S<\/a>/);
});

test("Scout cabinet makes the metric cards interactive", () => {
  assert.match(scoutCabinet, /<button\s+className=\{`scout-metric/);
  assert.match(scoutCabinet, /data-filter=\{filter\}/);
  assert.match(scoutCabinet, /onClick=\{\(\) => onSelect\(filter\)\}/);
});

test("Scout cabinet navigation opens real sections", () => {
  assert.match(scoutCabinet, /openCabinetSection\("notifications", "notifications-panel"\)/);
  assert.match(scoutCabinet, /id="notifications-panel"/);
  assert.match(scoutCabinet, /strictApiFetch\("\/customer\/notifications"\)/);
  assert.match(scoutCabinet, /openCabinetSection\("campaigns", "campaigns-panel"\)/);
  assert.match(scoutCabinet, /openCabinetSection\("payment", "payment-panel"\)/);
  assert.match(scoutCabinet, /createPayment\(planCode/);
  assert.match(scoutCabinet, /openCabinetSection\("settings", "settings-panel"\)/);
  assert.match(scoutCabinet, /startEditing\(\)/);
  assert.match(scoutCabinet, /router\.push\("\/cabinet\/access"\)/);
});

test("Scout creator cabinet has permanent access instead of a trial counter", () => {
  assert.match(scoutCabinet, /overview\.role === "CREATOR"/);
  assert.match(scoutCabinet, /ПОСТОЯННЫЙ ДОСТУП/);
  assert.match(scoutCabinet, /без тестового периода/);
});

test("Scout support chat keeps readable contrast and names its actual channel", () => {
  assert.match(supportStyles, /\.cabinet-shell:not\(\.constructive-app\) \.customer-panel\.support-chat\s*\{[\s\S]*?background:\s*var\(--cb-carbon\);[\s\S]*?color:\s*var\(--cb-text\)/);
  assert.match(supportStyles, /\.cabinet-shell:not\(\.constructive-app\) \.customer-panel\.support-chat h2\s*\{[\s\S]*?color:\s*var\(--cb-text\)/);
  assert.match(supportChat, /Внутренний чат кабинета/);
  assert.match(supportChat, /Telegram.*не подключён/);
});

test("Scout cabinet displays the saved campaign minimum budget", () => {
  assert.match(scoutCabinet, /minimum_value: number \| null/);
  assert.match(scoutCabinet, /selected\.minimum_value/);
  assert.doesNotMatch(scoutCabinet, /от 400 000 ₽/);
});

test("Scout campaign form requires and normalizes the minimum budget", () => {
  assert.match(scoutCabinet, /function parseMinimumValue\(raw: string\): number \| null/);
  assert.match(scoutCabinet, /type=\{key === "minimum_value" \? "number" : "text"\}/);
  assert.match(scoutCabinet, /minimum_value: parseMinimumValue\(form\.minimum_value\)/);
  assert.match(scoutCabinet, /required=\{\s*key === "name"\s*\|\|\s*key === "demand"\s*\|\|\s*key === "minimum_value"\s*\}/);
});

test("Scout campaign submit is locked while the request is in flight", () => {
  assert.match(scoutCabinet, /const \[submitting, setSubmitting\] = useState\(false\)/);
  assert.match(scoutCabinet, /if \(submitting\) return;/);
  assert.match(scoutCabinet, /setSubmitting\(true\)/);
  assert.match(scoutCabinet, /disabled=\{submitting\}/);
});

test("Scout cabinet counters use live overview values without demo numbers", () => {
  assert.match(scoutCabinet, /contacts: number/);
  assert.match(scoutCabinet, /value=\{overview\.in_work\}/);
  assert.match(scoutCabinet, /value=\{overview\.contacts\}/);
  assert.doesNotMatch(scoutCabinet, /in_work \+ 2|value="31 ч"/);
});

test("Scout source registry separates catalog and verified operational sources", () => {
  assert.match(sourceRegistryPanel, /operational\?\.active/);
  assert.doesNotMatch(sourceRegistryPanel, /active_adapter_keys\?\.length/);
  assert.match(sourceRegistryPanel, /latest-source-coverage/);
  assert.match(sourceRegistryPanel, /ФАКТИЧЕСКОЕ ЧТЕНИЕ ПОСЛЕДНЕГО ЦИКЛА/);
  assert.match(sourceRegistryPanel, /доступ есть, чтение не подтверждено/);
  assert.match(sourceRegistryPanel, /прочитано записей:/);
});

test("Scout cabinet uses the readable compact Scout mark in its product switcher", () => {
  assert.match(scoutCabinet, /className="cabinet-product-logo"\s+src=\{appPath\("\/brand\/scout-master-1254\.png"\)\}/);
  assert.doesNotMatch(scoutCabinet, /className="cabinet-product-icon scout">S<\/span>/);
});

test("Scout surfaces use the Scout logo and do not label the product as LeadHunter", () => {
  for (const source of [scoutHome, scoutLogin, scoutCabinet]) {
    assert.ok(source.includes("/brand/scout-master-1254.png"));
    assert.doesNotMatch(source, /<strong>LEADHUNTER<\/strong>|<small>LEADHUNTER<\/small>|LEADHUNTER \/ SCOUT/);
  }
});

test("Scout authentication survives a page refresh", () => {
  assert.match(apiClient, /credentials:\s*"same-origin"/);
  assert.match(apiClient, /readCsrfToken/);
  assert.doesNotMatch(apiClient + scoutLogin + scoutRegister, /localStorage|sessionStorage|storeAuthToken|storeRefreshToken/);
});

test("Scout refreshes its HttpOnly BFF session before redirecting to login", () => {
  assert.match(apiClient, /\/auth\/refresh/);
  assert.match(apiClient, /if \(response\.status === 401/);
  assert.match(apiClient, /credentials:\s*"same-origin"/);
  assert.doesNotMatch(scoutLogin + scoutRegister, /refresh_token|access_token/);
});

test("Scout BFF stores auth tokens in scoped HttpOnly cookies, not browser storage", () => {
  assert.match(apiProxy, /httpOnly/);
  assert.match(apiProxy, /cookieOptions\(request,[^)]*true\)/);
  assert.match(apiProxy, /refresh_token/);
  assert.match(apiProxy, /csrf/);
  assert.match(apiProxy, /authorization.*Bearer/i);
  assert.match(apiProxy, /access_token/);
  assert.match(apiProxy, /response\.cookies\.set/);
  assert.doesNotMatch(apiProxy, /localStorage|sessionStorage/);
});

test("Pioneer login preserves the requested slot through redirect", () => {
  assert.match(scoutLogin, /get\("scope"\)/);
  assert.match(scoutLogin, /setAuthScope\(scope\)/);
  assert.match(scoutLogin, /`\/cabinet\/\$\{scope\}`/);
});

test("Scout Pioneer 01 has a dedicated login-free registration route", () => {
  assert.match(pioneerRegister, /PioneerRegisterForm slot="pioneer01"/);
  assert.match(pioneerRegisterForm, /\/customer\/pioneer01\/register/);
  assert.match(pioneerRegisterForm, /login:\s*login/);
  assert.match(pioneerRegisterForm, /window\.location\.assign\(appPath\(`/);
  assert.match(pioneerRegisterForm, /`\/cabinet\/\$\{slot\}`/);
  assert.doesNotMatch(pioneerRegister, /name=["']email|email:/i);
  assert.match(pioneerCabinet, /"pioneer01" \| "pioneer02" \| "pioneer03" \| "pioneer04"/);
});

test("Pioneer sees only requests and receives the delayed three-day terms", () => {
  assert.match(pioneerCabinet, /scope=\$\{encodeURIComponent\(slot\)\}/);
  assert.match(scoutCabinet, /overview\.role === "PIONEER" \? "Первый цикл сканирования ещё не завершён"/);
  assert.match(scoutCabinet, /3 дня начинают отсчитываться после окончания первого полного цикла/);
  assert.match(scoutCabinet, /12 500 ₽/);
  assert.match(scoutCabinet, /overview\.role === "CREATOR" && <ScoutSourceRegistryPanel/);
  assert.match(scoutCabinet, /overview\.role === "CREATOR" && \(overview\.new_prospects_with_signal/);
});

test("Scout workspace subtitle avoids repeating the generic workspace name", () => {
  assert.match(scoutCabinet, /function scoutWorkspaceSubtitle\(organization: string\)/);
  assert.match(scoutCabinet, /organizationName\.toLowerCase\(\) === "scout"/);
  assert.match(scoutCabinet, /return "Scout ищет подходящие заказы"/);
  assert.match(scoutCabinet, /scoutWorkspaceSubtitle\(overview\.organization\)/);
});

test("Pioneer does not see the Creator-only access-management entry", () => {
  assert.match(scoutCabinet, /overview\.role === "CREATOR" && \(\s*<button[\s\S]*?router\.push\("\/cabinet\/access"\)/);
});

test("Pioneer cabinets isolate authentication by slot", () => {
  assert.match(apiClient, /setAuthScope/);
  assert.match(apiClient, /scopedCookieName\(suffix/);
  assert.match(apiClient, /headers\.set\("x-auth-scope", authScope\)/);
  assert.match(pioneerCabinet, /window\.location\.replace\(\s*appPath\(`/);
  assert.match(scoutCabinet, /setAuthScope\(authScope\)/);
  assert.match(scoutCabinet, /\["pioneer01", "pioneer02", "pioneer03", "pioneer04"\]/);
  assert.match(pioneer02Cabinet, /Pioneer01CabinetPage[\s\S]*slot="pioneer02"/);
  assert.match(pioneer03Cabinet, /Pioneer01CabinetPage[\s\S]*slot="pioneer03"/);
  assert.match(pioneer04Cabinet, /Pioneer01CabinetPage[\s\S]*slot="pioneer04"/);
  assert.match(pioneerRegisterForm, /setAuthScope\(slot\)/);
  assert.match(apiClient, /scopedCookieName\(suffix/);
  assert.doesNotMatch(pioneerRegisterForm, /storeAuthToken|storeRefreshToken|localStorage|sessionStorage/);
});

test("Pioneer cabinet has a safe visual preview without account creation", () => {
  assert.match(pioneerCabinet, /process\.env\.NODE_ENV !== "production" && params\.get\("preview"\) === "1"/);
  assert.match(pioneerCabinet, /&preview=1/);
  assert.match(scoutCabinet, /process\.env\.NODE_ENV !== "production"/);
  assert.match(scoutCabinet, /demoOverview/);
  assert.match(scoutCabinet, /demoOpportunities/);
});

test("Creator has a separate access-management cabinet", () => {
  assert.match(creatorAccess, /customer\/access/);
  assert.match(creatorAccess, /reset-password/);
  assert.match(creatorAccess, /Пароли не хранятся в открытом\s+виде/);
  assert.match(sourceRegistryPanel, /cabinet\/access/);
});

test("Creator user area exposes complete cycle reports", () => {
  assert.match(creatorAccess, /strictApiFetch\("\/customer\/access"\)/);
  assert.match(creatorAccess, /user-reports/);
  assert.match(creatorAccess, /Отчёты по пользователям/);
  assert.match(creatorAccess, /Количество лидов/);
  assert.match(creatorAccess, /Источники/);
  assert.match(creatorAccess, /Связались/);
  assert.match(creatorAccess, /Посчитали интересным/);
  assert.match(creatorAccess, /READ_WITH_NEW_RECORDS/);
  assert.match(creatorAccess, /доступ есть, чтение не подтверждено/);
  assert.match(creatorAccess, /запросы покупателей/);
  assert.match(creatorAccess, /перспективные клиенты с сигналом/);
  assert.doesNotMatch(creatorAccess, /source\.status === "SUCCEEDED" \? `\$\{readCount/);
});

test("Scout labels buyer requests separately from prospect signals", () => {
  assert.match(scoutCabinet, /Активный спрос · запрос покупателя/);
  assert.match(scoutCabinet, /Перспективный клиент · сигнал, не заявка/);
  assert.match(scoutCabinet, /Отдельно: \{overview\.new_prospects_with_signal/);
});

test("Creator report panel keeps headings readable on its light surface", () => {
  assert.match(dashboardStyles, /customer-panel:not\(\.support-chat\) h2[\s\S]*color:\s*#202522/);
  assert.match(dashboardStyles, /customer-panel:not\(\.support-chat\) h3[\s\S]*color:\s*#284b38/);
  assert.match(dashboardStyles, /access-page \.customer-hero h1[\s\S]*color:\s*#202522/);
  assert.match(dashboardStyles, /access-page \.customer-panel[\s\S]*color:\s*#202522/);
  assert.match(creatorAccess, /<details className="creator-cycle-report"[^>]*\bopen>/);
});

test("Scout homepage keeps the full commercial narrative", () => {
  assert.ok((scoutHome.match(/<section/g) ?? []).length >= 7);
  assert.match(scoutHome, /Мы не создаём спрос рекламой/);
  assert.match(scoutHome, /Не больше лидов/);
  assert.match(scoutHome, /КАК ЭТО РАБОТАЕТ/);
  assert.match(scoutHome, /Монтаж системы вентиляции/);
  assert.match(scoutHome, /Первые три дня/);
  assert.match(scoutHome, /Первый результат/);
});
