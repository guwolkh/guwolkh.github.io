"""site.config.json + src/ 를 합쳐 dist/ 에 완성된 홈페이지를 만듭니다.

실행: python build.py
(Python 3 기본 기능만 사용하므로 따로 설치할 것이 없습니다.)
"""
import json
import re
import shutil
import sys
from datetime import date
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
DIST = ROOT / "dist"

# 기획서 5번 표현 기준. 빌드할 때마다 검사해서 걸리면 경고를 띄웁니다.
BANNED = [
    (r"완치", "완치"),
    # 2026-10-19 기준 완화: 질환 통계(예: "약 80%는 회복")는 허용, 우리 치료의 효과율만 경고
    (r"\d+\s*%[^.]{0,12}(호전|효과|개선|완치|만족|치료율)", "우리 치료 효과율(○○%)"),
    (r"전문(?!가과정)", "'전문' 수식 (수료 과정 정식 명칭 제외)"),
    (r"최고|최초|유일|대표하는|으뜸|No\.?\s*1|넘버원", "최상급 표현"),
    (r"호전|좋아졌|나아졌|사라졌", "치료 결과 문구"),
    (r"전\s*/\s*후|전후\s*비교|비포|애프터", "치료 전후 비교"),
    # 2026-11-13 원장님: '한방'이라는 말은 쓰지 않음 (학회·기관 고유명사는 제외)
    (r"한방(?!내과학회|재활의학과학회|부인과학회|병원|과장)", "'한방' 표현"),
    # 2026-11-24 원장님: '한약 초진' 대신 '중점 질환 초진'
    (r"한약\s*초진", "'한약 초진' → '중점 질환 초진'"),
]

def e(s):
    return escape(str(s), quote=True)


def ext_link(url, cls, inner):
    return f'<a class="{cls}" href="{e(url)}" target="_blank" rel="noopener">{inner}</a>'


def render_fields(cfg):
    cards = []
    for f in cfg.get("fields", []):
        if f.get("page"):
            link = f'<a class="field-link" href="/{e(f["page"])}/">자세히 보기 ›</a>'
        elif f.get("link"):
            link = ext_link(f["link"], "field-link", "관련 글 보기 ›")
        else:
            link = ""
        desc = f'<p class="field-desc">{e(f["desc"])}</p>' if f.get("desc") else ""
        cards.append(f'<div class="field-card"><h3>{e(f["name"])}</h3>{desc}{link}</div>')
    return "\n      ".join(cards)


def render_fields_extra(cfg):
    x = cfg.get("fieldsExtra") or {}
    if not x.get("items"):
        return ""
    return f'<p class="fields-extra"><span>{e(x.get("label", ""))}</span> {e(" · ".join(x["items"]))}</p>'


def page_date(pg):
    """칼럼의 공개일(published). 공개일이 없으면 검토일(reviewed)을 씁니다. 형식: 2026-10-27"""
    return pg.get("published") or pg.get("reviewed") or ""


def last_modified(pg):
    """사이트맵 수정일: 공개일과 검토일 중 늦은 날 (공개 뒤 다시 검토하면 검토일이 반영됩니다)."""
    return max(pg.get("published") or "", pg.get("reviewed") or "")


def site_columns(cfg):
    """홈페이지에 공개된 칼럼(상위 질환이 있는 페이지)을 최신순으로 돌려줍니다."""
    cols = [p for p in cfg.get("pages", []) if p.get("parent") and p.get("kind") == "condition"]
    return sorted(cols, key=page_date, reverse=True)


def render_cases(cfg, limit=4):
    blog = cfg.get("blogUrl", "")
    navs = {p["slug"]: p["nav"] for p in cfg.get("pages", [])}
    cards = []
    # 홈페이지에 공개된 칼럼을 최신순으로 먼저, 블로그 글은 그 뒤에
    for c in site_columns(cfg)[:limit]:
        when = f'<time>{e(page_date(c).replace("-", "."))}</time>' if page_date(c) else ""
        cards.append(f'<a class="case" href="/{e(c["slug"])}/">'
                     '<div class="case-thumb"><span class="case-thumb-empty" aria-hidden="true"></span></div>'
                     f'<div class="case-body"><div class="case-tags"><span>{e(navs.get(c["parent"], ""))}</span></div>'
                     f'<h3>{e(c.get("cardTitle") or c["h1"])}</h3>{when}</div></a>')
    for c in cfg.get("cases", []):
        if not c.get("url"):
            continue
        img = (f'<img src="{e(quote(c["image"]))}" alt="" loading="lazy">' if c.get("image")
               else '<span class="case-thumb-empty" aria-hidden="true"></span>')
        tags = "".join(f"<span>{e(k)}</span>" for k in c.get("keywords", []))
        when = f'<time>{e(c["date"])}</time>' if c.get("date") else ""
        cards.append(ext_link(c["url"], "case",
                              f'<div class="case-thumb">{img}</div><div class="case-body">'
                              f'<div class="case-tags">{tags}</div><h3>{e(c.get("title", ""))}</h3>{when}</div>'))
    html = f'<div class="cases">{"".join(cards)}</div>' if cards else ""
    if blog:
        html += f'<div class="case-more">{ext_link(blog, "btn btn-outline", "블로그에서 칼럼 전체 보기")}</div>'
    return html


