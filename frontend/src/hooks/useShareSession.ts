import { useCallback, useState } from "react";
import { useSession } from "../state/SessionContext";

/** Build and copy a shareable URL for the current session selection. */
export function useShareSession() {
  const { year, event, code, isComplete } = useSession();
  const [copied, setCopied] = useState(false);

  const shareUrl = useCallback(() => {
    if (!isComplete || year == null || !event || !code) return null;
    const url = new URL(window.location.href);
    url.searchParams.set("year", String(year));
    url.searchParams.set("event", event);
    url.searchParams.set("session", code);
    return url.toString();
  }, [year, event, code, isComplete]);

  const copyLink = useCallback(async () => {
    const link = shareUrl();
    if (!link) return false;
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
      return true;
    } catch {
      return false;
    }
  }, [shareUrl]);

  return { isComplete, copied, shareUrl, copyLink };
}
