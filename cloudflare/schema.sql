-- Resume-Craft · Cloudflare D1 Schema for Anonymous Crowd Pulse & Serverless OTP Relay
CREATE TABLE IF NOT EXISTS crowd_pulse (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  company_norm TEXT NOT NULL,
  company_display TEXT NOT NULL,
  stage TEXT NOT NULL,
  tags_json TEXT DEFAULT '[]',
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_pulse_comp ON crowd_pulse(company_norm, created_at DESC);