def render_hours(cfg):
    rows = []
    for h in cfg["hours"]:
        note = f'<small>{e(h["note"])}</small>' if h.get("note") else ""
        rows.append(f'<div class="hours-row"><dt>{e(h["label"])}</dt><dd>{e(h["time"])}{note}</dd></div>')
    return "\n      ".join(rows)


def render_contact(url, label):
    # 링크가 아직 없으면 공개 사이트에 '준비 중'을 띄우지 않고 감춥니다
    return ext_link(url, "contact", f"<span>{label}</span><strong>열기 ›</strong>") if url else ""


def render_social(cfg):
    links = [(cfg.get(k), label) for k, label in
             (("blogUrl", "블로그"), ("youtubeUrl", "유튜브"), ("instagramUrl", "인스타그램"), ("tiktokUrl", "틱톡"))]
    items = "".join(ext_link(u, "", label) for u, label in links if u)
    return f'<p class="social">{items}</p>' if items else ""


def render_booking_options(cfg):
    out = []
    for key in ("herbalFirstVisit", "general"):
        b = cfg["booking"][key]
        body = f'<strong>{e(b["title"])}</strong><span>{e(b["desc"])}</span>'
        if b.get("url"):
            out.append(ext_link(b["url"], "sheet-option", body))
        else:
            tel = re.sub(r"[^0-9+-]", "", cfg["phone"])
            out.append(f'<a class="sheet-option" href="tel:{e(tel)}">{body}<span>전화로 예약해 주세요 · {e(cfg["phone"])}</span></a>')
    return "\n    ".join(out)


def clinic_jsonld(cfg):
    a = cfg["address"]
    site = cfg.get("siteUrl", "").rstrip("/")
    data = {
        "@context": "https://schema.org",
        "@type": "MedicalClinic",
        "name": cfg["name"],
        "telephone": cfg["phone"],
        "address": {
            "@type": "PostalAddress",
            "addressCountry": "KR",
            "addressRegion": a["region"],
            "addressLocality": a["locality"],
            "streetAddress": a["street"],
        },
        "openingHoursSpecification": [
            {"@type": "OpeningHoursSpecification", "dayOfWeek": o["days"],
             "opens": o["opens"], "closes": o["closes"]}
            for o in cfg["openingHoursSchema"]
        ],
        # medicalSpecialty 는 schema.org 정해진 값만 받으므로, 진료 질환은 knowsAbout 로 적습니다
        "knowsAbout": conditions_known(cfg),
        "founder": physician_ref(cfg),
        "employee": physician_ref(cfg),
        "hasMap": cfg.get("naverPlaceUrl") or "https://map.naver.com/p/search/" + quote(cfg.get("mapQuery") or cfg["name"]),
        "sameAs": [u for u in (cfg.get("blogUrl"), cfg.get("youtubeUrl"), cfg.get("instagramUrl"),
                               cfg.get("tiktokUrl"), cfg.get("naverPlaceUrl"), cfg.get("googleMapsUrl"),
                               kakao_channel(cfg)) if u],
    }
    if cfg.get("alternateName"):
        data["alternateName"] = cfg["alternateName"]
    if cfg.get("home", {}).get("description"):
        data["description"] = cfg["home"]["description"]
    if cfg.get("geo"):
        data["geo"] = {"@type": "GeoCoordinates", "latitude": cfg["geo"]["latitude"],
                       "longitude": cfg["geo"]["longitude"]}
    if site:
        data["@id"] = site + "/#clinic"
        data["url"] = site + "/"
        data["image"] = site + "/" + quote(cfg["director"]["photo"])
    return data


def conditions_known(cfg):
    out = []
    for pg in cfg.get("pages", []):
        if pg.get("kind") == "condition":
            out.append(pg["condition"])
            out.extend(pg.get("alternateNames", []))
            out.extend(pg.get("relatedConditions", []))
    return list(dict.fromkeys(out))  # 순서는 지키고 중복만 뺍니다


