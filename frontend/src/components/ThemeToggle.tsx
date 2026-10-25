import { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";
import { cn } from "../lib/format";
import { t } from "../i18n";

type Theme = "light" | "dark";
const KEY = "cvmaker.theme";

/** The saved choice, else the computer's setting on the very first visit. */
function initialTheme(): Theme {
  try {
    const saved = localStorage.getItem(KEY);
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    /* private mode */
  }
  return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

/** One click switches between light and dark (no third "system" mode). */
export function ThemeToggle({ className }: { className?: string }) {
  const [theme, setTheme] = useState<Theme>(initialTheme);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  const toggle = () => {
    const next: Theme = theme === "dark" ? "light" : "dark";
    setTheme(next);
    try {
      localStorage.setItem(KEY, next);
    } catch {
      /* private mode */
    }
  };

  const label = theme === "dark" ? t("Switch to light mode") : t("Switch to dark mode");
  return (
    <button onClick={toggle} title={label} aria-label={label}
      className={cn("grid size-9 place-items-center rounded-lg text-muted transition-colors hover:bg-subtle hover:text-fg", className)}>
      {theme === "dark" ? <Sun className="size-4.5" /> : <Moon className="size-4.5" />}
    </button>
  );
}
