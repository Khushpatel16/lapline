import { describe, expect, it, vi } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { useApi } from "./useApi";
import { ApiError } from "../api/client";

describe("useApi", () => {
  it("loads data when enabled", async () => {
    const fetcher = vi.fn(async () => ({ ok: true }));
    const { result } = renderHook(() => useApi(fetcher, [], true));
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.data).toEqual({ ok: true });
    expect(result.current.error).toBeNull();
    expect(fetcher).toHaveBeenCalledOnce();
  });

  it("skips fetch when disabled", async () => {
    const fetcher = vi.fn(async () => 1);
    const { result } = renderHook(() => useApi(fetcher, [], false));
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.data).toBeNull();
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("surfaces ApiError status", async () => {
    const fetcher = vi.fn(async () => {
      throw new ApiError("nope", 404);
    });
    const { result } = renderHook(() => useApi(fetcher, [], true));
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.error).toBe("nope");
    expect(result.current.status).toBe(404);
  });

  it("reload re-runs the fetcher", async () => {
    let n = 0;
    const fetcher = vi.fn(async () => ++n);
    const { result } = renderHook(() => useApi(fetcher, [], true));
    await waitFor(() => expect(result.current.data).toBe(1));
    result.current.reload();
    await waitFor(() => expect(result.current.data).toBe(2));
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
});
