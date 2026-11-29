import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { newQueryClient, signIn } from "@/test/render";
import { server } from "@/test/server";

import { NonBusinessDayWarning } from "./businessDays";

function show(date: string | null) {
  return render(
    <QueryClientProvider client={newQueryClient()}>
      <NonBusinessDayWarning date={date} />
    </QueryClientProvider>,
  );
}

const holidays = http.get("/api/calendar/holidays/", ({ request }) =>
  HttpResponse.json({
    year: Number(new URL(request.url).searchParams.get("year")),
    holidays: ["2026-12-08", "2026-12-25"],
  }),
);

describe("NonBusinessDayWarning (5b: warns, never blocks)", () => {
  it.each([
    ["2026-12-06", "domingo"],
    ["2026-12-05", "sábado"],
    ["2026-12-08", "festivo"],
  ])("%s is a %s", async (date, reason) => {
    signIn();
    server.use(holidays);
    show(date);
    expect(await screen.findByRole("status")).toHaveTextContent(`La fecha elegida es ${reason}: no es un día hábil.`);
  });

  it("says nothing for a business day, an empty date or an impossible year", async () => {
    signIn();
    server.use(holidays);
    show("2026-12-09");
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    show(null);
    show("0002-01-01");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
});