def physician_ref(cfg):
    site = cfg.get("siteUrl", "").rstrip("/")
    # 원장 개인: schema.org Physician 은 기관 타입이라 개인은 Person + IndividualPhysician 로 표시
    ref = {"@type": ["Person", "IndividualPhysician"], "name": cfg["director"]["name"]}
    if site:
        ref = {"@id": site + "/director/#physician", **ref, "url": site + "/director/"}
    return ref


def kakao_channel(cfg):
    # 상담 채팅 주소(…/chat)가 아니라 채널 프로필 주소를 같은 기관 표시로 씁니다
    u = cfg.get("kakaoUrl", "")
    return u[:-len("/chat")] if u.endswith("/chat") else u


def jsonld_tags(items):
    # </script> 가 끼어들지 않도록 '<' 를 이스케이프
    return "\n  ".join(
        '<script type="application/ld+json">'
        + json.dumps(d, ensure_ascii=False).replace("<", "\\u003c") + "</script>" for d in items)


def build_context(cfg):
    d = cfg["director"]
    q = quote(cfg.get("mapQuery") or cfg["name"])
    site = cfg.get("siteUrl", "").rstrip("/")
    photo = quote(d["photo"])
    kakao, talk = cfg.get("kakaoUrl", ""), cfg.get("talktalkUrl", "")

    start = int(cfg["careerStartYear"])
    return {
        "careerStartYear": str(start),
        "careerYears": str(date.today().year - start + 1),
        "name": e(cfg["name"]),
        "phone": e(cfg["phone"]),
        # 하이픈을 남겨야 휴대폰 전화 앱이 지역번호(032)를 제대로 끊어 보여 줍니다
        "phoneTel": re.sub(r"[^0-9+-]", "", cfg["phone"]),
        "address": e(cfg["address"]["full"]),
        "locationNote": (f'<p class="location-note">{e(cfg["locationNote"])}</p>' if cfg.get("locationNote") else ""),
        "parking": ('<h3 class="sub-title">주차</h3><ul class="hours-notes">'
                    + "".join(f"<li>{e(x)}</li>" for x in cfg.get("parking", [])) + "</ul>")
                   if cfg.get("parking") else "",
        "ogImage": e(f"{site}/{photo}" if site else photo),
        "verification": "\n  ".join(
            f'<meta name="{n}" content="{e(cfg[k])}">'
            for n, k in (("naver-site-verification", "naverSiteVerification"),
                         ("google-site-verification", "googleSiteVerification"))
            if cfg.get(k)),
        "directorPhoto": photo,
        "directorPhotoAlt": e(d["photoAlt"]),
        "directorName": e(d["name"]),
        "directorTitle": e(d["title"]),
        "fields": render_fields(cfg),
        "fieldsExtra": render_fields_extra(cfg),
        "cases": render_cases(cfg),
        "hours": render_hours(cfg),
        "hoursNotes": "\n      ".join(f"<li>{e(n)}</li>" for n in cfg.get("hoursNotes", [])),
        "naverMapUrl": f"https://map.naver.com/p/search/{q}",
        "kakaoMapUrl": f"https://map.kakao.com/?q={q}",
        "kakaoContact": render_contact(kakao, "카카오톡"),
        "talktalkContact": render_contact(talk, "네이버 톡톡"),
        # 하단 바 가운데 칸: 카톡 링크가 생기면 카톡, 그전에는 오시는 길
        "thirdBar": (ext_link(kakao, "bb-btn", "카톡") if kakao
                     else '<a class="bb-btn" href="/#visit">오시는 길</a>'),
        "bookingOptions": render_booking_options(cfg),
        "socialLinks": render_social(cfg),
        "representative": e(cfg.get("representative", "")),
        "businessNumber": e(cfg.get("businessNumber", "")),
    }


def nav_links(cfg, current):
    items = [(f'/{pg["slug"]}/', pg["nav"], pg["slug"]) for pg in cfg.get("pages", [])
             if pg.get("nav") and not pg.get("hideNav")]
    if cfg.get("reviewsFirebase"):
        items.append(("/reviews/", "치료후기", None))  # 회원 전용 페이지(src/standalone/reviews)
    items.append(("/#visit", "오시는 길", None))
    out = []
    for href, label, slug in items:
        cur = ' aria-current="page"' if slug and slug == current else ""
        out.append(f'<a href="{e(href)}"{cur}>{e(label)}</a>')
    return "\n    ".join(out)


