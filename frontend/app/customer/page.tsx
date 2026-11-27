"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { setAuthScope, strictApiFetch } from "../api-client";
import { appPath } from "../paths";
import { SupportChat } from "./support-chat";
import { ScoutSourceRegistryPanel } from "./source-registry-panel";
import { TelegramReportingPanel } from "./telegram-reporting-panel";

type Campaign = {
  id: string;
  company: string;
  name: string;
  task: string;
  geography: string;
  minimum_value: number | null;
  understanding: {
    what_we_sell?: string[];
    who_we_seek?: string[];
    where?: string[];
  };
  approval_status?: string | null;
  is_pioneer_campaign?: boolean;
  requires_creator_approval?: boolean;
  status: string;
  campaign_launch_state?: string;
  access_until: string | null;
};
type Opportunity = {
  id: string;
  title: string;
  summary: string;
  need: string;
  location?: string;
  budget?: string;
  appeared_at: string;
  freshness: number;
  why_matches: string;
  status: string;
  track?: "ACTIVE_DEMAND" | "PROSPECT_SIGNAL" | string;
};
type NotificationItem = {
  id: string;
  campaign_id: string;
  kind: string;
  title: string;
  body: string;
  created_at: string;
  read: boolean;
};
type Overview = {
  organization: string;
  role: string;
  campaigns: Campaign[];
  new_opportunities: number;
  new_prospects_with_signal?: number;
  in_work: number;
  skipped: number;
  contacts: number;
};

const blank = {
  name: "",
  website: "",
  social_url: "",
  description: "",
  country: "Россия",
  region: "",
  demand: "",
  commercial_task: "",
  minimum_value: "",
};
const scoutOnboardingDraftKey = "scout-onboarding-draft";
const demoCampaign: Campaign = {
  id: "demo-scout",
  company: "ООО «Север»",
  name: "Коммерческий монтаж",
  task: "Находим коммерческие объекты на монтаж и обслуживание инженерных систем",
  geography: "Красноярск, Сибирь",
  minimum_value: 400000,
  understanding: {
    what_we_sell: ["монтаж инженерных систем"],
    who_we_seek: ["коммерческие объекты"],
    where: ["Красноярск"],
  },
  status: "ACTIVE",
  access_until: null,
};
const demoOverview: Overview = {
  organization: "ООО «Север»",
  role: "MEMBER",
  campaigns: [demoCampaign],
  new_opportunities: 3,
  new_prospects_with_signal: 0,
  in_work: 1,
  skipped: 8,
  contacts: 0,
};
const demoOpportunities: Opportunity[] = [
  {
    id: "demo-1",
    title: "Монтаж системы вентиляции",
    summary: "Коммерческий объект · исполнитель ещё не выбран",
    need: "Проектирование и монтаж",
    location: "Красноярск",
    budget: "2,4–3,1 млн ₽",
    appeared_at: "сегодня",
    freshness: 4,
    why_matches: "совпадает география и тип работ",
    status: "NEW",
  },
  {
    id: "demo-2",
    title: "Обслуживание инженерных систем",
    summary: "Производственное помещение · нужен подрядчик на сезон",
    need: "Регулярное обслуживание",
    location: "Сосновоборск",
    budget: "от 480 000 ₽",
    appeared_at: "вчера",
    freshness: 22,
    why_matches: "подходит минимальный бюджет",
    status: "NEW",
  },
  {
    id: "demo-3",
    title: "Автоматика для нового объекта",
    summary: "Строящийся объект · сроки согласуются",
    need: "Поставка и монтаж",
    location: "Красноярск",
    budget: "от 920 000 ₽",
    appeared_at: "вчера",
    freshness: 28,
    why_matches: "совпадает категория",
    status: "TAKEN",
  },
];
const demoNotifications: NotificationItem[] = [
  {
    id: "demo-notification-1",
    campaign_id: demoCampaign.id,
    kind: "IN_APP",
    title: "Новая возможность Scout",
    body: "Появился новый запрос, подходящий вашему профилю",
    created_at: "2026-09-18T09:00:00Z",
    read: false,
  },
  {
    id: "demo-notification-2",
    campaign_id: demoCampaign.id,
    kind: "IN_APP",
    title: "Цикл сканирования завершён",
    body: "Результаты цикла доступны в рабочей ленте",
    created_at: "2026-09-18T08:45:00Z",
    read: true,
  },
  {
    id: "demo-notification-3",
    campaign_id: demoCampaign.id,
    kind: "IN_APP",
    title: "Профиль поиска обновлён",
    body: "Scout применил сохранённые критерии кампании",
    created_at: "2026-09-18T08:30:00Z",
    read: true,
  },
];
const emptyCampaign: Campaign = {
  id: "onboarding",
  company: "",
  name: "",
  task: "",
  geography: "",
  minimum_value: null,
  understanding: {},
  status: "",
  access_until: null,
};
const emptyOverview: Overview = {
  organization: "Scout",
  role: "MEMBER",
  campaigns: [],
  new_opportunities: 0,
  new_prospects_with_signal: 0,
  in_work: 0,
  skipped: 0,
  contacts: 0,
};

type CabinetSection = "overview" | "notifications" | "campaigns" | "payment" | "settings";

function scoutWorkspaceSubtitle(organization: string): string {
  const organizationName = organization.trim();
  if (!organizationName || organizationName.toLowerCase() === "scout") {
    return "Scout ищет подходящие заказы";
  }
  return `Scout ищет подходящие заказы для ${organizationName.toLowerCase()}`;
}

function parseMinimumValue(raw: string): number | null {
  const normalized = raw.replace(/\s+/g, "").replace(",", "");
  if (!normalized) return null;
  const value = Number(normalized);
  return Number.isFinite(value) && value >= 0 ? value : null;
}

