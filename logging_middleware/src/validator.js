// ─── Validator ─────────────────────────────────────────────────────────────
// Validates stack, level, and package values per the spec (lowercase only)

const VALID_STACKS = ["backend", "frontend"];

const VALID_LEVELS = ["debug", "info", "warn", "error", "fatal"];

const BACKEND_PACKAGES = [
  "cache", "controller", "cron_job", "handler",
  "repository", "route", "service",
];

const FRONTEND_PACKAGES = [
  "api", "component", "hook", "page", "state", "style",
];

const SHARED_PACKAGES = ["auth", "config", "middleware", "utils"];

function validate(stack, level, pkg, message) {
  const errors = [];

  if (!VALID_STACKS.includes(stack)) {
    errors.push(`Invalid stack "${stack}". Must be one of: ${VALID_STACKS.join(", ")}`);
  }

  if (!VALID_LEVELS.includes(level)) {
    errors.push(`Invalid level "${level}". Must be one of: ${VALID_LEVELS.join(", ")}`);
  }

  // Validate package against the correct stack
  const allowedPackages =
    stack === "backend"
      ? [...BACKEND_PACKAGES, ...SHARED_PACKAGES]
      : [...FRONTEND_PACKAGES, ...SHARED_PACKAGES];

  if (!allowedPackages.includes(pkg)) {
    errors.push(
      `Invalid package "${pkg}" for stack "${stack}". Allowed: ${allowedPackages.join(", ")}`
    );
  }

  if (!message || typeof message !== "string" || message.trim() === "") {
    errors.push("Message must be a non-empty string.");
  }

  return errors;
}

module.exports = { validate };