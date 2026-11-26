type ApiFetch = (path: string, init?: RequestInit) => Promise<Response>;

export function integrationCapabilities(role: string) {
  const creator = role === "CREATOR";
  return { canLoad: creator || role === "MASTER", canManageTelegram: creator, canConnectMaxBot: creator };
}

export type TelegramAccountData = { id: string; display_name: string; phone_masked: string | null; authorization_status: string; connection_status: string; last_successful_sync_at: string | null };
export type TelegramStatusData = { enabled: boolean; organization_id: string; accounts: TelegramAccountData[] };
export type MaxMemberData = { user_id: string; name: string; role: string; linked: boolean; max_user_id_masked: string | null };
export type MaxStatusData = { organization_id: string; bot_configured: boolean; webhook_configured: boolean; connected: boolean; last_checked_at: string | null; members: MaxMemberData[] };
export type TelegramDialogData = { id: string; title: string; dialog_type: string; can_view_history: boolean };
export type MessageSyncResult = { synced_messages: number; detected_entities: number; dialog_id: string };
export type RawArchiveSyncResult = {
  batch_id: string;
  dialog_id: string;
  status: string;
  fetched: number;
  inserted: number;
  updated: number;
  duplicates: number;
  errors: number;
  first_message_at: string | null;
  last_message_at: string | null;
  checkpoint_before_message_id: string | null;
};

function requestError(status: number): Error {
  if (status === 401) return new Error("Сессия истекла. Войдите в кабинет снова.");
  if (status === 403 || status === 404) return new Error("Нет доступа к интеграциям выбранной организации.");
  if (status === 409) return new Error("Действие уже выполнено или срок подтверждения истёк. Начните заново.");
  if (status === 503) return new Error("Интеграция пока не настроена на сервере.");
  return new Error("Не удалось выполнить действие. Повторите позже.");
}

async function responseData<T>(response: Response): Promise<T> {
  if (!response.ok) throw requestError(response.status);
  return response.json() as Promise<T>;
}

/** UI flow guard shared by React handlers and behavioral tests. */
export class ConstructiveIntegrationsFlow {
  private generation = 0;
  private organizationId: string;
  private role: string;
  private fetcher: ApiFetch;
  selectedDialogId = "";
  telegramStatus: TelegramStatusData | null = null;
  maxStatus: MaxStatusData | null = null;

  constructor(fetcher: ApiFetch, organizationId: string, role: string) {
    this.fetcher = fetcher;
    this.organizationId = organizationId;
    this.role = role;
  }

  switchOrganization(organizationId: string, role: string): void {
    this.generation += 1;
    this.organizationId = organizationId;
    this.role = role;
    this.selectedDialogId = "";
    this.telegramStatus = null;
    this.maxStatus = null;
  }

  async loadStatuses(): Promise<{ telegram: TelegramStatusData; max: MaxStatusData } | null> {
    if (!integrationCapabilities(this.role).canLoad) return null;
    const generation = this.generation;
    const organizationId = this.organizationId;
    const encoded = encodeURIComponent(organizationId);
    const [telegramResponse, maxResponse] = await Promise.all([
      this.fetcher(`/constructive/integrations/telegram?organization_id=${encoded}`),
      this.fetcher(`/constructive/integrations/max/status?organization_id=${encoded}`),
    ]);
    if (generation !== this.generation) return null;
    const [telegram, max] = await Promise.all([
      responseData<TelegramStatusData>(telegramResponse),
      responseData<MaxStatusData>(maxResponse),
    ]);
    if (generation !== this.generation) return null;
    if (telegram.organization_id !== organizationId || max.organization_id !== organizationId) {
      throw new Error("Получены данные другой организации. Повторите загрузку.");
    }
    this.telegramStatus = telegram;
    this.maxStatus = max;
    return { telegram, max };
  }

  async loadDialogs(accountId: string): Promise<TelegramDialogData[]> {
    if (!integrationCapabilities(this.role).canManageTelegram) throw new Error("Creator role required");
    const generation = this.generation;
    const organizationId = this.organizationId;
    this.selectedDialogId = "";
    const response = await this.fetcher("/constructive/integrations/telegram/dialogs/sync", {
      method: "POST",
      body: JSON.stringify({ organization_id: organizationId, account_id: accountId }),
    });
    const dialogs = await responseData<TelegramDialogData[]>(response);
    return generation === this.generation ? dialogs : [];
  }

  selectDialog(dialogId: string): void {
    if (!integrationCapabilities(this.role).canManageTelegram) throw new Error("Creator role required");
    this.selectedDialogId = dialogId;
  }

  async syncSelectedMessages(accountId: string): Promise<MessageSyncResult> {
    if (!integrationCapabilities(this.role).canManageTelegram) throw new Error("Creator role required");
    if (!this.selectedDialogId) throw new Error("No selected dialog");
    const generation = this.generation;
    const organizationId = this.organizationId;
    const dialogId = this.selectedDialogId;
    const response = await this.fetcher("/constructive/integrations/telegram/messages/sync", {
      method: "POST",
      body: JSON.stringify({ organization_id: organizationId, account_id: accountId, dialog_id: dialogId, max_messages: 100 }),
    });
    const result = await responseData<MessageSyncResult>(response);
    if (generation !== this.generation) throw new Error("Организация изменилась. Повторите действие в выбранной организации.");
    return result;
  }

  async syncFullRawHistory(accountId: string, onProgress?: (result: RawArchiveSyncResult) => void): Promise<RawArchiveSyncResult> {
    if (!integrationCapabilities(this.role).canManageTelegram) throw new Error("Creator role required");
    if (!this.selectedDialogId) throw new Error("No selected dialog");
    const generation = this.generation;
    const organizationId = this.organizationId;
    const dialogId = this.selectedDialogId;
    let result: RawArchiveSyncResult | null = null;
    for (let requestNo = 0; requestNo < 25; requestNo += 1) {
      const response = await this.fetcher("/constructive/integrations/telegram/archive/sync", {
        method: "POST",
        body: JSON.stringify({ organization_id: organizationId, account_id: accountId, dialog_id: dialogId, page_size: 100, max_pages: 10 }),
      });
      result = await responseData<RawArchiveSyncResult>(response);
      if (generation !== this.generation) throw new Error("Организация изменилась. Повторите действие в выбранной организации.");
      onProgress?.(result);
      if (result.status !== "RUNNING") return result;
    }
    if (!result) throw new Error("Telegram не вернул состояние RAW-импорта.");
    return result;
  }
}
