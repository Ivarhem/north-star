#!/usr/bin/env python3
"""Static regression checks for the monitor recommendation-card UI.

This intentionally avoids browser/test dependencies. It catches the recurring
class of regressions where a data/wording change reintroduces duplicate card
facts or breaks the price-plan layout contract.
"""

from __future__ import annotations

import json
import hashlib
import re
import sys
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MONITOR_JS = ROOT / "static" / "monitor.js"
STYLE_CSS = ROOT / "static" / "style.css"
MONITOR_HTML = ROOT / "static" / "monitor.html"
MONITOR_MOBILE_HTML = ROOT / "static" / "monitor-mobile-live.html"
RECOMMENDATIONS_JSON = ROOT / "static" / "recommendations_latest.json"
ORG_SUMMARY_JSON = ROOT / "static" / "research_org_suborg_summary_latest.json"
EXECUTIVE_JSON = ROOT / "static" / "executive_director_latest.json"


def monitor_cache_token(content: bytes) -> str:
    """Bind the HTML cache key to the exact JavaScript bytes being released."""
    return 'sha256-' + hashlib.sha256(content).hexdigest()[:16]


class ScriptLoads(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.links = []
        self.inert_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {'template', 'noscript'}:
            self.inert_depth += 1
        if tag == 'script' and not self.inert_depth:
            self.scripts.append(dict(attrs))
        if tag == 'link' and not self.inert_depth:
            self.links.append(dict(attrs))

    def handle_endtag(self, tag):
        if tag in {'template', 'noscript'}:
            self.inert_depth = max(0, self.inert_depth - 1)


def check_monitor_script_loading(html: str, js_bytes: bytes, label: str) -> str:
    parser = ScriptLoads()
    parser.feed(html)
    loads = [attrs for attrs in parser.scripts if re.search(r'(?:^|/)monitor\.js(?:[?#]|$)', attrs.get('src') or '')]
    require(len(loads) == 1, f'{label} must load exactly one executable monitor.js script')
    attrs = loads[0]
    require(attrs.get('type', '').lower() in {'', 'text/javascript', 'application/javascript'}, f'{label} monitor.js must be a classic executable script')
    require(not {'nomodule', 'async', 'defer'}.intersection(attrs), f'{label} monitor.js must preserve ordered classic loading')
    token = monitor_cache_token(js_bytes)
    require(attrs.get('src') == f'./static/monitor.js?v={token}', f'{label} monitor.js URL/cache token must match the current JavaScript bytes ({token})')
    return token


def check_readability_assets(html: str, label: str) -> None:
    parser = ScriptLoads()
    parser.feed(html)
    for asset in ('style.css', 'investment-evidence.css', 'monitor-readability.css', 'monitor-navigation.js'):
        is_script = asset.endswith('.js')
        attr = 'src' if is_script else 'href'
        tags = parser.scripts if is_script else parser.links
        loads = [a for a in tags if re.search(r'(?:^|/)' + re.escape(asset) + r'(?:[?#]|$)', a.get(attr) or '')]
        require(len(loads) == 1, f'{label} must load exactly one active {asset}')
        attrs = loads[0]
        require(attrs.get(attr) == './static/' + asset + '?v=' + monitor_cache_token((ROOT / 'static' / asset).read_bytes()), f'{label} must load current bytes of {asset}')
        if is_script:
            require(attrs.get('type', '').lower() in {'', 'text/javascript', 'application/javascript'}, f'{label} executable navigation required')
            require(not {'async', 'defer', 'nomodule'}.intersection(attrs), f'{label} ordered navigation required')
            order = [a.get('src', '').split('?')[0] for a in parser.scripts]
            require(order.index('./static/monitor-navigation.js') > order.index('./static/investment-evidence.js') > order.index('./static/monitor.js'), f'{label} presentation dependencies must load in order')
        else:
            require(attrs.get('rel') == 'stylesheet', f'{label} {asset} must be a stylesheet')


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def function_body(source: str, name: str) -> str:
    match = re.search(rf"function\s+{re.escape(name)}\s*\([^)]*\)\s*\{{", source)
    require(match is not None, f"missing function {name}()")
    start = match.end()
    depth = 1
    i = start
    while i < len(source) and depth:
        char = source[i]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        i += 1
    require(depth == 0, f"could not parse function {name}()")
    return source[start : i - 1]


def check_protective_order_contract() -> None:
    main_py = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    database_py = (ROOT / "app" / "database.py").read_text(encoding="utf-8")
    morning = (ROOT / "scripts" / "run_morning_recommendation_report_cron.sh").read_text(encoding="utf-8")
    require("paper_protective_orders" in database_py, "paper protective order table must exist")
    require("build_paper_protective_plan" in main_py, "paper buy flow must build a protective bracket plan")
    require("persist_paper_protective_plan" in main_py, "paper buy flow must persist protective bracket plans")
    require("paper_protective_plan" in main_py, "paper buy response must include the protective bracket plan")
    require('"real_trading": False' in main_py and '"order_calls": "none"' in main_py, "protective plan must remain paper-only with no order calls")
    require("block_if_open_at_or_above_target_1" in main_py and "gap_up_watch_pct" in main_py, "paper buy flow must keep gap/opening chase guards")
    require("extended_session_profile" in main_py and "nxt_if_eligible_pre_main_after" in main_py, "paper buy flow must model KR NXT/after-hours capability")
    require("position_response_policy" in main_py, "paper buy flow must classify drawdowns as stop/average-down/revalidate")
    require("cut_loss_no_average_down" in main_py and "average_down_on_confirmed_discount" in main_py, "drawdown policy must distinguish speculative stops from fundamental accumulation")
    require("average_down_candidate" in main_py and "requires_thesis_recheck" in main_py, "average-down legs must require thesis recheck")
    require("paper_only_bracket_and_extended_session_plan" in morning, "morning report must expose bracket and extended-session plan")
    require("drawdown policy:" in morning, "morning report must expose stop-vs-average-down policy")
    require("Execution guard" in morning and "paper bracket" in morning, "morning report must include execution guard text")

def check_monitor_source(js: str) -> None:
    render_card = function_body(js, "renderRecommendationCard")
    price_plan = function_body(js, "pricePlanBlock")
    price_format = function_body(js, "fmtPrice")
    evidence = function_body(js, "compactEvidenceStatus")
    bullets = function_body(js, "plainSummaryBullets")
    audit_evidence = function_body(js, "auditEvidenceBlock")
    audit_profile = function_body(js, "auditReliabilityProfile")
    audit_normalize = function_body(js, "normalizeAuditReliabilityTag")
    validation_summary = function_body(js, "compactValidationSummary")
    validation_row = function_body(js, "validationSummaryRow")

    decision_card = function_body(js, "renderDecisionBriefCard")
    watch_card = function_body(js, "renderResearchWatchCard")
    paper_card = function_body(js, "renderPaperCandidateCard")
    scenario = function_body(js, "priceScenarioDetail")
    compact_price = function_body(js, "compactPriceSummary")
    require("row.trade_eligible === true" in render_card and "renderPaperCandidateCard" in render_card and "renderResearchWatchCard" in render_card, "recommendation renderer must split paper candidates from research watch")
    require("pricePlanBlock(row)" not in render_card and "scoreBreakdownBlock(row)" not in render_card and "evidenceMatchPanel(row" not in render_card, "default recommendation dispatcher must not restore the legacy dense card")
    require("renderDecisionBriefCard" in watch_card and "research-watch-card" in watch_card, "research-watch must have a dedicated card template")
    require("renderDecisionBriefCard" in paper_card and "paper-candidate-card" in paper_card, "paper candidates must have a dedicated card template")
    require("isKoreanPriceContext(context)" in price_format and "Math.round(n)" in price_format, "KR recommendation prices must render without decimal places")
    require(price_plan.count("fmtPrice(") >= 5 and price_plan.count(", row)") >= 5, "current/target/stop prices must pass market context to the formatter")
    require("decision-summary" in decision_card and "decision-fact-list" in decision_card and "decision-meta" in decision_card, "default card must expose one-flow reason, blocker, facts, decision change, and freshness")
    require("추천 판단점수" in decision_card and "bucket 우선 정렬" in decision_card, "default card must explain its score label and bucket-first sort context")
    require("decision-card-copy" not in decision_card and "decision-facts" not in decision_card and "decision-next" not in decision_card, "legacy multi-column summary widgets must not return")
    require(".slice(0, 3)" in decision_card, "default decision facts must be capped at three")
    require("compactValidationSummary(row, vb)" in decision_card, "detail drawer must use the readable validation summary")
    require("scoreBreakdownBlock(row)" not in decision_card and "evidenceMatchPanel(row, vb)" not in decision_card, "dense score and evidence matrices must not return to the detail reading path")
    require("decision-secondary-evidence" in decision_card and "Audit·Fund 원자료 보기" in decision_card and "위원회 판단 이력 보기" in decision_card, "full audit, Fund, and committee evidence must remain available through explicit disclosures")
    detail_toggle_pos = decision_card.find("decision-detail-toggle")
    detail_drawer_pos = decision_card.find("decision-evidence-groups")
    summary_pos = decision_card.find("compactValidationSummary(row, vb)")
    require(0 <= detail_toggle_pos < detail_drawer_pos < summary_pos, "validation summary must appear only after the detail toggle")
    for group in ("Thesis", "Validation quality", "Risk / invalidation", "Provenance / decision trail"):
        require(group in decision_card, f"detail drawer must include grouped evidence: {group}")
    require("compactPriceSummary(brief, row)" in decision_card, "every default recommendation card must expose compact price context")
    require("reference.analysis_price" in compact_price and "reference.asof" in compact_price, "compact price context must consume server-contracted analysis price and date")
    require("reference.status === 'valid'" in compact_price and "'재산출 필요'" in compact_price, "invalid or unavailable target/stop references must use an explicit recalculation state")
    require("fmtPrice(reference.target_price, row)" in compact_price and "fmtPrice(reference.stop_price, row)" in compact_price, "valid compact references must expose target and stop levels")
    require("row.target_1" not in compact_price and "row.target_price" not in compact_price and "row.stop_reference" not in compact_price, "UI must not bypass the server reference contract with raw target/stop fallbacks")
    require(compact_price.find("<dt>기준가</dt>") < compact_price.find("<dt>목표가</dt>") < compact_price.find("<dt>손절가</dt>"), "price roles must stay ordered as reference, target, stop")
    require("reference.label" in compact_price and "진입 계획 불일치" in compact_price, "compact reference must preserve the non-order label and distinguish an invalid entry plan")
    require("scenario.status !== 'valid'" in scenario and "가격 기준" in scenario, "invalid research price bases must show a reason instead of levels")
    require("예측이나 주문 가격이 아닌 paper 분석 가정" in scenario, "valid price scenarios must remain explicitly hypothetical")
    require("renderRiskSummary(row, blockers, human)" not in render_card, "core caution must live in evidence strip, not as a standalone price-adjacent card")
    require("function renderRiskSummary" not in js, "standalone core caution card renderer must not be reintroduced")
    require("function recommendationRiskMode" in js, "recommendation risk-mode classifier must stay present")
    require("recommendationDecisionBrief(row)" in decision_card, "default recommendation UI must consume the decision brief contract")
    require("escapeHtml(brief.why_now" in decision_card and "escapeHtml(blocker.label" in decision_card, "decision prose must be HTML-escaped")
    summary_body = function_body(js, "recommendationCoreSummary")
    require("row.reason_summary" in summary_body and "row.risk_summary" in summary_body, "UI summary must consume compact API reason/risk fields")
    require("companyNameOf(row)" in summary_body and "row.symbol" in summary_body and "stripIdentity" in summary_body, "UI summary must strip duplicated company/ticker prefixes")
    require("risk-mode-detail" in decision_card, "detail drawer must explain the risk-mode framing")
    require("균형형" in js and "공격형 paper 후보" in js and "보수형/관찰" in js, "risk-mode labels must keep balanced/aggressive/observation framing")
    require("단기/고위험/추격주의" in js, "aggressive candidates must keep short-term chase caution wording")
    require("공격형 신호도 paper-buy 승인과 분리" in js, "aggressive wording must not read like a normal approved recommendation")
    bucket_body = function_body(js, "recommendationBucket")
    require("row.trade_eligible === true" in bucket_body, "approved recommendations must require explicit trade_eligible true")
    require("row.trade_eligible || row.recommendation_bucket === 'approved'" not in bucket_body, "approved bucket must not trust approved label without trade eligibility")
    require("row.recommendation_bucket || row.bucket" in bucket_body, "compact recommendation buckets must be normalized without dropping held rows")
    require("declaredBucket === 'research_watch'" in bucket_body, "research_watch recommendations must keep the fund/strategy validation bucket")
    render_sections = function_body(js, "renderRecommendationSections")
    require("bucketCounts.research_watch" in render_sections, "recommendation summary must count fund/strategy validation candidates separately")
    normalize_payload = function_body(js, "normalizeRecommendationPayload")
    visible_items = function_body(js, "visibleRecommendationItems")
    require("payload.research_watch_items" in normalize_payload, "compact research-watch rows must survive recommendation normalization")
    require("trade_eligible: false" in normalize_payload and "visibility_authority: 'none'" in normalize_payload, "visible research-watch rows must have zero trade authority")
    require("payload.research_watch_items" in visible_items, "recommendation rendering must include the separate research-watch visibility lane")
    fund_leaderboard = function_body(js, "renderFundLeaderboard")
    require("fundRegistry?.validating_funds" in fund_leaderboard, "Fund inventory must consume validating funds separately from admitted league funds")
    require("D-3Y 검증대기 Fund" in fund_leaderboard, "Fund inventory must render the validating lifecycle section")
    require("league 순위와 추천 권한에는 반영하지 않습니다" in fund_leaderboard, "validating Fund copy must preserve zero ranking/recommendation authority")
    require("D-3Y admission 미통과" in js, "recommendation copy must distinguish fixed D-3Y admission from generic strategy validation")
    require("function kisMarketContextBlock" in js, "KIS read-only market context block must stay present")
    require("kisMarketContextBlock(row)" in decision_card, "recommendation detail drawer must render KIS market context")
    kis_body = function_body(js, "kisMarketContextBlock")
    require("단독 매수 권한이나 점수 가산은 없습니다" in kis_body, "KIS UI copy must say it has no standalone buy authority or score boost")
    require("raw" not in kis_body.lower(), "KIS UI block must not expose raw provider payloads")

    require("핵심 주의" in evidence, "compact evidence strip must expose core caution beside committee/risk facts")
    require('<b>Risk Gate</b>' in evidence, "compact evidence strip must expose Risk Gate")
    require('<b>Gate</b>' not in evidence, "generic Gate label must not be reintroduced beside Risk Gate")
    require("조건 라벨" in evidence, "strategy/audit condition label should stay distinct from Risk Gate")
    require("승인 보류 사유" in bullets, "watch/research cards must lead with approval-hold reason, not bullish evidence")
    require("관찰 참고" in bullets, "watch/research cards must label relative strength as observation context")
    require("판단 근거" in bullets, "approved cards should keep the decision-reason label")
    require(bullets.count("Array.isArray") >= 2, "newbie evidence arrays must be type-guarded before slicing")
    require("find(Array.isArray)" in audit_evidence, "audit flags must be type-guarded before slicing")
    require("find(Array.isArray)" in audit_profile, "audit flags must be type-guarded before includes checks")
    require("typeof tag === 'string'" in audit_normalize and "typeof tag !== 'object'" in audit_normalize, "audit labels must normalize string, object, and malformed values")
    require("Array.isArray(explicitTags)" in audit_profile and ".filter(Boolean)" in audit_profile, "explicit audit labels must be normalized before rendering")
    for label in ("점수", "Fund", "시장", "장중", "검증 품질", "안전 게이트"):
        require(label in validation_summary, f"readable validation summary must keep the {label} row")
    require(validation_row.count("escapeHtml(") >= 4, "validation summary rows must escape every dynamic field")
    require("undefined" not in audit_evidence, "audit evidence renderer must not expose an undefined fallback")

    state_banner = function_body(js, "renderRecommendationDecisionState")
    require("현재 매수 권한 없음" in state_banner and "decision_state" in state_banner, "global fail-safe authority banner must consume server decision state")
    org_brief = function_body(js, "renderOrgBrief")
    for axis in ("runtime", "decision_authority", "outcome_quality", "work_queue"):
        require(axis in org_brief, f"organization brief must render the {axis} axis")
    require("brief.bottlenecks" in org_brief and "brief.actions" in org_brief and "brief.watches" in org_brief, "organization brief must separate bottlenecks, actions, and watches")


def check_css_contract(css: str) -> None:
    require("20260804singleFlow3" in css, "single-flow component CSS marker is missing")
    require("20260804strictSingleColumn4" in css, "strict single-column recommendation override is missing")
    require("20260804detailFlow5" in css, "sequential recommendation detail override is missing")
    require("20260721recommendationOverflowPrice1" in css, "recommendation overflow containment guard must stay present")
    overflow_guard = css.rsplit("/* 20260721recommendationOverflowPrice1", 1)[-1]
    require("overflow-wrap:anywhere!important" in overflow_guard and "word-break:break-word!important" in overflow_guard, "long recommendation text must wrap inside cards")
    require(".decision-brief-card>*" in overflow_guard and "min-width:0!important" in overflow_guard and "max-width:100%!important" in overflow_guard, "decision card children must stay width-contained")
    require(".decision-state-banner" in css and ".decision-summary" in css and ".decision-fact-list" in css and ".decision-meta" in css and ".decision-evidence-groups" in css, "single-flow recommendation components need explicit layout rules")
    require(".decision-price-summary" in css and ".decision-price-strip" not in css, "default price context must use the stable list instead of a multi-column widget grid")
    require(".decision-summary{display:block!important" in css and ".decision-fact-list{display:block!important" in css and ".decision-meta{display:block!important" in css, "default summary groups must stay single-flow at every viewport")
    strict_single = css.rsplit("/* 20260804strictSingleColumn4", 1)[-1].split("/* 20260721recommendationOverflowPrice1", 1)[0]
    for selector in (".decision-state-banner", ".rec-card-grid", ".high-score-blocked-list", ".decision-evidence-groups:not([hidden])", ".observation-scenario"):
        require(selector in strict_single, f"strict recommendation flow must cover {selector}")
    require("grid-template-columns:1fr!important" in strict_single, "strict recommendation flow must force one visual column")
    require(".decision-price-summary dl>div" in strict_single and ".decision-fact-list li" in strict_single and "display:block!important" in strict_single, "price and fact rows must no longer render as label/value columns")
    detail_flow = css.rsplit("/* 20260804detailFlow5", 1)[-1]
    require(".decision-evidence-groups:not([hidden])" in detail_flow and "display:block!important" in detail_flow, "expanded evidence must be a sequential block at every viewport")
    require(".validation-summary-list" in detail_flow and ".validation-summary-row" in detail_flow, "validation summary rows need explicit readable layout rules")
    require(".decision-secondary-evidence>summary" in detail_flow and "min-height:44px!important" in detail_flow, "secondary evidence disclosure must remain touch accessible")
    require("overflow:visible!important" in detail_flow and "overflow-wrap:anywhere!important" in detail_flow, "detail evidence must wrap without clipping meaningful content")
    require("-webkit-line-clamp:3!important" in css and "-webkit-line-clamp:2!important" in css, "summary prose and widget values need stable line limits")
    require(".org-axis-grid" in css and ".org-priority-list" in css and ".org-diagnostics" in css, "exception-first organization components need explicit layout rules")
    require(".ui-system .rec-product-price-plan" in css, "missing recommendation price-plan layout rules")
    require(".ui-system .price-plan-section.context" in css, "missing current-price section styling")
    require(".ui-system .price-plan-section.exit" in css, "missing exit-plan section styling")
    require("align-items:stretch!important" in css, "price-plan sections must stretch to equal card height")
    require("grid-template-rows:auto 1fr!important" in css, "price-plan sections must share a header/content row contract")
    require("min-height:58px!important" in css, "price-plan cells must keep stable minimum height")
    final_price_grid = css.rsplit("/* 20260520 recommendation card price-grid polish", 1)[-1]
    final_price_grid = final_price_grid.split("@media(max-width:1320px)", 1)[0]
    require("align-items:start!important" not in final_price_grid, "price-plan layout must not revert to start alignment")
    require("align-self:start!important" not in final_price_grid, "price-plan sections must not opt out of equal-height stretching")
    require("align-self:stretch!important" in final_price_grid, "final price-plan override must keep sections stretched")
    require("minmax(118px,.26fr) minmax(0,1.74fr)" in final_price_grid, "desktop price-plan layout must keep current price as the left rail")
    require("grid-row:1/3!important" in final_price_grid, "current price must span the entry and price-plan rows")
    require(".ui-system .price-plan-section.entry{\n  grid-column:2!important;\n  grid-row:1!important;" in final_price_grid, "entry plan must occupy the first right-side row")
    require(".ui-system .price-plan-section.exit{\n  grid-column:2!important;\n  grid-row:2!important;" in final_price_grid, "exit price-plan section must occupy the second right-side row")
    require(".ui-system .rec-evidence-strip" in css, "missing compact evidence strip layout rules")
    require("20260529riskModeFraming1" in css, "missing recommendation risk-mode framing styles")
    require(".risk-mode-badge" in css and ".risk-mode-caution" in css and ".risk-mode-detail" in css, "risk-mode badge/caution/detail styles must stay visible")
    require("repeat(4,minmax(0,1fr))" in css, "compact evidence strip should keep four visible facts")
    require(".ui-system .rec-evidence-strip>span:last-child" in css, "extra evidence fact should remain hidden in the primary card")
    require("@media(max-width:560px)" in css, "mobile single-column fallback is required")
    for obsolete_marker in [
        "20260504v emergency layout stabilization",
        "20260504aa mobile hardening",
        "20260504ab mobile reset",
        "20260504ac mobile compact bar/card polish",
        "20260504ad mobile compact recommendation item cards",
    ]:
        require(obsolete_marker not in css, f"obsolete emergency CSS block must stay removed: {obsolete_marker}")
    require("20260512strategyCards1" not in css, "obsolete 20260512 strategy-card overrides must stay removed")
    require("rec-readable-kpis" not in css, "dead readable recommendation KPI styles must stay removed")
    require("rec-compact-decision-line" not in css, "obsolete compact recommendation line styles must stay removed")
    rescue = css.rsplit("/* 20260529recLayoutRescue1", 1)[-1]
    require("#recommendations-cards .rec-card-grid" in rescue, "recommendation card bucket rescue block is missing")
    require("grid-template-columns:1fr!important" in rescue, "recommendation buckets must remain one readable column")
    require("writing-mode:horizontal-tb!important" in rescue, "recommendation cards must force horizontal text flow")
    require("text-orientation:mixed!important" in rescue, "recommendation cards must prevent vertical glyph layout")
    require("minmax(220px,.75fr)" in rescue, "desktop recommendation cards must preserve a usable third column")
    require(".ui-system .topbar-actions.title-actions .admin-button" in css, "monitor admin button must have an explicit visible topbar rule")
    require(".topbar-actions.title-actions .admin-button{display:inline-flex!important" in css, "monitor admin button must not be hidden by mobile action rules")
    require("20260703codexUiAudit1" in css, "Codex UI audit guard block must stay present")
    codex_guard = css.rsplit("/* 20260703codexUiAudit1", 1)[-1]
    require("--menu-radius:8px" in codex_guard and "letter-spacing:0!important" in codex_guard, "Codex UI guard must keep compact radii and neutral heading spacing")
    require(".floating-admin-button" in codex_guard and "display:none!important" in codex_guard, "floating admin link must stay hidden; use the topbar admin control instead")
    readability = css.rsplit("/* 20260529readabilityOverlapPolish1", 1)[-1]
    require("#recommendations-cards .rec-evidence-strip>span" in readability, "readability block must keep evidence cards compact")
    require("min-height:54px!important" in readability, "evidence facts need a compact stable height")
    require("overflow-wrap:anywhere!important" in readability, "readability block must protect long text wrapping")
    require(".history-table td" in readability, "readability block must cover history table cells")
    require("grid-template-columns:repeat(2,minmax(0,1fr))!important" in readability, "mobile evidence strip should stay readable as two columns")
    committee_readability = css.rsplit("/* 20260529committeeInsightReadability1", 1)[-1]
    require(".committee-insight-strip" in committee_readability, "committee insight strip must have explicit layout rules")
    require("grid-template-columns:repeat(4,minmax(0,1fr))!important" in committee_readability, "committee insight strip should render as four readable cards on desktop")
    require("-webkit-line-clamp:2!important" in committee_readability, "committee insight hints must not run across the whole card")
    require("@media(max-width:560px)" in committee_readability, "committee insight strip needs a mobile single-column fallback")
    require("20260622fundConsensusMobileTitle1" in css, "fund consensus mobile title guard is missing")
    fund_consensus_guard = css.rsplit("/* 20260622fundConsensusMobileTitle1", 1)[-1]
    require(".fund-consensus-rec .readable-card-head" in fund_consensus_guard, "fund consensus card title must keep explicit header layout")
    require("grid-template-columns:1fr!important" in fund_consensus_guard, "fund consensus mobile card must collapse to one readable column")
    require("20260622fundConsensusCardDecouple1" in css, "fund consensus card must be decoupled from rec-card-v2 grids")

    fund_guard = css.rsplit("/* 20260604fundInventoryInlineDetail1", 1)[-1].split("/* Empty-state visibility", 1)[0]
    monitor_js = MONITOR_JS.read_text(encoding="utf-8")
    require("fund-consensus-card" in monitor_js and "recommendation-card rec-card-v2 fund-consensus-rec" not in monitor_js, "fund consensus renderer must not reuse generic recommendation-card rec-card-v2 classes")
    forbidden_fund_inventory_terms = ["fund-detail-dock", "fund-asset-splitter", "is-detail-open"]
    for term in forbidden_fund_inventory_terms:
        require(term not in monitor_js, f"Fund inventory JS must not reintroduce right-dock term {term!r}")
        require(term not in css, f"Fund inventory CSS must not reintroduce right-dock term {term!r}")
    require("fund-inline-detail" in monitor_js and "renderFundLeagueItem" in monitor_js, "Fund inventory must render inline detail panels per row")
    require("<aside" not in function_body(monitor_js, "renderFundLeaderboard"), "Fund inventory must not render a right-side aside dock")
    require("querySelector('.fund-inline-detail')?.remove()" in monitor_js, "clicking another fund must collapse the previous inline detail")
    require("window.__selectedFundId===btn.dataset.fundId ? null : btn.dataset.fundId" in monitor_js, "clicking the selected fund must collapse it")
    require('aria-label="Fund 상세 접기"' in monitor_js and '>접기</button>' in monitor_js, "Fund detail collapse control must be labeled, not a bare x button")
    require(".fund-league-item .fund-league-row.clean" in fund_guard, "Fund inventory inline row wrapper styles are missing")
    require(".fund-inline-detail" in fund_guard and "position:absolute" not in fund_guard and "right:12px" not in fund_guard, "Fund detail must be inline, not an absolute right dock")
    require(".fund-inline-detail .fund-detail-close" in fund_guard and "background:#111827!important" in fund_guard, "Fund detail close control must stay styled as a quiet secondary control")
    require("fund-inline-splitter" not in css, "Fund inventory must not keep splitter styles under a renamed selector")
    overlap_guard = css.rsplit("/* 20260602monitorOverlapGuard1", 1)[-1]
    require("isolation:isolate!important" in overlap_guard, "monitor shell must isolate stacking contexts")
    require(".ui-system .tab-panel:not(.active)" in overlap_guard and "display:none!important" in overlap_guard, "inactive monitor tabs must stay hidden")
    require(".ui-system .tab-panel.active" in overlap_guard and "display:block!important" in overlap_guard, "active monitor tabs must render as normal document flow")
    require("contain:layout paint!important" in overlap_guard, "fund engine surfaces must contain layout/paint to prevent overlap bleed")
    inventory_guard = css.rsplit("/* 20260602fundInventoryMenu1", 1)[-1]
    require('data-tab="fund-inventory"' in (MONITOR_HTML.read_text(encoding="utf-8") + MONITOR_MOBILE_HTML.read_text(encoding="utf-8")), "Fund inventory tab must exist in monitor HTML")
    require('[data-tab-panel="fund-inventory"] #fund-performance-cards' in css, "Fund inventory cards must be scoped to the inventory panel")
    require('[data-tab-panel="funds"] #fund-performance-cards' in inventory_guard and "display:none!important" in inventory_guard, "engine tab must not display the Fund inventory card container")
    require('function fundAgeLabel' in (MONITOR_JS.read_text(encoding="utf-8")), "Fund leaderboard must expose fund age formatting")
    require('function holdingNameOf' in (MONITOR_JS.read_text(encoding="utf-8")), "Fund holdings must use a name-aware display helper")
    require('function fundStabilityRaw' in monitor_js and 'Fund 안정성순 표시' in monitor_js, "Fund inventory must rank by internal stability score, not raw return percent")
    require('(b.return_pct||0)-(a.return_pct||0)' in monitor_js, "Fund inventory may use raw return only as a secondary tiebreaker")
    require('fundStabilityRaw(b)' in monitor_js.split('(b.return_pct||0)-(a.return_pct||0)', 1)[0], "Fund inventory sort must compare internal stability before raw return")
    require('function fundStabilityScore' in monitor_js and 'function fundStabilityDisplay' in monitor_js and 'function fundStabilityExplanation' in monitor_js and 'quality_after_duplicate_penalty' in monitor_js, "Fund stability display helpers must stay present")
    require('평가자산 / 안정성·raw' in monitor_js and 'fundStabilityInline(f)' in monitor_js and 'raw 수익률은 참고값' in monitor_js, "Fund inventory must show 100-point stability and raw return together while labeling raw return as reference")
    require('40+ champion, 10+ candidate, 0+ watch, 음수 retire pressure' in monitor_js, "Fund stability explanation must disclose internal thresholds")
    require('20260602fundAgeColumn1' in css, "Fund age column style guard is missing")
    require('grid-template-columns:54px 1.2fr 1.15fr .72fr .65fr .72fr 1.25fr .65fr!important' in css, "Fund asset grid must include the age column")
    lifecycle_list = function_body(monitor_js, "renderFundLifecycleList")
    lifecycle_detail = function_body(monitor_js, "renderFundLifecycleDetail")
    holdings_table = function_body(monitor_js, "renderFundHoldingsTable")
    inventory_bind = function_body(monitor_js, "bindFundInventoryRows")
    inventory_render = function_body(monitor_js, "renderFundLeaderboard")
    detail_loader = function_body(monitor_js, "loadFundDetailIntoItem")
    require("expanded'} lifecycle-item" not in lifecycle_list and "aria-expanded=\"false\"" in lifecycle_list, "validating Funds must render collapsed by default")
    require("<button class=\"fund-league-row clean lifecycle-row\"" in lifecycle_list and "aria-controls=" in lifecycle_list, "validating Fund rows must use accessible disclosure buttons")
    require("data-fund-item-id=" in lifecycle_list and "blocked_source_integrity" in lifecycle_list, "validating rows need selection identity and source-integrity handling")
    require("raw 성과 숨김" in lifecycle_list, "source-integrity-blocked validating rows must not expose raw returns")
    require("표시 전용 · 추천 아님" in lifecycle_detail and "league·순위·추천 권한은 없습니다" in lifecycle_detail, "validating detail must preserve zero decision authority")
    require("renderFundHoldingsTable(f)" in lifecycle_detail and "최종 보유종목 없음" in holdings_table, "validating detail must show holdings with an explicit empty state")
    require("Array.isArray(f?.holdings)" in holdings_table and "typeof h==='object'" in holdings_table, "holdings renderer must reject malformed payloads")
    require("escapeHtml(holdingNameOf(h))" in holdings_table and "escapeHtml(h.symbol||'-')" in holdings_table, "holding identity fields must be HTML-escaped")
    require("querySelectorAll('.fund-league-row.clean[data-fund-id]')" in inventory_bind and "setAttribute('aria-expanded'" in inventory_bind, "Fund disclosure binding must update accessible state")
    require(inventory_render.count("bindFundInventoryRows()") == 2, "both empty-admitted and normal inventory branches must bind Fund disclosures")
    require("renderFundLifecycleDetail(detail" in detail_loader, "validating Fund detail must use the lifecycle renderer after full detail fetch")
    main_py = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    fund_lookup = main_py.split("def find_fund_detail", 1)[-1].split("@app.get", 1)[0]
    require("validating_funds" in fund_lookup and "all_current_funds" in fund_lookup, "Fund detail API must resolve validating registry rows")
    require("function compactRescueRecommendationSummary" in monitor_js, "recommendation rescue fallback must keep a compact summary helper")
    rescue_body = function_body(monitor_js, "rescueMonitorDataVisibility")
    require("compactRescueRecommendationSummary(row)" in rescue_body, "recommendation rescue fallback must render compact human summary text")
    require("row.recommendation_reason" not in rescue_body, "recommendation rescue fallback must not dump raw recommendation_reason text")

    load_body = function_body(monitor_js, "load")
    require("ensureTabLoaded(activeMonitorTab())" in load_body, "monitor load() must delegate to the active-tab lazy loader")
    require("Promise.all" not in load_body, "monitor load() must not fetch every tab with a monolithic Promise.all")
    require("const monitorTabDataKeys" in monitor_js and "async function ensureTabLoaded" in monitor_js, "monitor must keep explicit per-tab lazy loading")
    tab_map = re.search(r"const\s+monitorTabDataKeys\s*=\s*\{(?P<body>.*?)\n\};", monitor_js, re.S)
    require(tab_map is not None, "monitor tab data map is missing")
    tab_map_body = tab_map.group("body")
    overview_match = re.search(r"overview:\s*\[(?P<keys>.*?)\]", tab_map_body, re.S)
    validation_match = re.search(r"validation:\s*\[(?P<keys>.*?)\]", tab_map_body, re.S)
    require(overview_match is not None and validation_match is not None, "monitor tab data map must include overview and validation tabs")
    overview_keys = overview_match.group("keys")
    validation_keys = validation_match.group("keys")
    require("recommendationOutcomes" not in overview_keys, "overview initial load must not fetch daily outcomes")
    require("recommendationOutcomes" in validation_keys, "validation tab must load daily outcomes on demand")
    require("/api/recommendations/evaluation-outcomes?limit=500&compact=true" in monitor_js, "evaluation outcome lazy fetch must use compact rows")
    require("/api/recommendations/daily-outcomes?limit=1500" not in monitor_js and "/api/recommendations/evaluation-outcomes?limit=1500" not in monitor_js, "monitor must not fetch oversized outcome payloads")
    require("apiWithStaticFallback('/api/recommendations/latest?limit=100','/static/recommendations_status_latest.json'" in monitor_js, "overview recommendations must use the compact API and status artifact fallback")
    require("payload.items || payload.top_items || payload.recommendations" in monitor_js, "recommendation payload normalization must retain compact and held rows")
    require("if (activeTab === 'fund-inventory')" in monitor_js and "renderFundLeaderboard();" in monitor_js, "Fund inventory async render must only run when its tab is active")
    require("if (activeTab === 'details')" in monitor_js and "renderFundTradeHistory" in monitor_js, "Fund trade history fetch must only run from the details tab")
    require("if (activeTab === 'validation')" in monitor_js and "renderValidationMain" in monitor_js, "validation-heavy rendering must only run on the validation tab")
    require("'pipeline'" not in overview_keys and '"pipeline"' not in overview_keys, "overview initial load must not fetch pipeline full artifact")
    require("/api/research/org/evaluation/latest" in monitor_js, "org tab must fetch canonical research_org_evaluation_latest API")
    require("/api/research/org/improvement-guardian/latest" in monitor_js, "org tab must fetch canonical org improvement guardian API")
    require("outputs['/tmp/org_improvement_guardian_latest.json']" in monitor_js and "org_improvement_summary" in monitor_js, "guardian UI fallback must read both step outputs and pipeline org_improvement_summary")
    require("audit-card agent-strategy org-supervisor-agent-card" not in monitor_js, "organization supervisor cards must not nest generic audit-card cards inside supervisor cards")
    require('<div class="org-supervisor-agent-card">' in monitor_js, "organization supervisor agent entries must render as nested blocks, not article cards")
    require("function isStrategyValidationWatchAgent" in monitor_js, "strategy validation watch helper must normalize fund-first non-blocking strategy gates")
    require("active pool remains empty after balancing" in monitor_js and "no high-confidence historical active strategy" in monitor_js, "strategy active-pool warnings must stay mapped to non-blocking watch UI")
    require("'검증 관찰' : '경고'" in monitor_js, "strategy validation watch copy must distinguish watch gates from warnings in Korean")


def check_monitor_html_contract() -> None:
    asset_versions = []
    expected_tabs = ["overview", "evidence", "portfolio", "funds", "fund-inventory", "validation", "org", "symbols", "details"]
    expected_detail_tabs = ["fund-trades", "validation-raw", "strategy-raw", "research-raw", "org-raw", "universe", "disclosures", "walkforward", "backtests"]
    html_by_name = {}
    for path in (MONITOR_HTML, MONITOR_MOBILE_HTML):
        html = path.read_text(encoding="utf-8")
        html_by_name[path.name] = html
        require("class=\"button admin-button\" href=\"/paper-trader/users\"" in html, f"{path.name} must expose the user-management button in the topbar")
        require("class=\"floating-admin-button\" href=\"/paper-trader/users\"" in html, f"{path.name} must keep the fallback user-management link")
        style_match = re.search(r"style\.css\?v=([A-Za-z0-9_-]+)", html)
        script_match = re.search(r"monitor\.js\?v=([A-Za-z0-9_-]+)", html)
        require(style_match is not None, f"{path.name} must load style.css with a cache token")
        require(script_match is not None, f"{path.name} must load monitor.js with a cache token")
        check_readability_assets(html, path.name)
        check_monitor_script_loading(html, MONITOR_JS.read_bytes(), path.name)
        evidence_hash = hashlib.sha256((ROOT / 'static/investment-evidence.js').read_bytes()).hexdigest()[:16]
        require('id="investment-evidence-content"' in html and f'investment-evidence.js?v=sha256-{evidence_hash}' in html, f"{path.name} must load the current shared evidence view")
        asset_versions.append((path.name, style_match.group(1), script_match.group(1)))
        tabs = re.findall(r'data-tab="([^"]+)"', html)
        panels = re.findall(r'data-tab-panel="([^"]+)"', html)
        detail_tabs = re.findall(r'data-detail-tab="([^"]+)"', html)
        require(tabs == expected_tabs, f"{path.name} monitor tabs must keep the purpose-aligned order: {expected_tabs}")
        require(sorted(set(panels)) == sorted(expected_tabs), f"{path.name} must render one panel group for every monitor tab")
        require(detail_tabs == expected_detail_tabs, f"{path.name} detail tabs must keep desktop/mobile parity")
        require('data-tab="fund-inventory"' in html, f"{path.name} must expose Fund asset inventory as a top-level tab")
        require('data-tab-panel="fund-inventory"' in html, f"{path.name} must render Fund asset inventory in its own panel")
        funds_panel = html.split('data-tab-panel="funds"', 1)[1].split('</section>', 1)[0]
        inventory_panel = html.split('data-tab-panel="fund-inventory"', 1)[1].split('</section>', 1)[0]
        require('id="fund-performance-cards"' not in funds_panel, f"{path.name} must keep Fund asset inventory out of the engine tab")
        require('id="fund-performance-cards"' in inventory_panel, f"{path.name} must place Fund asset inventory in the inventory tab")
        require('id="recommendation-decision-state"' in html, f"{path.name} must render the fail-safe recommendation authority banner")
        require('id="portfolio-decision-banner"' in html and 'id="portfolio-holding-list"' in html, f"{path.name} must render the read-only portfolio decision flow")
        for element_id in ("org-axis-status", "org-priority-findings", "org-watch-findings", "org-domain-summary"):
            require(f'id="{element_id}"' in html, f"{path.name} must render {element_id}")
        require(html.count('data-tab-panel="org"') == 1, f"{path.name} must keep one canonical organization panel")
        require('class="org-diagnostics"' in html and html.find('id="org-topology"') > html.find('class="org-diagnostics"'), f"{path.name} must keep topology inside organization diagnostics")
    require(asset_versions[0][1:] == asset_versions[1][1:], "desktop and mobile monitor HTML must load matching asset cache tokens")
    require(html_by_name[MONITOR_HTML.name] == html_by_name[MONITOR_MOBILE_HTML.name], "desktop and mobile monitor HTML must keep the same information architecture")

def check_executive_org_status_contract() -> None:
    if not EXECUTIVE_JSON.exists():
        return
    payload = json.loads(EXECUTIVE_JSON.read_text(encoding="utf-8"))
    contract = payload.get("contract") or {}
    metrics = contract.get("metrics") or {}
    status_counts = payload.get("status_counts") or {}
    action_count = int(metrics.get("director_action_required_count") or status_counts.get("action_required") or 0)
    failed_count = int(status_counts.get("failed") or 0)
    if action_count == 0 and failed_count == 0:
        require(payload.get("org_status") != "degraded", "executive director must not degrade organization status when only watch-level bottlenecks remain")
        require(contract.get("status") != "degraded", "executive director contract must stay ok/watch without action-required directors")
        joined_actions = " ".join(str(x) for x in (contract.get("next_actions") or payload.get("next_cycle_priorities") or []))
        require("Resolve action-severity" not in joined_actions, "executive director must not show action-severity copy without action-required directors")


def check_latest_recommendation_data() -> None:
    # Source-only checkouts do not carry generated production artifacts. When
    # present, still validate the live recommendation data contract below.
    if not RECOMMENDATIONS_JSON.exists():
        return
    payload = json.loads(RECOMMENDATIONS_JSON.read_text(encoding="utf-8"))
    rows = payload.get("items") or []
    if len(rows) < 3:
        return

    sources = [str(r.get("recommendation_source_model") or r.get("target_price_source") or "") for r in rows]
    fund_backed = [s for s in sources if "fund" in s]
    require(len(fund_backed) >= max(1, len(rows) // 2), "latest recommendations no longer look fund-backed")

    missing_decision = [
        r.get("symbol")
        for r in rows
        if not (
            (((r.get("investment_committee") or {}).get("synthesis") or {}).get("decision"))
            or (((r.get("committee") or {}).get("synthesis") or {}).get("decision"))
            or ((r.get("presentation") or {}).get("decision_label"))
            or ((r.get("presentation") or {}).get("status_line"))
        )
    ]
    require(not missing_decision, f"latest recommendations missing committee/presentation decisions: {missing_decision[:5]}")

    d3y_unsafe = [
        r.get("symbol")
        for r in rows
        if (((r.get("validation_basis") or {}).get("validation_gap_context") or {}).get("needs_fixed_d3y_admission"))
        and (r.get("trade_eligible") is True or r.get("recommendation_bucket") == "approved")
    ]
    require(not d3y_unsafe, f"D-3Y admission-limited recommendations must stay watch-only: {d3y_unsafe[:5]}")

    committee_supported = [
        r for r in rows
        if (((r.get("investment_committee") or r.get("committee") or {}).get("synthesis") or {}).get("decision") in ("committee_support", "research_support"))
    ]
    if committee_supported:
        invalid_authority = [
            r.get("symbol") for r in committee_supported
            if not (r.get("committee_labels") or {}).get("label_only")
            or (r.get("committee_labels") or {}).get("recommendation_authority") not in (None, "none")
            or (r.get("committee_labels") or {}).get("promotion_authority") not in (None, "none")
        ]
        require(not invalid_authority, f"committee support must remain label-only with no recommendation/promotion authority: {invalid_authority[:5]}")

    stop_values = {
        round(float(r["downside_stop_pct"]), 2)
        for r in rows
        if isinstance(r.get("downside_stop_pct"), (int, float))
    }
    require(len(stop_values) > 1, "downside stop percentages collapsed to one repeated value")

    kr_rows = [r for r in rows if str(r.get("symbol") or "").endswith((".KS", ".KQ"))]
    coverage = payload.get("kis_coverage_summary") or {}
    require("kis_coverage_summary" in payload, "latest recommendations must expose KIS coverage summary")
    if kr_rows:
        require(coverage.get("kr_symbol_count") == len(kr_rows), "KIS coverage summary must match current KR recommendation count")
        provider_disabled = any("KIS_ENABLE_READONLY is not true" in str(w) or "optional_disabled" in str(w) for w in (payload.get("warnings") or []))
        if not provider_disabled:
            require(any((r.get("kis_market_context") or {}).get("quote_reference") for r in kr_rows), "current KR recommendations must include at least one KIS quote reference context")


def check_agent_guardrail_data() -> None:
    if not ORG_SUMMARY_JSON.exists():
        return
    payload = json.loads(ORG_SUMMARY_JSON.read_text(encoding="utf-8"))
    details: list[dict] = []

    def collect(value):
        if isinstance(value, dict):
            rows = value.get("managed_agent_details") or []
            if isinstance(rows, list):
                details.extend(row for row in rows if isinstance(row, dict))
            for child in value.values():
                collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)

    collect(payload)
    if not details:
        return
    guardrails = [str(row.get("guardrail") or "").strip() for row in details]
    missing = [row.get("agent_name") for row in details if not str(row.get("guardrail") or "").strip()]
    unique_guardrails = set(guardrails)
    generic_guardrails = [
        text for text in guardrails
        if text.startswith("proposal/context/validation output only")
        or text.startswith("paper recommendation evidence only")
        or text.startswith("historical/paper validation only")
        or text.startswith("data/context producer only")
        or text.startswith("market context is supporting evidence")
        or text.startswith("organization/governance output is proposal")
        or text.startswith("paper fund consensus is an overlay")
    ]
    require(not missing, f"managed agent guardrails missing: {missing[:8]}")
    require(len(unique_guardrails) >= min(40, len(details) // 2), "managed agent guardrails collapsed to repeated generic text")
    require(len(generic_guardrails) <= max(4, len(details) // 10), "too many managed agent guardrails still use generic fallback text")


def main() -> None:
    js = MONITOR_JS.read_text(encoding="utf-8")
    css = STYLE_CSS.read_text(encoding="utf-8")
    check_monitor_source(js)
    check_css_contract(css)
    check_monitor_html_contract()
    check_executive_org_status_contract()
    check_latest_recommendation_data()
    check_agent_guardrail_data()
    print("OK: monitor UI contract")


if __name__ == "__main__":
    main()
