#!/usr/bin/env python3
from __future__ import annotations
import collections, json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app.database import latest_artifact, save_latest_artifact
from app.symbols import display_name
from tools.agents.lib.agent_contract import attach_contract
from tools.agents.lib.runtime import read_json, write_json

def artifact_key_from_path(path): return Path(path).name.removesuffix(".json")
def load(path, default=None):
    try:
        v = latest_artifact(artifact_key_from_path(path))
        if v is not None: return v
    except Exception: pass
    try: return read_json(path)
    except Exception: return default if default is not None else {}
def as_float(v, d=0.0):
    try: return d if v is None else float(v)
    except Exception: return d
def as_int(v, d=0):
    try: return d if v is None else int(float(v))
    except Exception: return d
def clamp(v, lo, hi): return max(lo, min(hi, v))
def norm_text(*xs): return " ".join(str(x or "") for x in xs).lower()
STYLE_TAGS={
 "volume_surge":{"momentum","volume_surge","event_momentum"},"breakout":{"momentum","breakout","event_momentum"},"trend":{"trend","relative_strength","momentum"},"event_momentum":{"event_momentum","momentum","issue_watch"},"value":{"value","fundamental"},"quality":{"quality","fundamental"},"garp":{"garp","quality","growth"},"dividend":{"dividend","defensive_income"},"financial_safety":{"financial_safety","quality","defensive"},"rebound":{"rebound","mean_reversion"},"oversold":{"rebound","mean_reversion"}}
ROLE_KEYS={"technical_volume_breakout":{"momentum","volume_surge","breakout","event_momentum"},"volume_breakout":{"momentum","volume_surge","breakout","event_momentum"},"relative_strength":{"trend","relative_strength","momentum"},"pullback_uptrend":{"trend","pullback","relative_strength"},"stable_relative_strength":{"trend","relative_strength"},"value":{"value","fundamental"},"quality":{"quality","fundamental"},"garp":{"garp","quality","growth"},"dividend":{"dividend","defensive_income"},"rebound":{"rebound","mean_reversion"},"oversold":{"rebound","mean_reversion"}}
REASON_KEYS=[("volume",{"volume_surge","momentum"}),("거래량",{"volume_surge","momentum"}),("breakout",{"breakout","momentum"}),("신고가",{"breakout","momentum"}),("상한가",{"event_momentum","limit_up"}),("limit",{"event_momentum"}),("issue",{"issue_watch"}),("theme",{"issue_watch"}),("trend",{"trend"}),("relative",{"relative_strength","trend"}),("rebound",{"rebound"}),("oversold",{"rebound","mean_reversion"}),("value",{"value"}),("quality",{"quality"}),("dividend",{"dividend","defensive_income"})]
def tags_from_role(role):
    text=str(role or "").lower(); out=set()
    if text.startswith('quality_'):
        out.update({'quality', 'fundamental'})
        if 'pullback' in text: out.add('pullback')
        if 'breakout' in text: out.add('breakout')
        return out
    if text.startswith('value_'):
        out.update({'value', 'fundamental'})
        if 'rebound' in text or 'oversold' in text: out.update({'rebound', 'mean_reversion'})
        return out
    if text.startswith('dividend_'):
        return {'dividend', 'defensive_income'}
    for k,v in ROLE_KEYS.items():
        if k in text: out.update(v)
    return out
def tags_from_style(style): return set(STYLE_TAGS.get(str(style or "unknown").lower(), {str(style or "unknown").lower()}))
def dominant_styles(item, limit=3):
    pct = item.get("style_contribution_pct") or {}
    if isinstance(pct, dict) and pct:
        rows = sorted(((str(k), as_float(v)) for k, v in pct.items()), key=lambda x: x[1], reverse=True)
        picked = [k for k, v in rows if v >= 15.0][:limit]
        return picked or [k for k, _ in rows[:limit]]
    styles = item.get("supporting_fund_styles") or item.get("fund_styles") or {}
    if isinstance(styles, dict):
        return [str(k) for k, _ in sorted(styles.items(), key=lambda x: as_float(x[1]), reverse=True)[:limit]]
    return [str(x) for x in list(styles or [])[:limit]]