export default function CustomerPage({ loginPath = "/login", homePath = "/", initialSection = "overview" }: { loginPath?: string; homePath?: string; initialSection?: CabinetSection } = {}) {
  const router = useRouter();
  const [overview, setOverview] = useState<Overview>(emptyOverview);
  const [selected, setSelected] = useState<Campaign>(emptyCampaign);
  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [filter, setFilter] = useState("NEW");
  const [form, setForm] = useState(blank);
  const [message, setMessage] = useState(
    "Демо-режим: покажем рабочее пространство до подключения API",
  );
  const [loading, setLoading] = useState(true);
  const [demo, setDemo] = useState(true);
  const [draftReady, setDraftReady] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [launching, setLaunching] = useState(false);
  const [campaignAction, setCampaignAction] = useState(false);
  const [paymentAction, setPaymentAction] = useState(false);
  const [approvalAction, setApprovalAction] = useState(false);
  const [reviewCampaignId, setReviewCampaignId] = useState<string | null>(null);
  const [activeSection, setActiveSection] = useState<CabinetSection>(initialSection);
  const [editing, setEditing] = useState(false);
  const [editForm, setEditForm] = useState({
    name: "",
    task: "",
    geography: "",
    minimum_value: "",
  });

  useEffect(() => setActiveSection(initialSection), [initialSection]);

  function openCabinetSection(section: CabinetSection, targetId: string) {
    setActiveSection(section);
    router.push(section === "overview" ? "/cabinet" : `/cabinet/${section}`);
    window.requestAnimationFrame(() => {
      document.getElementById(targetId)?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    });
  }

  async function load() {
    try {
      const response = await Promise.race([
        strictApiFetch("/customer/overview"),
        new Promise<Response>((_, reject) =>
          window.setTimeout(() => reject(new Error("overview timeout")), 1800),
        ),
      ]);
      if (response.status === 401) {
        window.location.assign(appPath(loginPath));
        return;
      }
      if (!response.ok) throw new Error("overview unavailable");
      const data = (await response.json()) as Overview;
      const campaign =
        (data.role === "CREATOR"
          ? data.campaigns.find((item) => !item.is_pioneer_campaign)
          : data.campaigns[0]) ?? data.campaigns[0] ?? emptyCampaign;
      setOverview(data);
      setSelected(campaign);
      setDemo(false);
      setMessage("");
      if (campaign?.id) {
        const feed = await strictApiFetch(
          `/customer/campaigns/${campaign.id}/opportunities`,
        );
        if (feed.ok) {
          const payload = (await feed.json()) as {
            opportunities?: Opportunity[];
          };
          setOpportunities(payload.opportunities ?? []);
        }
      }
      const notificationResponse = await strictApiFetch("/customer/notifications");
      if (notificationResponse.ok) {
        const notificationPayload = (await notificationResponse.json()) as {
          notifications?: NotificationItem[];
        };
        setNotifications(notificationPayload.notifications ?? []);
      }
    } catch {
      setDemo(false);
      setOverview(emptyOverview);
      setSelected(emptyCampaign);
      setOpportunities([]);
      setNotifications([]);
      setMessage("Scout сейчас не может получить рабочие данные с сервера");
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    const requestedScope = new URLSearchParams(window.location.search).get("scope");
    const authScope = ["pioneer01", "pioneer02", "pioneer03", "pioneer04"].includes(requestedScope ?? "")
      ? requestedScope!
      : "base";
    setAuthScope(authScope);
    const savedDraft = window.localStorage.getItem(scoutOnboardingDraftKey);
    if (savedDraft) {
      try {
        setForm({ ...blank, ...JSON.parse(savedDraft) });
      } catch {
        window.localStorage.removeItem(scoutOnboardingDraftKey);
      }
    }
    setDraftReady(true);
    const preview =
      process.env.NODE_ENV !== "production" &&
      new URLSearchParams(window.location.search).get("preview") === "1";
    if (preview) {
      setOverview(demoOverview);
      setSelected(demoCampaign);
      setOpportunities(demoOpportunities);
      setNotifications(demoNotifications);
      setDemo(true);
      setLoading(false);
      return;
    }
    void load();
  }, []);
  useEffect(() => {
    if (!draftReady) return;
    const hasDraft = Object.entries(form).some(
      ([key, value]) =>
        key !== "country" && typeof value === "string" && value.trim(),
    );
    if (hasDraft)
      window.localStorage.setItem(
        scoutOnboardingDraftKey,
        JSON.stringify(form),
      );
    else window.localStorage.removeItem(scoutOnboardingDraftKey);
  }, [draftReady, form]);

  async function onboard(event: FormEvent) {
    event.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setMessage("Настраиваем профиль поиска…");
    try {
      const response = await strictApiFetch("/customer/onboarding", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          commercial_task: form.description,
          minimum_value: parseMinimumValue(form.minimum_value),
        }),
      });
      setMessage(
        response.ok
          ? "Профиль поиска сохранён — проверьте настройки"
          : "Не получилось сохранить профиль поиска",
      );
      if (response.ok) {
        setForm(blank);
        window.localStorage.removeItem(scoutOnboardingDraftKey);
        await load();
      }
    } catch {
      setMessage("Не удалось связаться с кабинетом — проверьте подключение");
    } finally {
      setSubmitting(false);
    }
  }
  async function launchCampaign() {
    if (!selected.id || selected.id === "onboarding" || launching) return;
    setLaunching(true);
    setMessage("Запускаем кампанию…");
    try {
      const response = await strictApiFetch(
        `/customer/campaigns/${selected.id}/launch`,
        { method: "POST" },
      );
      const payload = (await response.json()) as Campaign & { detail?: string };
      if (!response.ok) {
        setMessage(payload.detail ?? "Не удалось запустить кампанию");
        return;
      }
      setSelected(payload);
      setOverview((current) => ({
        ...current,
        campaigns: current.campaigns.map((item) =>
          item.id === payload.id ? payload : item,
        ),
      }));
      setMessage("Кампания запущена. Scout начнёт первый цикл по расписанию");
    } catch {
      setMessage("Не удалось связаться с сервером запуска");
    } finally {
      setLaunching(false);
    }
  }

  async function changeCampaignStatus(status: "PAUSED" | "CLOSED") {
    if (!selected.id || selected.id === "onboarding" || campaignAction) return;
    setCampaignAction(true);
    setMessage(
      status === "PAUSED"
        ? "Приостанавливаем кампанию…"
        : "Закрываем кампанию…",
    );
    try {
      const endpoint = status === "PAUSED" ? "pause" : "close";
      const response = await strictApiFetch(
        `/customer/campaigns/${selected.id}/${endpoint}`,
        { method: "POST" },
      );
      const payload = (await response.json()) as Campaign & { detail?: string };
      if (!response.ok)
        throw new Error(payload.detail ?? "Операция не выполнена");
      setSelected(payload);
      setOverview((current) => ({
        ...current,
        campaigns: current.campaigns.map((item) =>
          item.id === payload.id ? payload : item,
        ),
      }));
      setMessage(
        status === "PAUSED"
          ? "Кампания приостановлена. Радар выключен, время продолжает отсчитываться"
          : "Кампания закрыта",
      );
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Не удалось изменить состояние кампании",
      );
    } finally {
      setCampaignAction(false);
    }
  }

  async function decidePioneerCampaign(campaignId: string, approved: boolean) {
    if (approvalAction) return;
    setApprovalAction(true);
    try {
      const response = await strictApiFetch(
        `/customer/campaigns/${campaignId}/approval`,
        { method: "POST", body: JSON.stringify({ approved }) },
      );
      const payload = (await response.json()) as Campaign & { detail?: string };
      if (!response.ok)
        throw new Error(payload.detail ?? "Не удалось обработать кампанию");
      setOverview((current) => ({
        ...current,
        campaigns: current.campaigns.map((item) =>
          item.id === payload.id ? payload : item,
        ),
      }));
      setMessage(approved ? "Кампания Дарьи подтверждена и запущена" : "Кампания отклонена");
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Не удалось обработать кампанию",
      );
    } finally {
      setApprovalAction(false);
    }
  }

  function startEditing() {
    if (!selected.id || selected.id === "onboarding") return;
    setEditForm({
      name: selected.name,
      task: selected.task,
      geography: selected.geography,
      minimum_value:
        selected.minimum_value == null ? "" : String(selected.minimum_value),
    });
    setEditing(true);
  }

  async function saveEdit(event: FormEvent) {
    event.preventDefault();
    if (!selected.id || selected.id === "onboarding" || campaignAction) return;
    setCampaignAction(true);
    try {
      const response = await strictApiFetch(
        `/customer/campaigns/${selected.id}`,
        {
          method: "PATCH",
          body: JSON.stringify({
            name: editForm.name,
            commercial_task: editForm.task,
            geography: editForm.geography,
            minimum_value: Number(editForm.minimum_value),
          }),
        },
      );
      const payload = (await response.json()) as Campaign & { detail?: string };
      if (!response.ok)
        throw new Error(payload.detail ?? "Не удалось сохранить изменения");
      setSelected(payload);
      setOverview((current) => ({
        ...current,
        campaigns: current.campaigns.map((item) =>
          item.id === payload.id ? payload : item,
        ),
      }));
      setEditing(false);
      setMessage("Кампания изменена");
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Не удалось сохранить изменения",
      );
    } finally {
      setCampaignAction(false);
    }
  }
  async function createPayment(planCode: string) {
    if (!selected.id || selected.id === "onboarding" || paymentAction) return;
    setPaymentAction(true);
    setMessage("Создаём платёжное поручение…");
    try {
      const response = await strictApiFetch(`/customer/campaigns/${selected.id}/payments`, {
        method: "POST",
        body: JSON.stringify({ plan_code: planCode }),
      });
      const payload = (await response.json()) as { payment_id?: string; amount?: number; plan?: string; detail?: string };
      if (!response.ok) {
        setMessage(payload.detail ?? "Не удалось создать платёж");
        return;
      }
      setMessage(`Платёж создан: ${payload.plan ?? planCode}, ${Number(payload.amount ?? 0).toLocaleString("ru-RU")} ₽. Номер ${payload.payment_id ?? "—"}`);
      await load();
    } catch {
      setMessage("Не удалось связаться с сервисом оплаты");
    } finally {
      setPaymentAction(false);
    }
  }
  async function feedback(id: string, action: "TAKE" | "SKIP") {
    setOpportunities((rows) =>
      rows.map((row) =>
        row.id === id
          ? { ...row, status: action === "TAKE" ? "TAKEN" : "SKIPPED" }
          : row,
      ),
    );
    setMessage(
      action === "TAKE"
        ? "Возможность добавлена в работу"
        : "Возможность скрыта из новых",
    );
    if (!demo)
      await strictApiFetch(`/customer/opportunities/${id}/feedback`, {
        method: "POST",
        body: JSON.stringify({ action }),
      });
  }

  function selectMetric(nextFilter: string) {
    setFilter(nextFilter);
    window.requestAnimationFrame(() =>
      document
        .querySelector(".scout-feed")
        ?.scrollIntoView({ behavior: "smooth", block: "start" }),
    );
  }

  const visibleOpportunities = useMemo(
    () =>
      opportunities.filter(
        (item) =>
          filter === "ALL" ||
          (filter === "NEW" && item.status === "NEW") ||
          (filter === "TAKEN" && item.status === "TAKEN") ||
          (filter === "SKIPPED" && item.status === "SKIPPED") ||
          (filter === "CONTACT" && item.status === "CONTACT"),
      ),
    [filter, opportunities],
  );
  const pendingPioneerCampaigns = useMemo(
    () =>
      overview.campaigns.filter(
        (item) =>
          overview.role === "CREATOR" &&
          item.requires_creator_approval &&
          item.approval_status === "PENDING",
      ),
    [overview.campaigns, overview.role],
  );
  if (!loading && selected.id === "onboarding")
    return (
      <OnboardingWorkspace
        form={form}
        setForm={setForm}
        onSubmit={onboard}
        message={message}
        submitting={submitting}
      />
    );
  if (!loading && (!overview.organization || !selected.id))
    return (
      <main className="customer-app cabinet-shell">
        <div className="cabinet-wrap">
          <div className="cabinet-page-heading">
            <div>
              <p className="cabinet-kicker">SCOUT / WORKSPACE</p>
              <h1>
                Рабочие данные
                <br />
                не загружены
              </h1>
              <p>
                {message ||
                  "В вашем аккаунте пока нет подключённого Scout-профиля"}
              </p>
            </div>
          </div>
          <a className="cabinet-primary-action" href={appPath(loginPath)}>
            Повторить вход
          </a>
        </div>
      </main>
    );
  if (loading)
    return (
      <main className="customer-app cabinet-shell">
        <div className="customer-loading">Открываем рабочее пространство…</div>
      </main>
    );

  return (
    <main className="customer-app cabinet-shell">
      <aside className="cabinet-sidebar" aria-label="Навигация кабинета">
        <a href={appPath(homePath)} className="cabinet-brand">
          <Image
            className="scout-brand-logo"
            src={appPath("/brand/scout-master-1254.png")}
            alt="Scout"
            width={1254}
            height={1254}
            unoptimized
            sizes="44px"
            quality={100}
          />
          <span>
            <strong>SCOUT</strong>
            <small>РАБОЧЕЕ ПРОСТРАНСТВО</small>
          </span>
        </a>
        <div className="cabinet-product-label">РАБОЧЕЕ ПРОСТРАНСТВО</div>
        <div className="cabinet-product-switcher">
          <button
            className="active"
            type="button"
            onClick={() => {
              openCabinetSection("overview", "cabinet-overview");
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
          >
            <Image
              className="cabinet-product-logo"
              src={appPath("/brand/scout-master-1254.png")}
              alt=""
              width={1254}
              height={1254}
              unoptimized
              sizes="30px"
              quality={100}
            />
            <span>
              <strong>Scout</strong>
              <small>Поиск возможностей</small>
            </span>
          </button>
        </div>
        <div className="cabinet-nav-label">КАБИНЕТ</div>
        <nav className="cabinet-nav">
          <button
            className={activeSection === "overview" ? "active" : ""}
            type="button"
            onClick={() => {
              setActiveSection("overview");
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
          >
            <span>01</span>Обзор
          </button>
          <button
            type="button"
            className={activeSection === "notifications" ? "active" : ""}
            onClick={() => openCabinetSection("notifications", "notifications-panel")}
          >
            <span>02</span>Уведомления {notifications.filter((item) => !item.read).length > 0 && <b>{notifications.filter((item) => !item.read).length}</b>}
          </button>
          <button
            type="button"
            className={activeSection === "campaigns" ? "active" : ""}
            onClick={() => openCabinetSection("campaigns", "campaigns-panel")}
          >
            <span>03</span>Кампания
          </button>
          {overview.role === "CREATOR" && (
            <button
              type="button"
              onClick={() => router.push("/cabinet/access")}
            >
              <span>04</span>Пользователи
            </button>
          )}
          <button
            type="button"
            className={activeSection === "payment" ? "active" : ""}
            onClick={() =>
              openCabinetSection("payment", "payment-panel")
            }
          >
            <span>05</span>Оплата
          </button>
          <button
            type="button"
            className={activeSection === "settings" ? "active" : ""}
            onClick={() => openCabinetSection("settings", "settings-panel")}
          >
            <span>06</span>Настройки
          </button>
        </nav>
        <div className="cabinet-sidebar-foot">
          <span className="cabinet-live-dot" />
          <div>
            <strong>Scout active</strong>
            <small>синхронизация включена</small>
          </div>
        </div>
      </aside>
      <div className="cabinet-main">
        <header className="cabinet-topbar">
          <div className="cabinet-top-actions">
            <span className="cabinet-org">{overview.organization}</span>
          </div>
        </header>
        <div className={`cabinet-wrap cabinet-section-page cabinet-section-${activeSection}`}>
          <div className="cabinet-page-heading">
            <div>
              <p className="cabinet-kicker">SCOUT / РАБОЧИЙ ЭКРАН</p>
              <h1>{{ overview: "Новые возможности", notifications: "Уведомления", campaigns: "Кампания", payment: "Оплата", settings: "Настройки" }[activeSection]}</h1>
              <p>
                {activeSection !== "overview" ? "Раздел рабочего пространства Scout" : selected.status === "DRAFT"
                  ? "Профиль кампании сохранён. Запустите кампанию, чтобы начать поиск."
                  : scoutWorkspaceSubtitle(overview.organization)}
              </p>
            </div>
            <div className="cabinet-heading-actions">
              <div className="cabinet-heading-status">
                <span className="cabinet-live-dot" />{" "}
                {selected.status === "DRAFT" ? (
                  <>
                    DRAFT
                    <br />
                    <small>НЕ ЗАПУЩЕНА</small>
                  </>
                ) : selected.status === "PAUSED" ? (
                  <>
                    PAUSED
                    <br />
                    <small>РАДАР ВЫКЛЮЧЕН</small>
                  </>
                ) : selected.status === "CLOSED" ? (
                  <>
                    CLOSED
                    <br />
                    <small>КАМПАНИЯ ЗАКРЫТА</small>
                  </>
                ) : overview.role === "CREATOR" ? (
                  <>
                    CREATOR
                    <br />
                    <small>ПОСТОЯННЫЙ ДОСТУП</small>
                  </>
                ) : (
                  <>
                    ACTIVE
                    <br />
                    <small>РАБОТАЕТ</small>
                  </>
                )}
              </div>
            </div>
          </div>
          {message && (
            <div
              className={`cabinet-message ${demo ? "is-demo" : ""}`}
              role="status"
            >
              {message}
            </div>
          )}
          {activeSection === "notifications" && (
            <section className="cabinet-panel cabinet-nav-panel" id="notifications-panel">
              <div className="cabinet-panel-head">
                <div>
                  <p className="cabinet-kicker">УВЕДОМЛЕНИЯ</p>
                  <h2>Новые события Scout</h2>
                </div>
                <span className="cabinet-count">{notifications.filter((item) => !item.read).length}</span>
              </div>
              {notifications.length ? notifications.map((item) => (
                <div className="cabinet-nav-event" key={item.id}>
                  <strong>{item.title}</strong>
                  <span>{item.body}</span>
                  <small>{new Date(item.created_at).toLocaleString("ru-RU")}</small>
                </div>
              )) : (
                <div className="cabinet-empty">
                  <strong>Новых уведомлений нет</strong>
                  <span>Здесь появятся результаты и события ваших кампаний</span>
                </div>
              )}
            </section>
          )}
          {activeSection === "payment" && (
            <section className="cabinet-panel cabinet-nav-panel" id="payment-panel">
              <p className="cabinet-kicker">ОПЛАТА</p>
              <h2>Статус доступа кампании</h2>
              <p className="cabinet-nav-panel-copy">
                {overview.role === "CREATOR" ? "Для Создателя доступ постоянный, оплата не требуется" : selected.access_until ? `Доступ активен до ${new Date(selected.access_until).toLocaleDateString("ru-RU")}` : "Доступ ещё не оплачен"}
              </p>
              {overview.role === "CLIENT" && (
                <div className="cabinet-payment-actions">
                  <button className="cabinet-secondary-action" type="button" disabled={paymentAction} onClick={() => void createPayment("CLIENT_SETUP")}>Настройка и 14 дней · 25 000 ₽</button>
                  <button className="cabinet-primary-action" type="button" disabled={paymentAction} onClick={() => void createPayment("CLIENT_MONTHLY")}>Месяц работы · 40 000 ₽</button>
                </div>
              )}
            </section>
          )}
          {activeSection === "settings" && (
            <section className="cabinet-panel cabinet-nav-panel" id="settings-panel">
              <p className="cabinet-kicker">НАСТРОЙКИ</p>
              <h2>{selected.name || selected.company || "Профиль поиска"}</h2>
              <p className="cabinet-nav-panel-copy">
                {selected.task || "Кампания ещё не заполнена"}
              </p>
              <button className="cabinet-secondary-action" type="button" onClick={startEditing}>Редактировать профиль</button>
            </section>
          )}
          {pendingPioneerCampaigns.length > 0 && (
            <section className="cabinet-panel creator-approval-panel">
              <div className="cabinet-panel-head">
                <div>
                  <p className="cabinet-kicker">КАМПАНИИ НА ПРОВЕРКЕ</p>
                  <h2>Запросы на кампании</h2>
                </div>
                <span className="cabinet-count">{pendingPioneerCampaigns.length}</span>
              </div>
              {pendingPioneerCampaigns.map((campaign) => (
                <article className="creator-approval-row" key={campaign.id}>
                  <div>
                    <strong>{campaign.company}</strong>
                    <p>{campaign.task}</p>
                    <small>{campaign.geography} · {campaign.minimum_value != null ? `от ${campaign.minimum_value.toLocaleString("ru-RU")} ₽` : "бюджет не указан"}</small>
                    <button className="creator-approval-preview" type="button" onClick={() => setReviewCampaignId((current) => current === campaign.id ? null : campaign.id)}>
                      {reviewCampaignId === campaign.id ? "Скрыть кампанию" : "Открыть кампанию"}
                    </button>
                    {reviewCampaignId === campaign.id && (
                      <div className="creator-approval-details">
                        <strong>Полное описание кампании</strong>
                        <p>{campaign.task}</p>
                        <dl>
                          <div><dt>География</dt><dd>{campaign.geography || "Не указана"}</dd></div>
                          <div><dt>Минимальный бюджет</dt><dd>{campaign.minimum_value != null ? `от ${campaign.minimum_value.toLocaleString("ru-RU")} ₽` : "Не указан"}</dd></div>
                          <div><dt>Что ищет Scout</dt><dd>{campaign.understanding.who_we_seek?.join(", ") || "По заданному описанию"}</dd></div>
                        </dl>
                      </div>
                    )}
                  </div>
                  <div className="creator-approval-actions">
                    <button className="cabinet-primary-action" type="button" disabled={approvalAction} onClick={() => void decidePioneerCampaign(campaign.id, true)}>Да, запустить</button>
                    <button className="cabinet-secondary-action" type="button" disabled={approvalAction} onClick={() => void decidePioneerCampaign(campaign.id, false)}>Нет, отклонить</button>
                  </div>
                </article>
              ))}
            </section>
          )}
          {editing && (
            <form className="cabinet-panel" id="campaign-edit-panel" onSubmit={saveEdit}>
              <p className="cabinet-kicker">РЕДАКТИРОВАНИЕ КАМПАНИИ</p>
              <label>
                Название
                <input
                  value={editForm.name}
                  onChange={(event) =>
                    setEditForm({ ...editForm, name: event.target.value })
                  }
                  required
                />
              </label>
              <label>
                Что должен находить Scout
                <textarea
                  value={editForm.task}
                  onChange={(event) =>
                    setEditForm({ ...editForm, task: event.target.value })
                  }
                  required
                />
              </label>
              <label>
                География
                <input
                  value={editForm.geography}
                  onChange={(event) =>
                    setEditForm({ ...editForm, geography: event.target.value })
                  }
                  required
                />
              </label>
              <label>
                Минимальный бюджет
                <input
                  inputMode="decimal"
                  value={editForm.minimum_value}
                  onChange={(event) =>
                    setEditForm({
                      ...editForm,
                      minimum_value: event.target.value,
                    })
                  }
                  required
                />
              </label>
              <div className="scout-campaign-actions">
                <button
                  className="cabinet-primary-action"
                  type="submit"
                  disabled={campaignAction}
                >
                  Сохранить изменения
                </button>
                <button
                  className="cabinet-secondary-action"
                  type="button"
                  onClick={() => setEditing(false)}
                >
                  Отмена
                </button>
              </div>
            </form>
          )}
          {selected.status === "DRAFT" ? (
            <section className="scout-status-row scout-status-row-draft">
              <div>
                <span className="cabinet-kicker">SCOUT SEARCHING</span>
                <strong>Кампания не запущена</strong>
                <small>
                  Профиль сохранён. После запуска Scout начнёт первый цикл по
                  расписанию
                </small>
              </div>
              <div className="scout-progress">
                <span>
                  <b>—</b> ожидание запуска
                </span>
                <i>
                  <em />
                </i>
              </div>
            </section>
          ) : selected.status === "PAUSED" ? (
            <section className="scout-status-row scout-status-row-draft">
              <div>
                <span className="cabinet-kicker">SCOUT SEARCHING</span>
                <strong>Радар приостановлен</strong>
                <small>
                  Радар выключен. Время кампании и отсчёт после первого цикла
                  продолжаются
                </small>
              </div>
              <div className="scout-progress">
                <span>
                  <b>Ⅱ</b> ожидание запуска
                </span>
                <i>
                  <em />
                </i>
              </div>
            </section>
          ) : overview.role === "CREATOR" ? (
            <section className="scout-status-row">
              <div>
                <span className="cabinet-kicker">SCOUT SEARCHING</span>
                <strong>Поиск активен</strong>
                <small>
                  постоянный доступ без тестового периода · только подходящие
                  возможности
                </small>
              </div>
              <div className="scout-progress">
                <span>
                  <b>∞</b> доступ создателя
                </span>
                <i>
                  <em />
                </i>
              </div>
            </section>
          ) : (
            <section className="scout-status-row">
              <div>
                <span className="cabinet-kicker">{overview.role === "PIONEER" ? "КАБИНЕТ ПИОНЕРА" : "SCOUT SEARCHING"}</span>
                <strong>{overview.role === "PIONEER" ? "Первый цикл сканирования ещё не завершён" : "Поиск активен"}</strong>
                <small>
                  {overview.role === "PIONEER"
                    ? "3 дня начинают отсчитываться после окончания первого полного цикла. Затем — 12 500 ₽ за настройку и 14 дней работы."
                    : "первые 3 дня работы Scout бесплатны · только подходящие возможности"}
                </small>
              </div>
              <div className="scout-progress">
                <span>
                  <b>3</b> дня после первого цикла
                </span>
                <i>
                  <em />
                </i>
              </div>
            </section>
          )}
          {(selected.status === "DRAFT" || selected.status === "PAUSED" || selected.campaign_launch_state === "PREPARATION") && (
            <div className="scout-campaign-actions">
              <button
                className="cabinet-primary-action scout-launch-button"
                type="button"
                onClick={() => void launchCampaign()}
                disabled={launching || campaignAction}
              >
                {launching ? "Запускаем…" : "Запустить кампанию"}
              </button>
            </div>
          )}
          <div className="scout-campaign-actions">
            <button
              className="cabinet-secondary-action"
              type="button"
              onClick={startEditing}
              disabled={campaignAction || selected.status === "CLOSED"}
            >
              Редактировать кампанию
            </button>
            <button
              className="cabinet-secondary-action"
              type="button"
              onClick={() => void changeCampaignStatus("PAUSED")}
              disabled={campaignAction || selected.status !== "ACTIVE"}
            >
              Приостановить кампанию
            </button>
            <button
              className="cabinet-primary-action"
              type="button"
              onClick={() => void changeCampaignStatus("CLOSED")}
              disabled={campaignAction || selected.status === "CLOSED"}
            >
              Закрыть кампанию
            </button>
          </div>
          <section className="scout-metrics">
            <Metric
              filter="NEW"
              label="Новые сегодня"
              value={overview.new_opportunities}
              accent
              onSelect={selectMetric}
            />
            <Metric
              filter="TAKEN"
              label="Подходят"
              value={overview.in_work}
              onSelect={selectMetric}
            />
            <Metric
              filter="SKIPPED"
              label="Отфильтровано"
              value={overview.skipped}
              onSelect={selectMetric}
            />
            <Metric
              filter="CONTACT"
              label="Контакты"
              value={overview.contacts}
              onSelect={selectMetric}
            />
          </section>
          {overview.role === "CREATOR" && (overview.new_prospects_with_signal ?? 0) > 0 && <p className="scout-track-note"><strong>Отдельно: {overview.new_prospects_with_signal} перспективных сигналов.</strong> Это не подтверждённые запросы покупателей; проверьте компанию и сигнал перед контактом.</p>}
          <div className="scout-layout" id="campaigns-panel">
            <section className="cabinet-panel scout-feed">
              <div className="cabinet-panel-head">
                <div>
                  <p className="cabinet-kicker">РАБОЧАЯ ЛЕНТА</p>
                  <h2>Новые возможности</h2>
                </div>
                <span className="cabinet-count">
                  {visibleOpportunities.length} / {opportunities.length}
                </span>
              </div>
              <div className="scout-filters">
                {[
                  ["NEW", "Новые"],
                  ["TAKEN", "Подходят"],
                  ["CONTACT", "На проверке"],
                  ["SKIPPED", "Архив"],
                  ["ALL", "Все"],
                ].map(([value, label]) => (
                  <button
                    className={filter === value ? "active" : ""}
                    type="button"
                    key={value}
                    onClick={() => setFilter(value)}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {visibleOpportunities.length ? (
                <div className="scout-opportunities">
                  {visibleOpportunities.map((opportunity) => (
                    <OpportunityCard
                      key={opportunity.id}
                      opportunity={opportunity}
                      onFeedback={feedback}
                    />
                  ))}
                </div>
              ) : (
                <div className="cabinet-empty">
                  <strong>В этой вкладке пока пусто</strong>
                  <span>
                    Scout продолжает искать и обновит ленту автоматически
                  </span>
                </div>
              )}
            </section>
            <aside className="scout-rail">
              <section className="cabinet-panel scout-profile">
                <div className="cabinet-panel-head">
                  <div>
                    <p className="cabinet-kicker">ПРОФИЛЬ ПОИСКА</p>
                    <h2>{selected.company}</h2>
                  </div>
                  <button
                    type="button"
                    className="cabinet-quiet-action"
                    onClick={() =>
                      setMessage(
                        "Профиль поиска можно изменить через поддержку",
                      )
                    }
                  >
                    Изменить
                  </button>
                </div>
                <p>{selected.task}</p>
                <dl>
                  <div>
                    <dt>ГЕОГРАФИЯ</dt>
                    <dd>{selected.geography || "Красноярск"}</dd>
                  </div>
                  <div>
                    <dt>КАТЕГОРИИ</dt>
                    <dd>
                      {selected.understanding.what_we_sell?.join(", ") ||
                        "инженерные работы"}
                    </dd>
                  </div>
                  <div>
                    <dt>МИНИМАЛЬНЫЙ БЮДЖЕТ</dt>
                    <dd>
                      {selected.minimum_value != null
                        ? `от ${selected.minimum_value.toLocaleString("ru-RU")} ₽`
                        : "Не указан"}
                    </dd>
                  </div>
                </dl>
              </section>
              <section className="cabinet-panel scout-activity">
                <div className="cabinet-panel-head">
                  <div>
                    <p className="cabinet-kicker">ПОСЛЕДНИЕ СОБЫТИЯ</p>
                    <h2>Активность Scout</h2>
                  </div>
                </div>
                {[
                  "Новая возможность подходит профилю",
                  "Контакт передан в кабинет",
                  "Фильтр географии применён",
                  "Профиль поиска обновлён",
                ].map((item, index) => (
                  <div className="scout-activity-row" key={item}>
                    <span className={index === 0 ? "is-live" : ""} />{" "}
                    <div>
                      <strong>{item}</strong>
                      <small>
                        {index === 0 ? "сейчас" : `${index + 1} ч. назад`}
                      </small>
                    </div>
                  </div>
                ))}
              </section>
            </aside>
          </div>
          <section className="cabinet-panel scout-onboarding" id="new-campaign">
            <div>
              <p className="cabinet-kicker">НАСТРОИТЬ ЕЩЁ ОДИН ПОИСК</p>
              <h2>Расскажите, что искать</h2>
              <p>
                Обычными словами — Scout уточнит детали и начнёт фильтровать
                возможности под ваш бизнес
              </p>
            </div>
            <form onSubmit={onboard} className="scout-form">
              {[
                ["name", "Имя и фамилия"],
                [
                  "region",
                  "География поиска",
                  "Например: онлайн — Красноярск, офлайн — весь мир; возможен выезд; все русскоязычные ресурсы",
                ],
                [
                  "demand",
                  "Сфера деятельности",
                  "Например: IT, строительство, маркетинг",
                ],
                [
                  "minimum_value",
                  "Минимальный бюджет запроса",
                  "Например: 100000 ₽",
                ],
              ].map(([key, label, placeholder]) => (
                <label key={key}>
                  {label}
                  <input
                    type={key === "minimum_value" ? "number" : "text"}
                    min={key === "minimum_value" ? "0" : undefined}
                    step={key === "minimum_value" ? "1" : undefined}
                    value={form[key as keyof typeof form]}
                    onChange={(event) =>
                      setForm({ ...form, [key]: event.target.value })
                    }
                    placeholder={placeholder}
                    required={
                      key === "name" ||
                      key === "demand" ||
                      key === "minimum_value"
                    }
                  />
                </label>
              ))}
              <label className="scout-form-wide">
                Описание кампании
                <textarea
                  value={form.description}
                  onChange={(event) =>
                    setForm({ ...form, description: event.target.value })
                  }
                  placeholder="Опишите, какие заказы или клиенты должен находить Scout"
                  required
                />
              </label>
              <button
                className="cabinet-primary-action"
                type="submit"
                disabled={submitting}
              >
                {submitting ? "Сохраняем…" : "Создать кампанию"}
              </button>
            </form>
          </section>
          {overview.role === "CREATOR" && <TelegramReportingPanel />}
          {overview.role === "CREATOR" && <ScoutSourceRegistryPanel campaignId={selected.id} />}
          <SupportChat campaignId={selected.id} />
        </div>
      </div>
      <nav className="cabinet-mobile-nav" aria-label="Мобильная навигация">
        <button
          className="active"
          type="button"
          onClick={() => {
            setActiveSection("overview");
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
        >
          ⌂<span>Обзор</span>
        </button>
        <button type="button" onClick={() => setMessage("Scout активен")}>
          S<span>Scout</span>
        </button>
        <button
          type="button"
          onClick={() => openCabinetSection("notifications", "notifications-panel")}
        >
          ◌<span>События</span>
        </button>
      </nav>
    </main>
  );
}

function Metric({
  label,
  value,
  filter,
  accent,
  onSelect,
}: {
  label: string;
  value: number | string;
  filter: string;
  accent?: boolean;
  onSelect: (filter: string) => void;
}) {
  return (
    <button
      className={`scout-metric ${accent ? "accent" : ""}`}
      type="button"
      data-filter={filter}
      onClick={() => onSelect(filter)}
    >
      <small>{label}</small>
      <strong>{value}</strong>
    </button>
  );
}
function OnboardingWorkspace({
  form,
  setForm,
  onSubmit,
  message,
  submitting,
}: {
  form: typeof blank;
  setForm: (value: typeof blank) => void;
  onSubmit: (event: FormEvent) => void;
  message: string;
  submitting: boolean;
}) {
  return (
    <main className="customer-app cabinet-shell">
      <div className="cabinet-wrap">
        <div className="cabinet-page-heading">
          <div>
            <p className="cabinet-kicker">SCOUT / WORKSPACE</p>
            <h1>
              Настройте профиль
              <br />
              <em>Scout</em>
            </h1>
            <p>
              Регистрация сохранена. Ответьте на несколько вопросов — и Scout
              начнёт искать подходящие возможности
            </p>
          </div>
          <div className="cabinet-heading-status">
            <span className="cabinet-live-dot" /> ACCOUNT SAVED
            <br />
            <small>ПЕРВЫЙ ШАГ</small>
          </div>
        </div>
        {message && (
          <div className="cabinet-message" role="status">
            {message}
          </div>
        )}
        <section className="cabinet-panel scout-onboarding" id="new-campaign">
          <div>
            <p className="cabinet-kicker">ПЕРВЫЙ ПРОФИЛЬ ПОИСКА</p>
            <h2>Расскажите, что искать</h2>
            <p>
              После сохранения профиль останется в кабинете, а Scout уточнит и
              применит критерии поиска
            </p>
          </div>
          <form onSubmit={onSubmit} className="scout-form">
            {[
              ["name", "Имя и фамилия"],
              [
                "region",
                "География поиска",
                "Например: онлайн — Красноярск, офлайн — весь мир; возможен выезд; все русскоязычные ресурсы",
              ],
              [
                "demand",
                "Сфера деятельности",
                "Например: IT, строительство, маркетинг",
              ],
              [
                "minimum_value",
                "Минимальный бюджет запроса",
                "Например: 100000 ₽",
              ],
            ].map(([key, label, placeholder]) => (
              <label key={key}>
                {label}
                <input
                  type={key === "minimum_value" ? "number" : "text"}
                  min={key === "minimum_value" ? "0" : undefined}
                  step={key === "minimum_value" ? "1" : undefined}
                  value={form[key as keyof typeof form]}
                  onChange={(event) =>
                    setForm({ ...form, [key]: event.target.value })
                  }
                  placeholder={placeholder}
                  required={
                    key === "name" ||
                    key === "demand" ||
                    key === "minimum_value"
                  }
                />
              </label>
            ))}
            <label className="scout-form-wide">
              Описание кампании
              <textarea
                value={form.description}
                onChange={(event) =>
                  setForm({ ...form, description: event.target.value })
                }
                placeholder="Опишите, какие заказы или клиенты должен находить Scout"
                required
              />
            </label>
            <button
              className="cabinet-primary-action"
              type="submit"
              disabled={submitting}
            >
              {submitting ? "Сохраняем…" : "Создать кампанию"}
            </button>
          </form>
        </section>
      </div>
    </main>
  );
}
function OpportunityCard({
  opportunity,
  onFeedback,
}: {
  opportunity: Opportunity;
  onFeedback: (id: string, action: "TAKE" | "SKIP") => void;
}) {
  const fresh =
    opportunity.freshness < 24
      ? "Свежая возможность"
      : `${opportunity.freshness} ч. назад`;
  return (
    <article
      className={`scout-opportunity ${opportunity.status !== "NEW" ? "acted" : ""}`}
    >
      <div className="scout-opportunity-top">
        <span className="fresh">{fresh}</span>
        <span>{opportunity.location ?? "Удалённо"}</span>
      </div>
      <p className={`scout-track-badge ${opportunity.track === "PROSPECT_SIGNAL" ? "is-prospect" : "is-demand"}`}>
        {opportunity.track === "PROSPECT_SIGNAL" ? "Перспективный клиент · сигнал, не заявка" : "Активный спрос · запрос покупателя"}
      </p>
      <h3>{opportunity.title}</h3>
      <p>{opportunity.summary}</p>
      <div className="scout-need">
        <small>ЧТО НУЖНО</small>
        <strong>{opportunity.need}</strong>
      </div>
      <div className="scout-opportunity-meta">
        <span>
          <small>БЮДЖЕТ</small>
          <b>{opportunity.budget ?? "Уточняется"}</b>
        </span>
        <span>
          <small>ПОЧЕМУ ПОДХОДИТ</small>
          <b>{opportunity.why_matches}</b>
        </span>
      </div>
      {opportunity.status === "NEW" ? (
        <div className="scout-opportunity-actions">
          <button
            className="cabinet-primary-action"
            type="button"
            onClick={() => onFeedback(opportunity.id, "TAKE")}
          >
            В работу
          </button>
          <button
            className="cabinet-secondary-action"
            type="button"
            onClick={() => onFeedback(opportunity.id, "SKIP")}
          >
            Не подходит
          </button>
        </div>
      ) : (
        <span className="scout-acted">
          {opportunity.status === "TAKEN" ? "В РАБОТЕ" : "В АРХИВЕ"}
        </span>
      )}
    </article>
  );
}
