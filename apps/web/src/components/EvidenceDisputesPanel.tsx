"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  Badge,
  Button,
  CameraIcon,
  Card,
  CheckCircleIcon,
  EmptyState,
  Input,
  MessageSquareIcon,
  ShieldCheckIcon,
  StarIcon,
  TrashIcon,
  UploadCloudIcon,
  useAuth,
} from "@anytime/design-system";
import type {
  ConditionStage,
  DeliveryJob,
  Dispute,
  DisputeCategory,
  EvidenceMissingReason,
  ItemMediaType,
  RentalAgreement,
  RentalEvidence,
  RentalEvidenceCheckpoint,
  RentalReview,
  ReviewSubjectRole,
} from "@anytime/shared-types";

export interface EvidenceDisputesPanelProps {
  rental: RentalAgreement;
  deliveryJobs?: DeliveryJob[];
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
  deliveryJobs = [],
  onRentalUpdated,
}: EvidenceDisputesPanelProps) {
  const { user, client } = useAuth();
  const [checkpoints, setCheckpoints] = useState<RentalEvidenceCheckpoint[]>(
    [],
  );
  const [reviews, setReviews] = useState<RentalReview[]>([]);
  const [disputes, setDisputes] = useState<Dispute[]>([]);
  const [previewUrls, setPreviewUrls] = useState<
    Record<string, { url: string; mediaType: ItemMediaType }>
  >({});

  const [stageSelect, setStageSelect] =
    useState<ConditionStage>("PRE_HANDOVER");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [localFilePreview, setLocalFilePreview] = useState<string | null>(null);
  const [description, setDescription] = useState("");
  const [conditionNotes, setConditionNotes] = useState("");
  const [accessoriesNotes, setAccessoriesNotes] = useState("");
  const [defectsNotes, setDefectsNotes] = useState("");
  const [uploadStatusText, setUploadStatusText] = useState<string | null>(null);

  const [exceptionReason, setExceptionReason] =
    useState<EvidenceMissingReason>("PARTY_REFUSED");
  const [exceptionNotes, setExceptionNotes] = useState("");

  const assignedJob = deliveryJobs.find((j) => Boolean(j.assigned_partner));
  const [reviewTargetRole, setReviewTargetRole] = useState<ReviewSubjectRole>(
    rental.owner_id === user?.id ? "RENTER" : "OWNER",
  );
  const [overallRating, setOverallRating] = useState("5");
  const [conditionRating, setConditionRating] = useState("5");
  const [communicationRating, setCommunicationRating] = useState("5");
  const [punctualityRating, setPunctualityRating] = useState("5");
  const [timelinessRating, setTimelinessRating] = useState("5");
  const [professionalismRating, setProfessionalismRating] = useState("5");
  const [itemHandlingRating, setItemHandlingRating] = useState("5");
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
  const [appendFiles, setAppendFiles] = useState<Record<string, File | null>>(
    {},
  );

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
        err instanceof Error
          ? err.message
          : "Failed to load evidence & disputes.",
      );
    }
  }, [client, rental.id]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!selectedFile || !selectedFile.type.startsWith("image/")) {
      setLocalFilePreview(null);
      return;
    }
    const url = URL.createObjectURL(selectedFile);
    setLocalFilePreview(url);
    return () => URL.revokeObjectURL(url);
  }, [selectedFile]);

  if (!user) return null;

  const isOwner = rental.owner_id === user.id;
  const counterpartyRole: ReviewSubjectRole = isOwner ? "RENTER" : "OWNER";
  const myCounterpartyReviewExists = reviews.some(
    (r) => r.reviewer_id === user.id && r.reviewee_role !== "DELIVERY_PARTNER",
  );
  const myPartnerReviewExists = reviews.some(
    (r) => r.reviewer_id === user.id && r.reviewee_role === "DELIVERY_PARTNER",
  );
  const canReviewCounterparty =
    (rental.status === "RETURNED" || rental.status === "COMPLETED") &&
    !myCounterpartyReviewExists;
  const canReviewPartner =
    (rental.status === "RETURNED" || rental.status === "COMPLETED") &&
    Boolean(assignedJob) &&
    !myPartnerReviewExists;
  const canReview = canReviewCounterparty || canReviewPartner;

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
        err instanceof Error
          ? err.message
          : "Failed to load signed preview URL.",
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
      setError(
        err instanceof Error ? err.message : "Failed to record exception.",
      );
    } finally {
      setActing(false);
    }
  }

  async function handleSubmitReview(event: FormEvent) {
    event.preventDefault();
    setActing(true);
    setError(null);
    try {
      const target =
        (!canReviewCounterparty && canReviewPartner) ||
        (reviewTargetRole === "DELIVERY_PARTNER" && canReviewPartner)
          ? "DELIVERY_PARTNER"
          : counterpartyRole;
      await client.createRentalReview(
        rental.id,
        target === "DELIVERY_PARTNER" && assignedJob
          ? {
              target_role: "DELIVERY_PARTNER",
              delivery_job_id: assignedJob.id,
              overall_rating: Number(overallRating),
              timeliness_rating: Number(timelinessRating),
              professionalism_rating: Number(professionalismRating),
              item_handling_rating: Number(itemHandlingRating),
              comment: reviewComment.trim(),
            }
          : {
              target_role: counterpartyRole,
              overall_rating: Number(overallRating),
              condition_rating: Number(conditionRating),
              communication_rating: Number(communicationRating),
              punctuality_rating: Number(punctualityRating),
              comment: reviewComment.trim(),
            },
      );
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
    <div className="space-y-6">
      {notice && <Alert tone="success">{notice}</Alert>}
      {error && <Alert tone="error">{error}</Alert>}

      <Card
        title="Condition Evidence Checkpoints"
        subtitle="Encrypted private MinIO storage for PRE_HANDOVER and POST_RETURN proof — separated by Owner, Renter & Delivery Partner"
      >
        <div className="space-y-5">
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
                className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-4 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EAEAEA] pb-3">
                  <div className="flex items-center gap-2">
                    <CameraIcon size={16} className="text-[#242424]" />
                    <span className="font-bold text-[#242424]">
                      {cp.stage} Checkpoint
                    </span>
                  </div>
                  <Badge
                    tone={
                      cp.status === "LOCKED" || cp.status === "SUBMITTED"
                        ? "success"
                        : cp.status === "MISSING_EXCEPTION"
                          ? "danger"
                          : "accent"
                    }
                  >
                    {cp.status}
                  </Badge>
                </div>

                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <div className="rounded-lg border border-[#EAEAEA] bg-white p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[#242424]">
                        Owner Evidence
                      </span>
                      <Badge
                        tone={
                          cp.owner_submitted_at
                            ? "success"
                            : cp.owner_locked_at
                              ? "danger"
                              : "neutral"
                        }
                      >
                        {cp.owner_submitted_at
                          ? cp.owner_locked_at
                            ? "Confirmed & Locked"
                            : "Confirmed"
                          : cp.owner_locked_at
                            ? "Locked (Missing)"
                            : "Pending"}
                      </Badge>
                    </div>
                    <p className="mt-1 text-[#737373]">
                      Uploaded: {cp.owner_uploaded_photos}/{cp.min_photo_count}+
                      required photos
                    </p>
                  </div>

                  <div className="rounded-lg border border-[#EAEAEA] bg-white p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[#242424]">
                        Renter Evidence
                      </span>
                      <Badge
                        tone={
                          cp.renter_submitted_at
                            ? "success"
                            : cp.renter_locked_at
                              ? "danger"
                              : "neutral"
                        }
                      >
                        {cp.renter_submitted_at
                          ? cp.renter_locked_at
                            ? "Confirmed & Locked"
                            : "Confirmed"
                          : cp.renter_locked_at
                            ? "Locked (Missing)"
                            : "Pending"}
                      </Badge>
                    </div>
                    <p className="mt-1 text-[#737373]">
                      Uploaded: {cp.renter_uploaded_photos}/
                      {cp.min_photo_count}+ required photos
                    </p>
                  </div>
                </div>

                {cp.exception_reason && (
                  <Alert tone="error" className="mt-3">
                    Exception Recorded: {cp.exception_reason}
                    {cp.exception_notes ? ` — ${cp.exception_notes}` : ""}
                  </Alert>
                )}

                {cp.evidence_items.length > 0 && (
                  <div className="mt-3 grid gap-2.5 sm:grid-cols-2">
                    {cp.evidence_items.map((ev) => (
                      <div
                        key={ev.id}
                        className="rounded-xl border border-[#EAEAEA] bg-white p-3 text-xs shadow-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="truncate font-semibold text-[#242424]">
                            [{ev.submitter_role}] {ev.safe_filename}
                          </span>
                          <Badge
                            tone={
                              ev.upload_status === "UPLOADED"
                                ? "success"
                                : "neutral"
                            }
                          >
                            {ev.media_type} • {ev.upload_status}
                          </Badge>
                        </div>
                        {ev.is_append_only && (
                          <span className="mt-1 inline-block text-[10px] font-semibold uppercase tracking-wide text-[#D99B00]">
                            Append-Only Dispute Record
                          </span>
                        )}
                        {(ev.condition_notes ||
                          ev.accessories_notes ||
                          ev.visible_defects_notes) && (
                          <p className="mt-1.5 text-[#242424]">
                            {ev.condition_notes
                              ? `Condition: ${ev.condition_notes}. `
                              : ""}
                            {ev.accessories_notes
                              ? `Accessories: ${ev.accessories_notes}. `
                              : ""}
                            {ev.visible_defects_notes
                              ? `Defects: ${ev.visible_defects_notes}.`
                              : ""}
                          </p>
                        )}
                        <div className="mt-2.5 flex flex-wrap gap-2">
                          {ev.upload_status === "UPLOADED" && (
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={acting}
                              onClick={() => void handlePreview(ev)}
                            >
                              View Signed Media
                            </Button>
                          )}
                          {ev.submitted_by_user_id === user.id &&
                            !ev.is_locked &&
                            !ev.is_append_only &&
                            !myLocked && (
                              <Button
                                variant="ghost"
                                size="sm"
                                disabled={acting}
                                onClick={() => void handleDelete(ev.id)}
                                className="text-[#B9382C]"
                              >
                                <TrashIcon size={13} /> Delete
                              </Button>
                            )}
                        </div>
                        {previewUrls[ev.id] && (
                          <div className="mt-2.5 overflow-hidden rounded-lg border border-[#EAEAEA]">
                            {previewUrls[ev.id].mediaType === "VIDEO" ? (
                              <video
                                controls
                                src={previewUrls[ev.id].url}
                                className="max-h-52 w-full bg-black object-contain"
                              />
                            ) : (
                              // eslint-disable-next-line @next/next/no-img-element
                              <img
                                src={previewUrls[ev.id].url}
                                alt={ev.safe_filename}
                                className="max-h-52 w-full object-cover"
                              />
                            )}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {!cp.locked_at && rental.status !== "CANCELLED" && (
                  <div className="mt-4 flex flex-wrap items-end gap-2.5 border-t border-[#EAEAEA] pt-3">
                    {!myConfirmed && !myLocked && (
                      <Button
                        variant="accent"
                        size="sm"
                        disabled={acting}
                        onClick={() => void handleConfirmCheckpoint(cp.stage)}
                      >
                        <CheckCircleIcon size={14} /> Confirm My {cp.stage}{" "}
                        Submission
                      </Button>
                    )}
                    <select
                      value={exceptionReason}
                      onChange={(e) =>
                        setExceptionReason(
                          e.target.value as EvidenceMissingReason,
                        )
                      }
                      className="rounded-lg border border-[#EAEAEA] bg-white px-2.5 py-1.5 text-xs text-[#242424]"
                    >
                      <option value="OWNER_MISSING">Owner did not submit</option>
                      <option value="RENTER_MISSING">
                        Renter did not submit
                      </option>
                      <option value="PARTY_REFUSED">Party refused</option>
                      <option value="UPLOAD_FAILED">Upload failed</option>
                    </select>
                    <input
                      value={exceptionNotes}
                      onChange={(e) => setExceptionNotes(e.target.value)}
                      placeholder="Missing evidence exception note..."
                      className="min-w-[180px] flex-1 rounded-lg border border-[#EAEAEA] bg-white px-3 py-1.5 text-xs text-[#242424]"
                    />
                    <Button
                      variant="outline"
                      size="sm"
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
              className="space-y-4 rounded-xl border border-[#EAEAEA] bg-white p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-bold text-[#242424]">
                    Upload Condition Photo or Short Video
                  </p>
                  <p className="text-xs text-[#737373]">
                    Direct-to-MinIO presigned upload (JPEG, PNG, WebP, MP4,
                    WebM, MOV)
                  </p>
                </div>
                <select
                  value={stageSelect}
                  onChange={(e) =>
                    setStageSelect(e.target.value as ConditionStage)
                  }
                  className="rounded-lg border border-[#EAEAEA] bg-[#FFF9E8] px-3 py-1.5 text-xs font-semibold text-[#242424]"
                >
                  <option value="PRE_HANDOVER">Stage: PRE_HANDOVER</option>
                  <option value="POST_RETURN">Stage: POST_RETURN</option>
                </select>
              </div>

              <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#E9AD16] bg-[#FFF9E8] p-5 text-center transition hover:border-[#242424]">
                <UploadCloudIcon size={24} className="text-[#242424]" />
                <span className="mt-2 text-xs font-semibold text-[#242424]">
                  {selectedFile
                    ? `Selected: ${selectedFile.name} (${Math.round(selectedFile.size / 1024)} KB)`
                    : "Click to choose condition photo or short video"}
                </span>
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime"
                  onChange={(e) =>
                    setSelectedFile(e.target.files?.[0] ?? null)
                  }
                  className="hidden"
                />
              </label>

              {localFilePreview && (
                <div className="overflow-hidden rounded-lg border border-[#EAEAEA] bg-[#FFF9E8] p-2">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={localFilePreview}
                    alt="Selected local preview"
                    className="mx-auto max-h-40 rounded object-contain"
                  />
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-2">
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
                <Alert tone="info">{uploadStatusText}</Alert>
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
        subtitle="Available after Rental reaches RETURNED; reported reviews go to Admin Moderation"
      >
        <div className="space-y-4">
          {canReview && (
            <form
              onSubmit={handleSubmitReview}
              className="space-y-4 rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-4"
            >
              {canReviewCounterparty && canReviewPartner && (
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant={reviewTargetRole !== "DELIVERY_PARTNER" ? "primary" : "outline"}
                    onClick={() => setReviewTargetRole(counterpartyRole)}
                  >
                    Review {counterpartyRole}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant={reviewTargetRole === "DELIVERY_PARTNER" ? "primary" : "outline"}
                    onClick={() => setReviewTargetRole("DELIVERY_PARTNER")}
                  >
                    Review Delivery Partner ({assignedJob?.assigned_partner?.display_name})
                  </Button>
                </div>
              )}
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-[#242424]">
                  Overall Rating (
                  {reviewTargetRole === "DELIVERY_PARTNER" && canReviewPartner
                    ? "Delivery Partner"
                    : counterpartyRole}
                  )
                </p>
                <div className="mt-1.5 flex items-center gap-1.5">
                  {[1, 2, 3, 4, 5].map((score) => (
                    <button
                      key={score}
                      type="button"
                      onClick={() => setOverallRating(String(score))}
                      className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-semibold transition ${
                        Number(overallRating) >= score
                          ? "border-[#D99B00] bg-[#D99B00]/20 text-[#7A5500]"
                          : "border-[#EAEAEA] bg-white text-[#737373]"
                      }`}
                    >
                      <StarIcon size={13} /> {score}
                    </button>
                  ))}
                </div>
              </div>
              {reviewTargetRole === "DELIVERY_PARTNER" && canReviewPartner ? (
                <div className="grid gap-3 sm:grid-cols-3">
                  <Input
                    label="Timeliness (1-5)"
                    type="number"
                    min={1}
                    max={5}
                    value={timelinessRating}
                    onChange={(e) => setTimelinessRating(e.target.value)}
                  />
                  <Input
                    label="Professionalism (1-5)"
                    type="number"
                    min={1}
                    max={5}
                    value={professionalismRating}
                    onChange={(e) => setProfessionalismRating(e.target.value)}
                  />
                  <Input
                    label="Item Handling (1-5)"
                    type="number"
                    min={1}
                    max={5}
                    value={itemHandlingRating}
                    onChange={(e) => setItemHandlingRating(e.target.value)}
                  />
                </div>
              ) : (
                <div className="grid gap-3 sm:grid-cols-3">
                  <Input
                    label="Condition (1-5)"
                    type="number"
                    min={1}
                    max={5}
                    value={conditionRating}
                    onChange={(e) => setConditionRating(e.target.value)}
                  />
                  <Input
                    label="Communication (1-5)"
                    type="number"
                    min={1}
                    max={5}
                    value={communicationRating}
                    onChange={(e) => setCommunicationRating(e.target.value)}
                  />
                  <Input
                    label="Punctuality (1-5)"
                    type="number"
                    min={1}
                    max={5}
                    value={punctualityRating}
                    onChange={(e) => setPunctualityRating(e.target.value)}
                  />
                </div>
              )}
              <Input
                label="Written Feedback"
                value={reviewComment}
                onChange={(e) => setReviewComment(e.target.value)}
                placeholder="Share your honest rental experience"
                required
              />
              <Button type="submit" variant="primary" disabled={acting}>
                Submit Post-Rental Review
              </Button>
            </form>
          )}

          {reviews.length === 0 ? (
            <EmptyState
              icon={<StarIcon size={20} />}
              title="No Reviews Yet"
              description="Reviews unlock once the rental item is verified as RETURNED."
            />
          ) : (
            <div className="space-y-3">
              {reviews.map((rev) => (
                <div
                  key={rev.id}
                  className="rounded-xl border border-[#EAEAEA] bg-white p-4 text-xs shadow-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-[#242424]">
                      {rev.reviewer_name} ({rev.reviewer_role} → {rev.reviewee_role}) •{" "}
                      <span className="text-[#D99B00]">
                        {rev.overall_rating}/5 ★
                      </span>
                    </span>
                    <Badge tone="neutral">{rev.moderation_status}</Badge>
                  </div>
                  <p className="mt-1.5 text-sm text-[#242424]">{rev.comment}</p>
                  {rev.reviewer_id !== user.id && (
                    <div className="mt-3 flex flex-wrap items-end gap-2 border-t border-[#FFF9E8] pt-3">
                      <div className="min-w-[200px] flex-1">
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
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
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
              ))}
            </div>
          )}
        </div>
      </Card>

      <Card
        title="Disputes & Case Thread"
        subtitle={`Structured issue resolution linked to ${rental.rental_code} and condition evidence`}
      >
        <div className="space-y-5">
          {disputes.length === 0 ? (
            <EmptyState
              icon={<ShieldCheckIcon size={20} />}
              title="No Disputes Filed"
              description="Everything running smoothly? If damage, missing components, or handover issues arise, open a dispute case below."
            />
          ) : (
            <div className="space-y-4">
              {disputes.map((dsp) => (
                <div
                  key={dsp.id}
                  className="rounded-xl border border-[#EAEAEA] bg-[#FFF9E8] p-4 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-bold text-[#242424]">
                      {dsp.dispute_code} • {dsp.category} — {dsp.title}
                    </span>
                    <Badge
                      tone={
                        dsp.status === "RESOLVED"
                          ? "success"
                          : dsp.status === "REJECTED" ||
                              dsp.status === "CLOSED"
                            ? "neutral"
                            : "accent"
                      }
                    >
                      {dsp.status}
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-sm text-[#242424]">
                    {dsp.description}
                  </p>
                  {dsp.additional_info_prompt && (
                    <Alert tone="info" className="mt-3">
                      Admin requested additional info (
                      {dsp.additional_info_requested_from ?? "PARTICIPANTS"}):{" "}
                      {dsp.additional_info_prompt}
                    </Alert>
                  )}
                  {dsp.resolution_summary && (
                    <Alert tone="success" className="mt-3">
                      Resolution Decision: {dsp.resolution_summary}
                    </Alert>
                  )}
                  <p className="mt-2 font-medium text-[#737373]">
                    Attached Evidence: {dsp.evidence_links.length} item(s)
                  </p>

                  {dsp.messages.length > 0 && (
                    <div className="mt-3 space-y-1.5">
                      {dsp.messages.map((m) => (
                        <div
                          key={m.id}
                          className="flex items-start gap-2 rounded-lg border border-[#EAEAEA] bg-white px-3 py-2"
                        >
                          <MessageSquareIcon
                            size={13}
                            className="mt-0.5 text-[#242424]"
                          />
                          <div>
                            <span className="font-semibold text-[#242424]">
                              [{m.sender_role}]
                            </span>{" "}
                            <span className="text-[#242424]">
                              {m.message_text}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {dsp.status !== "CLOSED" && dsp.status !== "REJECTED" && (
                    <div className="mt-4 space-y-3 border-t border-[#EAEAEA] pt-3">
                      <div className="flex flex-wrap items-end gap-2">
                        <div className="min-w-[200px] flex-1">
                          <Input
                            label="Reply on Dispute Thread"
                            value={disputeMessageInputs[dsp.id] ?? ""}
                            onChange={(e) =>
                              setDisputeMessageInputs((prev) => ({
                                ...prev,
                                [dsp.id]: e.target.value,
                              }))
                            }
                            placeholder="Write reply for Admin & counterparty..."
                          />
                        </div>
                        <Button
                          variant="primary"
                          size="sm"
                          disabled={
                            acting ||
                            !(disputeMessageInputs[dsp.id] ?? "").trim()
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
                          className="text-xs text-[#242424]"
                        />
                        <Button
                          variant="outline"
                          size="sm"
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
            </div>
          )}

          <form
            onSubmit={handleOpenDispute}
            className="space-y-4 rounded-xl border border-[#EAEAEA] bg-white p-4"
          >
            <p className="text-sm font-bold text-[#242424]">Open a Dispute</p>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#242424]">
                  Category
                </label>
                <select
                  value={disputeCategory}
                  onChange={(e) =>
                    setDisputeCategory(e.target.value as DisputeCategory)
                  }
                  className="w-full rounded-lg border border-[#EAEAEA] bg-white px-3 py-2 text-sm text-[#242424]"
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
              <div className="space-y-1.5 text-xs text-[#242424]">
                <p className="font-semibold">
                  Attach Existing Uploaded Evidence:
                </p>
                <div className="flex flex-wrap gap-2">
                  {allUploadedEvidence.map((ev) => {
                    const checked = selectedEvidenceIds.includes(ev.id);
                    return (
                      <label
                        key={ev.id}
                        className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#EAEAEA] bg-[#FFF9E8] px-2.5 py-1.5"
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