def candidate_tags(item):
    tags=set(); styles=set(dominant_styles(item))
    for style in styles: tags.update(tags_from_style(style))
    for r in item.get("preferred_strategy_roles") or []:
        role_style=str(r.get("style") or "")
        if role_style and role_style not in styles:
            continue
        tags.update(tags_from_role(r.get("strategy_role")))
        if len(tags) >= 8:
            break
    for r in item.get("preferred_fund_eligible_strategies") or []:
        fam=str(r.get("family") or "").lower()
        logic=str(r.get("logic") or "")
        role_tags=tags_from_role(logic)
        if role_tags & tags or fam in tags:
            tags.update(role_tags)
            if fam: tags.add(fam)
    texts=[norm_text(item.get("support_type"), item.get("recommendation_bucket"), item.get("action_label"), item.get("buy_reasons"))]
    for d in item.get("fund_details") or []:
        if str(d.get("style") or "") not in styles:
            continue
        tags.update(tags_from_style(d.get("style"))); tags.update(tags_from_role(d.get("strategy_role")))
        texts.append(norm_text(d.get("reason"), d.get("fundamental_factor"), d.get("daily_market_context_parameter")))
        ctx=d.get("daily_market_context_parameter") or {}
        if ctx.get("issue_keywords"): tags.add("issue_watch")
    text=" ".join(texts)
    for k,v in REASON_KEYS:
        if k in text:
            if k == "limit" and "limit_up" not in text and "상한가" not in text:
                continue
            tags.update(v)
    return sorted(tags or {"general_fund_consensus"})

def build_indexes(perf):
    sr={}; rr={}; ii={}
    for r in perf.get("style_strategy_role_quality") or []:
        if r.get("strategy_role"): sr[(str(r.get("style") or "unknown"), str(r.get("strategy_role")))] = r
    for r in perf.get("strategy_role_quality") or []:
        if r.get("strategy_role"): rr[str(r.get("strategy_role"))]=r
    for r in perf.get("issue_strategy_outcomes") or []:
        ii[(str(r.get("fund_style") or "unknown"), str(r.get("strategy_role") or ""), str(r.get("issue_action") or "neutral_context"))]=r
    return sr,rr,ii
def row_quality(row):
    if not row: return 0.5,0,{"source":"missing_role_evidence"}
    n=as_int(row.get("trade_count")); pr=as_float(row.get("positive_rate_pct"),50)/100; ar=as_float(row.get("avg_return_pct"))
    sample=clamp(math.log1p(max(0,n))/math.log1p(120),0.15,1.0); payoff=1.0 if ar>=200 else clamp((ar+5)/25,0,1)
    score=clamp(0.50*pr+0.25*sample+0.25*payoff,0,1)
    return score,n,{"source":"strategy_role_quality","positive_rate_pct":row.get("positive_rate_pct"),"avg_return_pct":row.get("avg_return_pct"),"trade_count":n,"fund_count":row.get("fund_count")}
def infer_roles(detail,item):
    roles=[]
    for k in ("strategy_role","logic"):
        if detail.get(k): roles.append(str(detail.get(k)))
    for r in item.get("preferred_strategy_roles") or []:
        if r.get("style")==detail.get("style") and r.get("strategy_role"): roles.append(str(r.get("strategy_role")))
    if not roles:
        for r in item.get("preferred_strategy_roles") or []:
            if r.get("strategy_role"): roles.append(str(r.get("strategy_role")))
            if len(roles)>=2: break
    return list(dict.fromkeys(roles))
def issue_action(detail,item):
    text=norm_text(detail.get("daily_market_context_parameter"), detail.get("reason"), item.get("support_type"))
    return "watch_or_validation_priority" if any(k in text for k in ("issue","theme","watch","상한가")) else "neutral_context"