def footer_links(cfg):
    links = "".join(f'<a href="/{e(pg["slug"])}/">{e(pg["nav"])}</a>'
                    for pg in cfg.get("pages", []) if pg.get("nav") and (not pg.get("hideNav") or pg.get("footer")))
    if cfg.get("reviewsFirebase"):
        links += '<a href="/reviews/">치료후기</a>'
    return links


def render_faq_list(items):
    rows = "".join(
        f'<details class="faq-item"><summary>{e(q["q"])}</summary><p>{e(q["a"])}</p></details>'
        for q in items)
    return f'<div class="faq">{rows}</div>'


def render_faq(items, heading=True):
    if not items:
        return ""
    # FAQ 전용 페이지는 맨 위 제목이 이미 '자주 묻는 질문'이라 섹션 제목을 다시 달지 않습니다
    title = '<p class="kicker">FAQ</p><h2 class="section-title">자주 묻는 질문</h2>' if heading else ""
    return f'<section class="section section-tint" id="faq">{title}{render_faq_list(items)}</section>'


def render_related(items):
    if not items:
        return ""
    links = "".join(f"<li>{ext_link(r['url'], 'related-link', e(r['title']) + ' <span>›</span>')}</li>"
                    for r in items)
    return ('<section class="section" id="related">'
            '<p class="kicker">Column</p><h2 class="section-title">관련 글 (원장 칼럼)</h2>'
            f'<ul class="related">{links}</ul>'
            '<p class="related-note">네이버 블로그로 연결됩니다.</p></section>')


def render_columns(cfg, pg):
    """질환 페이지와 그 칼럼 페이지 아래에 같은 질환 칼럼 목록을 보여 줍니다 (칼럼이 생기면 자동 추가)."""
    root = pg.get("parent") or pg["slug"]
    cols = [p for p in cfg.get("pages", [])
            if p.get("parent") == root and p.get("kind") == "condition" and p["slug"] != pg["slug"]]
    if not cols:
        return ""
    cards = "".join(
        f'<li><a class="column-card" href="/{e(c["slug"])}/">'
        f'<strong>{e(c.get("cardTitle") or c["h1"])}</strong>'
        f'<span>{e(c.get("eyebrow", ""))}</span></a></li>'
        for c in cols)
    if root == "faq":
        title = "한약 치료 칼럼"
    else:
        title = "이 질환 칼럼" if not pg.get("parent") else "같은 질환 다른 칼럼"
    return ('<section class="section" id="columns">'
            f'<p class="kicker">Column</p><h2 class="section-title">{title}</h2>'
            f'<ul class="columns">{cards}</ul></section>')


def render_director_box(cfg, pg):
    """칼럼 페이지(상위 질환이 있는 페이지) 아래에 대표원장 사진·약력 박스를 붙입니다."""
    if not pg.get("parent"):
        return ""
    d = cfg["director"]
    start = int(cfg["careerStartYear"])
    bio = [f"{start}년부터 {date.today().year - start + 1}년째 이명 진료"] + d.get("columnBio", [])
    items = "".join(f"<li>{e(x)}</li>" for x in bio)
    return ('<section class="section director-box">'
            f'<img class="director-photo" src="/{quote(d["photo"])}" alt="{e(d["photoAlt"])}" width="1200" height="750" loading="lazy">'
            f'<h2 class="director-box-name">{e(d["name"])} <span>{e(d["title"])}</span></h2>'
            f'<ul class="director-box-bio">{items}</ul>'
            '<p class="note"><a href="/director/">대표원장 소개 자세히 보기</a></p></section>')


def render_page_cta(cfg):
    notes = "".join(f"<li>{e(n)}</li>" for n in cfg.get("hoursNotes", []))
    fee = ('<p class="cta-fee"><a href="/npay/">한약·검사 비용 안내 ›</a></p>'
           if any(p["slug"] == "npay" for p in cfg.get("pages", [])) else "")
    return ('<section class="section section-dark page-cta">'
            '<h2 class="section-title">상담 · 예약 안내</h2>'
            f'<dl class="hours hours-dark">{render_hours(cfg)}</dl>'
            f'<ul class="hours-notes">{notes}</ul>'
            + fee +
            '<div class="btn-row">'
            '<button type="button" class="btn btn-light" data-open-booking>네이버로 예약하기</button>'
            f'<a class="btn btn-ghost" href="tel:{e(re.sub(r"[^0-9+-]", "", cfg["phone"]))}">전화 상담 {e(cfg["phone"])}</a>'
            '</div></section>')


