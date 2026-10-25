import { Compass } from "lucide-react";
import { ButtonLink, Card, EmptyState } from "../components/ui";
import { t } from "../i18n";

export default function NotFound() {
  return (
    <Card>
      <EmptyState icon={<Compass className="size-5" />} title={t("Page not found")} description={t("This page does not exist.")}
        action={<ButtonLink to="/" variant="primary">{t("Back to the dashboard")}</ButtonLink>} />
    </Card>
  );
}
