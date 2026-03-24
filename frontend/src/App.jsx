import { useState, useCallback, useRef } from "react";

const API_BASE = "https://ggd551k5nk.execute-api.ap-northeast-1.amazonaws.com/dev";

// ─── カラーパレット ───
const C = {
  bg: "#0a0f1a",
  card: "#111827",
  cardHover: "#1a2332",
  accent: "#06b6d4",
  accentDim: "#0891b2",
  gold: "#f59e0b",
  green: "#10b981",
  red: "#ef4444",
  text: "#e2e8f0",
  textDim: "#94a3b8",
  border: "#1e293b",
  gradientStart: "#06b6d4",
  gradientEnd: "#8b5cf6",
};

// ─── サンプルデータ（デモ用） ───
const SAMPLE_PROFILE = {
  name: "山田太郎",
  years_experience: 8,
  skills: [
    { name: "Python", category: "backend", years: 6, level: "advanced" },
    { name: "AWS", category: "infrastructure", years: 4, level: "advanced" },
    { name: "React", category: "frontend", years: 3, level: "intermediate" },
    { name: "TypeScript", category: "backend", years: 3, level: "intermediate" },
    { name: "Docker", category: "infrastructure", years: 4, level: "advanced" },
    { name: "PostgreSQL", category: "database", years: 5, level: "advanced" },
    { name: "Kubernetes", category: "infrastructure", years: 2, level: "intermediate" },
    { name: "Terraform", category: "infrastructure", years: 2, level: "intermediate" },
  ],
  certifications: [
    { name: "AWS Solutions Architect Associate", category: "aws", year: 2023 },
    { name: "応用情報技術者", category: "japanese_national", year: 2020 },
  ],
  industries: ["金融", "製造", "SaaS"],
  roles: [{ title: "バックエンド開発", is_management: false }, { title: "テックリード", is_management: true }],
  projects: [
    { summary: "銀行向け勘定系リプレース", duration_months: 18, team_size: 12, role: "テックリード", technologies: ["Java", "AWS", "PostgreSQL"], industry: "金融" },
    { summary: "製造業向けIoTプラットフォーム", duration_months: 12, team_size: 6, role: "バックエンド", technologies: ["Python", "AWS", "Docker"], industry: "製造" },
    { summary: "SaaS型CRMシステム開発", duration_months: 8, team_size: 4, role: "フルスタック", technologies: ["React", "TypeScript", "Python"], industry: "SaaS" },
  ],
  management_experience: { has_experience: true, max_team_size: 12, roles: ["テックリード"] },
  education: { degree: "学士", field: "情報工学", university: null },
};

