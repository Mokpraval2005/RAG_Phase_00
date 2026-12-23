"""Generate 15 fictional sample policies as PDF, DOCX, and PPTX files."""

from __future__ import annotations

import argparse
from html import escape
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches as PptInches, Pt as PptPt
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[1]
POLICY_DIR = ROOT / "data" / "policies"
DEMO_NOTICE = "Fictional training example only. Not an official North Star Bank policy."

# The source names and content are intentionally illustrative, not bank rules.
POLICIES = {
    "pdf": [
        (
            "Failed Transaction Reversal Policy",
            "A declined card payment that still appears as pending is usually an authorization hold, not a completed charge. "
            "First ask the merchant whether it voided the authorization; do not dispute a pending item as if it were already "
            "posted. If it posts, record the transaction date, amount, merchant, currency, and last four card digits, then use "
            "the normal dispute channel. Fictional demo timing examples: ordinary holds may release within 7 calendar days; "
            "hotel or rental-car holds may remain for up to 30 calendar days. Sample service targets are acknowledgment within "
            "2 business days and a status update within 10 business days. These examples are not guarantees or legal deadlines; "
            "the merchant, network, and transaction status affect the actual outcome.",
        ),
        (
            "Unauthorized Transaction Dispute Policy",
            "Customers should report an unrecognized transaction promptly through an authenticated bank channel and freeze the "
            "card if they suspect ongoing misuse. Capture the transaction date, amount, merchant, currency, and whether the "
            "card is still in the customer's possession. The customer may provide a receipt or merchant correspondence if "
            "available, but must never share a PIN, password, or one-time passcode. Fictional demo handling targets: "
            "acknowledgment within 2 business days, initial investigation update within 10 business days, and a further status "
            "update by 30 calendar days for a complex case. These targets do not promise a decision or provisional credit; "
            "actual rights and timelines depend on applicable law and current account terms.",
        ),
        (
            "Lost or Stolen Card Policy",
            "Report a missing card through the authenticated service channel or the official number on the bank's statement. "
            "After identity verification, the fictional demo block target is within 5 minutes. The first replacement in a "
            "calendar year has a $0 sample fee; each additional replacement has a $10 sample fee, with estimated delivery in "
            "5-7 business days. These are fictional examples, not guarantees or approved terms. Review recent transactions, "
            "remove the old card from digital wallets where possible, and route unfamiliar posted transactions to the dispute "
            "process. Never ask the customer to provide a PIN or full card security code.",
        ),
        (
            "Savings Account Fees and Charges",
            "Fictional demo fee schedule in USD: monthly maintenance is $5, waived when the average monthly balance is at least "
            "$500; online statements cost $0; paper statements cost $2 per cycle; the first 2 in-network ATM withdrawals per "
            "cycle cost $0; and each out-of-network withdrawal costs $2.50. A linked debit card has a 2.5% foreign-currency "
            "purchase fee. Example: a $100 equivalent foreign purchase adds a $2.50 sample fee, before any separate network "
            "conversion or tax. ATM operators may charge their own fees. These values are not approved bank fees; check the "
            "customer's actual product disclosure and statement cycle before quoting a real amount.",
        ),
        (
            "Personal Loan Interest Rates and Charges",
            "Fictional demo APR bands use a sample credit-score scale of 300-850: 740 or higher, 8.9% APR; 700-739, 11.9%; "
            "660-699, 15.9%; below 660, manual review with no sample rate shown. Sample loan amounts are $1,000-$25,000 for "
            "12-60 months. A score alone does not guarantee approval or a rate. The sample origination fee is 2% of principal "
            "(minimum $50, maximum $300); the sample late fee is $25 after a 10-calendar-day grace period; and the sample "
            "prepayment fee is $0. All figures are fictional, not approved offers; the signed agreement and applicable law "
            "control any real loan.",
        ),
    ],
    "docx": [
        (
            "Personal Loan Agreement",
            "Fictional demo agreement summary: sample principal $1,000-$25,000, repayment term 12-60 months, and APR bands "
            "of 8.9% for a sample score of 740 or higher, 11.9% for 700-739, and 15.9% for 660-699; lower scores require "
            "manual review. The sample origination fee is 2% (minimum $50, maximum $300), late fee $25 after a 10-calendar-day "
            "grace period, and prepayment fee $0. A score does not guarantee approval. The executed agreement controls the "
            "borrower's actual APR, installment amount, due date, and fees. Use an authenticated statement for a payoff quote; "
            "never infer one customer's terms from another loan.",
        ),
        (
            "Travel Insurance Policy",
            "Fictional demo benefit: eligible cardholders must pay at least 50% of the round-trip fare with the eligible card; "
            "sample maximum trip duration is 30 consecutive days. Example limits are $50,000 emergency medical, $1,500 trip "
            "cancellation, and $500 baggage cover with a $100 sample deductible. Notify the insurer within 30 days of an "
            "incident and retain receipts; a theft claim may require a local police report. Sample exclusions include known "
            "events, undeclared pre-existing conditions, and certain high-risk activities. These figures are illustrative only: "
            "verify traveler eligibility, the insurance certificate, exclusions, and insurer decision before discussing a claim.",
        ),
        (
            "Hotel Pre-Authorization / Blocked Amount Policy",
            "A hotel may place a temporary authorization for the stay and incidentals; it reduces available funds but is not "
            "necessarily a settled charge. Fictional demo example: $100 per night plus a $200 incidentals amount, subject to a "
            "$1,500 sample cap. After checkout, the hotel must release or complete the hold. Sample release visibility is "
            "3-7 business days after the merchant submits a release and may take up to 30 calendar days in a complex case. "
            "Ask the hotel for its release confirmation first; if the hold remains, collect the date, amount, and authorization "
            "reference. Never promise that a specific release date is guaranteed.",
        ),
        (
            "Airport Lounge Access Policy",
            "Fictional demo benefit: eligible cardholders receive 2 complimentary visits per calendar quarter after at least "
            "$500 eligible card spend in the prior quarter. One accompanying guest costs $32 per visit; additional guests pay "
            "the same sample fee. Entry is limited to 3 hours before scheduled departure and a 3-hour visit. The traveler needs "
            "the eligible card, same-day boarding pass, and matching identification. Participating lounges may deny entry for "
            "capacity or local rules. Verify the card variant, spend period, visit balance, and lounge directory; access is "
            "never guaranteed by this fictional example.",
        ),
        (
            "International Transaction Charges",
            "Fictional demo foreign-currency purchase fee: 2.5% of the converted transaction amount. Example: a purchase "
            "converted to $100 USD has a $2.50 sample fee, for a $102.50 total before any tax. The network conversion rate is "
            "set when the transaction is processed, so a pending amount may differ from the posted amount. If a merchant offers "
            "dynamic currency conversion, compare its displayed rate and total; choosing the home currency does not necessarily "
            "remove the sample bank fee. Keep the receipt and compare the final statement entry. This example does not replace "
            "the customer's actual card schedule.",
        ),
    ],
    "pptx": [
        (
            "Debit Card Fees and Charges",
            "Fictional demo USD schedule: annual fee $0; first replacement in a calendar year $0 and each additional replacement "
            "$10; first 2 in-network ATM withdrawals per cycle $0; out-of-network ATM withdrawal $2.50; international ATM "
            "withdrawal $5 plus any operator charge; foreign-currency purchases 2.5%. Example: a $100 equivalent foreign "
            "purchase adds a $2.50 sample fee. A pending authorization is not a final debit. Confirm the card variant, cycle, "
            "currency, and transaction status before quoting; operator fees and taxes may be separate. These values are "
            "fictional examples, not approved bank charges.",
        ),
        (
            "Debit Card Terms and Conditions",
            "Fictional demo daily limits: $3,000 in purchases and $500 in ATM cash withdrawals. Contactless payments up to "
            "$100 per transaction may not request a PIN; a terminal can still request verification. Three consecutive incorrect "
            "PIN entries temporarily lock the card until the customer completes verification. Keep the card and PIN separate, "
            "use account alerts, and report a lost card immediately; a sample block target is 5 minutes after identity checks. "
            "Limits may be lower for available balance or merchant controls. Never share a PIN or one-time passcode; the actual "
            "card agreement and applicable law control.",
        ),
        (
            "Credit Card Fees and Charges",
            "Fictional demo USD schedule: annual fee $95 (waived in year one); purchase APR 18.9%-29.9% variable; cash advance "
            "fee 5% of the advance, minimum $10; balance transfer fee 3%, minimum $5; late fee 5% of the past-due amount, "
            "minimum $15 and maximum $39; foreign transaction fee 2.5%. Example: a $200 foreign purchase adds a $5 sample "
            "fee. Interest and fees depend on posting date, payment history, and the card agreement. These illustrative values "
            "are not approved rates; check the current statement and disclosure before quoting any real amount.",
        ),
        (
            "Credit Card Terms and Conditions",
            "Fictional demo terms: credit limits range from $500 to $10,000 subject to underwriting; payment is due 25 days "
            "after statement close. The sample minimum payment is the greater of 2% of the statement balance or $25. Purchases "
            "may have up to a 25-day grace period only when the prior statement balance is paid in full; cash advances accrue "
            "interest from the transaction date. Sample purchase APR is 18.9%-29.9% variable. A merchant authorization can "
            "temporarily reduce available credit before posting. Report unrecognized transactions promptly and protect login "
            "credentials. The signed agreement controls all actual terms.",
        ),
        (
            "Account Service Fees and Charges",
            "Fictional demo USD service schedule: online statements $0; mailed paper statements $2 per cycle; a replacement "
            "statement copy $5; domestic wire transfer $25; and a stop-payment request $30. A document expedited within "
            "2 business days costs a sample $15. Before charging, confirm the customer requested the service, explain any "
            "available no-fee alternative, and state when the fee will post. Fees may differ by account, location, and channel; "
            "these figures are fictional examples, not approved charges. Verify the current account disclosure before quoting.",
        ),
    ],
}


