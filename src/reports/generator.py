"""
Live Case-Scoped Report Generator for CRIMENET.
Extracts live database evidence, graph entities, CCC metrics, and generates
transparent analytical reports with version lineage and Section 65B Drafts.
Zero hardcoding — strictly compiles live case state.
"""

import hashlib
import html
import time
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from src.reports.models import (
    ReportDetail,
    ReportGenerateRequest,
    ReportTemplateType,
    ReportStatus
)


class ReportGenerator:
    @staticmethod
    def generate(
        case: Any,
        artifacts: List[Any],
        graph_data: Dict[str, Any],
        parsed_observations_count: int,
        request: ReportGenerateRequest,
        version_str: str,
        version_number: int,
        previous_version_id: Optional[str],
        author: str,
        locations_data: Optional[Dict[str, Any]] = None,
        observations_summary: Optional[Dict[str, Any]] = None,
    ) -> ReportDetail:
        now_ts = time.time()
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        case_id = case.case_id if hasattr(case, "case_id") else str(case.get("case_id", "UNKNOWN"))
        case_name = case.case_name if hasattr(case, "case_name") else str(case.get("case_name", "Untitled Case"))
        case_desc = case.description if hasattr(case, "description") else str(case.get("description", ""))
        case_status = case.status.value if hasattr(case.status, "value") else str(case.status)

        report_id = f"REP-{case_id}-{uuid.uuid4().hex[:8].upper()}"

        # Default title based on template if not provided
        default_titles = {
            ReportTemplateType.COMPREHENSIVE_DOSSIER: f"Forensic Investigation Report — Human Review Required — {case_name}",
            ReportTemplateType.EXECUTIVE_BRIEF: f"Executive Analytical Intelligence Brief (Human Review Required) — {case_name}",
            ReportTemplateType.SECTION_65B_DRAFT: f"Section 65B Electronic Evidence Review Draft (Human Review Required) — {case_name}",
            ReportTemplateType.NETWORK_LINKAGE: f"Contact Network & Analytical Linkage Report (Human Review Required) — {case_name}",
        }
        title = request.title.strip() if request.title and request.title.strip() else default_titles.get(
            request.template_type, f"Forensic Investigation Report — Human Review Required — {case_name}"
        )

        def _val(obj: Any, key: str, default: Any = "") -> Any:
            if isinstance(obj, dict):
                return obj.get(key, default)
            val = getattr(obj, key, default)
            if hasattr(val, "value"):
                return val.value
            return val if val is not None else default

        # 1. Artifacts summary from live data
        total_artifacts = len(artifacts)
        category_counts: Dict[str, int] = {}
        deleted_count = 0
        allocated_count = 0
        artifacts_sample = []

        for a in artifacts:
            cat = str(_val(a, "category", "OTHER"))
            alloc = str(_val(a, "allocation_status", "ALLOCATED"))
            category_counts[cat] = category_counts.get(cat, 0) + 1
            if alloc == "DELETED" or cat in ["DELETED", "DELETED_FILE"]:
                deleted_count += 1
            else:
                allocated_count += 1

            if len(artifacts_sample) < 15:
                artifacts_sample.append({
                    "id": str(_val(a, "artifact_id", "")),
                    "filename": str(_val(a, "filename", "")),
                    "category": cat,
                    "mime": str(_val(a, "mime_type", "")),
                    "size_bytes": int(_val(a, "size_bytes", 0) or 0),
                    "sha256": str(_val(a, "sha256", "")),
                    "status": alloc
                })

        # 2. Live graph nodes (Entity Intelligence & Analytical Leads)
        nodes = graph_data.get("nodes", [])
        total_entities = len(nodes)
        leads_sample = []
        for n in nodes:
            leads_sample.append({
                "id": n.get("id", ""),
                "name": n.get("canonical_name") or n.get("label") or n.get("id", ""),
                "type": n.get("entity_type", "ENTITY"),
                "layer": n.get("layer", 3),
                "is_anchor": n.get("is_anchor", False),
                "role": n.get("role", "Identified Entity Lead"),
                "status": n.get("human_verification_status", "UNDER_REVIEW"),
                "evidence_refs": n.get("source_evidence_ids", [])
            })

        # 3. Live graph edges (Evidence-backed Relationships)
        edges = graph_data.get("edges", [])
        total_relationships = len(edges)
        relationships_sample = []
        for e in edges:
            relationships_sample.append({
                "id": e.get("id", ""),
                "source": e.get("source", ""),
                "target": e.get("target", ""),
                "relationship": e.get("relationship") or e.get("relationship_type", "CONNECTED_TO"),
                "interaction_count": e.get("interaction_count", 1),
                "ccc_score": e.get("ccc_score", 0),
                "is_consolidated": e.get("is_consolidated", False)
            })

        # 3b. Victim, Anchor, Locations & Observation Signals
        anchor_info = graph_data.get("anchor") if isinstance(graph_data, dict) else None
        victim_info = graph_data.get("victim") if isinstance(graph_data, dict) else None
        anchor_name = (
            (anchor_info.get("label") or anchor_info.get("id")) if isinstance(anchor_info, dict) else None
        ) or (
            getattr(getattr(case, "anchor", None), "canonical_name", None)
        ) or f"Primary Subject ({case_id})"
        victim_name = (
            (victim_info.get("label") or victim_info.get("id")) if isinstance(victim_info, dict) else None
        ) or f"Case Victim ({case_id})"

        loc_payload = locations_data or {}
        location_items = loc_payload.get("locations") or []
        route_items = loc_payload.get("routes") or []
        total_locations = int(loc_payload.get("total_locations", len(location_items)) or len(location_items))
        active_routes = int(loc_payload.get("active_routes", len(route_items)) or len(route_items))
        obs_breakdown = (observations_summary or {}).get("breakdown", {})

        # Prioritize Anchor -> Layer 1 -> Layer 2 -> Layer 3 leads cleanly
        leads_sample.sort(key=lambda item: (0 if item.get("is_anchor") else 1, int(item.get("layer", 3))))
        relationships_sample.sort(key=lambda item: (-int(item.get("ccc_score", 0) or 0), -int(item.get("interaction_count", 1) or 1)))

        # Stats dictionary
        stats = {
            "total_artifacts": total_artifacts,
            "allocated_artifacts": allocated_count,
            "deleted_artifacts": deleted_count,
            "category_breakdown": category_counts,
            "total_entities": total_entities,
            "total_relationships": total_relationships,
            "parsed_observations_count": parsed_observations_count,
            "observation_breakdown": obs_breakdown,
            "total_locations": total_locations,
            "active_routes": active_routes,
            "anchor_id": anchor_info.get("id") if isinstance(anchor_info, dict) else None,
            "anchor_name": anchor_name,
            "victim_name": victim_name,
        }

        source_scope = {
            "template_type": request.template_type.value,
            "include_deleted": request.include_deleted,
            "include_unverified": request.include_unverified,
            "author_notes": request.notes or "",
            "case_status": case_status
        }

        template_focus = {
            ReportTemplateType.COMPREHENSIVE_DOSSIER: "Full multi-source forensic synthesis covering artifacts, canonical entity leads, contact networks, and GPS movement traces.",
            ReportTemplateType.EXECUTIVE_BRIEF: "Executive intelligence brief summarizing key suspects, high-risk connections, and spatial movements.",
            ReportTemplateType.SECTION_65B_DRAFT: "Statutory electronic evidence verification and hash-integrity ledger prepared for examiner sign-off.",
            ReportTemplateType.NETWORK_LINKAGE: "Graph-centric relationship & Cross-Case Corroboration (CCC) analysis centered on the case subject.",
        }.get(request.template_type, "Forensic analytical dossier compiled from live case evidence.")

        summary_text = (
            f"Analytical report for {case_name} ({case_id}) compiled on {now_iso}. "
            f"Encompasses {total_artifacts} evidentiary artifacts, {parsed_observations_count} parsed observations, "
            f"{total_entities} canonical entity leads, {total_relationships} interaction links, and "
            f"{total_locations} geolocation waypoints ({active_routes} travel routes)."
        )

        # 4. Generate Section 65B / BSA Section 63 Draft
        legal_draft = {
            "draft_title": "Section 65B / BSA Sec 63 Certificate Draft — Examiner Review",
            "statutory_reference": "Section 63 Bharatiya Sakshya Adhiniyam (BSA), 2023 / Section 65B Indian Evidence Act",
            "certification_status": "DRAFT_PENDING_HUMAN_SIGNATURE",
            "examiner_disclaimer": "This document is a system-generated analytical draft. It does not constitute completed certification, judicial approval, or an examiner oath. An authorized human forensic examiner must review, complete, and execute this certificate prior to judicial presentation.",
            "target_case_id": case_id,
            "evidence_image_hash": artifacts_sample[0]["sha256"] if artifacts_sample else "NOT_AVAILABLE",
            "artifacts_covered_count": total_artifacts,
            "generated_timestamp": now_iso
        }

        # 5. Build Markdown content
        markdown_content = ReportGenerator._build_markdown(
            report_id=report_id,
            title=title,
            version=version_str,
            case_id=case_id,
            case_name=case_name,
            case_desc=case_desc,
            author=author,
            timestamp_iso=now_iso,
            request=request,
            stats=stats,
            leads=leads_sample,
            relationships=relationships_sample,
            artifacts=artifacts_sample,
            locations=location_items,
            routes=route_items,
            template_focus=template_focus,
            legal_draft=legal_draft
        )

        # Compute cryptographic SHA-256 digest of the markdown content
        sha256_digest = hashlib.sha256(markdown_content.encode("utf-8")).hexdigest()

        # 6. Build HTML content
        html_content = ReportGenerator._build_html(
            report_id=report_id,
            title=title,
            version=version_str,
            case_id=case_id,
            case_name=case_name,
            case_desc=case_desc,
            author=author,
            timestamp_iso=now_iso,
            sha256_digest=sha256_digest,
            request=request,
            stats=stats,
            leads=leads_sample,
            relationships=relationships_sample,
            artifacts=artifacts_sample,
            locations=location_items,
            routes=route_items,
            template_focus=template_focus,
            legal_draft=legal_draft
        )

        return ReportDetail(
            report_id=report_id,
            case_id=case_id,
            version=version_str,
            version_number=version_number,
            previous_version_id=previous_version_id,
            is_current=True,
            title=title,
            template_type=request.template_type.value,
            status=ReportStatus.SYSTEM_GENERATED.value,
            author=author,
            created_at=now_ts,
            created_at_iso=now_iso,
            sha256=sha256_digest,
            summary=summary_text,
            content_html=html_content,
            content_markdown=markdown_content,
            stats=stats,
            source_scope=source_scope,
            legal_draft=legal_draft
        )

    @staticmethod
    def _build_markdown(
        report_id: str,
        title: str,
        version: str,
        case_id: str,
        case_name: str,
        case_desc: str,
        author: str,
        timestamp_iso: str,
        request: ReportGenerateRequest,
        stats: Dict[str, Any],
        leads: List[Dict[str, Any]],
        relationships: List[Dict[str, Any]],
        artifacts: List[Dict[str, Any]],
        locations: List[Dict[str, Any]],
        routes: List[Dict[str, Any]],
        template_focus: str,
        legal_draft: Dict[str, Any]
    ) -> str:
        cat_lines = "\n".join([f"- **{k}**: {v} artifacts" for k, v in stats.get("category_breakdown", {}).items()]) or "- None recorded"
        obs_lines = "\n".join([f"- **{k}**: {v} observations" for k, v in sorted(stats.get("observation_breakdown", {}).items(), key=lambda kv: -kv[1])[:10]]) or "- Pending deep binary parsing"

        leads_table = "| Entity ID | Canonical Label / Name | Type | Layer | Status |\n|---|---|---|---|---|\n"
        for l in leads[:25]:
            leads_table += f"| `{l['id']}` | {l['name']} | {l['type']} | Layer {l['layer']} | {l['status']} |\n"
        if not leads:
            leads_table = "_No entity leads currently identified for this case._\n"

        rel_table = "| Source | Target | Interaction Type | Volume | CCC Score |\n|---|---|---|---|---|\n"
        for r in relationships[:25]:
            rel_table += f"| `{r['source']}` | `{r['target']}` | {r['relationship']} | {r['interaction_count']}x | {r['ccc_score']} |\n"
        if not relationships:
            rel_table = "_No relationship links currently recorded for this case._\n"

        art_table = "| Artifact ID | Filename | Category | Size | SHA-256 Digest |\n|---|---|---|---|---|\n"
        for a in artifacts[:20]:
            art_table += f"| `{a['id']}` | {a['filename']} | {a['category']} | {a['size_bytes'] / 1024:.1f} KB | `{a['sha256'][:16]}...` |\n"
        if not artifacts:
            art_table = "_No artifacts currently registered for this case._\n"

        loc_table = "| Timestamp | Waypoint / City | Coordinates | Source & Device | Artifact |\n|---|---|---|---|---|\n"
        for loc in locations[:20]:
            loc_table += (
                f"| {loc.get('timestamp', '--')} | {loc.get('city', 'Waypoint')} | "
                f"`{float(loc.get('lat', 0)):.4f}, {float(loc.get('lng', 0)):.4f}` | "
                f"{loc.get('device', 'Device')} ({loc.get('source_type', 'GPS')}) | `{loc.get('source_artifact', '--')}` |\n"
            )
        if not locations:
            loc_table = "_No GPS, EXIF, or cellular location waypoints extracted for this case._\n"

        route_lines = "\n".join([f"- **{rt.get('label', '')}** ({rt.get('departure', '')} -> {rt.get('arrival', '')})" for rt in routes[:10]]) or "- No sequential multi-stop routes established."
        notes_sec = f"\n### Investigator Review Notes\n{request.notes}\n" if request.notes else ""

        return f"""# CRIMENET Forensic Investigation Report
**System-generated analytical report — Human review required**

---

### Report Metadata
- **Report Title:** {title}
- **Report ID:** `{report_id}`
- **Template Focus:** {request.template_type.value} — {template_focus}
- **Version:** {version}
- **Target Case:** {case_name} (`{case_id}`)
- **Center Victim:** {stats.get('victim_name', '--')}
- **Case Anchor Subject:** {stats.get('anchor_name', '--')}
- **Author / Generated By:** {author}
- **Generated Timestamp:** {timestamp_iso}
- **Status:** SYSTEM_GENERATED (Human Review Required)
{notes_sec}
---

## 1. Case Overview & Scope
- **Case Identifier:** `{case_id}`
- **Title:** {case_name}
- **Summary:** {case_desc or 'Standard evidentiary scope.'}
- **Total Forensic Artifacts:** {stats.get('total_artifacts', 0)} ({stats.get('allocated_artifacts', 0)} allocated, {stats.get('deleted_artifacts', 0)} recovered/deleted)
- **Deep Observations Extracted:** {stats.get('parsed_observations_count', 0)}
- **Resolved Entity Leads:** {stats.get('total_entities', 0)}
- **Evidence-Backed Relationships:** {stats.get('total_relationships', 0)}
- **Geolocation Waypoints & Routes:** {stats.get('total_locations', 0)} waypoints, {stats.get('active_routes', 0)} sequential routes

### Artifact Category Distribution
{cat_lines}

### Extracted Observation Signals
{obs_lines}

---

## 2. Entity Intelligence & Analytical Leads
_Analytical prioritization based on case evidence. These leads represent analytical entities identified from parsed data and require human examiner validation._

{leads_table}

---

## 3. Contact Network & Analytical Prioritization
_Summary of evidence-backed relationships, interaction counts, and Cross-Case Corroboration (CCC) scores._

{rel_table}

---

## 4. Evidence & Artifact Provenance Register
_Cryptographically verified artifacts associated with this investigation._

{art_table}

---

## 5. Victim Travel & Geolocation Intelligence
_Geographic coordinates, device EXIF tags, and chronological trajectory routes extracted from case evidence._

{loc_table}

### Chronological Movement Routes
{route_lines}

---

## 6. Section 65B Certificate Draft / Examiner Review
> [!IMPORTANT]
> **DRAFT FOR HUMAN EXAMINER REVIEW — NOT AN OFFICIAL COURT CERTIFICATION**
> In accordance with Section 63 of the Bharatiya Sakshya Adhiniyam (BSA), 2023 and Section 65B of the Indian Evidence Act, this section serves as an analytical draft. It does not constitute legal admissibility, judicial approval, or an examiner oath. An authorized human digital forensics examiner must independently verify, complete, and sign the official certificate prior to court tender.

- **Target Evidence Reference:** `{case_id}`
- **Artifacts Included:** {stats.get('total_artifacts', 0)} items
- **Primary Digest Reference:** `{legal_draft.get('evidence_image_hash', '--')}`
- **Draft Generation Timestamp:** {timestamp_iso}
- **Human Examiner Signature:** `___________________________` (Pending Execution)
- **Examiner Designation / Badge:** `___________________________`
- **Date of Execution:** `___________________________`
"""

    @staticmethod
    def _build_html(
        report_id: str,
        title: str,
        version: str,
        case_id: str,
        case_name: str,
        case_desc: str,
        author: str,
        timestamp_iso: str,
        sha256_digest: str,
        request: ReportGenerateRequest,
        stats: Dict[str, Any],
        leads: List[Dict[str, Any]],
        relationships: List[Dict[str, Any]],
        artifacts: List[Dict[str, Any]],
        locations: List[Dict[str, Any]],
        routes: List[Dict[str, Any]],
        template_focus: str,
        legal_draft: Dict[str, Any]
    ) -> str:
        esc = lambda v: html.escape(str(v or ""))
        short_id = lambda v, n=18: (str(v)[:n] + "…") if len(str(v or "")) > n else str(v or "")

        leads_rows = "".join([
            f"<tr><td class='mono accent' title='{esc(l['id'])}'>{esc(short_id(l['id'], 18))}</td><td><strong>{esc(l['name'])}</strong></td><td><span class='badge-role'>{esc(l['type'])}</span></td><td>L{esc(l['layer'])}</td><td><span class='badge-status'>{esc(l['status'])}</span></td></tr>"
            for l in leads[:25]
        ]) or "<tr><td colspan='5' style='text-align:center; color:#64748b; padding:12px;'>No entity leads identified in case evidence.</td></tr>"

        rel_rows = "".join([
            f"<tr><td class='mono' title='{esc(r['source'])}'>{esc(short_id(r['source'], 16))}</td><td class='mono' title='{esc(r['target'])}'>{esc(short_id(r['target'], 16))}</td><td><strong>{esc(r['relationship'])}</strong></td><td class='mono'>{r['interaction_count']}x</td><td><span class='badge-ccc'>{r['ccc_score']}</span></td></tr>"
            for r in relationships[:25]
        ]) or "<tr><td colspan='5' style='text-align:center; color:#64748b; padding:12px;'>No relationship links identified in case evidence.</td></tr>"

        art_rows = "".join([
            f"<tr><td class='mono accent' title='{esc(a['id'])}'>{esc(short_id(a['id'], 18))}</td><td title='{esc(a['filename'])}'>{esc(short_id(a['filename'], 28))}</td><td><span class='badge-cat'>{esc(a['category'])}</span></td><td class='mono'>{a['size_bytes'] / 1024:.1f} KB</td><td class='mono hash' title='{esc(a['sha256'])}'>{esc(a['sha256'][:14])}…</td></tr>"
            for a in artifacts[:20]
        ]) or "<tr><td colspan='5' style='text-align:center; color:#64748b; padding:12px;'>No artifacts registered for this case.</td></tr>"

        loc_rows = "".join([
            f"<tr><td class='mono'>{esc(loc.get('timestamp', '--'))}</td><td><strong>{esc(loc.get('city', 'Waypoint'))}</strong></td><td class='mono'>{float(loc.get('lat', 0)):.4f}, {float(loc.get('lng', 0)):.4f}</td><td>{esc(loc.get('device', 'Camera'))}</td><td class='mono accent' title='{esc(loc.get('source_artifact', ''))}'>{esc(short_id(loc.get('source_artifact', '--'), 16))}</td></tr>"
            for loc in locations[:20]
        ]) or "<tr><td colspan='5' style='text-align:center; color:#64748b; padding:12px;'>No geolocation waypoints extracted for this case.</td></tr>"

        cat_badges = " ".join([
            f"<span class='stat-pill'><strong>{esc(k)}:</strong> {v}</span>"
            for k, v in stats.get("category_breakdown", {}).items()
        ]) or "<span class='stat-pill'>None</span>"

        obs_badges = " ".join([
            f"<span class='stat-pill'><strong>{esc(k)}:</strong> {v}</span>"
            for k, v in sorted(stats.get("observation_breakdown", {}).items(), key=lambda kv: -kv[1])[:8]
        ])

        routes_html = ""
        if routes:
            route_items_html = "".join([
                f"<li style='margin-bottom:4px;'><strong>{esc(rt.get('label', ''))}</strong> <span class='mono' style='font-size:10px; opacity:0.8;'>({esc(rt.get('departure', ''))} &rarr; {esc(rt.get('arrival', ''))})</span></li>"
                for rt in routes[:8]
            ])
            routes_html = f"<div class='summary-card' style='margin-top:10px;'><strong>Chronological Movement Segments ({len(routes)}):</strong><ul style='margin:6px 0 0 18px; padding:0; font-size:11px;'>{route_items_html}</ul></div>"

        notes_html = ""
        if request.notes:
            notes_html = f"""
            <div class="report-box" style="margin-top:14px; border-left:3px solid #0284c7;">
                <div style="font-size:10.5px; font-weight:700; color:#0284c7; text-transform:uppercase; margin-bottom:4px;">Investigator Review Notes</div>
                <div style="font-size:12px; line-height:1.5;">{esc(request.notes)}</div>
            </div>
            """

        return f"""
        <div class="report-document">
            <!-- REPORT IDENTITY BANNER -->
            <div class="report-header-banner">
                <div class="report-header-top" style="flex-wrap:wrap; gap:10px;">
                    <div class="report-brand">
                        <div class="report-shield">⚖️</div>
                        <div>
                            <div class="report-title-main">CRIMENET Forensic Investigation Report</div>
                            <div class="report-subtitle-main">System-generated analytical report — Human review required</div>
                        </div>
                    </div>
                    <div class="report-meta-badge">
                        <span class="report-ver-badge">{esc(version)}</span>
                        <span class="report-status-badge">SYSTEM_GENERATED</span>
                    </div>
                </div>
            </div>

            <!-- METADATA STRIP -->
            <div class="report-meta-grid">
                <div class="meta-item">
                    <span class="meta-label">Dossier Title</span>
                    <span class="meta-value"><strong>{esc(title)}</strong></span>
                </div>
                <div class="meta-item">
                    <span class="meta-label">Report ID</span>
                    <span class="meta-value mono accent" title="{esc(report_id)}">{esc(report_id)}</span>
                </div>
                <div class="meta-item">
                    <span class="meta-label">Target Case Scope</span>
                    <span class="meta-value"><strong>{esc(case_name)}</strong> <span class="mono" style="color:#64748b;">({esc(case_id)})</span></span>
                </div>
                <div class="meta-item">
                    <span class="meta-label">Case Victim / Subject</span>
                    <span class="meta-value">{esc(stats.get('victim_name', '--'))} / <strong>{esc(stats.get('anchor_name', '--'))}</strong></span>
                </div>
                <div class="meta-item">
                    <span class="meta-label">Generated By</span>
                    <span class="meta-value">{esc(author)} &bull; <span class="mono">{esc(timestamp_iso)}</span></span>
                </div>
                <div class="meta-item">
                    <span class="meta-label">Cryptographic SHA-256</span>
                    <span class="meta-value mono hash" title="{esc(sha256_digest)}">{esc(sha256_digest[:22])}…</span>
                </div>
            </div>

            {notes_html}

            <!-- SECTION 1: CASE OVERVIEW -->
            <div class="report-section">
                <h3 class="section-title">1. Case Overview &amp; Evidence Scope</h3>
                <div class="summary-card">
                    <p style="margin-bottom:6px; line-height:1.5;">{esc(case_desc or 'Evidentiary investigation conducted under CRIMENET isolated analytical workspace.')}</p>
                    <p style="margin-bottom:10px; font-size:11px; color:#64748b;"><strong>Scope ({esc(request.template_type.value)}):</strong> {esc(template_focus)}</p>
                    <div style="display:flex; flex-wrap:wrap; gap:6px; margin-top:8px;">
                        <span class="stat-pill"><strong>Artifacts:</strong> {stats.get('total_artifacts', 0)}</span>
                        <span class="stat-pill"><strong>Observations:</strong> {stats.get('parsed_observations_count', 0)}</span>
                        <span class="stat-pill"><strong>Entity Leads:</strong> {stats.get('total_entities', 0)}</span>
                        <span class="stat-pill"><strong>Links:</strong> {stats.get('total_relationships', 0)}</span>
                        <span class="stat-pill"><strong>GPS Waypoints:</strong> {stats.get('total_locations', 0)}</span>
                        <span class="stat-pill"><strong>Travel Routes:</strong> {stats.get('active_routes', 0)}</span>
                    </div>
                    <div style="margin-top:10px; font-size:11px;">
                        <strong>Artifact Categories:</strong> {cat_badges}
                    </div>
                    {f"<div style='margin-top:8px; font-size:11px;'><strong>Parsed Signals:</strong> {obs_badges}</div>" if obs_badges else ""}
                </div>
            </div>

            <!-- SECTION 2: ENTITY INTELLIGENCE & ANALYTICAL LEADS -->
            <div class="report-section">
                <h3 class="section-title">2. Entity Intelligence &amp; Analytical Leads</h3>
                <div class="section-note">
                    Analytical entities identified and resolved across evidence artifacts. Subject leads require human examiner validation.
                </div>
                <div class="table-container">
                    <table class="report-table">
                        <thead>
                            <tr>
                                <th>Entity ID</th>
                                <th>Canonical Name</th>
                                <th>Type</th>
                                <th>Zone</th>
                                <th>Status</th>
                            </tr>
                        </thead>
                        <tbody>
                            {leads_rows}
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- SECTION 3: CONTACT NETWORK & PRIORITIZATION -->
            <div class="report-section">
                <h3 class="section-title">3. Contact Network &amp; Analytical Prioritization</h3>
                <div class="section-note">
                    Evidence-backed interaction vectors between identified entities, including interaction volume and Cross-Case Corroboration (CCC) scores.
                </div>
                <div class="table-container">
                    <table class="report-table">
                        <thead>
                            <tr>
                                <th>Source</th>
                                <th>Target</th>
                                <th>Vector</th>
                                <th>Vol</th>
                                <th>CCC</th>
                            </tr>
                        </thead>
                        <tbody>
                            {rel_rows}
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- SECTION 4: FORENSIC EVIDENCE & ARTIFACT PROVENANCE -->
            <div class="report-section">
                <h3 class="section-title">4. Evidence &amp; Artifact Provenance Ledger</h3>
                <div class="section-note">
                    Register of forensically preserved artifacts with verified SHA-256 cryptographic digests.
                </div>
                <div class="table-container">
                    <table class="report-table">
                        <thead>
                            <tr>
                                <th>Artifact ID</th>
                                <th>Filename</th>
                                <th>Category</th>
                                <th>Size</th>
                                <th>SHA-256</th>
                            </tr>
                        </thead>
                        <tbody>
                            {art_rows}
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- SECTION 5: VICTIM TRAVEL & GEOLOCATION INTELLIGENCE -->
            <div class="report-section">
                <h3 class="section-title">5. Victim Travel &amp; Geolocation Intelligence</h3>
                <div class="section-note">
                    Chronological GPS coordinates, camera EXIF headers, and tower/binary traces extracted across case artifacts.
                </div>
                <div class="table-container">
                    <table class="report-table">
                        <thead>
                            <tr>
                                <th>Timestamp</th>
                                <th>Waypoint</th>
                                <th>Coordinates</th>
                                <th>Device</th>
                                <th>Source</th>
                            </tr>
                        </thead>
                        <tbody>
                            {loc_rows}
                        </tbody>
                    </table>
                </div>
                {routes_html}
            </div>

            <!-- SECTION 6: SECTION 65B / BSA SECTION 63 CERTIFICATE DRAFT -->
            <div class="report-section">
                <h3 class="section-title">6. Section 65B Certificate Draft / Examiner Review</h3>
                <div class="legal-draft-card">
                    <div class="legal-draft-header" style="flex-wrap:wrap; gap:6px;">
                        <span class="badge-draft">DRAFT FOR HUMAN EXAMINER REVIEW</span>
                        <span class="mono" style="font-size:10px; color:#64748b;">Ref: Sec 63 BSA, 2023 / Sec 65B Indian Evidence Act</span>
                    </div>
                    <div class="legal-disclaimer">
                        <strong>NOTICE:</strong> This section is a system-generated analytical draft. It does not claim legal admissibility, official certification, examiner oath, judicial approval, or completed certification. An authorized human forensic examiner must independently verify, verify hashes, and sign prior to court submission.
                    </div>
                    <div class="legal-draft-body">
                        <div class="draft-row">
                            <span class="draft-lbl">Target Case ID:</span>
                            <span class="draft-val mono">{esc(case_id)}</span>
                        </div>
                        <div class="draft-row">
                            <span class="draft-lbl">Artifacts Analyzed:</span>
                            <span class="draft-val">{stats.get('total_artifacts', 0)} digital items ({stats.get('total_locations', 0)} geo traces)</span>
                        </div>
                        <div class="draft-row">
                            <span class="draft-lbl">Primary Hash Reference:</span>
                            <span class="draft-val mono hash" style="word-break:break-all;">{esc(legal_draft.get('evidence_image_hash', '--'))}</span>
                        </div>
                        <div class="draft-row">
                            <span class="draft-lbl">Draft Generated:</span>
                            <span class="draft-val mono">{esc(timestamp_iso)}</span>
                        </div>

                        <div class="signature-block">
                            <div class="sig-line">
                                <div class="sig-field">________________________</div>
                                <div class="sig-desc">Digital Evidence Examiner</div>
                            </div>
                            <div class="sig-line">
                                <div class="sig-field">________________________</div>
                                <div class="sig-desc">Designation / Seal</div>
                            </div>
                            <div class="sig-line">
                                <div class="sig-field">________________________</div>
                                <div class="sig-desc">Date of Execution</div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- CRYPTOGRAPHIC INTEGRITY BLOCK -->
            <div class="report-crypto-seal">
                <div style="font-size:11px; font-weight:700; color:#0284c7; text-transform:uppercase; letter-spacing:0.5px;">
                    Report Cryptographic Integrity Digest
                </div>
                <div class="mono" style="font-size:10px; margin-top:4px; word-break:break-all;">
                    SHA-256: <strong>{esc(sha256_digest)}</strong>
                </div>
                <div style="font-size:9.5px; color:#64748b; margin-top:4px;">
                    Calculated across compiled markdown analytical structure. Immutable audit trail maintained in SQLite ledger.
                </div>
            </div>
        </div>
        """