// ─── 算出ロジック（フロント版・デモ用） ───
function assessLocally(profile) {
  const RATES = {
    python: { demand: 5, low: 500, high: 1100 }, java: { demand: 4, low: 450, high: 1000 },
    go: { demand: 5, low: 550, high: 1200 }, rust: { demand: 4, low: 600, high: 1300 },
    ruby: { demand: 3, low: 450, high: 900 }, php: { demand: 3, low: 380, high: 800 },
    typescript: { demand: 5, low: 500, high: 1100 }, "c#": { demand: 4, low: 450, high: 950 },
    react: { demand: 5, low: 480, high: 1050 }, vue: { demand: 4, low: 430, high: 900 },
    "next.js": { demand: 5, low: 520, high: 1100 }, angular: { demand: 3, low: 420, high: 850 },
    aws: { demand: 5, low: 520, high: 1150 }, gcp: { demand: 4, low: 500, high: 1100 },
    azure: { demand: 4, low: 480, high: 1050 }, kubernetes: { demand: 5, low: 580, high: 1200 },
    docker: { demand: 5, low: 480, high: 1000 }, terraform: { demand: 5, low: 550, high: 1150 },
    postgresql: { demand: 4, low: 430, high: 950 }, mysql: { demand: 3, low: 400, high: 850 },
    "machine learning": { demand: 5, low: 650, high: 1400 }, llm: { demand: 5, low: 750, high: 1600 },
    swift: { demand: 4, low: 480, high: 1000 }, kotlin: { demand: 4, low: 480, high: 1000 },
  };

  const expMult = (y) => y < 1 ? 0.5 : y < 3 ? 0.7 : y < 5 ? 1.0 : y < 10 ? 1.2 : 1.4;
  const skills = profile.skills || [];

  // Technical Score
  let techSum = 0, techWeight = 0;
  skills.forEach(s => {
    const r = RATES[s.name.toLowerCase()] || { demand: 3 };
    const lvl = { beginner: 30, intermediate: 55, advanced: 75, expert: 95 }[s.level] || 55;
    const sc = Math.min(100, lvl * expMult(s.years || 0));
    techSum += sc * r.demand;
    techWeight += r.demand;
  });
  const technical = Math.min(100, (techSum / Math.max(techWeight, 1)) + Math.min(15, skills.length * 1.5));

  // Experience Score
  const years = profile.years_experience || 0;
  const projects = profile.projects || [];
  const industries = [...new Set(profile.industries || [])];
  const experience = Math.min(100, Math.min(40, years * 4) + Math.min(30, projects.length * 3) + Math.min(30, industries.length * 10));

  // Management Score
  const mgmt = profile.management_experience || {};
  let management = 20;
  if (mgmt.has_experience) {
    management += Math.min(40, (mgmt.max_team_size || 0) * 4);
    const roleVal = { PM: 20, PL: 15, テックリード: 15, アーキテクト: 15, CTO: 25 };
    management += Math.min(40, (mgmt.roles || []).reduce((s, r) => s + (roleVal[r] || 5), 0));
  }
  management = Math.min(100, management);

  // Certification Score
  const certs = profile.certifications || [];
  const certVal = { aws: 7, azure: 6, gcp: 6, security: 7, pm: 6, japanese_national: 4, other: 2 };
  const certification = Math.min(100, 10 + certs.reduce((s, c) => s + Math.min(15, (certVal[c.category] || 2) * 0.5 * 10), 0));

  // Scarcity Score
  const cats = new Set(skills.map(s => s.category));
  const highDemand = skills.filter(s => (RATES[s.name.toLowerCase()] || {}).demand >= 4).length;
  const hasFe = cats.has("frontend"), hasBe = cats.has("backend"), hasInfra = cats.has("infrastructure") || cats.has("devops");
  const scarcity = Math.min(100, Math.min(30, cats.size * 8) + Math.min(35, highDemand * 7) + (hasFe + hasBe + hasInfra) * 12);

  const scores = { technical: Math.round(technical), experience: Math.round(experience), management: Math.round(management), certification: Math.round(certification), scarcity: Math.round(scarcity) };
  const W = { technical: 0.3, experience: 0.25, management: 0.15, certification: 0.1, scarcity: 0.2 };
  const total = Math.round(Object.keys(W).reduce((s, k) => s + scores[k] * W[k], 0));

  // Base annual
  const skillVals = skills.map(s => {
    const r = RATES[s.name.toLowerCase()] || { low: 400, high: 800 };
    return ((r.low || 400) + (r.high || 800)) / 2 * expMult(s.years || 0);
  }).sort((a, b) => b - a).slice(0, 5);
  const weights = [1.0, 0.7, 0.5, 0.3, 0.2];
  const baseAnnual = skillVals.reduce((s, v, i) => s + v * (weights[i] || 0.1), 0) / weights.slice(0, skillVals.length).reduce((a, b) => a + b, 0);

  const mod = 0.6 + (total / 100) * 0.8;
  const mid = Math.round(baseAnnual * mod);
  const ff = 1.2;

  const topSkills = skills.map(s => {
    const r = RATES[s.name.toLowerCase()] || { demand: 3 };
    return { name: s.name, demand: r.demand, years: s.years, impact: +(r.demand * expMult(s.years || 0)).toFixed(2) };
  }).sort((a, b) => b.impact - a.impact).slice(0, 5);

  return {
    scores, total_score: total,
    estimated_annual: { low: Math.round(mid * 0.85), mid, high: Math.round(mid * 1.2) },
    estimated_rate: { low: Math.round(mid * 0.85 / 12 * ff), mid: Math.round(mid / 12 * ff), high: Math.round(mid * 1.2 / 12 * ff) },
    confidence: 75,
    top_skills: topSkills,
    recommendations: [],
  };
}

// ─── コンポーネント ───

