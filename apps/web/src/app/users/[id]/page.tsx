"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import {
  Alert,
  AnytimeLogo,
  Badge,
  Card,
  ShieldCheckIcon,
  StarIcon,
  StatCard,
  UserIcon,
  useAuth,
} from "@anytime/design-system";
import type { PublicProfile } from "@anytime/shared-types";

export default function PublicUserProfilePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { client } = useAuth();
  const [profile, setProfile] = useState<PublicProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    client
      .getPublicProfile(id)
      .then((data) => {
        if (active) setProfile(data);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Profile not found.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [client, id]);

  const avatarUrl = profile?.avatar_thumb_url
    ? client.resolveMediaUrl(profile.avatar_thumb_url)
    : profile?.avatar_url
      ? client.resolveMediaUrl(profile.avatar_url)
      : null;

  return (
    <div className="min-h-screen bg-[#FFF9E8] text-[#242424]">
      <header className="border-b border-[#EAEAEA] bg-white px-4 py-3 sm:px-6">
        <div className="mx-auto flex max-w-5xl items-center justify-between">
          <Link href="/" className="flex items-center gap-2">
            <AnytimeLogo size="sm" />
          </Link>
          <Link
            href="/"
            className="rounded-xl border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs font-semibold text-[#242424] hover:bg-[#FFF9E8]"
          >
            Back to Marketplace
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
        {loading ? (
          <Card>
            <p className="text-sm text-[#737373]">Loading public profile…</p>
          </Card>
        ) : error || !profile ? (
          <Alert tone="error">{error ?? "Public profile unavailable."}</Alert>
        ) : (
          <>
            <Card>
              <div className="flex flex-wrap items-center gap-4">
                <div className="h-20 w-20 overflow-hidden rounded-full border-2 border-[#F5C542] bg-[#FFF9E8]">
                  {avatarUrl ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={avatarUrl}
                      alt={profile.display_name}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full w-full items-center justify-center text-[#7A5500]">
                      <UserIcon size={28} />
                    </div>
                  )}
                </div>
                <div className="min-w-0 flex-1 space-y-1.5">
                  <h1 className="text-2xl font-extrabold text-[#242424]">
                    {profile.display_name}
                  </h1>
                  <p className="text-xs text-[#737373]">
                    {profile.neighborhood
                      ? `${profile.neighborhood}${profile.city ? `, ${profile.city}` : ""}`
                      : profile.city ?? "Verified Anytime Member"}{" "}
                    · Member since {new Date(profile.member_since).toLocaleDateString()}
                  </p>
                  {profile.bio ? (
                    <p className="text-sm text-[#242424]">{profile.bio}</p>
                  ) : null}
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {profile.is_identity_verified ? (
                      <Badge tone="success">Identity Verified</Badge>
                    ) : null}
                    {profile.is_email_verified ? (
                      <Badge tone="accent">Email Verified</Badge>
                    ) : null}
                    {profile.is_phone_verified ? (
                      <Badge tone="accent">Phone Verified</Badge>
                    ) : null}
                  </div>
                </div>
              </div>
            </Card>

            <div className="grid gap-4 md:grid-cols-3">
              <StatCard
                label="Owner Rating"
                value={
                  profile.owner_stats.average_rating
                    ? `${profile.owner_stats.average_rating.toFixed(1)} ★`
                    : "No ratings yet"
                }
                hint={`${profile.owner_stats.completed_count} rentals · ${profile.owner_stats.active_listings_count} listings`}
                tone="primary"
                icon={<StarIcon size={16} />}
              />
              <StatCard
                label="Renter Rating"
                value={
                  profile.renter_stats.average_rating
                    ? `${profile.renter_stats.average_rating.toFixed(1)} ★`
                    : "No ratings yet"
                }
                hint={`${profile.renter_stats.completed_count} completed · ${profile.renter_stats.review_count} reviews`}
                tone="success"
                icon={<ShieldCheckIcon size={16} />}
              />
              {profile.partner_stats ? (
                <StatCard
                  label="Courier Rating"
                  value={
                    profile.partner_stats.average_rating
                      ? `${profile.partner_stats.average_rating.toFixed(1)} ★`
                      : "No ratings yet"
                  }
                  hint={`${profile.partner_stats.completed_count} deliveries · ${profile.partner_stats.review_count} reviews`}
                  tone="neutral"
                />
              ) : null}
            </div>

            <Card
              title="Public Post-Rental Reviews"
              subtitle="Only verified reviews after completed rentals appear here."
            >
              {profile.reviews.length === 0 ? (
                <p className="text-xs text-[#737373]">No public reviews yet.</p>
              ) : (
                <div className="space-y-3">
                  {profile.reviews.map((rev) => (
                    <div
                      key={rev.id}
                      className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-3.5 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="font-bold text-[#242424]">{rev.reviewer_name}</span>
                          <span className="ml-2 text-[#737373]">
                            reviewed as {rev.reviewee_role.replace("_", " ")}
                          </span>
                        </div>
                        <Badge tone="primary">{rev.overall_rating} / 5 ★</Badge>
                      </div>
                      <p className="mt-1.5 text-sm text-[#242424]">{rev.comment}</p>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </>
        )}
      </main>
    </div>
  );
}
