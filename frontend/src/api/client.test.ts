import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, liveWsUrl } from "./client";

describe("liveWsUrl", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("builds a ws URL from the current origin when API_BASE is empty", () => {
    vi.stubGlobal("location", { origin: "http://localhost:5173" });
    const url = liveWsUrl(9158);
    expect(url).toBe("ws://localhost:5173/api/live/ws/9158");
  });
});

describe("ApiError", () => {
  it("stores status", () => {
    const err = new ApiError("boom", 502);
    expect(err.message).toBe("boom");
    expect(err.status).toBe(502);
  });
});
