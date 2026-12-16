"use client";

import { useCallback, useEffect, useState } from "react";
import type { AnytimeApiClient } from "@anytime/api-client";
import type { UserNotification } from "@anytime/shared-types";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { BellIcon } from "./Icons";

export interface NotificationBellMenuProps {
  client: AnytimeApiClient;
  onNavigate?: (entityType?: string | null, entityId?: string | null) => void;
  onOpenPreferences?: () => void;
}

export function NotificationBellMenu({
  client,
  onNavigate,
  onOpenPreferences,
}: NotificationBellMenuProps) {
  const [open, setOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [items, setItems] = useState<UserNotification[]>([]);
  const [loading, setLoading] = useState(false);

  const loadFeed = useCallback(async () => {
    setLoading(true);
    try {
      const feed = await client.getNotifications(false, 25, 0);
      setUnreadCount(feed.unread_count);
      setItems(feed.items);
    } catch {
      // Keep UI quiet on transient network checks
    } finally {
      setLoading(false);
    }
  }, [client]);

  useEffect(() => {
    void loadFeed();
    const timer = setInterval(() => {
      void loadFeed();
    }, 30000);
    return () => clearInterval(timer);
  }, [loadFeed]);

  async function handleMarkRead(notif: UserNotification) {
    if (!notif.is_read) {
      try {
        await client.markNotificationRead(notif.id);
        setItems((prev) =>
          prev.map((n) => (n.id === notif.id ? { ...n, is_read: true } : n)),
        );
        setUnreadCount((c) => Math.max(0, c - 1));
      } catch {
        // ignore
      }
    }
    if (onNavigate && notif.entity_type) {
      setOpen(false);
      onNavigate(notif.entity_type, notif.entity_id);
    }
  }

  async function handleMarkAllRead() {
    try {
      await client.markAllNotificationsRead();
      setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // ignore
    }
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => {
          const next = !open;
          setOpen(next);
          if (next) void loadFeed();
        }}
        aria-label="Open notifications"
        className="relative inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[#EAEAEA] bg-white text-[#242424] transition hover:border-[#E9AD16] hover:bg-[#FFF9E8]"
      >
        <BellIcon size={17} />
        {unreadCount > 0 ? (
          <span className="absolute -right-1 -top-1 inline-flex min-w-[18px] items-center justify-center rounded-full bg-[#D99B00] px-1 text-[10px] font-bold text-white">
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        ) : null}
      </button>

      {open ? (
        <div className="absolute right-0 z-50 mt-2 w-[min(92vw,360px)] rounded-2xl border border-[#EAEAEA] bg-white p-3 shadow-lg">
          <div className="flex items-center justify-between border-b border-[#EAEAEA] pb-2">
            <div className="flex items-center gap-2">
              <p className="text-sm font-semibold text-[#242424]">Notifications</p>
              {unreadCount > 0 ? (
                <Badge tone="accent">{unreadCount} unread</Badge>
              ) : null}
            </div>
            <div className="flex items-center gap-2">
              {unreadCount > 0 ? (
                <button
                  type="button"
                  onClick={() => void handleMarkAllRead()}
                  className="text-xs font-semibold text-[#946400] hover:underline"
                >
                  Mark all read
                </button>
              ) : null}
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="text-xs text-[#737373] hover:text-[#242424]"
              >
                Close
              </button>
            </div>
          </div>

          <div className="mt-2 max-h-80 space-y-1.5 overflow-y-auto pr-0.5">
            {loading && items.length === 0 ? (
              <p className="py-6 text-center text-xs text-[#737373]">Loading notifications…</p>
            ) : items.length === 0 ? (
              <p className="py-6 text-center text-xs text-[#737373]">
                No notifications yet. Activity updates appear here cleanly.
              </p>
            ) : (
              items.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => void handleMarkRead(n)}
                  className={`w-full rounded-xl border p-2.5 text-left transition ${
                    n.is_read
                      ? "border-[#EAEAEA] bg-white hover:bg-[#FAFAFA]"
                      : "border-[#F5C542] bg-[#FFF9E8] hover:bg-[#FFF1BD]/60"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-[#242424]">{n.title}</p>
                    <span className="shrink-0 text-[10px] text-[#737373]">
                      {new Date(n.created_at).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </span>
                  </div>
                  <p className="mt-1 text-xs leading-snug text-[#525252]">{n.body}</p>
                </button>
              ))
            )}
          </div>

          {onOpenPreferences ? (
            <div className="mt-2 border-t border-[#EAEAEA] pt-2 text-right">
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setOpen(false);
                  onOpenPreferences();
                }}
              >
                Notification Preferences
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
