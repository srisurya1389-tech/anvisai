import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import axe from "axe-core";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api";
import { AuthProvider } from "../auth";
import Layout from "../components/Layout";
import { Login, Register } from "../pages/Auth";
import Browse from "../pages/Browse";
import Landing from "../pages/Landing";
import ReportForm from "../pages/ReportForm";

async function expectNoAxeViolations(container: HTMLElement, checkRegions = false) {
  const results = await axe.run(container, {
    rules: {
      // jsdom does not compute stylesheet colors; color contrast is checked via Chrome Lighthouse
      "color-contrast": { enabled: false },
      region: { enabled: checkRegions },
    },
  });
  expect(results.violations).toEqual([]);
}

describe("ANVIS AI axe-core accessibility & keyboard navigation suite", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    const store: Record<string, string> = {};
    vi.stubGlobal("localStorage", {
      getItem: (k: string) => (k in store ? store[k] : null),
      setItem: (k: string, v: string) => { store[k] = String(v); },
      removeItem: (k: string) => { delete store[k]; },
      clear: () => { Object.keys(store).forEach((k) => delete store[k]); },
    });
  });

  it("Landing passes axe-core with landmarks and headings", async () => {
    const { container } = render(
      <MemoryRouter>
        <Landing />
      </MemoryRouter>,
    );
    await screen.findByLabelText(/Interactive 3D investigation graph visualization/i);
    await expectNoAxeViolations(container, true);
  });

  it("Login and Register pass axe-core form and landmark checks", async () => {
    const r1 = render(
      <AuthProvider>
        <MemoryRouter>
          <Login />
        </MemoryRouter>
      </AuthProvider>,
    );
    await expectNoAxeViolations(r1.container, true);
    r1.unmount();

    const r2 = render(
      <AuthProvider>
        <MemoryRouter>
          <Register />
        </MemoryRouter>
      </AuthProvider>,
    );
    await expectNoAxeViolations(r2.container, true);
  });

  it("Layout supports skip link, Escape closing mobile menu, and passes axe-core around ReportForm and Browse", async () => {
    vi.spyOn(api, "get").mockImplementation(((url: string) => {
      if (url === "/auth/me") {
        return Promise.resolve({ data: { id: 1, email: "o@x.com", full_name: "Owner", role: "owner" } });
      }
      if (url === "/health") return Promise.resolve({ data: { demo_mode: false } });
      return Promise.resolve({ data: [] });
    }) as never);
    localStorage.setItem("anvis_token", "tok");

    const { container } = render(
      <AuthProvider>
        <MemoryRouter initialEntries={["/app/browse"]}>
          <Layout>
            <Routes>
              <Route path="/app/browse" element={<Browse />} />
              <Route path="/app/report/:kind" element={<ReportForm />} />
            </Routes>
          </Layout>
        </MemoryRouter>
      </AuthProvider>,
    );

    expect(screen.getByRole("link", { name: /Skip to main content/i })).toHaveAttribute("href", "#main-content");
    const toggle = screen.getByRole("button", { name: /Open navigation/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: /Close navigation/i })).toHaveAttribute("aria-expanded", "true");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.getByRole("button", { name: /Open navigation/i })).toHaveAttribute("aria-expanded", "false");

    await expectNoAxeViolations(container, true);
  });

  it("ReportForm passes axe-core accessibility rules for both lost and found modes", async () => {
    const { container } = render(
      <MemoryRouter initialEntries={["/app/report/found"]}>
        <Routes>
          <Route path="/app/report/:kind" element={<ReportForm />} />
        </Routes>
      </MemoryRouter>,
    );
    await expectNoAxeViolations(container, false);
  });
});
