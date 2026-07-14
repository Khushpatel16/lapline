import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { createElement, type ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { SessionProvider } from "../state/SessionContext";
import { useShareSession } from "./useShareSession";

function wrapper({ children }: { children: ReactNode }) {
  return createElement(
    MemoryRouter,
    {
      initialEntries: ["/compare?year=2024&event=Monaco&session=Q"],
      future: { v7_startTransition: true, v7_relativeSplatPath: true },
    },
    createElement(SessionProvider, null, children),
  );
}

describe("useShareSession", () => {
  beforeEach(() => {
    vi.stubGlobal("location", { href: "http://localhost/compare" });
    Object.assign(navigator, {
      clipboard: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("builds a share URL from session state", () => {
    const { result } = renderHook(() => useShareSession(), { wrapper });
    expect(result.current.isComplete).toBe(true);
    expect(result.current.shareUrl()).toContain("year=2024");
    expect(result.current.shareUrl()).toContain("session=Q");
  });

  it("copies link to clipboard", async () => {
    const { result } = renderHook(() => useShareSession(), { wrapper });
    await act(async () => {
      await result.current.copyLink();
    });
    expect(navigator.clipboard.writeText).toHaveBeenCalled();
    expect(result.current.copied).toBe(true);
  });
});
