"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Alert, Badge, Button, Card, Input, useAuth } from "@anytime/design-system";
import type {
  ConditionStage,
  Dispute,
  DisputeCategory,
  EvidenceMissingReason,
  ItemMediaType,
  RentalAgreement,
  RentalEvidence,
  RentalEvidenceCheckpoint,
  RentalReview,
} from "@anytime/shared-types";

export interface EvidenceDisputesPanelProps {
  rental: RentalAgreement;
  onRentalUpdated?: () => void;
}

const DISPUTE_CATEGORIES: Array<{ value: DisputeCategory; label: string }> = [
  { value: "ITEM_DAMAGED", label: "Item damaged" },
  { value: "CONDITION_MISMATCH", label: "Condition different from listing" },
  { value: "MISSING_ACCESSORIES", label: "Missing accessories / components" },
  { value: "ITEM_NOT_RETURNED", label: "Item not returned" },
  { value: "LATE_RETURN", label: "Late return" },
  { value: "DELIVERY_DAMAGE", label: "Delivery damage" },
  { value: "DELIVERY_FAILURE", label: "Delivery failure" },
  { value: "INCOMPLETE_HANDOVER", label: "Incorrect or incomplete handover" },
  { value: "OTHER", label: "Other" },
];

export function EvidenceDisputesPanel({
  rental,
  onRentalUpdated,
}: EvidenceDisputesPanelProps) {
  const { user, client } = useAuth();
  const [checkpoints, setCheckpoints] = useState<RentalEvidenceCheckpoint[]>([]);
  const [reviews, setReviews] = useState<RentalReview[]>([]);
  const [disputes, setDisputes] = useState<Dispute[]>([]);
  const [previewUrls, setPreviewUrls] = useState<
    Record<string, { url: string; mediaType: ItemMediaType }>
  >({});

  const [stageSelect, setStageSelect] = useState<ConditionStage>("PRE_HANDOVER");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [description, setDescription] = useState("");
  const [conditionNotes, setConditionNotes] = useState("");
  const [accessoriesNotes, setAccessoriesNotes] = useState("");
  const [defectsNotes, setDefectsNotes] = useState("");
  const [uploadStatusText, setUploadStatusText] = useState<string | null>(null);

  const [exceptionReason, setExceptionReason] =
    useState<EvidenceMissingReason>("PARTY_REFUSED");
  const [exceptionNotes, setExceptionNotes] = useState("");

  const [overallRating, setOverallRating] = useState("5");
  const [conditionRating, setConditionRating] = useState("5");
  const [communicationRating, setCommunicationRating] = useState("5");
  const [punctualityRating, setPunctualityRating] = useState("5");
  const [reviewComment, setReviewComment] = useState("");
  const [reportReasonInputs, setReportReasonInputs] = useState<
    Record<string, string>
  >({});

  const [disputeCategory, setDisputeCategory] =
    useState<DisputeCategory>("ITEM_DAMAGED");
  const [disputeTitle, setDisputeTitle] = useState("");
  const [disputeDescription, setDisputeDescription] = useState("");
  const [selectedEvidenceIds, setSelectedEvidenceIds] = useState<string[]>([]);
  const [disputeMessageInputs, setDisputeMessageInputs] = useState<
    Record<string, string>
  >({});
  const [appendFiles, setAppendFiles] = useState<Record<string, File | null>>({});

  const [acting, setActing] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setError(null);
    try {
      const [cps, revs, dsps] = await Promise.all([
        client.getRentalEvidenceCheckpoints(rental.id),
        client.getRentalReviews(rental.id),
        client.getMyDisputes(rental.id),
      ]);
      setCheckpoints(cps);
      setReviews(revs);
      setDisputes(dsps);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load evidence & disputes.",
      );
    }
  }, [client, rental.id]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  if (!user) return null;

  const isOwner = rental.owner_id === user.id;
  const myReviewExists = reviews.some((r) => r.reviewer_id === user.id);
  const canReview =
    (rental.status === "RETURNED" || rental.status === "COMPLETED") &&
    !myReviewExists;

  const allUploadedEvidence = checkpoints.flatMap((cp) =>
    cp.evidence_items.filter((ev) => ev.upload_status === "UPLOADED"),
  );

  async function handleUploadEvidence(event: FormEvent) {
    event.preventDefault();
    if (!selectedFile) return;
    setActing(true);
    setError(null);
    setNotice(null);
    setUploadStatusText("Requesting private upload URL...");
    try {
      const isVideo = selectedFile.type.startsWith("video/");
      const presigned = await client.presignRentalEvidence(rental.id, {
        stage: stageSelect,
        media_type: isVideo ? "VIDEO" : "IMAGE",
        filename: selectedFile.name,
        mime_type: selectedFile.type || "image/jpeg",
        file_size_bytes: selectedFile.size,
        captured_at: new Date().toISOString(),
        description: description || undefined,
        condition_notes: conditionNotes || undefined,
        accessories_notes: accessoriesNotes || undefined,
        visible_defects_notes: defectsNotes || undefined,
      });

      setUploadStatusText("Uploading directly to private storage...");
      try {
        await client.uploadFileToPresignedUrl(presigned, selectedFile);
      } catch (uploadErr) {
        await client.confirmEvidenceUpload(presigned.evidence_id, {
          mark_failed: true,
        });
        throw uploadErr;
      }

      setUploadStatusText("Confirming uploaded metadata...");
      await client.confirmEvidenceUpload(presigned.evidence_id, {
        description: description || undefined,
        condition_notes: conditionNotes || undefined,
        accessories_notes: accessoriesNotes || undefined,
        visible_defects_notes: defectsNotes || undefined,
      });

      setSelectedFile(null);
      setDescription("");
      setConditionNotes("");
      setAccessoriesNotes("");
      setDefectsNotes("");
      setUploadStatusText(null);
      setNotice(`Condition evidence uploaded to ${stageSelect}.`);
      await loadAll();
    } catch (err) {
      setUploadStatusText(null);
      setError(err instanceof Error ? err.message : "Evidence upload failed.");
    } finally {
      setActing(false);
    }
  }

  async function handlePreview(ev: RentalEvidence) {
    setError(null);
    try {
      const signed = await client.getEvidenceDownloadUrl(ev.id);
      setPreviewUrls((prev) => ({
        ...prev,
        [ev.id]: { url: signed.download_url, mediaType: ev.media_type },
      }));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load signed preview URL.",
      );
    }
  }

  async function handleDelete(evidenceId: string) {
    setActing(true);
    setError(null);
    setNotice(null);
    try {
      await client.deleteEvidence(evidenceId);
      setNotice("Pre-lock evidence deleted.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    } finally {
      setActing(false);
    }
  }

  async function handleConfirmCheckpoint(stage: ConditionStage) {
    setActing(true);
    setError(null);
    setNotice(null);
    try {
      await client.confirmEvidenceCheckpoint(rental.id, stage);
      setNotice(`${stage} evidence submission confirmed.`);
      await loadAll();
      onRentalUpdated?.();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Checkpoint confirmation failed.",
      );
    } finally {
      setActing(false);
    }
  }

  async function handleRecordException(stage: ConditionStage) {
    if (!exceptionNotes.trim()) return;
    setActing(true);
    setError(null);
    try {
      await client.recordEvidenceException(
        rental.id,
        stage,
        exceptionReason,
        exceptionNotes.trim(),
      );
      setExceptionNotes("");
      setNotice(`${stage} missing/exception status recorded.`);
      await loadAll();
      onRentalUpdated?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record exception.");
    } finally {
      setActing(false);
    }
  }

  async function handleSubmitReview(event: FormEvent) {
    event.preventDefault();
    setActing(true);
    setError(null);
    try {
      await client.createRentalReview(rental.id, {
        overall_rating: Number(overallRating),
        condition_rating: Number(conditionRating),
        communication_rating: Number(communicationRating),
        punctuality_rating: Number(punctualityRating),
        comment: reviewComment.trim(),
      });
      setReviewComment("");
      setNotice("Post-rental review submitted.");
      await loadAll();
      onRentalUpdated?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit review.");
    } finally {
      setActing(false);
    }
  }

  async function handleOpenDispute(event: FormEvent) {
    event.preventDefault();
    setActing(true);
    setError(null);
    try {
      await client.createDispute({
        rental_id: rental.id,
        category: disputeCategory,
        title: disputeTitle.trim(),
        description: disputeDescription.trim(),
        evidence_ids: selectedEvidenceIds,
      });
      setDisputeTitle("");
      setDisputeDescription("");
      setSelectedEvidenceIds([]);
      setNotice("Dispute opened and linked to Rental ID.");
      await loadAll();
      onRentalUpdated?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to open dispute.");
    } finally {
      setActing(false);
    }
  }

  async function handleAppendDisputeEvidence(dispute: Dispute) {
    const file = appendFiles[dispute.id];
    if (!file) return;
    setActing(true);
    setError(null);
    try {
      const isVideo = file.type.startsWith("video/");
      const presigned = await client.presignRentalEvidence(rental.id, {
        stage: "POST_RETURN",
        media_type: isVideo ? "VIDEO" : "IMAGE",
        filename: file.name,
        mime_type: file.type || "image/jpeg",
        file_size_bytes: file.size,
        captured_at: new Date().toISOString(),
        is_append_only: true,
        dispute_id: dispute.id,
        description: `Append-only dispute evidence for ${dispute.dispute_code}`,
      });
      await client.uploadFileToPresignedUrl(presigned, file);
      await client.confirmEvidenceUpload(presigned.evidence_id);
      await client.attachDisputeEvidence(
        dispute.id,
        presigned.evidence_id,
        "Additional dispute evidence",
      );
      setAppendFiles((prev) => ({ ...prev, [dispute.id]: null }));
      setNotice(`Additional evidence attached to ${dispute.dispute_code}.`);
      await loadAll();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to upload dispute evidence.",
      );
    } finally {
      setActing(false);
    }
  }

  return (
    <div className="space-y-4">
      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      <Card
        title="Condition Evidence Checkpoints (MinIO Private Storage)"
        subtitle="PRE_HANDOVER and POST_RETURN photo/video proof — separated by Owner, Renter & Delivery Partner"
      >
        <div className="space-y-4">
          {checkpoints.map((cp) => {
            const myConfirmed = isOwner
              ? !!cp.owner_submitted_at
              : !!cp.renter_submitted_at;
            const myLocked =
              !!cp.locked_at ||
              (isOwner ? !!cp.owner_locked_at : !!cp.renter_locked_at);
            return (
              <div
                key={cp.id}
                className="rounded-md border border-[#DCE1E5] bg-[#F2F4F5] p-3 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-[#172B40]">
                    {cp.stage} Checkpoint
                  </span>
                  <Badge
                    tone={
                      cp.status === "LOCKED" || cp.status === "SUBMITTED"
                        ? "success"
                        : cp.status === "MISSING_EXCEPTION"
                          ? "neutral"
                          : "accent"
                    }
                  >
                    {cp.status}
                  </Badge>
                </div>
                <p className="mt-1 text-xs text-[#34495E]">
                  Owner Photos: {cp.owner_uploaded_photos}/{cp.min_photo_count}+{" "}
                  {cp.owner_submitted_at
                    ? cp.owner_locked_at
                      ? "(Confirmed & Locked)"
                      : "(Confirmed)"
                    : cp.owner_locked_at
                      ? "(Locked — Missing)"
                      : "(Pending)"}{" "}
                  • Renter Photos: {cp.renter_uploaded_photos}/
                  {cp.min_photo_count}+{" "}
                  {cp.renter_submitted_at
                    ? cp.renter_locked_at
                      ? "(Confirmed & Locked)"
                      : "(Confirmed)"
                    : cp.renter_locked_at
                      ? "(Locked — Missing)"
                      : "(Pending)"}
                </p>
                {cp.exception_reason && (
                  <p className="mt-1 text-xs text-[#B9382C]">
                    Exception Recorded: {cp.exception_reason}
                    {cp.exception_notes ? ` — ${cp.exception_notes}` : ""}
                  </p>
                )}

                {cp.evidence_items.length > 0 && (
                  <div className="mt-3 space-y-2">
                    {cp.evidence_items.map((ev) => (
                      <div
                        key={ev.id}
                        className="rounded border border-[#DCE1E5] bg-white p-2 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-[#172B40]">
                            [{ev.submitter_role}] {ev.safe_filename} ({ev.media_type})
                            {ev.is_append_only ? " • APPEND-ONLY" : ""}
                          </span>
                          <Badge
                            tone={
                              ev.upload_status === "UPLOADED" ? "success" : "neutral"
                            }
                          >
                            {ev.upload_status}
                          </Badge>
                        </div>
                        {(ev.condition_notes ||
                          ev.accessories_notes ||
                          ev.visible_defects_notes) && (
                          <p className="mt-1 text-[#34495E]">
                            {ev.condition_notes ? `Condition: ${ev.condition_notes}. ` : ""}
                            {ev.accessories_notes
                              ? `Accessories: ${ev.accessories_notes}. `
                              : ""}
                            {ev.visible_defects_notes
                              ? `Defects: ${ev.visible_defects_notes}.`
                              : ""}
                          </p>
                        )}
                        <div className="mt-2 flex flex-wrap gap-2">
                          {ev.upload_status === "UPLOADED" && (
                            <Button
                              variant="outline"
                              disabled={acting}
                              onClick={() => void handlePreview(ev)}
                            >
                              Preview Private Media
                            </Button>
                          )}
                          {ev.submitted_by_user_id === user.id &&
                            !ev.is_locked &&
                            !ev.is_append_only &&
                            !myLocked && (
                              <Button
                                variant="outline"
                                disabled={acting}
                                onClick={() => void handleDelete(ev.id)}
                              >
                                Delete
                              </Button>
                            )}
                        </div>
                        {previewUrls[ev.id] && (
                          <div className="mt-2">
                            {previewUrls[ev.id].mediaType === "VIDEO" ? (
                              <video
                                controls
                                src={previewUrls[ev.id].url}
                                className="max-h-48 rounded border border-[#DCE1E5]"
                              />
                            ) : (
                              // eslint-disable-next-line @next/next/no-img-element
                              <img
                                src={previewUrls[ev.id].url}
                                alt={ev.safe_filename}
                                className="max-h-48 rounded border border-[#DCE1E5]"
                              />
                            )}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {!cp.locked_at && rental.status !== "CANCELLED" && (
                  <div className="mt-3 flex flex-wrap items-end gap-2">
                    {!myConfirmed && !myLocked && (
                      <Button
                        variant="accent"
                        disabled={acting}
                        onClick={() => void handleConfirmCheckpoint(cp.stage)}
                      >
                        Confirm My {cp.stage} Submission
                      </Button>
                    )}
                    <select
                      value={exceptionReason}
                      onChange={(e) =>
                        setExceptionReason(
                          e.target.value as EvidenceMissingReason,
                        )
                      }
                      className="rounded border border-[#DCE1E5] bg-white px-2 py-1.5 text-xs text-[#252B32]"
                    >
                      <option value="OWNER_MISSING">Owner did not submit</option>
                      <option value="RENTER_MISSING">Renter did not submit</option>
                      <option value="PARTY_REFUSED">Party refused</option>
                      <option value="UPLOAD_FAILED">Upload failed</option>
                    </select>
                    <Input
                      label="Exception Note"
                      value={exceptionNotes}
                      onChange={(e) => setExceptionNotes(e.target.value)}
                      placeholder="Explain missing evidence"
                    />
                    <Button
                      variant="outline"
                      disabled={acting || exceptionNotes.trim().length < 3}
                      onClick={() => void handleRecordException(cp.stage)}
                    >
                      Record Exception
                    </Button>
                  </div>
                )}
              </div>
            );
          })}

          {rental.status !== "CANCELLED" && (
            <form
              onSubmit={handleUploadEvidence}
              className="space-y-3 rounded-md border border-[#DCE1E5] bg-white p-3"
            >
              <p className="text-xs font-semibold uppercase tracking-wide text-[#172B40]">
                Upload Condition Photo or Short Video
              </p>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#34495E]">
                    Checkpoint Stage
                  </label>
                  <select
                    value={stageSelect}
                    onChange={(e) =>
                      setStageSelect(e.target.value as ConditionStage)
                    }
                    className="w-full rounded-md border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
                  >
                    <option value="PRE_HANDOVER">PRE_HANDOVER</option>
                    <option value="POST_RETURN">POST_RETURN</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#34495E]">
                    Photo / Video File
                  </label>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime"
                    onChange={(e) =>
                      setSelectedFile(e.target.files?.[0] ?? null)
                    }
                    className="block w-full text-xs text-[#252B32]"
                  />
                </div>
                <Input
                  label="Item Condition Notes"
                  value={conditionNotes}
                  onChange={(e) => setConditionNotes(e.target.value)}
                  placeholder="Clean lens & body"
                />
                <Input
                  label="Accessories Included"
                  value={accessoriesNotes}
                  onChange={(e) => setAccessoriesNotes(e.target.value)}
                  placeholder="Battery, strap, charger"
                />
                <Input
                  label="Visible Defects"
                  value={defectsNotes}
                  onChange={(e) => setDefectsNotes(e.target.value)}
                  placeholder="Minor scuff on corner"
                />
                <Input
                  label="Description"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Angle / overview note"
                />
              </div>
              {uploadStatusText && (
                <p className="text-xs text-[#D99A36]">{uploadStatusText}</p>
              )}
              <Button
                type="submit"
                variant="primary"
                disabled={acting || !selectedFile}
              >
                Upload Evidence to Private Storage
              </Button>
            </form>
          )}
        </div>
      </Card>

      <Card
        title="Post-Rental Reviews"
        subtitle="Available only after Rental reaches RETURNED; moderation supported"
      >
        <div className="space-y-3">
          {canReview && (
            <form
              onSubmit={handleSubmitReview}
              className="space-y-3 rounded border border-[#DCE1E5] bg-[#F2F4F5] p-3"
            >
              <div className="grid gap-2 sm:grid-cols-4">
                <Input
                  label="Overall (1-5)"
                  type="number"
                  min={1}
                  max={5}
                  value={overallRating}
                  onChange={(e) => setOverallRating(e.target.value)}
                  required
                />
                <Input
                  label="Condition (1-5)"
                  type="number"
                  min={1}
                  max={5}
                  value={conditionRating}
                  onChange={(e) => setConditionRating(e.target.value)}
                />
                <Input
                  label="Communication"
                  type="number"
                  min={1}
                  max={5}
                  value={communicationRating}
                  onChange={(e) => setCommunicationRating(e.target.value)}
                />
                <Input
                  label="Punctuality"
                  type="number"
                  min={1}
                  max={5}
                  value={punctualityRating}
                  onChange={(e) => setPunctualityRating(e.target.value)}
                />
              </div>
              <Input
                label="Written Feedback"
                value={reviewComment}
                onChange={(e) => setReviewComment(e.target.value)}
                placeholder="Share rental experience"
                required
              />
              <Button type="submit" variant="primary" disabled={acting}>
                Submit Post-Rental Review
              </Button>
            </form>
          )}

          {reviews.length === 0 ? (
            <p className="text-xs text-[#5C6873]">
              No reviews submitted for this rental yet.
            </p>
          ) : (
            reviews.map((rev) => (
              <div
                key={rev.id}
                className="rounded border border-[#DCE1E5] bg-white p-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-[#172B40]">
                    {rev.reviewer_name} ({rev.reviewer_role}) → {rev.overall_rating}
                    /5 ★
                  </span>
                  <Badge tone="neutral">{rev.moderation_status}</Badge>
                </div>
                <p className="mt-1 text-[#252B32]">{rev.comment}</p>
                {rev.reviewer_id !== user.id && (
                  <div className="mt-2 flex flex-wrap items-end gap-2">
                    <Input
                      label="Report Reason"
                      value={reportReasonInputs[rev.id] ?? ""}
                      onChange={(e) =>
                        setReportReasonInputs((prev) => ({
                          ...prev,
                          [rev.id]: e.target.value,
                        }))
                      }
                      placeholder="Abuse / spam / policy violation"
                    />
                    <Button
                      variant="outline"
                      disabled={
                        acting || !(reportReasonInputs[rev.id] ?? "").trim()
                      }
                      onClick={() =>
                        void client
                          .reportReview(
                            rev.id,
                            reportReasonInputs[rev.id] ?? "",
                          )
                          .then(() => {
                            setReportReasonInputs((prev) => ({
                              ...prev,
                              [rev.id]: "",
                            }));
                            setNotice("Review reported for Admin moderation.");
                            return loadAll();
                          })
                          .catch((e) =>
                            setError(
                              e instanceof Error
                                ? e.message
                                : "Failed to report review.",
                            ),
                          )
                      }
                    >
                      Report Review
                    </Button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </Card>

      <Card
        title="Disputes & Case Thread"
        subtitle={`Structured disputes tied to ${rental.rental_code} and condition evidence`}
      >
        <div className="space-y-4">
          {disputes.map((dsp) => (
            <div
              key={dsp.id}
              className="rounded-md border border-[#DCE1E5] bg-[#F2F4F5] p-3 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-[#172B40]">
                  {dsp.dispute_code} • {dsp.category} — {dsp.title}
                </span>
                <Badge
                  tone={
                    dsp.status === "RESOLVED"
                      ? "success"
                      : dsp.status === "REJECTED" || dsp.status === "CLOSED"
                        ? "neutral"
                        : "accent"
                  }
                >
                  {dsp.status}
                </Badge>
              </div>
              <p className="mt-1 text-[#252B32]">{dsp.description}</p>
              {dsp.additional_info_prompt && (
                <p className="mt-2 rounded bg-white p-2 text-[#8A5B12]">
                  Admin requested additional info (
                  {dsp.additional_info_requested_from ?? "PARTICIPANTS"}):{" "}
                  {dsp.additional_info_prompt}
                </p>
              )}
              {dsp.resolution_summary && (
                <p className="mt-2 rounded bg-white p-2 text-[#1E7E4E]">
                  Resolution Decision: {dsp.resolution_summary}
                </p>
              )}
              <p className="mt-2 text-[#5C6873]">
                Attached Evidence: {dsp.evidence_links.length} item(s)
              </p>

              <div className="mt-2 space-y-1">
                {dsp.messages.map((m) => (
                  <div key={m.id} className="rounded bg-white px-2 py-1.5">
                    <span className="font-semibold text-[#172B40]">
                      [{m.sender_role}]
                    </span>{" "}
                    <span>{m.message_text}</span>
                  </div>
                ))}
              </div>

              {dsp.status !== "CLOSED" && dsp.status !== "REJECTED" && (
                <div className="mt-3 space-y-2">
                  <div className="flex flex-wrap items-end gap-2">
                    <Input
                      label="Message"
                      value={disputeMessageInputs[dsp.id] ?? ""}
                      onChange={(e) =>
                        setDisputeMessageInputs((prev) => ({
                          ...prev,
                          [dsp.id]: e.target.value,
                        }))
                      }
                      placeholder="Reply on dispute thread"
                    />
                    <Button
                      variant="primary"
                      disabled={
                        acting || !(disputeMessageInputs[dsp.id] ?? "").trim()
                      }
                      onClick={() =>
                        void client
                          .postDisputeMessage(
                            dsp.id,
                            disputeMessageInputs[dsp.id] ?? "",
                          )
                          .then(() => {
                            setDisputeMessageInputs((prev) => ({
                              ...prev,
                              [dsp.id]: "",
                            }));
                            return loadAll();
                          })
                          .catch((e) =>
                            setError(
                              e instanceof Error
                                ? e.message
                                : "Failed to send message.",
                            ),
                          )
                      }
                    >
                      Send Message
                    </Button>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      type="file"
                      accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime"
                      onChange={(e) =>
                        setAppendFiles((prev) => ({
                          ...prev,
                          [dsp.id]: e.target.files?.[0] ?? null,
                        }))
                      }
                      className="text-xs text-[#252B32]"
                    />
                    <Button
                      variant="outline"
                      disabled={acting || !appendFiles[dsp.id]}
                      onClick={() => void handleAppendDisputeEvidence(dsp)}
                    >
                      Upload Append-Only Evidence
                    </Button>
                  </div>
                </div>
              )}
            </div>
          ))}

          <form
            onSubmit={handleOpenDispute}
            className="space-y-3 rounded-md border border-[#DCE1E5] bg-white p-3"
          >
            <p className="text-xs font-semibold uppercase tracking-wide text-[#172B40]">
              Open a Dispute
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-[#34495E]">
                  Category
                </label>
                <select
                  value={disputeCategory}
                  onChange={(e) =>
                    setDisputeCategory(e.target.value as DisputeCategory)
                  }
                  className="w-full rounded-md border border-[#DCE1E5] bg-white px-3 py-2 text-sm text-[#252B32]"
                >
                  {DISPUTE_CATEGORIES.map((cat) => (
                    <option key={cat.value} value={cat.value}>
                      {cat.label}
                    </option>
                  ))}
                </select>
              </div>
              <Input
                label="Dispute Title"
                value={disputeTitle}
                onChange={(e) => setDisputeTitle(e.target.value)}
                placeholder="Brief summary of issue"
                required
              />
            </div>
            <Input
              label="Detailed Description"
              value={disputeDescription}
              onChange={(e) => setDisputeDescription(e.target.value)}
              placeholder="Explain what happened and reference checkpoints"
              required
            />
            {allUploadedEvidence.length > 0 && (
              <div className="space-y-1 text-xs text-[#34495E]">
                <p className="font-medium">Attach Existing Uploaded Evidence:</p>
                <div className="flex flex-wrap gap-2">
                  {allUploadedEvidence.map((ev) => {
                    const checked = selectedEvidenceIds.includes(ev.id);
                    return (
                      <label
                        key={ev.id}
                        className="inline-flex items-center gap-1 rounded border border-[#DCE1E5] px-2 py-1"
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) =>
                            setSelectedEvidenceIds((prev) =>
                              e.target.checked
                                ? [...prev, ev.id]
                                : prev.filter((id) => id !== ev.id),
                            )
                          }
                        />
                        {ev.stage} [{ev.submitter_role}] {ev.safe_filename}
                      </label>
                    );
                  })}
                </div>
              </div>
            )}
            <Button type="submit" variant="accent" disabled={acting}>
              Submit Dispute for Admin Review
            </Button>
          </form>
        </div>
      </Card>
    </div>
  );
}