def page_jsonld(cfg, pg, url):
    site = cfg.get("siteUrl", "").rstrip("/")
    clinic_ref = {"@id": site + "/#clinic"} if site else {"name": cfg["name"]}
    items = [clinic_jsonld(cfg)]
    kind = pg.get("kind")
    if kind == "condition":
        items.append({
            "@context": "https://schema.org",
            "@type": "MedicalWebPage",
            "name": pg["h1"],
            "url": url,
            "description": pg["description"],
            "about": [{"@type": "MedicalCondition", "name": pg["condition"],
                       **({"alternateName": pg["alternateNames"]} if pg.get("alternateNames") else {})}]
                     + [{"@type": "MedicalCondition", "name": n} for n in pg.get("relatedConditions", [])],
            "publisher": clinic_ref,
            "author": physician_ref(cfg),
            **({"lastReviewed": pg["reviewed"], "reviewedBy": physician_ref(cfg)} if pg.get("reviewed") else {}),
            "inLanguage": "ko",
        })
    elif kind == "director":
        d = cfg["director"]
        items.append({
            "@context": "https://schema.org",
            "@type": ["Person", "IndividualPhysician"],
            **({"@id": site + "/director/#physician"} if site else {}),
            "name": d["name"],
            "jobTitle": d["title"],
            "url": url,
            "image": (site + "/" + quote(d["photo"])) if site else d["photo"],
            "worksFor": clinic_ref,
            "alumniOf": {"@type": "CollegeOrUniversity", "name": "경희대학교 한의과대학"},
            "knowsAbout": conditions_known(cfg),
            "description": pg["lead"],
            **({"memberOf": [{"@type": "Organization", "name": n} for n in d["memberOf"]]} if d.get("memberOf") else {}),
            **({"award": d["awards"]} if d.get("awards") else {}),
            "hasCredential": {"@type": "EducationalOccupationalCredential", "credentialCategory": "한의사 면허"},
            "sameAs": [u for u in (cfg.get("blogUrl"), cfg.get("youtubeUrl")) if u],
        })
    if pg.get("faq"):
        items.append({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q["q"],
                            "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in pg["faq"]],
        })
    crumbs = [(cfg["name"], site + "/")]
    parent = next((p for p in cfg.get("pages", []) if p["slug"] == pg.get("parent")), None)
    if parent:
        crumbs.append((parent["nav"], f"{site}/{parent['slug']}/"))
    crumbs.append((pg["nav"], url))
    items.append({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u}
                            for i, (n, u) in enumerate(crumbs, 1)],
    })
    return items


def render_llms(cfg):
    """AI 검색용 /llms.txt. 새 문장은 만들지 않고 설정·페이지에 이미 있는 문구만 모읍니다.
    사람에게 보이는 홈페이지와 같은 내용만 담습니다 (숨김 글·AI에만 다른 내용 금지)."""
    site = cfg.get("siteUrl", "").rstrip("/")
    pages = cfg.get("pages", [])
    by_slug = {p["slug"]: p for p in pages}
    d = cfg["director"]
    lines = [f"# {cfg['name']}", "", f"> {cfg['home']['description']}", "",
             f"마지막 갱신: {date.today().isoformat()} · 각 페이지 본문 전체: {site}/llms-full.txt", "",
             "## 기본 정보", ""]
    loc = cfg["address"]["full"] + (f" ({cfg['locationNote']})" if cfg.get("locationNote") else "")
    lines += [f"- 위치: {loc}", f"- 전화: {cfg['phone']}",
              f"- 대표원장: {d['name']} ({cfg['careerStartYear']}년부터 이명 진료)"]
    hours = " / ".join(f"{h['label']} {h['time']}" + (f" ({h['note']})" if h.get("note") else "")
                       for h in cfg["hours"])
    lines.append(f"- 진료시간: {hours}")
    lines += [f"- {n}" for n in cfg.get("hoursNotes", [])]
    for b in cfg["booking"].values():
        if b.get("url"):
            lines.append(f"- 네이버 예약 · {b['title']}: {b['url']}")
    channels = [("네이버 블로그", cfg.get("blogUrl")), ("유튜브", cfg.get("youtubeUrl")),
                ("인스타그램", cfg.get("instagramUrl")), ("네이버 지도", cfg.get("naverPlaceUrl")),
                ("구글 지도", cfg.get("googleMapsUrl"))]
    lines += [f"- {n}: {u}" for n, u in channels if u]
    if d.get("columnBio") or d.get("memberOf"):
        lines += ["", "## 대표원장 약력", ""]
        lines += [f"- {b}" for b in d.get("columnBio", [])]
        if d.get("memberOf"):
            lines.append("- 소속 학회: " + ", ".join(d["memberOf"]))
    lines += ["", "## 중점 진료 분야", ""]
    for f in cfg.get("fields", []):
        pg = by_slug.get(f.get("page"))
        if pg:
            lines.append(f"- [{f['name']}]({site}/{pg['slug']}/): {pg['description']}")
    faq = by_slug.get("faq", {}).get("faq", [])
    if faq:
        # 답 전문은 llms-full.txt에 있으므로 여기서는 질문과 주소만 둡니다 (llms.txt는 짧은 목차 용도)
        lines += ["", "## 자주 묻는 질문", ""]
        lines += [f"- [{q['q']}]({site}/faq/)" for q in faq]
    lines += ["", "## 안내", ""]
    for slug in ("director", "faq", "npay"):
        pg = by_slug.get(slug)
        if pg:
            lines.append(f"- [{pg['h1']}]({site}/{slug}/): {pg['description']}")
    cols = site_columns(cfg)
    if cols:
        # llms.txt 규격: 'Optional' 절은 짧은 맥락이 필요할 때 건너뛰어도 되는 부분
        lines += ["", "## Optional", "", "질환별 원장 칼럼입니다.", ""]
        for f in cfg.get("fields", []):
            for c in [c for c in cols if c["parent"] == f.get("page")]:
                lines.append(f"- [{c['h1']}]({site}/{c['slug']}/) ({f['name']}): {c['description']}")
        for c in [c for c in cols if c["parent"] == "faq"]:
            lines.append(f"- [{c['h1']}]({site}/{c['slug']}/) (한약 치료): {c['description']}")
    return "\n".join(lines) + "\n"


