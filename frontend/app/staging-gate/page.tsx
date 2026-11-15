export default async function StagingGatePage({
  searchParams,
}: {
  searchParams: Promise<{ from?: string; error?: string }>;
}) {
  const { from: rawFrom = "/", error } = await searchParams;
  const from =
    rawFrom.startsWith("/") &&
    !rawFrom.startsWith("/staging-gate") &&
    !rawFrom.startsWith("/_staging-gate")
      ? rawFrom
      : "/";

  return (
    <div className="min-h-screen flex items-center justify-center bg-background">
      <div className="w-full max-w-sm space-y-6 p-8 border rounded-lg shadow-sm">
        <div className="space-y-1 text-center">
          <h1 className="text-2xl font-semibold">Staging Environment</h1>
          <p className="text-sm text-muted-foreground">
            Enter the password to continue
          </p>
        </div>
        <form
          method="POST"
          action={`/api/staging-auth?from=${encodeURIComponent(from)}`}
          className="space-y-4"
        >
          <input
            type="password"
            name="password"
            placeholder="Password"
            required
            autoFocus
            className="w-full px-3 py-2 border rounded-md bg-background text-sm focus:outline-none focus:ring-2 focus:ring-ring"
          />
          {error && (
            <p className="text-sm text-destructive text-center">
              Incorrect password. Try again.
            </p>
          )}
          <button
            type="submit"
            className="w-full py-2 px-4 bg-primary text-primary-foreground rounded-md text-sm font-medium hover:bg-primary/90 transition-colors"
          >
            Continue
          </button>
        </form>
      </div>
    </div>
  );
}
