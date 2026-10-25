import { useState } from "react";
import type { User } from "../lib/types";
import { cn, initials } from "../lib/format";

/** The user's picture, or their initials on the brand gradient when there is none (or it fails to load). */
export function Avatar({ user, className }: { user: Pick<User, "name" | "avatar_url">; className?: string }) {
  const [broken, setBroken] = useState<string | null>(null);
  const src = user.avatar_url && user.avatar_url !== broken ? user.avatar_url : null;
  return (
    <span className={cn("grid size-8 shrink-0 place-items-center overflow-hidden rounded-full bg-gradient-to-br from-blue-600 to-sky-500 text-xs font-semibold text-white select-none", className)}>
      {src ? (
        <img src={src} alt="" className="size-full object-cover" draggable={false} onError={() => setBroken(src)} />
      ) : (
        initials(user.name)
      )}
    </span>
  );
}
