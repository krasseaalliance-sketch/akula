"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { strictApiFetch } from "./api-client";
import { ConstructiveIntegrationsFlow, integrationCapabilities, type MaxStatusData, type RawArchiveSyncResult, type TelegramAccountData, type TelegramDialogData, type TelegramStatusData } from "./constructive-integrations-flow";

type IntegrationsProps = {
  organizationId: string;
  role: string;
  userId: string;
  onObjectsChanged?: () => void;
};

type TelegramCandidate = { id: string; entity_type: string; name: string; source_chat_id: string; sample_message_id: string };
type AuthAttempt = { attempt_id: string; status: string; expires_at: string };

const MASTER_INTERVIEW_OPENING = `Здравствуйте! Хочу обсудить, как вам удобнее работать и какие правила важно зафиксировать. Интервью будет общим — не будем проходить каждый объект отдельно. Сначала скажите, пожалуйста, в каком порядке вам удобнее обсудить темы:

1. Задачи и ответственность: что вы делаете сами, за что отвечаете и что передаёте другим.
2. Входящие сообщения: от кого и в каком виде получаете информацию; как обрабатывать текст, фото, аудио и видео.
3. Объекты и темы: как определять, к чему относится сообщение; что делать, если объект неясен или сообщение касается нескольких объектов.
4. Уточнения: когда спрашивать, какие вопросы задавать и как не переспрашивать уже выясненное.
5. Уведомления и передача Создателю: о чём сообщать, в какой момент и что включать в сводку.
6. Границы самостоятельных действий: что можно выполнить самому, а для чего нужны черновик, согласование или решение Создателя.
7. Документы и материалы: как собирать исходные данные и готовить документы, отчёты, заявки, предложения и другие рабочие материалы — только черновики для проверки Создателем.
8. Хранение правил и поправки: где фиксировать ваши правила, как подтверждать итог и как вносить последующие изменения.

Для каждого правила уточним, относится ли оно к вашему профилю в целом или только к конкретному объекту или случаю. В конце каждого блока я подведу итог и попрошу вас подтвердить или поправить его. Неясное оставим черновиком; ваши ответы не будем переносить на других Мастеров или на весь бизнес.`;

function friendlyError(response: Response): string {
  if (response.status === 401) return "Сессия истекла. Войдите в кабинет снова.";
  if (response.status === 403 || response.status === 404) return "Нет доступа к интеграциям выбранной организации.";
  if (response.status === 409) return "Действие уже выполнено или срок подтверждения истёк. Начните заново.";
  if (response.status === 503) return "Интеграция пока не настроена на сервере.";
  return "Не удалось выполнить действие. Повторите позже.";
}

