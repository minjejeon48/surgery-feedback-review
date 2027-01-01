"""question_bank.json → 사람이 읽는 Markdown 문제은행.

Markdown은 항상 JSON에서 다시 생성한다. Markdown을 직접 고치지 말 것.
public=True이면 distribution.public_allowed가 true인 문항만 포함한다(현재 0개).
"""
from __future__ import annotations

from pathlib import Path

from . import config
from .bank import ORIGINS, REVIEW_STATUSES, answer_label, topics

HEADER = "<!-- 이 파일은 data/question_bank.json에서 자동 생성됩니다. 직접 수정하지 마세요. -->\n"


def _esc(s: str) -> str:
    return (s or "").replace("\n", "  \n")


def render(bank: dict, public: bool = False) -> str:
    items = [it for it in bank["items"] if (it["distribution"]["public_allowed"] or not public)]
    out = [HEADER, f"# 외과 학습 피드백 문제은행 ({'공개용' if public else '내부용 전체'})\n"]
    out.append(f"- 문제은행 버전: `{bank['bank_version']}` · 스키마 `{bank['schema_version']}`")
    out.append(f"- 상태: {bank['dataset_status']}")
    out.append(f"- 수록 문항: {len(items)}개 (전체 {len(bank['items'])}개 중)")
    if public:
        out.append("- 공개용 내보내기는 `distribution.public_allowed: true`인 문항만 포함합니다. 교재 유래 문항과 미검토 문항은 제외됩니다.")
    out.append("- ‘참고 정답’은 미검토 초안일 수 있습니다. 예상 난이도는 학생 정답률로 검증되지 않은 추정입니다.\n")
    if not items:
        out.append("> 현재 공개 가능으로 표시된 문항이 없습니다.\n")
        return "\n".join(out)

    out.append("## 목차\n")
    for t in topics(bank):
        ts = [it for it in items if it["topic"] == t]
        if ts:
            out.append(f"- **{t}** ({len(ts)}): " + ", ".join(f"[{it['id']}](#{it['id'].lower()})" for it in ts))
    out.append("")
    for t in topics(bank):
        ts = [it for it in items if it["topic"] == t]
        if not ts:
            continue
        out.append(f"## {t}\n")
        for it in ts:
            out.append(f"### {it['id']}\n")
            out.append(f"**{it['title']}** · v{it['version']}  ")
            out.append(f"출처 구분: {ORIGINS[it['origin']]} · 검토 상태: {REVIEW_STATUSES[it['review']['status']]} · "
                       f"예상 난이도: {it['difficulty_expected']} (실측 아님)  ")
            out.append(f"키워드: {', '.join(it['keywords'])}\n")
            out.append(_esc(it["stem"]) + "\n")
            for k in "12345":
                out.append(f"{k}. {it['choices'][k]}")
            out.append("")
            out.append(f"**{answer_label(it)}: {it['answer_key']}번**\n")
            out.append(f"- 정답 근거(해설): {it['correct_rationale']}")
            for k in sorted(it["distractor_rationales"]):
                out.append(f"- {k}번이 적절하지 않은 이유: {it['distractor_rationales'][k]}")
            if it.get("learning_objectives"):
                out.append("- 학습 목표: " + " / ".join(it["learning_objectives"]))
            out.append(f"- 난이도 추정 이유: {it['difficulty_reason']}")
            out.append("")
            out.append("<details><summary>연결된 근거</summary>\n")
            for eid in it["evidence_ids"]:
                ev = bank["evidence"][eid]
                src = bank["sources"][ev["source_id"]]
                chs = [c for c, ids in it["choice_evidence_map"].items() if eid in ids]
                out.append(f"- `{eid}` (선택지 {', '.join(sorted(chs))}) — {src['short_citation']}, {ev['location']}: {ev['text_ko']}")
            out.append("\n</details>\n")
            gen = it["generation"]
            out.append(f"- 생성: {gen.get('tool') or '해당 없음'} / {gen.get('model') or '-'} / {gen.get('date') or '-'}")
            out.append(f"- 검토 메모: " + " / ".join(it["review"]["notes"]))
            out.append(f"- 배포: {'공개 가능' if it['distribution']['public_allowed'] else '공개 불가'} — {it['distribution']['reason']}\n")
    out.append("## 출처 목록\n")
    used = {bank["evidence"][e]["source_id"] for it in items for e in it["evidence_ids"]}
    for sid, s in bank["sources"].items():
        if sid not in used:
            continue
        out.append(f"- **{sid}** — {s['title']} ({s['publisher']}, {s['year_or_update']}). "
                   f"{s.get('identifier') or ''} {s.get('url') or ''}  \n  이용 조건: {s['license']}")
    return "\n".join(out) + "\n"


def write(bank: dict, path: Path = config.BANK_MARKDOWN_PATH, public: bool = False) -> Path:
    path = Path(path)
    path.write_text(render(bank, public=public), encoding="utf-8")
    return path