class _MainText(HTMLParser):
    """완성된 페이지의 <main> 본문을 사람이 보는 순서 그대로 글로 옮깁니다 (예약 안내 반복 블록은 뺌)."""
    BLOCK = {"h1": "# ", "h2": "## ", "h3": "### ", "h4": "#### ", "p": "", "li": "- ",
             "dt": "", "dd": "", "summary": "### ", "figcaption": "", "tr": "", "blockquote": "> "}
    SKIP = {"script", "style", "button", "form", "svg", "nav"}

    def __init__(self):
        super().__init__()
        self.lines, self.buf, self.prefix = [], [], ""
        self.in_main = self.skip = self.cta = 0
        self.stack = []

    def flush(self):
        text = " ".join("".join(self.buf).split())
        if text:
            self.lines.append(self.prefix + text)
        self.buf, self.prefix = [], ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "main":
            self.in_main = 1
        if not self.in_main:
            return
        if tag in ("section", "div", "aside") :
            hit = "page-cta" in (a.get("class") or "")
            self.stack.append(hit)
            self.cta += hit
        if tag in self.SKIP:
            self.skip += 1
        if tag in self.BLOCK:
            self.flush()
            self.prefix = self.BLOCK[tag]
        elif tag in ("td", "th") and self.buf:
            self.buf.append(" | ")
        elif tag == "br":
            self.buf.append(" ")

    def handle_endtag(self, tag):
        if tag == "main":
            self.flush()
            self.in_main = 0
        if not self.in_main:
            return
        if tag in ("section", "div", "aside") and self.stack:
            self.cta -= self.stack.pop()
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in self.BLOCK:
            self.flush()

    def handle_data(self, data):
        if self.in_main and not self.skip and not self.cta:
            self.buf.append(data)


def main_text(html):
    p = _MainText()
    p.feed(html)
    # 칼럼 목록 묶음은 llms.txt에 제목·요약이 있으므로 본문 파일에서는 뺍니다
    list_heads = ("이 질환 칼럼", "관련 글 (원장 칼럼)", "원장 칼럼 · 상담일지", "한약 치료 칼럼")
    out, skip_level = [], 0
    for line in p.lines:
        m = re.match(r"(#+) (.*)", line)
        if m:
            level = len(m.group(1))
            if skip_level and level <= skip_level:
                skip_level = 0
            if m.group(2) in list_heads:
                skip_level = level
        if skip_level:
            continue
        # 영어 장식 머리말(Departments 등)과 '자세히 보기 ›' 같은 버튼 글은 뺍니다
        if re.fullmatch(r"[A-Za-z &'·-]+", line) or re.fullmatch(r"(- )?(자세히 보기|더 보기|전체 보기)\s*›?", line):
            continue
        if line.startswith("#") and out:
            out.append("")
        out.append(line)
        if line.startswith("#"):
            out.append("")
    return "\n".join(out).strip()


