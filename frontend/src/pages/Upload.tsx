import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Lock, ScanText, Sparkles } from "lucide-react";
import { useApp, useJob } from "../context/AppContext";
import { api } from "../lib/api";
import { t } from "../i18n";
import { Alert, Button, Card, CardHeader, PageHeader } from "../components/ui";
import { Dropzone } from "../components/Dropzone";
import { JobProgress } from "../components/JobProgress";

export default function UploadPage() {
  const { status, trackJob, jobs } = useApp();
  const navigate = useNavigate();
  const [fr, setFr] = useState<File | null>(null);
  const [en, setEn] = useState<File | null>(null);
  const [ar, setAr] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  // resume the running extraction if the page was left and opened again
  const [jobId, setJobId] = useState<string | null>(
    () => Object.values(jobs).find((j) => j.kind === "extract" && j.status === "running")?.id
      ?? status?.jobs.find((j) => j.kind === "extract")?.id ?? null,
  );
  const job = useJob(jobId);
  const running = job?.status === "running";

  useEffect(() => {
    if (job?.status === "done") navigate("/profile?tab=preferences");
  }, [job?.status, navigate]);

  const start = async () => {
    setError(null);
    if (!fr && !en) return setError(t("Choose your French CV, your English CV, or both."));
    if (status?.profile.ready && !window.confirm(t("This replaces the current profile ({name}). Continue?", { name: status.profile.name }))) return;
    const form = new FormData();
    if (fr) form.append("cv_fr", fr);
    if (en) form.append("cv_en", en);
    if (ar) form.append("cv_ar", ar);
    setStarting(true);
    try {
      const { job_id } = await api.extract(form);
      trackJob(job_id);
      setJobId(job_id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setStarting(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        title={t("Upload your CVs")}
        description={t("Your French and English CVs are read on this computer, without AI, and every fact goes into your profile with your own wording. Each tailored CV and letter is then written from these facts only.")}
      />

      <Card>
        <CardHeader title={t("Your CV files")} description={t("Upload both versions for the best result. Only one? The other language starts as a copy with translated section titles.")} />
        <div className="grid gap-4 px-5 pt-5 sm:px-6 md:grid-cols-2">
          <Dropzone code="FR" label={t("French CV")} file={fr} onFile={setFr} disabled={running} />
          <Dropzone code="EN" label={t("English CV")} file={en} onFile={setEn} disabled={running} />
        </div>
        <div className="px-5 pt-4 sm:px-6">
          <Dropzone code="AR" label={t("Arabic CV (optional)")} file={ar} onFile={setAr} disabled={running} />
          <p className="mt-2 text-xs text-faint">{t("Needed only for CVs in Arabic. A Word (.docx) file is read best: in PDFs, Arabic text mixed with numbers or Latin words can come out in the wrong order.")}</p>
        </div>
        <div className="grid gap-3 px-5 pt-5 text-sm sm:grid-cols-3 sm:px-6">
          <p className="flex gap-2 text-muted"><ScanText className="size-4 shrink-0 translate-y-0.5 text-faint" /> {t("Text PDFs, Word (DOCX) or plain text. Scanned images can't be read.")}</p>
          <p className="flex gap-2 text-muted"><Lock className="size-4 shrink-0 translate-y-0.5 text-faint" /> {t("Files are stored in your MongoDB and read by a script on this computer. Nothing leaves it.")}</p>
          <p className="flex gap-2 text-muted"><Sparkles className="size-4 shrink-0 translate-y-0.5 text-faint" /> {t("Nothing is invented or reworded: unclear or conflicting facts are listed for you to confirm.")}</p>
        </div>
        {status?.profile.ready && !running && (
          <div className="px-5 pt-5 sm:px-6">
            <Alert tone="info">{t("This replaces the current profile of {name}.", { name: status.profile.name })}</Alert>
          </div>
        )}
        {error && <div className="px-5 pt-5 sm:px-6"><Alert tone="danger">{error}</Alert></div>}
        <div className="mt-5 flex items-center justify-end gap-3 border-t border-line px-5 py-4 sm:px-6">
          <span className="me-auto text-xs text-faint">{t("Takes a few seconds.")}</span>
          <Button variant="primary" size="lg" icon={<Sparkles className="size-4.5" />} onClick={start}
            loading={starting} disabled={running || (!fr && !en)}>
            {t("Extract my information")}
          </Button>
        </div>
      </Card>

      {job && (
        <div className="mt-6">
          <JobProgress job={job} title={t("Extracting your profile")} hint={t("you can leave this page, it keeps running")} />
        </div>
      )}
    </div>
  );
}
