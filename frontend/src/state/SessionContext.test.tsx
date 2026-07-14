import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useSearchParams } from "react-router-dom";
import { SessionProvider, useSession } from "./SessionContext";

afterEach(() => cleanup());

function Probe() {
  const { year, event, code, isComplete, setYear, setEvent, setCode } = useSession();
  const [params] = useSearchParams();
  return (
    <div>
      <span data-testid="year">{year ?? "null"}</span>
      <span data-testid="event">{event ?? "null"}</span>
      <span data-testid="code">{code ?? "null"}</span>
      <span data-testid="complete">{String(isComplete)}</span>
      <span data-testid="url-year">{params.get("year") ?? "null"}</span>
      <button type="button" onClick={() => setYear(2024)}>
        set-year
      </button>
      <button type="button" onClick={() => setEvent("Monaco Grand Prix")}>
        set-event
      </button>
      <button type="button" onClick={() => setCode("Q")}>
        set-code
      </button>
    </div>
  );
}

function renderSession(initial = "/") {
  return render(
    <MemoryRouter
      initialEntries={[initial]}
      future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
    >
      <SessionProvider>
        <Probe />
      </SessionProvider>
    </MemoryRouter>,
  );
}

describe("SessionContext", () => {
  it("reads initial selection from the URL", () => {
    const { container } = renderSession("/?year=2023&event=Bahrain%20Grand%20Prix&session=R");
    const view = within(container);
    expect(view.getByTestId("year").textContent).toBe("2023");
    expect(view.getByTestId("event").textContent).toBe("Bahrain Grand Prix");
    expect(view.getByTestId("code").textContent).toBe("R");
    expect(view.getByTestId("complete").textContent).toBe("true");
  });

  it("clears event and session when year changes", async () => {
    const user = userEvent.setup();
    const { container } = renderSession("/?year=2023&event=Bahrain%20Grand%20Prix&session=R");
    const view = within(container);
    await user.click(view.getByText("set-year"));
    expect(view.getByTestId("year").textContent).toBe("2024");
    expect(view.getByTestId("event").textContent).toBe("null");
    expect(view.getByTestId("code").textContent).toBe("null");
    expect(view.getByTestId("complete").textContent).toBe("false");
  });

  it("mirrors a complete selection into the URL", async () => {
    const user = userEvent.setup();
    const { container } = renderSession("/");
    const view = within(container);
    await user.click(view.getByText("set-year"));
    await user.click(view.getByText("set-event"));
    await user.click(view.getByText("set-code"));
    await waitFor(() => {
      expect(view.getByTestId("url-year").textContent).toBe("2024");
      expect(view.getByTestId("complete").textContent).toBe("true");
    });
  });
});
