import { z } from "zod";

import { AUTOMATION_MODES } from "@/api/contracts";

export const automationSchema = z.object({
  mode: z.enum(AUTOMATION_MODES),
  reason: z.string().trim().max(500, "Reason is too long").optional(),
});

export type AutomationFormValues = z.infer<typeof automationSchema>;
