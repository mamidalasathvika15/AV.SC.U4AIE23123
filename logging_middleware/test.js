const { Log } = require("./index");

async function runTests() {
  console.log("=== Logging Middleware Test ===\n");

  await Log("backend", "info", "route", "GET /api/vehicles received");
  await Log("backend", "debug", "service", "Fetching maintenance schedule");
  await Log("backend", "warn", "controller", "Missing optional field: date");
  await Log("backend", "error", "handler", "Expected boolean, got string");
  await Log("backend", "fatal", "repository", "DB connection failure");

  console.log("\n=== Tests Complete ===");
}

runTests();