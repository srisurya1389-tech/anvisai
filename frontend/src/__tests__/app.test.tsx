import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api";
import { AuthProvider } from "../auth";
import { DemoBanner, LoadingState, SignalMeter } from "../components/ui";
import { AuthImage } from "../components/AuthImage";
import { Login } from "../pages/Auth";
import Browse from "../pages/Browse";
import ClaimDetail from "../pages/ClaimDetail";
import Landing from "../pages/Landing";
import MatchResults from "../pages/MatchResults";
import ReportForm from "../pages/ReportForm";
import Verify from "../pages/Verify";

describe("ANVIS AI functional UI tests", () => {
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

  it("renders Landing page with action links and disclaimer", async () => {
    render(
      <MemoryRouter>
        <Landing />
      </MemoryRouter>,
    );
    expect(screen.getByText(/Find it\. Investigate it\./i)).toBeInTheDocument();
    expect(await screen.findByLabelText(/Interactive 3D investigation graph visualization/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Get started/i })).toHaveAttribute("href", "/register");
    expect(screen.getByText(/Similarity scores are triage signals only/i)).toBeInTheDocument();
  });

  it("allows submitting 0-question claims in Verify without deadlock", async () => {
    vi.spyOn(api, "get").mockResolvedValueOnce({
      data: {
        id: 12,
        status: "investigating",
        created_at: "2026-12-09T10:00:00",
        item_title: "Red water bottle",
        match_id: 5,
        recovery_code_issued: false,
        prompts: ["Describe any marks."],
        questions: [],
      },
    } as never);
    const postSpy = vi.spyOn(api, "post").mockResolvedValueOnce({ data: { id: 12 } } as never);

    render(
      <MemoryRouter initialEntries={["/app/claims/12/verify"]}>
        <Routes>
          <Route path="/app/claims/:id/verify" element={<Verify />} />
          <Route path="/app/claims/:id" element={<div>Claim Detail Target</div>} />
        </Routes>
      </MemoryRouter>,
    );

    const btn = await screen.findByRole("button", { name: /Submit statement for staff review/i });
    fireEvent.click(btn);

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith("/claims/12/answers", { answers: {} });
    });
  });

  it("validates missing occurred_at in ReportForm without throwing RangeError", async () => {
    render(
      <MemoryRouter initialEntries={["/app/report/lost"]}>
        <Routes>
          <Route path="/app/report/:kind" element={<ReportForm />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText(/Item title/i), { target: { value: "Blue wallet" } });
    fireEvent.change(screen.getByLabelText(/Description/i), { target: { value: "Blue leather wallet lost in hall" } });
    fireEvent.change(screen.getByLabelText(/Location/i), { target: { value: "Main Hall" } });
    fireEvent.click(screen.getByRole("button", { name: /Submit report/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/approximate time lost/i);
  });

  it("renders MatchResults component breakdown, contradictions, and disclaimer", async () => {
    vi.spyOn(api, "get").mockResolvedValueOnce({
      data: [
        {
          id: 9,
          score: 0.87,
          status: "candidate",
          components: { visual: 0.91, text: 0.84, category: 1.0, location: 1.0, time: 0.9, attributes: 0.5, graph: 0.8 },
          contradictions: ["colour differs (black vs navy)"],
          explanation: ["Image similarity 0.91 (open_clip:ViT-B-32)."],
          scoring_source: "fusion:pytorch:fusion_latest.pt",
          visual_source: "open_clip:ViT-B-32",
          claim_id: null,
          claim_status: null,
          found_item: {
            id: 4,
            title: "Navy backpack",
            category: "bags",
            color: "navy",
            brand: "Wildcraft",
            distinctive_marks: "red tag",
            location: "Library",
            found_at: "2026-12-09T09:00:00",
            media_urls: [],
            status: "open",
          },
          disclaimer: "Similarity is a triage signal only.",
        },
      ],
    } as never);

    render(
      <MemoryRouter initialEntries={["/app/reports/1/matches"]}>
        <Routes>
          <Route path="/app/reports/:id/matches" element={<MatchResults />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Navy backpack/i)).toBeInTheDocument();
    expect(screen.getByText(/Contradictions:/i)).toBeInTheDocument();
    expect(screen.getByText(/colour differs/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Triage score 0\.87/i)).toBeInTheDocument();
    expect(screen.getByText(/Your lost item/i)).toBeInTheDocument();
  });

  it("passes q, location, and category filters in Browse", async () => {
    const getSpy = vi.spyOn(api, "get").mockResolvedValue({ data: [] } as never);
    render(
      <MemoryRouter>
        <Browse />
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByPlaceholderText(/Filter location/i), { target: { value: "Library" } });
    await waitFor(() => {
      expect(getSpy).toHaveBeenLastCalledWith("/reports", {
        params: { q: undefined, category: undefined, location: "Library" },
        signal: expect.any(AbortSignal),
      });
    });
  });

  it("exposes ARIA progressbar and status semantics and handles image load failure cleanly", async () => {
    vi.spyOn(api, "get").mockRejectedValueOnce(new Error("404"));
    render(
      <div>
        <SignalMeter label="visual" value={0.82} />
        <LoadingState label="Checking claim…" />
        <AuthImage url="/api/media/99" alt="Missing item" />
      </div>,
    );

    const bar = screen.getByRole("progressbar", { name: /visual similarity/i });
    expect(bar).toHaveAttribute("aria-valuenow", "82");
    expect(screen.getByText(/Checking claim/i).closest('[role="status"]')).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: /Missing item unavailable/i })).toBeInTheDocument();
  });

  it("renders DemoBanner only when demo_mode is true", async () => {
    vi.spyOn(api, "get").mockResolvedValueOnce({ data: { demo_mode: false } } as never);
    const { rerender } = render(<DemoBanner />);
    await waitFor(() => expect(screen.queryByText(/Demo mode active/i)).not.toBeInTheDocument());

    vi.spyOn(api, "get").mockResolvedValueOnce({ data: { demo_mode: true } } as never);
    rerender(<DemoBanner key="on" />);
    expect(await screen.findByText(/Demo mode active/i)).toBeInTheDocument();
  });

  it("renders ClaimDetail Evidence Discovery prompts cleanly and enforces safe login redirects", async () => {
    vi.spyOn(api, "get").mockImplementation(((url: string) => {
      if (url === "/claims/7") {
        return Promise.resolve({
          data: {
            id: 7,
            status: "investigating",
            created_at: "2026-12-09T10:00:00",
            item_title: "Black wallet",
            match_id: 2,
            recovery_code_issued: false,
            prompts: ["What cards or photo are inside?"],
            questions: [{ check_id: 1, question: "What sticker is inside the slot?", answered: false }],
          },
        });
      }
      if (url === "/claims/7/timeline") return Promise.resolve({ data: [] });
      return Promise.resolve({ data: { id: 1, email: "o@x.com", full_name: "Owner", role: "owner" } });
    }) as never);
    localStorage.setItem("anvis_token", "tok");
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={["/app/claims/7"]}>
          <Routes>
            <Route path="/app/claims/:id" element={<ClaimDetail />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    );
    expect(await screen.findByText(/Verification & Evidence Discovery/i)).toBeInTheDocument();
    expect(screen.getByText(/What cards or photo are inside\?/i)).toBeInTheDocument();
    expect(screen.getByText(/1\. What sticker is inside the slot\?/i)).toBeInTheDocument();
    localStorage.removeItem("anvis_token");

    vi.spyOn(api, "post").mockResolvedValueOnce({ data: { access_token: "tok2" } } as never);
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={[{ pathname: "/login", state: { from: "//evil.example/phish" } }]}>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/app" element={<div>Safe Dashboard Landing</div>} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    );
    fireEvent.change(screen.getByLabelText(/Email/i), { target: { value: "o@x.com" } });
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: "Password123!" } });
    fireEvent.click(screen.getByRole("button", { name: /Sign in/i }));
    expect(await screen.findByText(/Safe Dashboard Landing/i)).toBeInTheDocument();
  });

  it("clears stale tokens cleanly when 401 unauthorized event fires and warns if ephemeral_db is true", async () => {
    localStorage.setItem("anvis_token", "expired-tok");
    vi.spyOn(api, "get").mockImplementation(((url: string) => {
      if (url === "/health") return Promise.resolve({ data: { ephemeral_db: true } });
      return Promise.resolve({ data: { id: 1, email: "o@x.com", full_name: "Owner", role: "owner" } });
    }) as never);
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={["/login"]}>
          <Routes>
            <Route path="/login" element={<Login />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>,
    );
    await screen.findByRole("button", { name: /Sign in/i });
    expect(await screen.findByText(/Temporary serverless DB/i)).toBeInTheDocument();
    window.dispatchEvent(new CustomEvent("anvis:unauthorized"));
    expect(await screen.findByText(/session expired/i)).toBeInTheDocument();
    expect(localStorage.getItem("anvis_token")).toBeNull();
  });
});
