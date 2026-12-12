import re

from fastapi import APIRouter

from app.schemas.inspections import ChatQuery

router = APIRouter(tags=["advisor"])

ADVISOR_DISCLAIMER = (
    "Keyword-matched screening guidance under Legal Metrology (Packaged Commodities) Rules, 2011. "
    "This is not an authoritative legal opinion."
)


@router.post("/api/advisor/chat")
def advisor_chat(body: ChatQuery):
    q = body.query.lower().strip()

    if re.search(r"\b(hi|hello|hey|namaste|greetings)\b", q):
        answer = (
            "Hello! I am your <strong>Panoptes Legal Metrology Screening Advisor</strong>.<br><br>"
            "I can explain common packaging compliance scenarios under the <em>Legal Metrology (Packaged Commodities) Rules, 2011</em>.<br><br>"
            "Try asking about:<br>"
            "• <strong>Dual pricing or cooling charges</strong> (Airports, multiplexes, retail stores)<br>"
            "• <strong>Smudged price stickers</strong> or alteration of MRP<br>"
            "• <strong>Rule 6(11) Unit Sale Price (USP)</strong> and Second Proviso exemptions<br>"
            "• <strong>Section 36 penalties</strong> (Fines up to ₹25,000 / ₹50,000)<br>"
            "• <strong>National Consumer Helpline (NCH 1915)</strong> dispute routing"
        )
    elif re.search(r"(airport|multiplex|mall|cooling|refrigeration|overcharg|higher price|extra charge)", q):
        answer = (
            "<strong>Statutory Scenario Assessment: Overcharging & Cooling Charges</strong><br><br>"
            "Charging above the printed MRP—under the pretext of 'refrigeration charges' or at airports/malls—violates MRP rules.<br><br>"
            "• <strong>Legal Reference:</strong> Section 36(3) of the Legal Metrology Act, 2009 & Rule 18(2) of PCR 2011.<br>"
            "• <strong>Penalties:</strong> Up to ₹25,000 fine for a 1st offense, ₹50,000 for a 2nd offense.<br><br>"
            "<em>Consumer Redressal:</em> Call the <strong>National Consumer Helpline at 1915</strong> or register on <strong>consumerhelpline.gov.in</strong>."
        )
    elif re.search(r"(sticker|smudge|pasted|tamper|cover|alter|hidden)", q):
        answer = (
            "<strong>Statutory Scenario Assessment: Alteration via Price Stickers</strong><br><br>"
            "Pasting price stickers over the original MRP or manufacturing date is prohibited under Rule 6 of PCR 2011 unless specifically authorized.<br><br>"
            "• <strong>Enforcement Reference:</strong> Section 15 inspection/seizure provisions and Section 36(1) of the Act."
        )
    elif re.search(r"(usp|unit sale price|rule 6\(11\)|proviso|exemption|per gram|per ml)", q):
        answer = (
            "<strong>Rule 6(11) Unit Sale Price (USP) & Statutory Exemptions:</strong><br><br>"
            "• <strong>Packs < 1 kg or < 1 L:</strong> USP is declared in <strong>₹ per g</strong> or <strong>₹ per ml</strong>.<br>"
            "• <strong>Packs > 1 kg or > 1 L:</strong> USP is declared in <strong>₹ per kg</strong> or <strong>₹ per L</strong>.<br>"
            "• <strong>Second Proviso Exemption:</strong> Packages containing exactly <strong>1 kg, 1 L, or 1 unit</strong> are exempt from separate USP declaration.<br>"
            "• <strong>Rule 26 Small Pack Exemption:</strong> Packages <= 10 g or <= 10 ml are exempt from retail declarations."
        )
    elif re.search(r"(penalty|fine|jail|imprisonment|section 36|section 29)", q):
        answer = (
            "<strong>Penalties under Legal Metrology Act, 2009:</strong><br><br>"
            "• <strong>Section 36(1) (Non-standard Declarations):</strong> Fine up to ₹25,000 (1st), ₹50,000 (2nd), up to ₹1,00,000 or imprisonment for subsequent offenses.<br>"
            "• <strong>Section 36(3) (Overcharging over MRP):</strong> Fine up to ₹25,000 (1st), up to ₹50,000 (2nd).<br>"
            "• <strong>Section 29 (Non-SI Metric Units like 'gm', 'ltr'):</strong> Fine up to ₹10,000.<br>"
            "• <strong>Compounding:</strong> Compounding may apply under Section 48."
        )
    elif re.search(r"(contact|helpline|phone|email|call|nch|ingram|complain)", q):
        answer = (
            "<strong>Official Consumer Redressal Escalation Channels:</strong><br><br>"
            "• <strong>National Consumer Helpline (NCH):</strong> Toll-Free <strong>1915</strong> or <strong>1800-11-4000</strong><br>"
            "• <strong>SMS Support:</strong> 8800001915<br>"
            "• <strong>Portal:</strong> consumerhelpline.gov.in<br>"
            "• <strong>Legal Metrology Portal:</strong> lm.doca.gov.in"
        )
    else:
        answer = (
            "I am your <strong>Panoptes Legal Metrology Screening Advisor</strong>.<br><br>"
            "Ask about retail packaging compliance under PCR 2011, Section 36 penalties, "
            "Unit Sale Price exemptions, or filing grievances with the <strong>National Consumer Helpline (1915)</strong>."
        )

    return {"answer": answer, "disclaimer": ADVISOR_DISCLAIMER}