function RadarChart({ scores }) {
  const axes = [
    { key: "technical", label: "技術力", angle: -90 },
    { key: "experience", label: "経験値", angle: -18 },
    { key: "scarcity", label: "希少性", angle: 54 },
    { key: "certification", label: "資格", angle: 126 },
    { key: "management", label: "マネジメント", angle: 198 },
  ];
  const cx = 150, cy = 150, maxR = 110;
  const toXY = (angle, r) => ({
    x: cx + r * Math.cos((angle * Math.PI) / 180),
    y: cy + r * Math.sin((angle * Math.PI) / 180),
  });

  const gridLevels = [20, 40, 60, 80, 100];
  const dataPoints = axes.map(a => {
    const val = scores[a.key] || 0;
    return toXY(a.angle, (val / 100) * maxR);
  });
  const dataPath = dataPoints.map((p, i) => `${i === 0 ? "M" : "L"}${p.x},${p.y}`).join(" ") + "Z";

  return (
    <svg viewBox="0 0 300 300" style={{ width: "100%", maxWidth: 320, margin: "0 auto", display: "block" }}>
      {gridLevels.map(level => {
        const pts = axes.map(a => toXY(a.angle, (level / 100) * maxR));
        const path = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p.x},${p.y}`).join(" ") + "Z";
        return <path key={level} d={path} fill="none" stroke={C.border} strokeWidth="1" opacity="0.5" />;
      })}
      {axes.map(a => {
        const end = toXY(a.angle, maxR);
        return <line key={a.key} x1={cx} y1={cy} x2={end.x} y2={end.y} stroke={C.border} strokeWidth="1" opacity="0.3" />;
      })}
      <path d={dataPath} fill={C.accent} fillOpacity="0.15" stroke={C.accent} strokeWidth="2.5" />
      {dataPoints.map((p, i) => (
        <circle key={i} cx={p.x} cy={p.y} r="4" fill={C.accent} />
      ))}
      {axes.map(a => {
        const labelPos = toXY(a.angle, maxR + 24);
        return (
          <text key={a.key} x={labelPos.x} y={labelPos.y} textAnchor="middle" dominantBaseline="central"
            fill={C.textDim} fontSize="11" fontWeight="500">
            {a.label} {scores[a.key]}
          </text>
        );
      })}
    </svg>
  );
}

function ScoreBar({ label, value, color }) {
  return (
    <div style={{ marginBottom: 10 }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
        <span style={{ fontSize: 13, color: C.textDim }}>{label}</span>
        <span style={{ fontSize: 13, color, fontWeight: 700 }}>{value}</span>
      </div>
      <div style={{ height: 6, background: C.border, borderRadius: 3, overflow: "hidden" }}>
        <div style={{ width: `${value}%`, height: "100%", background: `linear-gradient(90deg, ${C.gradientStart}, ${color || C.gradientEnd})`, borderRadius: 3, transition: "width 1s ease-out" }} />
      </div>
    </div>
  );
}

function ValueCard({ label, value, unit, sub, accent }) {
  return (
    <div style={{ background: C.card, border: `1px solid ${C.border}`, borderRadius: 12, padding: "20px 16px", textAlign: "center", flex: 1, minWidth: 120 }}>
      <div style={{ fontSize: 12, color: C.textDim, marginBottom: 8, letterSpacing: 1 }}>{label}</div>
      <div style={{ fontSize: 32, fontWeight: 800, color: accent || C.accent, lineHeight: 1 }}>{value}</div>
      <div style={{ fontSize: 13, color: C.textDim, marginTop: 4 }}>{unit}</div>
      {sub && <div style={{ fontSize: 11, color: C.textDim, marginTop: 6, opacity: 0.7 }}>{sub}</div>}
    </div>
  );
}

// ─── メインアプリ ───

export default function App() {
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState("demo"); // demo | upload
  const [fileName, setFileName] = useState("");
  const fileRef = useRef(null);

  const runDemo = useCallback(() => {
    setLoading(true);
    setTimeout(() => {
      const r = assessLocally(SAMPLE_PROFILE);
      setResult({ ...r, profile: SAMPLE_PROFILE });
      setLoading(false);
    }, 1500);
  }, []);

  const handleFile = useCallback(async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setFileName(file.name);
    setLoading(true);

    if (!API_BASE) {
      // APIが未設定 → デモデータで算出
      setTimeout(() => {
        const r = assessLocally(SAMPLE_PROFILE);
        setResult({ ...r, profile: { ...SAMPLE_PROFILE, name: file.name.replace(/\.[^.]+$/, "") } });
        setLoading(false);
      }, 2000);
      return;
    }

    try {
      // 1. Presigned URL取得
      const uploadRes = await fetch(`${API_BASE}/upload`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ file_name: file.name, content_type: file.type }),
      });
      const { upload_url, assess_id } = await uploadRes.json();

      // 2. S3アップロード
      await fetch(upload_url, { method: "PUT", body: file, headers: { "Content-Type": file.type } });

      // 3. ポーリングで結果取得
      let attempts = 0;
      const poll = setInterval(async () => {
        attempts++;
        const res = await fetch(`${API_BASE}/assess/${assess_id}`);
        if (res.ok) {
          const data = await res.json();
          if (data.status === "completed") {
            clearInterval(poll);
            setResult(data);
            setLoading(false);
          } else if (data.status === "error" || attempts > 30) {
            clearInterval(poll);
            setLoading(false);
            alert("算出エラーが発生しました");
          }
        }
        if (attempts > 30) { clearInterval(poll); setLoading(false); }
      }, 2000);
    } catch (err) {
      console.error(err);
      setLoading(false);
      alert("エラーが発生しました");
    }
  }, []);

  const scoreColor = (v) => v >= 75 ? C.green : v >= 50 ? C.accent : v >= 30 ? C.gold : C.red;

  return (
    <div style={{ minHeight: "100vh", background: C.bg, color: C.text, fontFamily: "'Noto Sans JP', 'SF Pro Display', -apple-system, sans-serif" }}>
      {/* Header */}
      <div style={{ background: `linear-gradient(135deg, ${C.bg} 0%, #0f172a 100%)`, borderBottom: `1px solid ${C.border}`, padding: "32px 24px 28px" }}>
        <div style={{ maxWidth: 800, margin: "0 auto" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 8 }}>
            <div style={{ width: 36, height: 36, borderRadius: 8, background: `linear-gradient(135deg, ${C.gradientStart}, ${C.gradientEnd})`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 18 }}>⚡</div>
            <h1 style={{ margin: 0, fontSize: 22, fontWeight: 800, background: `linear-gradient(135deg, ${C.gradientStart}, ${C.gradientEnd})`, WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent" }}>
              SE Market Value
            </h1>
          </div>
          <p style={{ margin: 0, fontSize: 13, color: C.textDim, paddingLeft: 48 }}>
            スキルシートからエンジニアの市場価値を自動算出
          </p>
        </div>
      </div>

      <div style={{ maxWidth: 800, margin: "0 auto", padding: "24px 16px 60px" }}>
        {/* Upload Section */}
        {!result && !loading && (
          <div style={{ textAlign: "center", padding: "48px 20px" }}>
            <div style={{ background: C.card, border: `2px dashed ${C.border}`, borderRadius: 16, padding: "48px 24px", maxWidth: 500, margin: "0 auto", cursor: "pointer", transition: "border-color 0.2s" }}
              onMouseEnter={e => e.currentTarget.style.borderColor = C.accent}
              onMouseLeave={e => e.currentTarget.style.borderColor = C.border}
              onClick={() => fileRef.current?.click()}>
              <div style={{ fontSize: 48, marginBottom: 16 }}>📄</div>
              <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 8 }}>スキルシートをアップロード</div>
              <div style={{ fontSize: 13, color: C.textDim }}>PDF / Excel / CSV に対応</div>
              <input ref={fileRef} type="file" accept=".pdf,.xlsx,.xls,.csv,.txt" onChange={handleFile} style={{ display: "none" }} />
            </div>
            <div style={{ marginTop: 24 }}>
              <span style={{ fontSize: 12, color: C.textDim }}>or</span>
              <button onClick={runDemo}
                style={{ display: "block", margin: "12px auto", padding: "10px 28px", background: "transparent", border: `1px solid ${C.accent}`, borderRadius: 8, color: C.accent, fontSize: 14, fontWeight: 600, cursor: "pointer", transition: "all 0.2s" }}
                onMouseEnter={e => { e.currentTarget.style.background = C.accent; e.currentTarget.style.color = C.bg; }}
                onMouseLeave={e => { e.currentTarget.style.background = "transparent"; e.currentTarget.style.color = C.accent; }}>
                デモデータで試す
              </button>
            </div>
          </div>
        )}

        {/* Loading */}
        {loading && (
          <div style={{ textAlign: "center", padding: "80px 20px" }}>
            <div style={{ width: 56, height: 56, border: `3px solid ${C.border}`, borderTopColor: C.accent, borderRadius: "50%", margin: "0 auto 24px", animation: "spin 1s linear infinite" }} />
            <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 8 }}>解析中...</div>
            <div style={{ fontSize: 13, color: C.textDim }}>スキルシートをAIが読み取り、市場価値を算出しています</div>
            <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
          </div>
        )}

        {/* Results */}
        {result && !loading && (
          <div>
            {/* Name & Total */}
            <div style={{ textAlign: "center", marginBottom: 32 }}>
              <div style={{ fontSize: 14, color: C.textDim, marginBottom: 4 }}>{result.profile?.name || "匿名"} の市場価値</div>
              <div style={{ fontSize: 14, color: C.textDim }}>
                総合スコア
                <span style={{ fontSize: 48, fontWeight: 900, margin: "0 8px", background: `linear-gradient(135deg, ${C.gradientStart}, ${C.gradientEnd})`, WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent" }}>
                  {result.total_score}
                </span>
                / 100
              </div>
              <div style={{ display: "inline-block", padding: "4px 16px", borderRadius: 20, fontSize: 12, fontWeight: 600, marginTop: 8, background: `${scoreColor(result.total_score)}22`, color: scoreColor(result.total_score), border: `1px solid ${scoreColor(result.total_score)}44` }}>
                信頼度 {result.confidence}%
              </div>
            </div>

            {/* Value Cards */}
            <div style={{ display: "flex", gap: 12, marginBottom: 28, flexWrap: "wrap" }}>
              <ValueCard label="推定年収" value={result.estimated_annual.mid} unit="万円" sub={`${result.estimated_annual.low}〜${result.estimated_annual.high}万円`} accent={C.green} />
              <ValueCard label="推定単価(月)" value={result.estimated_rate.mid} unit="万円/月" sub={`${result.estimated_rate.low}〜${result.estimated_rate.high}万円`} accent={C.accent} />
            </div>

            {/* Radar + Bars */}
            <div style={{ display: "flex", gap: 20, marginBottom: 28, flexWrap: "wrap" }}>
              <div style={{ flex: "1 1 280px", background: C.card, border: `1px solid ${C.border}`, borderRadius: 12, padding: 20 }}>
                <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 16, color: C.textDim, letterSpacing: 1 }}>5軸評価</div>
                <RadarChart scores={result.scores} />
              </div>
              <div style={{ flex: "1 1 280px", background: C.card, border: `1px solid ${C.border}`, borderRadius: 12, padding: 20 }}>
                <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 16, color: C.textDim, letterSpacing: 1 }}>スコア内訳</div>
                <ScoreBar label="技術力 (30%)" value={result.scores.technical} color={scoreColor(result.scores.technical)} />
                <ScoreBar label="経験値 (25%)" value={result.scores.experience} color={scoreColor(result.scores.experience)} />
                <ScoreBar label="希少性 (20%)" value={result.scores.scarcity} color={scoreColor(result.scores.scarcity)} />
                <ScoreBar label="マネジメント (15%)" value={result.scores.management} color={scoreColor(result.scores.management)} />
                <ScoreBar label="資格 (10%)" value={result.scores.certification} color={scoreColor(result.scores.certification)} />
              </div>
            </div>

            {/* Top Skills */}
            {result.top_skills?.length > 0 && (
              <div style={{ background: C.card, border: `1px solid ${C.border}`, borderRadius: 12, padding: 20, marginBottom: 28 }}>
                <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 16, color: C.textDim, letterSpacing: 1 }}>市場価値貢献スキル TOP5</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                  {result.top_skills.map((s, i) => (
                    <div key={i} style={{ display: "flex", alignItems: "center", gap: 8, background: `${C.accent}11`, border: `1px solid ${C.accent}33`, borderRadius: 8, padding: "8px 14px" }}>
                      <span style={{ fontSize: 16, fontWeight: 800, color: i === 0 ? C.gold : C.accent, minWidth: 20 }}>#{i + 1}</span>
                      <div>
                        <div style={{ fontSize: 14, fontWeight: 600 }}>{s.name}</div>
                        <div style={{ fontSize: 11, color: C.textDim }}>需要{s.demand} · {s.years}年 · 影響度{s.impact}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Skills Grid */}
            {result.profile?.skills?.length > 0 && (
              <div style={{ background: C.card, border: `1px solid ${C.border}`, borderRadius: 12, padding: 20, marginBottom: 28 }}>
                <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 16, color: C.textDim, letterSpacing: 1 }}>抽出スキル一覧</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                  {result.profile.skills.map((s, i) => {
                    const catColor = { backend: "#3b82f6", frontend: "#f59e0b", infrastructure: "#10b981", database: "#8b5cf6", ai_ml: "#ef4444", mobile: "#ec4899", security: "#f97316", pm: "#06b6d4" };
                    const bg = catColor[s.category] || "#64748b";
                    return (
                      <span key={i} style={{ padding: "4px 12px", borderRadius: 6, fontSize: 12, fontWeight: 500, background: `${bg}22`, color: bg, border: `1px solid ${bg}44` }}>
                        {s.name} ({s.years}y)
                      </span>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Reset */}
            <div style={{ textAlign: "center", marginTop: 32 }}>
              <button onClick={() => { setResult(null); setFileName(""); }}
                style={{ padding: "10px 32px", background: "transparent", border: `1px solid ${C.border}`, borderRadius: 8, color: C.textDim, fontSize: 14, cursor: "pointer" }}>
                別のスキルシートを評価する
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
