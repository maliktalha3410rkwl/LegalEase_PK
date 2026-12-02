"""Database seeder for LegalEase PK.
Populates initial legal resources, standard templates, and administrator account.
"""

from datetime import datetime, timezone
import os
from app.extensions import db
from app.models import User, LegalResource, DocumentTemplate
from app.services.document_service import DOCUMENT_TYPES, compile_document_text


def seed_database():
    """Seed initial data if not already present."""
    # 1. Admin User
    admin_email = os.getenv('ADMIN_EMAIL', 'admin@legalease.pk').strip().lower()
    admin_pass = os.getenv('ADMIN_PASSWORD', 'AdminPassword123!')
    admin_user = User.query.filter_by(email=admin_email).first()
    if not admin_user:
        admin_user = User(
            name='LegalEase Administrator',
            email=admin_email,
            role='admin',
            preferred_language='en'
        )
        admin_user.set_password(admin_pass)
        db.session.add(admin_user)
    elif admin_user.role != 'admin':
        admin_user.role = 'admin'

    # 2. Regular Demo User
    demo_email = 'user@legalease.pk'
    demo_user = User.query.filter_by(email=demo_email).first()
    if not demo_user:
        demo_user = User(
            name='Tariq Mehmood',
            email=demo_email,
            role='user',
            preferred_language='en'
        )
        demo_user.set_password('UserPassword123!')
        db.session.add(demo_user)

    # 3. Default Curated Legal Resources
    if LegalResource.query.count() == 0:
        resources = [
            LegalResource(
                title="Punjab Rented Premises Act 2009: Tenancy Rights & Eviction Rules",
                category="Tenancy",
                summary="A comprehensive legal guide to residential and commercial tenancies, rent escalation limits, security deposits, and lawful grounds for eviction in Punjab.",
                content="""The Punjab Rented Premises Act, 2009 governs relationships between landlords and tenants in the province of Punjab.

Key Statutory Principles:
1. Mandatory Written Agreement: Every tenancy agreement must be in writing and attested or registered with the local Rent Registrar. An unregistered agreement incurs statutory penalties.
2. Rent Payment: Rent must be paid on or before the agreed date, or by the tenth day of each calendar month if no date is specified.
3. Eviction Grounds: A landlord cannot forcibly evict a tenant. Eviction applications can only be filed before the Rent Tribunal on grounds of:
   - Expiry of tenancy period.
   - Non-payment or default of agreed rent within 30 days of the due date.
   - Subletting without written permission.
   - Breach of agreed material conditions.
4. Security Deposit: Refundable upon peaceful handover of premises subject to adjustment for verified arrears or utility damage.
5. Adjudication: Disputes are disposed of expeditiously by specialized Special Rent Tribunals under summary procedure.""",
                source_url="http://punjablaws.gov.pk/laws/498.html",
                jurisdiction="Punjab, Pakistan",
                last_verified_at=datetime.now(timezone.utc),
                is_published=True
            ),
            LegalResource(
                title="Sindh Rented Premises Ordinance 1979: Tenancy Laws in Karachi & Hyderabad",
                category="Tenancy",
                summary="Statutory rules governing landlord and tenant obligations, fair rent determination, and eviction procedures in Sindh.",
                content="""The Sindh Rented Premises Ordinance, 1979 regulates tenancy disputes in urban areas of Sindh, notably Karachi and Hyderabad.

Salient Features:
1. Automatic Rent Increase: Under Section 8, in the absence of an agreed escalation clause, rent automatically increases by 10% every three years.
2. Eviction Petitions: Filed before the Rent Controller. Permissible grounds include:
   - Default in rent payment.
   - Bona fide personal requirement of the landlord, spouse, or children.
   - Subletting or impairment of the utility of the premises.
3. Fair Rent Determination: Either party may apply to the Rent Controller to assess fair rent considering prevailing neighborhood rates and local taxes.""",
                source_url="http://sindhlaws.gov.pk/",
                jurisdiction="Sindh, Pakistan",
                last_verified_at=datetime.now(timezone.utc),
                is_published=True
            ),
            LegalResource(
                title="Employment Rights & Termination: Standing Orders Ordinance 1968",
                category="Employment",
                summary="Statutory worker protections, notice periods, severance, and inquiry rules for industrial and commercial establishments in Pakistan.",
                content="""The Industrial and Commercial Employment (Standing Orders) Ordinance, 1968 sets minimum conditions of employment in establishments employing 20 or more workmen.

Key Protections:
1. Written Order of Appointment: Every employee must receive a formal appointment order defining job nature, wages, and terms.
2. Probationary Period: Statutory probation for permanent workmen is three months.
3. Termination of Permanent Employment: Requires one month's written notice or one month's gross wages in lieu of notice, with explicit reasons stated in writing.
4. Misconduct & Fair Inquiries: A workman cannot be dismissed for misconduct without a formal charge-sheet, opportunity of written defense, and an independent inquiry complying with natural justice principles.
5. Gratuity / Severance: Statutory gratuity of 30 days' wages for every completed year of service (or provident fund in lieu thereof).""",
                source_url="https://pakistancode.gov.pk/",
                jurisdiction="Pakistan Federal / Provincial",
                last_verified_at=datetime.now(timezone.utc),
                is_published=True
            ),
            LegalResource(
                title="Essentials of Valid Commercial Contracts: Contract Act 1872",
                category="Contracts",
                summary="Understanding offer, acceptance, lawful consideration, capacity, and grounds that render commercial agreements void under Pakistani law.",
                content="""The Contract Act, 1872 forms the foundation of commercial and civil transactions across Pakistan.

Section 10 Criteria for Enforceability:
All agreements are contracts if made:
- By the free consent of parties (without coercion, undue influence, fraud, or misrepresentation).
- For a lawful consideration and with a lawful object.
- Between parties competent to contract (major of sound mind, not disqualified).

Void Agreements (Sections 23 - 28):
- Agreements in restraint of trade (Section 27).
- Agreements in restraint of legal proceedings (Section 28).
- Agreements involving unlawful objects contrary to public policy.

Breach of Contract (Sections 73 - 74):
When a contract is broken, the injured party is entitled to compensation for natural loss or damage arising directly from the breach.""",
                source_url="https://pakistancode.gov.pk/",
                jurisdiction="All Pakistan",
                last_verified_at=datetime.now(timezone.utc),
                is_published=True
            ),
            LegalResource(
                title="Non-Judicial Stamp Paper, e-Stamping & Registration Act 1908",
                category="Formalities",
                summary="Practical steps to execute valid legal documents in Pakistan, e-stamp duty calculation, and mandatory registration requirements.",
                content="""Executing a legal draft in Pakistan requires compliance with statutory stamp duties and registration laws to ensure court admissibility.

1. E-Stamp Paper System:
Provincial governments (such as the Punjab e-Stamping system operated by the Bank of Punjab and Sindh Treasury) issue electronically verifiable stamp papers.
Agreements, deeds, and bonds must be printed directly onto this paper. Under Section 35 of the Stamp Act 1899, an insufficiently stamped document is inadmissible in court until impounded and validated with penalty.

2. Compulsory Registration (Section 17, Registration Act 1908):
The following documents must be registered with the Sub-Registrar:
- Instruments of gift of immovable property.
- Non-testamentary instruments transferring rights in immovable property exceeding PKR 100 in value.
- Leases of immovable property exceeding one year.

3. Attestation:
Agreements should be signed in the presence of two competent witnesses under Article 17 of the Qanun-e-Shahadat Order 1984, specifying their full names, residential addresses, and CNICs.""",
                source_url="https://pakistancode.gov.pk/",
                jurisdiction="All Pakistan",
                last_verified_at=datetime.now(timezone.utc),
                is_published=True
            )
        ]
        for res in resources:
            db.session.add(res)

    # 4. Default Document Templates
    if DocumentTemplate.query.count() == 0:
        for dtype, info in DOCUMENT_TYPES.items():
            # Seed English template
            sample_data_en = {f['name']: f"[{f['label_en'].upper()}]" for f in info['fields']}
            sample_text_en = compile_document_text(dtype, sample_data_en, 'en')
            tmpl_en = DocumentTemplate(
                title=f"Standard {info['name_en']}",
                document_type=dtype,
                language='en',
                template_content=sample_text_en,
                jurisdiction='Pakistan Federal',
                is_active=True
            )
            db.session.add(tmpl_en)

            # Seed Urdu template
            sample_data_ur = {f['name']: f"[{f['label_ur']}]" for f in info['fields']}
            sample_text_ur = compile_document_text(dtype, sample_data_ur, 'ur')
            tmpl_ur = DocumentTemplate(
                title=f"معیاری {info['name_ur']}",
                document_type=dtype,
                language='ur',
                template_content=sample_text_ur,
                jurisdiction='پاکستان (وفاقی و صوبائی)',
                is_active=True
            )
            db.session.add(tmpl_ur)

    db.session.commit()
