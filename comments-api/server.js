import express from "express";
import cors from "cors";
import { readFileSync } from "node:fs";
import { initializeApp, getApps } from "firebase-admin/app";
import { getFirestore, FieldValue } from "firebase-admin/firestore";

const firebaseConfig = JSON.parse(
  readFileSync(new URL("./firebase-applet-config.json", import.meta.url), "utf8")
);

const adminApp = getApps().length
  ? getApps()[0]
  : initializeApp({ projectId: firebaseConfig.projectId });

const db = getFirestore(adminApp, firebaseConfig.firestoreDatabaseId);

const app = express();
app.set("trust proxy", true);
app.use(express.json({ limit: "16kb" }));

const ALLOWED_ORIGIN_PATTERNS = [
  /^https:\/\/kaihsagort\.github\.io$/,
  /^http:\/\/localhost(:\d+)?$/,
  /^http:\/\/127\.0\.0\.1(:\d+)?$/,
];

app.use(
  cors({
    origin(origin, cb) {
      if (!origin) return cb(null, true);
      if (ALLOWED_ORIGIN_PATTERNS.some((re) => re.test(origin))) {
        return cb(null, true);
      }
      return cb(new Error("Origin not allowed"));
    },
    methods: ["GET", "POST", "OPTIONS"],
    allowedHeaders: ["Content-Type"],
  })
);

function normalizePage(raw) {
  if (typeof raw !== "string") return "";
  let p = raw.trim().split("?")[0].split("#")[0];
  if (!p) return "";
  if (!p.startsWith("/")) p = "/" + p;
  if (p.endsWith("/index.html")) {
    p = p.slice(0, -10) || "/";
  } else if (p === "/index.html") {
    p = "/";
  }
  if (p.length > 1 && !p.endsWith("/") && !/\.[a-z0-9]+$/i.test(p)) {
    p += "/";
  }
  if (p.length > 300) return "";
  return p;
}

// Simple in-memory per-IP rate limit (max 5 posts per 60s)
const rateBuckets = new Map();
function isRateLimited(ip) {
  const now = Date.now();
  const windowMs = 60_000;
  const maxRequests = 5;
  const prev = (rateBuckets.get(ip) || []).filter((t) => now - t < windowMs);
  if (prev.length >= maxRequests) {
    rateBuckets.set(ip, prev);
    return true;
  }
  prev.push(now);
  rateBuckets.set(ip, prev);
  if (rateBuckets.size > 2000) {
    for (const [k, v] of rateBuckets.entries()) {
      if (!v.length || now - v[v.length - 1] >= windowMs) {
        rateBuckets.delete(k);
      }
    }
  }
  return false;
}

app.get("/health", (_req, res) => {
  res.json({ ok: true });
});

app.get("/api/comments", async (req, res) => {
  const page = normalizePage(req.query.page);
  if (!page) {
    return res.status(400).json({ error: "Invalid page parameter" });
  }
  try {
    const snap = await db
      .collection("comments")
      .where("page", "==", page)
      .limit(200)
      .get();

    const comments = snap.docs
      .map((doc) => {
        const d = doc.data();
        const ts =
          d.createdAt && typeof d.createdAt.toMillis === "function"
            ? d.createdAt.toMillis()
            : Date.parse(d.createdAtIso || "") || 0;
        return {
          id: doc.id,
          author: d.author || "anonymous",
          body: d.body || "",
          createdAt: d.createdAtIso || new Date(ts).toISOString(),
          _ts: ts,
        };
      })
      .sort((a, b) => a._ts - b._ts)
      .map(({ _ts, ...rest }) => rest);

    res.json({ page, comments });
  } catch (err) {
    console.error("GET /api/comments error:", err);
    res.status(500).json({ error: "Failed to load comments" });
  }
});

app.post("/api/comments", async (req, res) => {
  const { page: rawPage, author: rawAuthor, body: rawBody, website } =
    req.body || {};

  // Honeypot check
  if (typeof website === "string" && website.trim().length > 0) {
    return res.status(201).json({
      comment: {
        id: "ok",
        author: "anonymous",
        body: "",
        createdAt: new Date().toISOString(),
      },
    });
  }

  const ip = req.ip || "unknown";
  if (isRateLimited(ip)) {
    return res
      .status(429)
      .json({ error: "Too many comments. Please wait a minute." });
  }

  const page = normalizePage(rawPage);
  if (!page) {
    return res.status(400).json({ error: "Invalid page parameter" });
  }

  const body = typeof rawBody === "string" ? rawBody.trim() : "";
  if (!body || body.length > 2000) {
    return res
      .status(400)
      .json({ error: "Comment must be between 1 and 2000 characters." });
  }

  let author = typeof rawAuthor === "string" ? rawAuthor.trim() : "";
  if (!author) author = "anonymous";
  if (author.length > 60) author = author.slice(0, 60);

  const createdAtIso = new Date().toISOString();

  try {
    const docRef = await db.collection("comments").add({
      page,
      author,
      body,
      createdAt: FieldValue.serverTimestamp(),
      createdAtIso,
    });

    res.status(201).json({
      comment: {
        id: docRef.id,
        author,
        body,
        createdAt: createdAtIso,
      },
    });
  } catch (err) {
    console.error("POST /api/comments error:", err);
    res.status(500).json({ error: "Failed to save comment" });
  }
});

const port = Number(process.env.PORT) || 8080;
const host = process.env.K_SERVICE ? "0.0.0.0" : "127.0.0.1";
app.listen(port, host, () => {
  console.log(`Comments API listening on http://localhost:${port}`);
});