function utcExpiry(value: string): number {
  return Date.parse(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
}

function statusText(account: TelegramAccountData): string {
  if (account.authorization_status === "AUTHORIZED") return "Авторизован";
  if (account.authorization_status === "PASSWORD_REQUIRED") return "Требуется пароль Telegram";
  return "Ожидает подключения";
}

export function ConstructiveIntegrations(props: IntegrationsProps) {
  if (!integrationCapabilities(props.role).canLoad) {
    return <section className="constructive-panel" role="alert">Интеграции доступны только участникам Constructive.</section>;
  }
  return <AuthorizedIntegrations {...props} />;
}

function AuthorizedIntegrations({ organizationId, role, userId, onObjectsChanged }: IntegrationsProps) {
  const { canManageTelegram, canConnectMaxBot } = integrationCapabilities(role);
  const [telegram, setTelegram] = useState<TelegramStatusData | null>(null);
  const [max, setMax] = useState<MaxStatusData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [deepLink, setDeepLink] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [interviewBusy, setInterviewBusy] = useState(false);
  const requestVersion = useRef(0);
  const flow = useRef(new ConstructiveIntegrationsFlow(strictApiFetch, organizationId, role));

  const loadStatuses = useCallback(async () => {
    const version = ++requestVersion.current;
    setLoading(true);
    setError("");
    try {
      const statuses = await flow.current.loadStatuses();
      if (version !== requestVersion.current) return;
      if (statuses === null) return;
      setTelegram(statuses.telegram);
      setMax(statuses.max);
    } catch (cause) {
      if (version === requestVersion.current) {
        setTelegram(null);
        setMax(null);
        setError(cause instanceof Error ? cause.message : "Не удалось загрузить интеграции. Проверьте соединение.");
      }
    } finally {
      if (version === requestVersion.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const integrationFlow = flow.current;
    integrationFlow.switchOrganization(organizationId, role);
    setTelegram(null);
    setMax(null);
    setDeepLink("");
    setExpiresAt("");
    setNotice("");
    void loadStatuses();
    return () => { requestVersion.current += 1; integrationFlow.switchOrganization("", role); };
  }, [loadStatuses, organizationId, role]);

  const ownMember = max?.members.find((item) => item.user_id === userId);
  useEffect(() => {
    if (ownMember?.linked) {
      setDeepLink("");
      setExpiresAt("");
    }
  }, [ownMember?.linked]);

  useEffect(() => {
    if (!deepLink || !expiresAt || ownMember?.linked) return;
    const timer = window.setInterval(async () => {
      if (Date.now() >= utcExpiry(expiresAt)) {
        setDeepLink("");
        setExpiresAt("");
        setNotice("Срок ссылки истёк. Создайте новую ссылку для привязки.");
        return;
      }
      try {
        const response = await strictApiFetch(`/constructive/integrations/max/status?organization_id=${encodeURIComponent(organizationId)}`);
        if (response.ok) {
          const payload = await response.json() as MaxStatusData;
          if (payload.organization_id === organizationId) setMax(payload);
        }
      } catch { /* The next poll retries a transient connection failure. */ }
    }, 5000);
    return () => window.clearInterval(timer);
  }, [deepLink, expiresAt, organizationId, ownMember?.linked]);

  async function connectMaxBot() {
    if (!canConnectMaxBot) return;
    setBusy(true);
    setError("");
    try {
      const response = await strictApiFetch("/constructive/integrations/max/connect", { method: "POST", body: JSON.stringify({ organization_id: organizationId }) });
      if (!response.ok) throw new Error(friendlyError(response));
      setNotice("Подключение бота проверено.");
      await loadStatuses();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Не удалось подключить MAX.");
    } finally { setBusy(false); }
  }

  async function startMaxLink() {
    setBusy(true);
    setError("");
    setDeepLink("");
    try {
      const response = await strictApiFetch("/constructive/integrations/max/link/start", {
        method: "POST", body: JSON.stringify({ organization_id: organizationId }),
      });
      if (!response.ok) throw new Error(friendlyError(response));
      const payload = await response.json() as { deep_link: string; expires_at: string };
      if (!payload.deep_link.startsWith("https://max.ru/")) throw new Error("Получена неверная ссылка MAX.");
      setDeepLink(payload.deep_link);
      setExpiresAt(payload.expires_at);
      setNotice("Откройте ссылку в MAX из своего аккаунта. Ожидаем подтверждения.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Не удалось создать ссылку MAX.");
    } finally { setBusy(false); }
  }

  async function startMasterInterview() {
    if (!canConnectMaxBot || !max?.connected || !max.members.some((item) => item.role === "MASTER" && item.linked)) return;
    setInterviewBusy(true);
    setError("");
    try {
      const response = await strictApiFetch("/constructive/asmet/max/master-interview/start", {
        method: "POST",
        body: JSON.stringify({ organization_id: organizationId, text: MASTER_INTERVIEW_OPENING }),
      });
      if (!response.ok) throw new Error(friendlyError(response));
      const payload = await response.json() as { already_sent?: boolean };
      setNotice(payload.already_sent ? "Стартовое сообщение Мастеру уже отправлено ранее." : "Стартовое сообщение отправлено Мастеру через ProMan.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Не удалось начать диалог с Мастером.");
    } finally { setInterviewBusy(false); }
  }

  return (
    <div className="constructive-integrations">
      <div className="constructive-section-head"><div><p className="cabinet-kicker">СВЯЗЬ С РАБОЧИМИ КАНАЛАМИ</p><h2>Интеграции</h2></div><button className="constructive-integration-quiet" type="button" onClick={() => void loadStatuses()} disabled={loading}>Обновить статусы</button></div>
      {loading && <div className="constructive-integration-loading" role="status" aria-busy="true">Загружаем состояние интеграций…</div>}
      {error && <div className="constructive-integration-error" role="alert">{error} <button type="button" onClick={() => void loadStatuses()}>Повторить</button></div>}
      {notice && <div className="constructive-integration-notice" role="status" aria-live="polite">{notice}</div>}
      {!loading && telegram && max && <div className="constructive-integration-grid">
        <section className="constructive-panel constructive-integration-panel" aria-labelledby="constructive-telegram-heading">
          <div className="constructive-section-head"><div><p className="cabinet-kicker">ИСТОЧНИК ОБЪЕКТОВ</p><h2 id="constructive-telegram-heading">Telegram</h2></div><span className="constructive-integration-state">{telegram.accounts.some((item) => item.authorization_status === "AUTHORIZED") ? "Подключён" : "Не подключён"}</span></div>
          {!telegram.enabled && <p className="constructive-integration-hint" role="status">Telegram API не настроен на сервере.</p>}
          {canManageTelegram ? <CreatorTelegram organizationId={organizationId} status={telegram} flow={flow.current} onRefreshStatus={loadStatuses} onObjectsChanged={onObjectsChanged} /> : <TelegramStatus status={telegram} />}
        </section>
        <section className="constructive-panel constructive-integration-panel" aria-labelledby="constructive-max-heading">
          <div className="constructive-section-head"><div><p className="cabinet-kicker">РАБОЧИЙ БОТ</p><h2 id="constructive-max-heading">MAX</h2></div><span className="constructive-integration-state">{max.connected ? "Подключён" : "Не подключён"}</span></div>
          <p className="constructive-integration-hint">Бот организации: {max.bot_configured ? "настроен" : "не настроен"}. Webhook: {max.webhook_configured ? "настроен" : "не настроен"}.</p>
          {max.last_checked_at && <p className="constructive-integration-hint">Последняя проверка: {new Date(max.last_checked_at).toLocaleString("ru-RU")}</p>}
          {canConnectMaxBot && <button className="constructive-integration-quiet" type="button" onClick={() => void connectMaxBot()} disabled={busy || !max.bot_configured || !max.webhook_configured}>Проверить и подключить бота</button>}
          <div className="constructive-integration-divider" />
          <h3>Мой аккаунт MAX</h3>
          <p className="constructive-integration-hint">{ownMember?.linked ? `Привязан ${ownMember.max_user_id_masked ?? ""}` : "Пока не привязан"}</p>
          {!ownMember?.linked && <button className="cabinet-primary-action" type="button" onClick={() => void startMaxLink()} disabled={busy || !max.connected}>Создать ссылку для моего MAX</button>}
          {!ownMember?.linked && !max.connected && <p className="constructive-integration-hint">Сначала подключите бота организации.</p>}
          {deepLink && !ownMember?.linked && <div className="constructive-integration-link" role="status"><p>Одноразовая ссылка действует 10 минут. Откройте её в своём MAX.</p><a href={deepLink} target="_blank" rel="noopener noreferrer">Открыть бота MAX ↗</a></div>}
          {canConnectMaxBot && <div className="constructive-integration-members"><h3>Участники организации</h3>{max.members.length ? <ul>{max.members.map((item) => <li key={item.user_id}><span>{item.name} · {item.role === "MASTER" ? "Мастер" : "Создатель"}</span><strong>{item.linked ? `Привязан ${item.max_user_id_masked ?? ""}` : "Не привязан"}</strong></li>)}</ul> : <p className="constructive-integration-hint">Активных участников пока нет.</p>}</div>}
          {canConnectMaxBot && <button className="cabinet-primary-action" type="button" onClick={() => void startMasterInterview()} disabled={busy || interviewBusy || !max.connected || !max.members.some((item) => item.role === "MASTER" && item.linked)}>Начать диалог с Мастером через ProMan</button>}
        </section>
      </div>}
    </div>
  );
}

function TelegramStatus({ status }: { status: TelegramStatusData }) {
  const connected = status.accounts.some((item) => item.authorization_status === "AUTHORIZED");
  return <p className="constructive-integration-hint">{connected ? "Рабочий Telegram подключён. Управление чатами доступно Создателю." : "Рабочий Telegram пока не подключён."}</p>;
}

function CreatorTelegram({ organizationId, status, flow, onRefreshStatus, onObjectsChanged }: { organizationId: string; status: TelegramStatusData; flow: ConstructiveIntegrationsFlow; onRefreshStatus: () => Promise<void>; onObjectsChanged?: () => void }) {
  const [accountId, setAccountId] = useState(status.accounts[0]?.id ?? "");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [attempt, setAttempt] = useState<AuthAttempt | null>(null);
  const [dialogs, setDialogs] = useState<TelegramDialogData[]>([]);
  const [selectedDialogId, setSelectedDialogId] = useState("");
  const [candidates, setCandidates] = useState<TelegramCandidate[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const candidateVersion = useRef(0);
  const account = status.accounts.find((item) => item.id === accountId);

  useEffect(() => {
    if (!status.accounts.some((item) => item.id === accountId)) setAccountId(status.accounts[0]?.id ?? "");
  }, [status.accounts, accountId]);

  async function createProfile() {
    setBusy(true); setError("");
    try {
      const response = await strictApiFetch("/constructive/integrations/telegram/accounts", {
        method: "POST", body: JSON.stringify({ organization_id: organizationId, display_name: "Constructive" }),
      });
      if (!response.ok) throw new Error(friendlyError(response));
      const payload = await response.json() as TelegramAccountData;
      setAccountId(payload.id);
      setNotice("Профиль создан. Введите номер Telegram-аккаунта, который нужно подключить.");
      await onRefreshStatus();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось создать профиль."); }
    finally { setBusy(false); }
  }

  async function startAuthorization(event: FormEvent) {
    event.preventDefault();
    if (!account || !phone.trim()) return;
    setBusy(true); setError(""); setAttempt(null);
    try {
      const response = await strictApiFetch(`/constructive/integrations/telegram/accounts/${encodeURIComponent(account.id)}/authorize/start?organization_id=${encodeURIComponent(organizationId)}`, {
        method: "POST", body: JSON.stringify({ phone: phone.trim() }),
      });
      if (!response.ok) throw new Error(friendlyError(response));
      setAttempt(await response.json() as AuthAttempt);
      setPhone("");
      setNotice("Telegram отправил код. Введите его ниже.");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось запросить код."); }
    finally { setBusy(false); }
  }

  async function verifyCode(event: FormEvent) {
    event.preventDefault();
    if (!account || !attempt || !code.trim()) return;
    setBusy(true); setError("");
    try {
      const response = await strictApiFetch(`/constructive/integrations/telegram/accounts/${encodeURIComponent(account.id)}/authorize/code?organization_id=${encodeURIComponent(organizationId)}`, {
        method: "POST", body: JSON.stringify({ attempt_id: attempt.attempt_id, code: code.trim() }),
      });
      if (!response.ok) throw new Error(friendlyError(response));
      const payload = await response.json() as { status?: string };
      if (payload.status === "PASSWORD_REQUIRED") {
        setAttempt({ ...attempt, status: "PASSWORD_REQUIRED" });
        setNotice("В этом аккаунте включена двухэтапная проверка. Введите пароль Telegram.");
      } else {
        setAttempt(null); setPhone(""); setNotice("Telegram-аккаунт подключён.");
        await onRefreshStatus();
      }
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось проверить код."); }
    finally { setCode(""); setBusy(false); }
  }

  async function verifyPassword(event: FormEvent) {
    event.preventDefault();
    if (!account || !attempt || !password) return;
    setBusy(true); setError("");
    try {
      const response = await strictApiFetch(`/constructive/integrations/telegram/accounts/${encodeURIComponent(account.id)}/authorize/password?organization_id=${encodeURIComponent(organizationId)}`, {
        method: "POST", body: JSON.stringify({ attempt_id: attempt.attempt_id, password }),
      });
      if (!response.ok) throw new Error(friendlyError(response));
      setAttempt(null); setPhone(""); setNotice("Telegram-аккаунт подключён.");
      await onRefreshStatus();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось проверить пароль."); }
    finally { setPassword(""); setBusy(false); }
  }

  async function loadDialogs() {
    if (!account) return;
    setBusy(true); setError(""); setSelectedDialogId(""); setCandidates([]); candidateVersion.current += 1;
    try {
      setDialogs(await flow.loadDialogs(account.id));
      setNotice("Список чатов обновлён. Сообщения ещё не загружены.");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось получить список чатов."); }
    finally { setBusy(false); }
  }

  async function loadCandidates(dialogId: string) {
    const version = ++candidateVersion.current;
    setCandidates([]);
    if (!dialogId) return;
    try {
      const query = `organization_id=${encodeURIComponent(organizationId)}&dialog_id=${encodeURIComponent(dialogId)}`;
      const response = await strictApiFetch(`/constructive/integrations/telegram/detected-entities?${query}`);
      if (!response.ok) throw new Error(friendlyError(response));
      const payload = await response.json() as TelegramCandidate[];
      if (version === candidateVersion.current) setCandidates(payload);
    } catch (cause) { if (version === candidateVersion.current) setError(cause instanceof Error ? cause.message : "Не удалось загрузить предложения."); }
  }

  async function syncMessages() {
    if (!selectedDialogId || !account) return;
    setBusy(true); setError("");
    try {
      const result = await flow.syncSelectedMessages(account.id);
      setNotice(`Проверено сообщений: ${result.synced_messages}. Найдено предложений: ${result.detected_entities}.`);
      await loadCandidates(selectedDialogId);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось синхронизировать сообщения."); }
    finally { setBusy(false); }
  }

  async function syncRawHistory() {
    if (!selectedDialogId || !account) return;
    setBusy(true); setError("");
    try {
      const result = await flow.syncFullRawHistory(account.id, (progress: RawArchiveSyncResult) => {
        setNotice("RAW-архив: получено " + progress.fetched + ", новых " + progress.inserted + ", обновлено " + progress.updated + ".");
      });
      const outcome = result.status === "COMPLETE" ? "История загружена до доступного конца." :
        result.status === "COMPLETE_WITH_ERRORS" ? "Достигнут конец истории, но часть сообщений не сохранилась; полнота не подтверждена." :
        result.status === "PAUSED" ? "Импорт остановлен на checkpoint из-за ограничения Telegram. Его можно продолжить позже." :
        result.status === "RUNNING" ? "Импорт сохранён на checkpoint; нажмите продолжить, чтобы закончить." :
        "Импорт приостановлен с checkpoint; можно повторить после устранения ошибки.";
      setNotice(outcome + " Пакет " + result.batch_id.slice(0, 8) + " · получено " + result.fetched + ", добавлено " + result.inserted + ", обновлено " + result.updated + ", дубли " + result.duplicates + ", ошибки " + result.errors + ".");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось синхронизировать RAW-архив."); }
    finally { setBusy(false); }
  }

  async function decideCandidate(candidateId: string, decision: "accept" | "reject") {
    setBusy(true); setError("");
    try {
      const response = await strictApiFetch(`/constructive/integrations/telegram/detected-entities/${encodeURIComponent(candidateId)}/${decision}`, {
        method: "POST", body: JSON.stringify({ organization_id: organizationId }),
      });
      if (!response.ok) throw new Error(friendlyError(response));
      setCandidates((rows) => rows.filter((item) => item.id !== candidateId));
      setNotice(decision === "accept" ? "Объект добавлен в справочник." : "Предложение отклонено.");
      if (decision === "accept") onObjectsChanged?.();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Не удалось обработать предложение."); }
    finally { setBusy(false); }
  }

  return <div className="constructive-telegram-flow">
    {error && <p className="constructive-integration-error" role="alert">{error}</p>}
    {notice && <p className="constructive-integration-notice" role="status">{notice}</p>}
    {status.accounts.length > 1 && <label className="constructive-integration-field">Аккаунт Telegram<select value={accountId} onChange={(event) => { setAccountId(event.target.value); setAttempt(null); setDialogs([]); flow.selectDialog(""); setSelectedDialogId(""); setCandidates([]); }}><option value="">Выберите аккаунт</option>{status.accounts.map((item) => <option value={item.id} key={item.id}>{item.display_name} · {item.phone_masked ?? "без номера"}</option>)}</select></label>}
    {account ? <div className="constructive-integration-account"><strong>{account.display_name}</strong><span>{account.phone_masked ?? "Номер ещё не указан"} · {statusText(account)}</span></div> : <div className="constructive-integration-empty">Отдельный Telegram-аккаунт Constructive ещё не создан.</div>}
    {!account && <button className="cabinet-primary-action" type="button" onClick={() => void createProfile()} disabled={busy || !status.enabled}>Создать профиль Telegram</button>}
    {account && status.enabled && <button className="constructive-integration-quiet" type="button" onClick={() => void createProfile()} disabled={busy || Boolean(attempt)}>Добавить аккаунт Telegram</button>}
    {account && account.authorization_status !== "AUTHORIZED" && status.enabled && <div className="constructive-integration-auth">
      <form onSubmit={(event) => void startAuthorization(event)}><label className="constructive-integration-field">Номер Telegram-аккаунта для подключения<input type="tel" autoComplete="tel" value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="+7 …" required /></label><button className="constructive-integration-quiet" type="submit" disabled={busy || !phone.trim()}>Получить код</button></form>
      {attempt && attempt.status !== "PASSWORD_REQUIRED" && <form onSubmit={(event) => void verifyCode(event)}><label className="constructive-integration-field">Код Telegram<input type="text" inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(event) => setCode(event.target.value)} required /></label><button className="cabinet-primary-action" type="submit" disabled={busy || !code.trim()}>Подтвердить код</button></form>}
      {attempt?.status === "PASSWORD_REQUIRED" && <form onSubmit={(event) => void verifyPassword(event)}><label className="constructive-integration-field">Пароль двухэтапной проверки<input type="password" autoComplete="off" value={password} onChange={(event) => setPassword(event.target.value)} required /></label><button className="cabinet-primary-action" type="submit" disabled={busy || !password}>Подтвердить пароль</button></form>}
    </div>}
    {account?.authorization_status === "AUTHORIZED" && <div className="constructive-integration-dialogs"><div className="constructive-integration-divider" /><h3>Рабочий чат</h3><p className="constructive-integration-hint">Сначала получите список чатов, затем выберите один для ограниченной загрузки сообщений.</p><button className="constructive-integration-quiet" type="button" onClick={() => void loadDialogs()} disabled={busy}>Получить список чатов</button>
      {dialogs.length > 0 && <><label className="constructive-integration-field">Чат для синхронизации<select value={selectedDialogId} onChange={(event) => { const id = event.target.value; flow.selectDialog(id); setSelectedDialogId(id); void loadCandidates(id); }}><option value="">Выберите чат</option>{dialogs.map((item) => <option key={item.id} value={item.id} disabled={!item.can_view_history}>{item.title}</option>)}</select></label><button className="constructive-integration-quiet" type="button" onClick={() => void syncMessages()} disabled={busy || !selectedDialogId}>Загрузить до 100 сообщений выбранного чата</button><p className="constructive-integration-hint">Полная загрузка сохранит сообщения и метаданные RAW-страницами до конца доступной истории; бизнес-обработка не запускается.</p><button className="cabinet-primary-action" type="button" onClick={() => void syncRawHistory()} disabled={busy || !selectedDialogId}>Загрузить всю историю в RAW</button></>}
      {selectedDialogId && <div className="constructive-integration-candidates"><h3>Предложения объектов</h3>{candidates.length ? <ul>{candidates.map((item) => <li key={item.id}><div><strong>{item.name}</strong><small>{item.entity_type === "OBJECT" ? "Объект" : item.entity_type}</small></div><div className="constructive-integration-actions"><button type="button" onClick={() => void decideCandidate(item.id, "accept")} disabled={busy || item.entity_type !== "OBJECT"}>Принять</button><button type="button" onClick={() => void decideCandidate(item.id, "reject")} disabled={busy}>Отклонить</button></div></li>)}</ul> : <p className="constructive-integration-hint">Предложений для этого чата пока нет.</p>}</div>}
    </div>}
  </div>;
}
