import type { Metadata } from "next";

import { Dashboard } from "@/features/dashboard/Dashboard";

export const metadata: Metadata = { title: "Dashboard · Personal Finance AI" };

export default function DashboardPage() {
  return <Dashboard />;
}