def render_llms_full(cfg, outputs):
    """AI 검색용 /llms-full.txt. 홈·중점 질환·원장 소개·FAQ·비용 안내 페이지의 본문을 화면 그대로 옮깁니다."""
    site = cfg.get("siteUrl", "").rstrip("/")
    parts = [f"# {cfg['name']} 주요 페이지 본문", "",
             f"> 홈페이지 {site}/ 에 사람이 보는 내용과 같은 글입니다. 목록과 칼럼 요약은 {site}/llms.txt 에 있습니다.", ""]
    # 잘려 읽힐 수 있어 자주 묻는 내용부터 둡니다: 홈 → FAQ → 중점 질환 → 원장 소개 → 비용
    slugs = ["", "faq"] + [f["page"] for f in cfg.get("fields", []) if f.get("page")] + ["director", "npay"]
    for slug in slugs:
        html = outputs.get(f"{slug}/index.html" if slug else "index.html")
        if not html:
            continue
        parts += ["", "---", "", f"출처: {site}/{slug + '/' if slug else ''}", "", main_text(html)]
    return "\n".join(parts) + "\n"


def fill(template, ctx):
    missing = set()

    def sub(m):
        key = m.group(1)
        if key not in ctx:
            missing.add(key)
            return m.group(0)
        return ctx[key]

    out = re.sub(r"\{\{(\w+)\}\}", sub, template)
    if missing:
        sys.exit(f"템플릿에 알 수 없는 항목이 있습니다: {', '.join(sorted(missing))}")
    return out


