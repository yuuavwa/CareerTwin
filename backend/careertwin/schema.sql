CREATE TABLE IF NOT EXISTS migrations(version INTEGER PRIMARY KEY, applied_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS records(
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
 data TEXT NOT NULL DEFAULT '{}', visibility TEXT NOT NULL DEFAULT 'private' CHECK(visibility IN ('private','public')),
 status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','approved','published')),
 demo INTEGER NOT NULL DEFAULT 0, revision INTEGER NOT NULL DEFAULT 1,
 updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS records_scope ON records(kind,status,visibility);
CREATE TABLE IF NOT EXISTS versions(
 id INTEGER PRIMARY KEY, record_id TEXT NOT NULL, revision INTEGER NOT NULL, snapshot TEXT NOT NULL,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(record_id,revision)
);
CREATE TABLE IF NOT EXISTS evidence(
 id TEXT PRIMARY KEY, record_id TEXT NOT NULL REFERENCES records(id), source_type TEXT NOT NULL,
 excerpt TEXT NOT NULL, location TEXT NOT NULL, commit_sha TEXT, path TEXT, start_line INTEGER, end_line INTEGER,
 visibility TEXT NOT NULL DEFAULT 'private' CHECK(visibility IN ('private','public')),
 status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','approved','published'))
);
CREATE INDEX IF NOT EXISTS evidence_scope ON evidence(record_id,status,visibility);
CREATE TABLE IF NOT EXISTS knowledge_nodes(
 id TEXT PRIMARY KEY, label TEXT NOT NULL, canonical TEXT NOT NULL UNIQUE, type TEXT NOT NULL,
 record_id TEXT NOT NULL REFERENCES records(id), status TEXT NOT NULL DEFAULT 'draft', visibility TEXT NOT NULL DEFAULT 'private'
);
CREATE TABLE IF NOT EXISTS knowledge_edges(
 id TEXT PRIMARY KEY, source TEXT NOT NULL REFERENCES knowledge_nodes(id), target TEXT NOT NULL REFERENCES knowledge_nodes(id),
 relation TEXT NOT NULL CHECK(relation IN ('belongs_to','uses','relates_to','certifies')),
 evidence_id TEXT NOT NULL REFERENCES evidence(id), status TEXT NOT NULL DEFAULT 'draft', visibility TEXT NOT NULL DEFAULT 'private'
);
CREATE TABLE IF NOT EXISTS github_repositories(
 id TEXT PRIMARY KEY, slug TEXT NOT NULL UNIQUE, public_code INTEGER NOT NULL DEFAULT 0,
 allow_model INTEGER NOT NULL DEFAULT 0, last_commit TEXT, hashes TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS github_analyses(
 id TEXT PRIMARY KEY, repository_id TEXT NOT NULL REFERENCES github_repositories(id), commit_sha TEXT NOT NULL,
 result TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS import_jobs(
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, status TEXT NOT NULL, result TEXT NOT NULL DEFAULT '{}',
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS jd_reports(
 id TEXT PRIMARY KEY, visitor TEXT NOT NULL, jd TEXT NOT NULL, report TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS chat_sessions(id TEXT PRIMARY KEY, visitor TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS chat_messages(
 id INTEGER PRIMARY KEY, session_id TEXT NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
 role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS admins(id INTEGER PRIMARY KEY CHECK(id=1), password_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS admin_sessions(token_hash TEXT PRIMARY KEY, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS usage(day TEXT PRIMARY KEY, calls INTEGER NOT NULL DEFAULT 0, tokens INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS rate_limits(key TEXT PRIMARY KEY, window INTEGER NOT NULL, count INTEGER NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS records_fts USING fts5(id UNINDEXED, tokens, tokenize='unicode61');
INSERT OR IGNORE INTO migrations(version) VALUES(1);
