import { FileQuestion } from "lucide-react";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/shared/States";

export function NotFound() {
  return (
    <div className="mx-auto max-w-lg py-16">
      <EmptyState
        title="Page not found"
        description="The page you’re looking for doesn’t exist or has moved."
        icon={<FileQuestion className="size-5" />}
        action={
          <Button asChild variant="outline" size="sm">
            <Link to="/dashboard">Back to dashboard</Link>
          </Button>
        }
      />
    </div>
  );
}

export function TicketNotFound() {
  return (
    <div className="mx-auto max-w-lg py-16">
      <EmptyState
        title="Ticket not found"
        description="This ticket doesn’t exist or you no longer have access to it."
        icon={<FileQuestion className="size-5" />}
        action={
          <Button asChild variant="outline" size="sm">
            <Link to="/tickets">Back to inbox</Link>
          </Button>
        }
      />
    </div>
  );
}
