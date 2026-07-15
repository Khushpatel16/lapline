import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiStatus } from "../components/ApiStatus";
import { api } from "../api/client";

vi.mock("../api/client", () => ({
  api: { health: vi.fn() },
  ApiError: class ApiError extends Error {
    status: number;
    constructor(message: string, status: number) {
      super(message);
      this.status = status;
    }
  },
}));

describe("ApiStatus", () => {
  afterEach(() => {
    vi.clearAllMocks();
  });

  it("shows ok when health returns ok", async () => {
    vi.mocked(api.health).mockResolvedValue({
      status: "ok",
      version: "1.0.0",
      fastf1_cache: "/tmp",
      response_cache_backend: "disk",
      cache_writable: true,
      prewarm_enabled: false,
      openf1_configured: true,
      openf1_authenticated: false,
    });
    render(<ApiStatus />);
    await waitFor(() => expect(screen.getByText(/API ok/i)).toBeInTheDocument());
  });

  it("shows offline when health fails", async () => {
    vi.mocked(api.health).mockRejectedValue(new Error("network"));
    render(<ApiStatus />);
    await waitFor(() => expect(screen.getByText(/API offline/i)).toBeInTheDocument());
  });
});
