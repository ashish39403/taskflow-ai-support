import { z } from "zod";

export const replySchema = z.object({
  body_text: z
    .string()
    .trim()
    .min(1, "A response is required")
    .max(20_000, "Response is too long"),
});

export type ReplyFormValues = z.infer<typeof replySchema>;