def _policy_sections(title: str, body: str) -> list[tuple[str, str]]:
    return [
        ("Policy summary", body),
        (
            "Customer-care handling",
            f"When a customer asks about {title.lower()}, first identify the relevant product, transaction, or benefit. "
            "Check the customer's current terms and the transaction's status before explaining the policy. State only what "
            "the current source confirms; do not infer a fee, eligibility result, exception, or resolution time. If the "
            "available information is incomplete, explain what must be verified next.",
        ),
        (
            "Escalation and source control",
            "Record the policy name, effective date, and relevant page or slide when documenting the answer. Protect the "
            "customer's authentication information and collect only the details needed for an approved review. If the policy "
            "does not resolve the case, or the document status is unclear, do not guess: refer the customer to an authorized "
            "bank representative and request confirmation from the current policy owner.",
        ),
    ]


def _write_pdf(path: Path, title: str, body: str) -> None:
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("PolicyTitle", parent=styles["Title"], alignment=TA_CENTER, fontSize=16)
    body_style = ParagraphStyle("PolicyBody", parent=styles["BodyText"], leading=15, spaceAfter=10)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
    )
    story = []
    for page_number, (heading, page_body) in enumerate(_policy_sections(title, body)):
        if page_number:
            story.append(PageBreak())
        story.extend(
            [
                Paragraph(escape(title), title_style),
                Spacer(1, 10),
                Paragraph("<b>Policy:</b> " + escape(title), body_style),
                Paragraph("<b>Effective date:</b> 2026-01-01", body_style),
                Paragraph("<b>Status:</b> DEMO", body_style),
                Paragraph("<b>Classification:</b> DEMO", body_style),
                Paragraph("<b>NOTICE:</b> " + escape(DEMO_NOTICE), body_style),
                Spacer(1, 8),
                Paragraph(escape(heading), styles["Heading2"]),
                Paragraph(escape(page_body), body_style),
            ]
        )
    doc.build(story)