def check_wording(html):
    text = re.sub(r"<script.*?</script>|<[^>]+>", " ", html, flags=re.S)
    problems = []
    for pattern, label in BANNED:
        for m in re.finditer(pattern, text):
            around = text[max(0, m.start() - 15): m.end() + 15].replace("\n", " ")
            problems.append(f"  - [{label}] …{' '.join(around.split())}…")
    return problems


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cfg = json.loads((ROOT / "site.config.json").read_text(encoding="utf-8"))
    ctx = build_context(cfg)
    site = cfg.get("siteUrl", "").rstrip("/")
    layout = (SRC / "layout.html").read_text(encoding="utf-8")

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for name in ("style.css", "main.js"):
        shutil.copy2(SRC / name, DIST / name)
    shutil.copytree(ROOT / "images", DIST / "images")
    # 따로 만든 단독 페이지(예: 모바일 문진 /munjin/)는 그대로 복사
    if (SRC / "standalone").exists():
        shutil.copytree(SRC / "standalone", DIST, dirs_exist_ok=True)
    # 치료후기(회원 전용, /reviews/)의 Firebase 설정값 (공개돼도 되는 값, 보안은 Firestore 규칙이 지킴)
    if cfg.get("reviewsFirebase") and (DIST / "reviews").exists():
        (DIST / "reviews" / "firebase-config.js").write_text(
            "export const firebaseConfig = " + json.dumps(cfg["reviewsFirebase"], ensure_ascii=False) + ";\n",
            encoding="utf-8")

    outputs = {}  # 경로 -> html

    # 홈
    home = cfg["home"]
    home_ctx = dict(ctx)
    home_ctx.update({
        "pageTitle": e(home["title"]),
        "pageDescription": e(home["description"]),
        "ogTitle": e(home["ogTitle"]),
        "canonical": f'<link rel="canonical" href="{e(site)}/">' if site else "",
        "ogUrl": f'<meta property="og:url" content="{e(site)}/">' if site else "",
        "jsonldTags": jsonld_tags([clinic_jsonld(cfg)]),
        "navLinks": nav_links(cfg, None),
        "footerLinks": footer_links(cfg),
        "faqPreview": render_faq_list(next((p for p in cfg.get("pages", []) if p["slug"] == "faq"), {}).get("faq", [])[:4]),
    })
    home_ctx["content"] = fill((SRC / "home.html").read_text(encoding="utf-8"), home_ctx)
    outputs["index.html"] = fill(layout, home_ctx)

    # 하위 페이지
    for pg in cfg.get("pages", []):
        url = f"{site}/{pg['slug']}/"
        body = fill((SRC / "pages" / f"{pg['slug']}.html").read_text(encoding="utf-8"), ctx)
        hero = ('<section class="page-hero">'
                f'<p class="hero-eyebrow">{e(pg.get("eyebrow", ""))}</p>'
                f'<h1 class="page-title">{e(pg["h1"])}</h1>'
                f'<p class="page-lead">{e(pg["lead"])}</p>'
                + (f'<p class="page-reviewed">최종 검토 {e(pg["reviewed"].replace("-", "."))} · '
                   f'{e(cfg["director"]["title"])} {e(cfg["director"]["name"])}</p>' if pg.get("reviewed") else "")
                + '</section>')
        content = (hero + "\n" + body + "\n" + render_columns(cfg, pg) + "\n" + render_faq(pg.get("faq"), heading=pg.get("kind") != "faq") + "\n"
                   + render_director_box(cfg, pg) + "\n" + render_related(pg.get("related")) + "\n" + render_page_cta(cfg))
        pctx = dict(ctx)
        pctx.update({
            "pageTitle": e(pg["title"]),
            "pageDescription": e(pg["description"]),
            "ogTitle": e(pg["title"]),
            "canonical": f'<link rel="canonical" href="{e(url)}">' if site else "",
            "ogUrl": f'<meta property="og:url" content="{e(url)}">' if site else "",
            "jsonldTags": jsonld_tags(page_jsonld(cfg, pg, url)),
            "navLinks": nav_links(cfg, pg.get("parent") or pg["slug"]),
            "footerLinks": footer_links(cfg),
            "content": content,
        })
        outputs[f"{pg['slug']}/index.html"] = fill(layout, pctx)

    for path, html in outputs.items():
        out = DIST / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")

    robots = "User-agent: *\nAllow: /\nDisallow: /munjin/\nDisallow: /imyeong/\nDisallow: /nanchung/\nDisallow: /gwimeokmeok/\nDisallow: /eojireom/\nDisallow: /hajibuluan/\nDisallow: /malcho/\nDisallow: /tablet/\nDisallow: /viewer/\nDisallow: /link/\n"
    if site:
        robots += f"Sitemap: {site}/sitemap.xml\n"
        today = date.today().isoformat()
        # 하위 페이지는 공개일·검토일 중 늦은 날을 수정일로 씁니다 (없으면 빌드한 날)
        # 질환 첫 페이지(이명·어지럼증 등)는 아래 칼럼이 새로 붙거나 고쳐질 때마다 목록이 바뀌므로,
        # 하위 칼럼 가운데 가장 늦은 날도 함께 봅니다
        def page_lastmod(pg):
            dates = [last_modified(pg)] + [last_modified(c) for c in cfg.get("pages", [])
                                           if c.get("parent") == pg["slug"]]
            return max(d for d in dates if d) if any(dates) else ""
        urls = [(f"{site}/", today)] + [(f"{site}/{pg['slug']}/", page_lastmod(pg) or today)
                                        for pg in cfg.get("pages", [])]
        # 그림 설명서(src/standalone, 자체 디자인 페이지)도 검색에 올립니다
        urls += [(f"{site}/{g}/", today) for g in ("peripheral-neuropathy/guide",)]
        (DIST / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"  <url><loc>{e(u)}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls)
            + "</urlset>\n", encoding="utf-8")
    (DIST / "robots.txt").write_text(robots, encoding="utf-8")
    llms = render_llms(cfg)
    (DIST / "llms.txt").write_text(llms, encoding="utf-8")
    llms_full = render_llms_full(cfg, outputs)
    (DIST / "llms-full.txt").write_text(llms_full, encoding="utf-8")
    outputs["llms.txt"] = llms  # 아래 표현 검사에 함께 넣습니다
    outputs["llms-full.txt"] = llms_full

    print(f"dist/ 생성 완료 (페이지 {len(outputs) - 2}개 + llms.txt·llms-full.txt)")
    pending = [k for k, v in [("중점 질환 초진 예약 링크", cfg["booking"]["herbalFirstVisit"]["url"]),
                              ("일반 진료 예약 링크", cfg["booking"]["general"]["url"]),
                              ("카카오톡 링크", cfg.get("kakaoUrl")),
                              ("네이버 톡톡 링크", cfg.get("talktalkUrl")),
                              ("사이트 주소(siteUrl)", cfg.get("siteUrl"))] if not v]
    if pending:
        print("아직 비어 있는 값: " + ", ".join(pending))

    problems = []
    for path, html in outputs.items():
        found = check_wording(html)
        if found:
            problems.append(f" {path}")
            problems.extend(found)
    if problems:
        print("\n[주의] 표현 기준(기획서 5번)에 걸릴 수 있는 문구:")
        print("\n".join(problems))
    else:
        print("표현 기준 검사: 문제 없음")


if __name__ == "__main__":
    main()
