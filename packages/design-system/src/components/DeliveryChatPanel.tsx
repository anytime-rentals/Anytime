"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { AnytimeApiClient } from "@anytime/api-client";
import type { ChatMessage, DeliveryConversation } from "@anytime/shared-types";
import { Alert } from "./Alert";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { Card } from "./Card";
import { Input } from "./Input";
import { MessageSquareIcon, SendIcon } from "./Icons";

export interface DeliveryChatPanelProps {
  client: AnytimeApiClient;
  jobId: string;
  currentUserId?: string;
  title?: string;
}

export function DeliveryChatPanel({
  client,
  jobId,
  currentUserId,
  title = "Delivery Coordination Chat",
}: DeliveryChatPanelProps) {
  const [conversation, setConversation] = useState<DeliveryConversation | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  const [reportOpen, setReportOpen] = useState(false);
  const [reportReason, setReportReason] = useState("Inappropriate conduct");
  const [reportDetails, setReportDetails] = useState("");
  const [blockChat, setBlockChat] = useState(false);
  const [reportNotice, setReportNotice] = useState<string | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);

  const loadSnapshot = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const conv = await client.getDeliveryJobChat(jobId);
      setConversation(conv);
      setMessages(conv.messages);
      if (conv.unread_count > 0) {
        void client.markDeliveryChatRead(jobId).catch(() => {});
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load delivery chat.");
    } finally {
      setLoading(false);
    }
  }, [client, jobId]);

  useEffect(() => {
    void loadSnapshot();
  }, [loadSnapshot]);

  useEffect(() => {
    const wsUrl = client.getDeliveryChatWebSocketUrl(jobId);
    if (!wsUrl) return;
    let closed = false;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl);
      ws.onopen = () => {
        if (!closed) setWsConnected(true);
      };
      ws.onclose = () => {
        if (!closed) setWsConnected(false);
      };
      ws.onmessage = (evt) => {
        try {
          const payload = JSON.parse(String(evt.data)) as {
            type?: string;
            message?: ChatMessage;
            conversation?: DeliveryConversation;
            reason?: string;
          };
          if (payload.type === "chat_snapshot" && payload.conversation) {
            setConversation(payload.conversation);
            setMessages(payload.conversation.messages);
          } else if (
            (payload.type === "chat_message" || payload.type === "message_ack") &&
            payload.message
          ) {
            const incoming = payload.message;
            setMessages((prev) =>
              prev.some((m) => m.id === incoming.id) ? prev : [...prev, incoming],
            );
            void client.markDeliveryChatRead(jobId).catch(() => {});
          } else if (payload.type === "connection_revoked") {
            setError(payload.reason || "Delivery chat access revoked.");
            setWsConnected(false);
          }
        } catch {
          // ignore malformed WS frame
        }
      };
    } catch {
      setWsConnected(false);
    }
    const pingTimer = setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "ping" }));
      }
    }, 25000);
    return () => {
      closed = true;
      clearInterval(pingTimer);
      ws?.close();
    };
  }, [client, jobId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages.length]);

  async function handleSend(text: string, isQuickReply = false) {
    const trimmed = text.trim();
    if (!trimmed || !conversation || conversation.is_read_only || conversation.is_blocked_by_me) {
      return;
    }
    setSending(true);
    setError(null);
    try {
      const sent = await client.sendDeliveryChatMessage(jobId, {
        body: trimmed,
        message_type: isQuickReply ? "QUICK_REPLY" : "TEXT",
        is_quick_reply: isQuickReply,
      });
      setMessages((prev) => (prev.some((m) => m.id === sent.id) ? prev : [...prev, sent]));
      if (!isQuickReply) setDraft("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setSending(false);
    }
  }

  async function handleSubmitReport() {
    setError(null);
    setReportNotice(null);
    try {
      await client.reportDeliveryChat(jobId, {
        reason: reportReason.trim() || "Inappropriate conduct",
        details: reportDetails.trim() || undefined,
        block_chat: blockChat,
      });
      setReportOpen(false);
      setReportNotice(
        blockChat
          ? "Report logged with Trust & Safety and chat blocked for your account."
          : "Chat report logged with Trust & Safety.",
      );
      await loadSnapshot();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit chat report.");
    }
  }

  if (loading && !conversation) {
    return (
      <Card>
        <p className="text-xs text-[#737373]">Connecting to delivery coordination chat…</p>
      </Card>
    );
  }

  const readOnly = Boolean(conversation?.is_read_only || conversation?.is_blocked_by_me);

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EAEAEA] pb-2">
        <div className="flex items-center gap-2">
          <MessageSquareIcon size={16} className="text-[#946400]" />
          <div>
            <p className="text-sm font-semibold text-[#242424]">{title}</p>
            <p className="text-[11px] text-[#737373]">
              Job {conversation?.job_code ?? "—"} • Rental {conversation?.rental_code ?? "—"}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={wsConnected ? "success" : "neutral"}>
            {wsConnected ? "Live" : "Syncing"}
          </Badge>
          {conversation?.is_read_only ? <Badge tone="neutral">Read-Only Archive</Badge> : null}
          {conversation?.is_blocked_by_me ? <Badge tone="danger">Blocked</Badge> : null}
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setReportOpen((v) => !v)}
          >
            Report / Block
          </Button>
        </div>
      </div>

      {error ? <Alert tone="error">{error}</Alert> : null}
      {reportNotice ? <Alert tone="info">{reportNotice}</Alert> : null}

      {conversation?.online_participant_roles?.length ? (
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-[#525252]">
          <span>Online:</span>
          {conversation.online_participant_roles.map((r) => (
            <Badge key={r} tone="accent">
              {r.replace("_", " ")}
            </Badge>
          ))}
        </div>
      ) : null}

      <div className="max-h-64 space-y-2 overflow-y-auto rounded-xl border border-[#EAEAEA] bg-[#FAFAFA] p-2.5">
        {messages.length === 0 ? (
          <p className="py-4 text-center text-xs text-[#737373]">
            Coordinate pickup arrival or drop-off details here. Never share your 6-digit Handover Code.
          </p>
        ) : (
          messages.map((m) => {
            const mine = Boolean(currentUserId && m.sender_id === currentUserId);
            return (
              <div
                key={m.id}
                className={`flex flex-col ${mine ? "items-end" : "items-start"}`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-3 py-2 text-xs shadow-xs ${
                    mine
                      ? "bg-[#172B40] text-white"
                      : "border border-[#EAEAEA] bg-white text-[#242424]"
                  }`}
                >
                  <p className={`text-[10px] font-semibold ${mine ? "text-[#F5C542]" : "text-[#737373]"}`}>
                    {m.sender_name} · {m.sender_role.replace("_", " ")}
                  </p>
                  <p className="mt-0.5 whitespace-pre-wrap break-words">{m.body}</p>
                </div>
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>

      {!readOnly && conversation?.quick_replies?.length ? (
        <div className="flex flex-wrap gap-1.5">
          {conversation.quick_replies.map((qr) => (
            <button
              key={qr}
              type="button"
              disabled={sending}
              onClick={() => void handleSend(qr, true)}
              className="rounded-full border border-[#EAEAEA] bg-[#FFF9E8] px-2.5 py-1 text-[11px] font-medium text-[#242424] transition hover:border-[#F5C542] hover:bg-[#FFF1BD]"
            >
              {qr}
            </button>
          ))}
        </div>
      ) : null}

      {!readOnly ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void handleSend(draft, false);
          }}
          className="flex gap-2"
        >
          <div className="flex-1">
            <Input
              label="Message"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="Message delivery participants (no OTP/handover codes)…"
              maxLength={1000}
            />
          </div>
          <div className="flex items-end">
            <Button
              type="submit"
              variant="primary"
              size="sm"
              disabled={sending || !draft.trim()}
            >
              <SendIcon size={14} />
              {sending ? "Sending…" : "Send"}
            </Button>
          </div>
        </form>
      ) : (
        <p className="text-xs text-[#737373]">
          This conversation is locked ({conversation?.is_blocked_by_me ? "chat blocked" : "delivery completed, retained for 30 days"}).
        </p>
      )}

      {reportOpen ? (
        <div className="space-y-2 rounded-xl border border-amber-200 bg-[#FFF9E8] p-3">
          <p className="text-xs font-semibold text-[#242424]">Report Delivery Chat Conduct</p>
          <Input
            label="Reason"
            value={reportReason}
            onChange={(e) => setReportReason(e.target.value)}
          />
          <Input
            label="Details (optional)"
            value={reportDetails}
            onChange={(e) => setReportDetails(e.target.value)}
          />
          <label className="flex items-center gap-2 text-xs text-[#242424]">
            <input
              type="checkbox"
              checked={blockChat}
              onChange={(e) => setBlockChat(e.target.checked)}
            />
            Block further messages in this conversation
          </label>
          <div className="flex gap-2">
            <Button size="sm" variant="danger" onClick={() => void handleSubmitReport()}>
              Submit Report
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setReportOpen(false)}>
              Cancel
            </Button>
          </div>
        </div>
      ) : null}
    </Card>
  );
}