def vote_for(detail,item,tags,evals,sr,rr,ii):
    fid=detail.get("fund_id"); style=str(detail.get("style") or "unknown"); fe=evals.get(fid) or {}
    quality=as_float(detail.get("quality"), as_float(fe.get("longevity_adjusted_quality_score") or fe.get("fund_quality_score")))
    q=clamp(quality/45,0.05,1.0); st=tags_from_style(style); overlap=len(st & tags)/max(1,len(tags)); sf=clamp(0.35+0.65*overlap,0,1)
    rs=[]; samples=[]; evidence=[]; roles=infer_roles(detail,item)
    for role in roles:
        score,n,e=row_quality(sr.get((style,role)) or rr.get(role)); rs.append(score); samples.append(n); e=dict(e); e.update({"strategy_role":role,"style":style}); evidence.append(e)
    rf=max(rs) if rs else 0.55; sample=max(samples or [0])
    ia=issue_action(detail,item); irow=ii.get((style, roles[0], ia)) if roles else None; iscore=0.5
    if irow:
        ipnl=as_float(irow.get("total_pnl_observed")); ins=as_int(irow.get("trade_count"))+as_int(irow.get("holding_count")); sample=max(sample,ins); iscore=clamp(0.55+(0.25 if ipnl>0 else -0.20)+min(0.20, math.log1p(ins)/30),0,1)
    sc=clamp(math.log1p(max(0,sample))/math.log1p(80),0.15,1.0)
    overlay=as_float(detail.get("recommendation_overlay_weight"),1); risk=as_float(detail.get("risk_cap_multiplier"),1); base=clamp(math.log1p(max(0,as_float(detail.get("contribution_weight"),1)))/math.log1p(8),0.1,1)
    fit=clamp(0.26*q+0.25*sf+0.24*rf+0.15*iscore+0.10*sc,0,1); eff=fit*base*clamp(overlay,0,1.2)*clamp(risk,0,1)
    if sample<8: eff*=0.55
    return {"fund_id":fid,"style":style,"quality":round(quality,2),"specialist_fit_score":round(fit,3),"effective_vote":round(eff,3),"sample_confidence":round(sc,3),"sample_count":sample,"style_tags":sorted(st),"style_overlap_tags":sorted(st&tags),"style_fit_score":round(sf,3),"role_fit_score":round(rf,3),"issue_fit_score":round(iscore,3),"base_support_score":round(base,3),"qualified_specialist":bool(fit>=0.70 and sample>=8),"evidence":evidence[:3],"issue_action":ia,"policy":"paper_only_specialist_vote_no_order_or_ranking_authority"}
def flag(base,score,conf,qc):
    if qc<=0 or conf<0.30: return "insufficient_specialist_evidence"
    if base>=8 and score<45: return "baseline_strong_specialist_weak"
    if score>=70 and base<8: return "specialist_stronger_than_baseline"
    if score>=55 and base>=5: return "aligned_positive"
    if score<45 and base<5: return "aligned_weak"
    return "mixed_evidence"
