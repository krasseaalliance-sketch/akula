export type PromanMessage = {
  id: string;
  external_chat_id: string;
  external_message_id: string;
  text: string;
  status: string;
  direction: "INBOUND" | "OUTBOUND";
  created_at: string;
  sent_at?: string | null;
  organization_name?: string;
};

export type PromanConversation = {
  dialogId: string;
  dialogType: "PERSONAL" | "WORK";
  title: string;
  messageCount: number;
  firstMessageAt: string;
  lastMessageAt: string;
  messages: PromanMessage[];
};

export type PromanConversationCatalog = {
  dialog_id: string;
  dialog_type?: "PERSONAL" | "WORK";
  title?: string | null;
  message_count?: number;
  first_message_at?: string | null;
  last_message_at?: string | null;
  history_available?: boolean;
  active?: boolean;
  discovery_source?: string;
};

export function groupPromanMessages(messages: PromanMessage[], catalog: PromanConversationCatalog[] = []): PromanConversation[] {
  const grouped = new Map<string, PromanConversation>();
  for (const dialog of catalog) {
    const dialogId = dialog.dialog_id;
    if (!dialogId) continue;
    const dialogType = dialog.dialog_type ?? (dialogId.startsWith("user:") ? "PERSONAL" : "WORK");
    grouped.set(dialogId, {
      dialogId,
      dialogType,
      title: dialog.title || (dialogType === "PERSONAL" ? "Личная переписка с Мастером" : "Рабочий чат ProMan"),
      messageCount: dialog.message_count ?? 0,
      firstMessageAt: dialog.first_message_at ?? "",
      lastMessageAt: dialog.last_message_at ?? "",
      messages: [],
    });
  }
  for (const message of messages) {
    const dialogId = message.external_chat_id;
    const timestamp = message.sent_at || message.created_at;
    const current = grouped.get(dialogId) ?? {
      dialogId,
      dialogType: dialogId.startsWith("user:") ? "PERSONAL" : "WORK",
      title: dialogId.startsWith("user:") ? "Личная переписка с Мастером" : "Рабочий чат ProMan",
      messageCount: 0,
      firstMessageAt: timestamp,
      lastMessageAt: timestamp,
      messages: [],
    };
    current.messageCount = Math.max(current.messageCount, current.messages.length + 1);
    current.firstMessageAt = !current.firstMessageAt || timestamp < current.firstMessageAt ? timestamp : current.firstMessageAt;
    current.lastMessageAt = !current.lastMessageAt || timestamp > current.lastMessageAt ? timestamp : current.lastMessageAt;
    current.messages.push(message);
    grouped.set(dialogId, current);
  }
  return [...grouped.values()].sort((left, right) => (left.firstMessageAt || "\uffff").localeCompare(right.firstMessageAt || "\uffff"));
}
