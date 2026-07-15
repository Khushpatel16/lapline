import { useShareSession } from "../hooks/useShareSession";

export function ShareLink() {
  const { isComplete, copied, copyLink } = useShareSession();

  return (
    <button
      type="button"
      className="btn btn--ghost btn--xs share-link"
      disabled={!isComplete}
      onClick={() => void copyLink()}
      title={isComplete ? "Copy a link to this session" : "Pick a full session first"}
    >
      {copied ? "Link copied" : "Copy link"}
    </button>
  );
}