def main():
    cons=load("/tmp/fund_recommendation_consensus_latest.json",{}); perf=load("/tmp/fund_performance_evaluator_latest.json",{}); reg=load("/tmp/fund_registry_latest.json",{})
    sr,rr,ii=build_indexes(perf); evals={r.get("id"):r for r in perf.get("evaluations") or [] if r.get("id")}; warnings=[]
    if not cons.get("items"): warnings.append("missing_fund_recommendation_consensus_items")
    if not sr and not rr: warnings.append("missing_strategy_role_quality; specialist scores use weak style proxies")
    items=[]
    for item in cons.get("items") or []:
        tags=set(candidate_tags(item)); votes=sorted([vote_for(d,item,tags,evals,sr,rr,ii) for d in (item.get("fund_details") or [])], key=lambda x:(x.get("effective_vote") or 0,x.get("specialist_fit_score") or 0), reverse=True)
        qualified=[v for v in votes if v.get("qualified_specialist")]; qvote=sum(as_float(v.get("effective_vote")) for v in qualified); tvote=sum(as_float(v.get("effective_vote")) for v in votes)
        avgfit=sum(as_float(v.get("specialist_fit_score")) for v in votes)/len(votes) if votes else 0; avgconf=sum(as_float(v.get("sample_confidence")) for v in votes)/len(votes) if votes else 0; breadth=clamp(len(qualified)/4,0,1)
        score=clamp(qvote*18+avgfit*45+breadth*20+avgconf*17,0,100) if votes else 0; conf=clamp(0.45*avgconf+0.35*breadth+0.20*clamp(len(votes)/8,0,1),0,1); base=as_float(item.get("weighted_score"))
        items.append({"symbol":item.get("symbol"),"name":item.get("name") or display_name(item.get("symbol")),"market":item.get("market"),"asof_date":item.get("asof_date") or cons.get("asof_date"),"candidate_tags":sorted(tags),"baseline_top_fund_consensus_score":round(base,2),"baseline_support_type":item.get("support_type"),"specialist_consensus_score":round(score,2),"specialist_confidence":round(conf,3),"specialist_participating_fund_count":len(votes),"qualified_specialist_fund_count":len(qualified),"qualified_vote_sum":round(qvote,3),"all_vote_sum":round(tvote,3),"avg_specialist_fit_score":round(avgfit,3),"avg_sample_confidence":round(avgconf,3),"disagreement_flag":flag(base,score,conf,len(qualified)),"top_specialist_funds":votes[:8],"policy":"validation_only_parallel_artifact; does_not_change_recommendation_ranking_or_trade_eligibility"})
    items=sorted(items,key=lambda x:(x.get("specialist_consensus_score") or 0,x.get("specialist_confidence") or 0,x.get("baseline_top_fund_consensus_score") or 0), reverse=True)
    flags=collections.Counter(x.get("disagreement_flag") for x in items); tags=collections.Counter(t for x in items for t in x.get("candidate_tags") or [])
    packet={"run_at":datetime.now(timezone.utc).isoformat(),"mode":"fund_specialist_consensus","status":"ok" if items else "degraded","real_trading":False,"authority":"paper_only_validation_parallel_artifact_no_recommendation_ranking_authority","source_artifacts":{"fund_recommendation_consensus_run_at":cons.get("run_at"),"fund_performance_evaluator_run_at":perf.get("run_at"),"fund_registry_run_at":reg.get("run_at")},"item_count":len(items),"items":items,"summary":{"top_symbols_by_specialist_score":[x.get("symbol") for x in items[:10]],"item_count":len(items),"qualified_specialist_symbol_count":sum(1 for x in items if as_int(x.get("qualified_specialist_fund_count"))>0),"disagreement_counts":dict(flags.most_common()),"top_candidate_tags":dict(tags.most_common(12)),"policy":"keep existing top30 consensus unchanged; compare specialist outcome before using as ranking weight","evidence_limit":"v1 uses current fund recommendation details plus style/strategy-role outcome tables; full per-fund per-tag hit-rate ledger is a recommended next improvement"},"scoring_policy":{"vote_weight_formula":"fund_quality_fit + candidate_style_overlap + strategy_role_quality + issue_context_quality + sample_confidence, capped by risk/overlay weights","qualified_specialist_threshold":{"specialist_fit_score_min":0.70,"sample_count_min":8},"baseline_policy":"top30 consensus remains displayed as baseline; specialist consensus is validation-only"},"warnings":warnings,"next_actions":["Track forward outcomes for specialist_consensus_score vs baseline_top_fund_consensus_score before changing recommendation ranking.","Add a persistent per-fund x candidate-tag outcome ledger when full historical trade events are available."]}
    attach_contract(packet,"fund_specialist_consensus_agent",status=packet["status"],outputs={"item_count":len(items)},metrics=packet["summary"],warnings=warnings,next_actions=packet["next_actions"])
    save_latest_artifact("fund_specialist_consensus_latest",packet,artifact_path="/tmp/fund_specialist_consensus_latest.json",status=packet["status"],summary=str(packet.get("summary") or "")[:1000])
    write_json(Path("/tmp/fund_specialist_consensus_latest.json"),packet); write_json(Path(ROOT/"static/fund_specialist_consensus_latest.json"),packet); print(json.dumps(packet,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