def _write_docx(path: Path, title: str, body: str) -> None:
    document = Document()
    for page_number, (heading, page_body) in enumerate(_policy_sections(title, body)):
        if page_number:
            document.add_page_break()
        document.add_heading(title, level=0)
        for label, value in (
            ("Policy", title),
            ("Effective date", "2026-01-01"),
            ("Status", "DEMO"),
            ("Classification", "DEMO"),
            ("NOTICE", DEMO_NOTICE),
        ):
            paragraph = document.add_paragraph()
            paragraph.add_run(f"{label}: ").bold = True
            paragraph.add_run(value)
        document.add_heading(heading, level=1)
        document.add_paragraph(page_body)
    for section in document.sections:
        section.top_margin = Inches(0.7)
        section.bottom_margin = Inches(0.7)
    document.styles["Normal"].font.size = Pt(11)
    document.save(path)


def _write_pptx(path: Path, title: str, body: str) -> None:
    presentation = Presentation()
    presentation.slide_width = PptInches(10)
    presentation.slide_height = PptInches(7.5)
    for heading, page_body in _policy_sections(title, body):
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        title_box = slide.shapes.add_textbox(PptInches(0.6), PptInches(0.4), PptInches(8.8), PptInches(0.7))
        title_frame = title_box.text_frame
        title_frame.text = f"{title} - {heading}"
        title_run = title_frame.paragraphs[0].runs[0]
        title_run.font.size = PptPt(24)
        title_run.font.bold = True
        title_run.font.color.rgb = RGBColor(22, 75, 141)

        content = slide.shapes.add_textbox(PptInches(0.7), PptInches(1.35), PptInches(8.6), PptInches(5.6))
        frame = content.text_frame
        frame.word_wrap = True
        lines = [
            f"Policy: {title}",
            "Effective date: 2026-01-01",
            "Status: DEMO",
            "Classification: DEMO",
            f"NOTICE: {DEMO_NOTICE}",
            "",
            heading,
            page_body,
        ]
        frame.text = lines[0]
        for line in lines[1:]:
            paragraph = frame.add_paragraph()
            paragraph.text = line
            paragraph.font.size = PptPt(16 if line else 8)
        for paragraph in frame.paragraphs:
            if paragraph.text.startswith("NOTICE:"):
                paragraph.font.bold = True
                paragraph.font.color.rgb = RGBColor(160, 64, 0)
    presentation.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate fictional sample policy documents.")
    parser.add_argument(
        "--pdf-only",
        action="store_true",
        help="Regenerate only PDFs, leaving DOCX and PPTX files unchanged.",
    )
    arguments = parser.parse_args()
    POLICY_DIR.mkdir(parents=True, exist_ok=True)
    writers = {"pdf": _write_pdf, "docx": _write_docx, "pptx": _write_pptx}
    file_types = ("pdf",) if arguments.pdf_only else tuple(POLICIES)
    for file_type in file_types:
        policies = POLICIES[file_type]
        for title, body in policies:
            filename = title.lower().replace(" / ", "_").replace(" ", "_").replace("-", "_")
            output_path = POLICY_DIR / f"{filename}.{file_type}"
            writers[file_type](output_path, title, body)
    document_count = sum(len(POLICIES[file_type]) for file_type in file_types)
    print(f"Generated {document_count} demo policy documents in {POLICY_DIR}")


if __name__ == "__main__":
    main()
